"""A API do Critério CRM.

Serve o funil: grupos, oportunidades, leads e, a partir do início da Etapa 2
(23/09/2026), o contrato que nasce de uma oportunidade aceita. Implantação e
carteira classificada continuam de fora — ainda não passam por aqui.

**Entrada (E1, 02/10/2026; e-mail e senha desde 05/10/2026, #89).** Com `CRM_ADMIN_EMAIL` no `.env`,
toda rota exige a sessão aberta com e-mail e senha; sem ela, com `CRM_ENTRA_TENANT_ID` e
`CRM_ENTRA_CLIENT_ID`, a entrada pela conta Microsoft. Nos dois casos vale a permissão do perfil
(`crm.acesso`), e cada gravação vai para o histórico de alterações com quem fez. **Sem nenhuma das
duas, a API segue sem login**, como antes do E1: só na máquina do CRM, escutando em `localhost`.
**Não publique a API em rede nenhuma sem a entrada configurada.**
"""

from __future__ import annotations

from pathlib import Path

import asyncio
from collections import defaultdict
import contextlib
from contextlib import asynccontextmanager
from types import SimpleNamespace
from datetime import date
from decimal import Decimal
from typing import Callable, Iterator, Literal

import sqlalchemy as sa
from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, object_session, selectinload, sessionmaker

from dataclasses import replace

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from crm.acesso import auditoria
from crm.acesso.auditoria import usuario_atual
from crm.acesso.catalogo import PUBLICAS, permissoes_da_rota
from crm.versao import identidade
from crm.acesso.entrada import (
    ConfiguracaoDeEntrada, ConfiguracaoDeSenha, EntradaRecusada, ler_configuracao, pessoa_do_email, pessoa_do_token,
    semear_administrador, validador_da_microsoft,
)
from crm.acesso.senha import Tentativas, ler_sessao
from crm.api import esquemas as e
from crm.api.acesso import quem_fez, roteador_do_acesso
from crm.api.inteligencia import roteador_de_inteligencia
from crm.api.metas import metas_vigentes, roteador_de_metas
from crm.api.parceiros import roteador_de_parceiros
from crm.api.ajustes import roteador_de_ajustes
from crm.api.base_de_conhecimento import roteador_da_base
from crm.api.sucesso import ServicosDaAta, roteador_do_sucesso, servicos_da_ata_reais
from crm.domain.alcada import motivo_da_alcada
from crm.domain.edicao_de_contrato import problema_na_edicao
from crm.api.abordagens import Servicos, roteador_de_abordagens, servicos_reais
from crm.api.backup import roteador as roteador_de_backup, roteador_da_migracao
from crm.api.classificacao import ServicosDeAnalise, parametros_vigentes, roteador as roteador_de_carteira, servicos_de_analise_reais
from crm.api.contatos import roteador as roteador_de_contatos
from crm.api.contatos import roteador_de_empresas
from crm.api.leads_do_meta import (
    ESTADO_DO_GOOGLE, buscador_do_google, buscador_real, laco_dos_leads_do_meta, roteador_de_leads_do_meta,
)
from crm.api.conversoes import enviadores_reais, laco_das_conversoes, roteador_de_conversoes
from crm.api.sdr import roteador as roteador_do_sdr
from crm.api.whatsapp_recebido import roteador_do_whatsapp_recebido
from crm.api.leads_do_site import PREFIXO as PREFIXO_PUBLICO, roteador_de_leads_do_site
from crm.api.respostas_do_sdr import clientes_reais, envio_real, laco_das_respostas, roteador_das_respostas
from crm.api.ficha import pendencias_de, roteador_da_ficha
from crm.api.propostas import roteador_de_propostas
from crm.api.busca_automatica import laco_da_busca
from crm.agente.disparo_do_questionario import Canais
from crm.api.disparo_do_questionario import canais_reais, laco_do_disparo
from crm.api.integracoes import Testadores, roteador_de_integracoes, testar_granola
from crm.api.granola import laco_do_granola, roteador_do_granola
from crm.granola.cliente import novo_http as http_real_do_granola
from crm.api.propostas_em_aberto import roteador_de_propostas_em_aberto
from crm.api.exportacao_da_composicao import roteador_da_exportacao_da_composicao
from crm.api.regimes_da_carteira import roteador_de_regimes_da_carteira
from crm.relatorios.cliente_e_cnpj import EmpresasDosClientes
from crm.api.kpis_lideranca import roteador_de_kpis
from crm.api.integralidade import roteador_de_lacunas
from crm.api.reajustes import roteador_de_reajustes
from crm.api.servicos_e_contratos import roteador_de_servicos_e_contratos
from crm.api.documento_de_contrato import roteador_do_documento_de_contrato
from crm.api.assinatura_de_contrato import roteador_da_assinatura
from crm.api.documentos import Leitor, roteador_de_documentos
from crm.indices.ipca import BuscarIpca
from crm.api.recebimentos import roteador_de_recebimentos
from crm.db.saidas import efetivar_saidas, laco_das_saidas
from crm import configuracao
from crm.api.questionarios import fonte_real, roteador_de_questionarios
from crm.questionario.endereco import BuscaDeEndereco, endereco_pelo_cnpj
from crm.questionario.fonte import FonteDeQuestionarios
from crm.carga.persistencia import CAMPOS as CAMPOS_DA_CARGA
from crm.db.base import agora
from crm.db.grupos import FusaoInvalida, desfazer_fusao, fundir_grupos
from crm.db import leads as regras_do_lead
from crm.db import excluir_oportunidade as regras_da_exclusao
from crm.db import excluir_contrato as regras_da_exclusao_do_contrato
from crm.db.modelos import (
    PedidoDeAprovacao,
    Contrato,
    Empresa,
    EventoDeContrato,
    FeeDeParceiro,
    FusaoDeGrupos,
    HistoricoDePreco,
    ReuniaoComLead,
    ExecucaoDeCarga,
    GrupoEconomico,
    Lead,
    OcorrenciaDeCarga,
    Oportunidade,
    Parceiro,
    PendenciaDaProposta,
    Proposta,
)
from crm.db.sessao import criar_engine, criar_fabrica_de_sessao, url_do_banco
from crm.domain import indicadores as regras_de_indicadores
from crm.domain.sugestoes_de_fusao import sugerir as sugerir_fusoes
from crm.domain.sugestoes_de_fusao import sugerir_clientes
from crm.domain import agenda as regras_da_agenda
from crm.domain import parceiros as regras_de_parceiros
from crm.domain import eventos_de_contrato as regras_de_eventos
from crm.domain import mrr as regras_de_mrr
from crm.domain import parcelas as regras_de_parcelas
from crm.domain import recortes as regras_de_recortes
from crm.relatorios.exportacao_de_contratos import LinhaDeContrato, gerar_planilha_de_contratos
from crm.relatorios.exportacao_do_funil import LinhaDoFunil, gerar_planilha_do_funil
from crm.domain.porte import DIRECIONADORES as DIRECIONADORES_DA_VOLUMETRIA
from crm.domain import porte as regras_de_porte
from crm.domain.servicos import (
    CATALOGO as CATALOGO_DE_SERVICOS, OUTRO, linha_do_servico, meses_no_ano, problema_na_descricao, problema_no_tema,
)
from crm.domain.listas import (
    AderenciaDaPromessa,
    SituacaoDaAprovacao,
    TemaDaExpectativa,
    ORIGEM_DA_MUDANCA_NO_CRM,
    IndiceDeReajuste,
    IniciativaDoEncerramento,
    LinhaServico,
    MotivoDeDescarte,
    MotivoDeEncerramento,
    MotivoRecusa,
    Origem,
    PapelContato,
    Situacao,
    SituacaoContrato,
    SituacaoGrupo,
    SituacaoLead,
    Temperatura,
    TipoCanal,
    TipoDeEventoDeContrato,
    TipoDeOcorrencia,
)
from crm.domain.listas import _CAPTADORES  # noqa: PLC2701 — única fonte da lista

__all__ = ["criar_app", "app"]

#: De onde a tela é servida durante o desenvolvimento.
ORIGENS_PERMITIDAS = ["http://localhost:5173", "http://127.0.0.1:5173"]


class _CorsMenosOPublico(CORSMiddleware):
    """O CORS da tela (só localhost, com credenciais) para toda a API, menos `/api/publico/`: ali cada rota
    responde o seu, com a origem salva na tela de Integrações (`crm.api.leads_do_site`). Sem a exceção, o
    "pode?" do navegador da landing page levaria 400 daqui antes de chegar à rota."""

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith(PREFIXO_PUBLICO):
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, send)

_fabrica: sessionmaker[Session] | None = None


def obter_sessao() -> Iterator[Session]:
    """Uma sessão por requisição, confirmada no fim ou desfeita por inteiro."""
    assert _fabrica is not None, "a aplicação não foi iniciada"
    sessao = _fabrica()
    try:
        yield sessao
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise
    finally:
        sessao.close()


def criar_app(
    fabrica: sessionmaker[Session] | None = None,
    servicos: Callable[[], Servicos] | None = None,
    servicos_de_analise: Callable[[], ServicosDeAnalise] | None = None,
    fonte_de_questionarios: Callable[[], FonteDeQuestionarios | None] | None = None,
    busca_de_endereco: BuscaDeEndereco | None = None,
    entrada: ConfiguracaoDeSenha | ConfiguracaoDeEntrada | None = None,
    validar_token: Callable[[str], dict] | None = None,
    servicos_da_ata: Callable[[], ServicosDaAta] | None = None,
    busca_automatica: bool | None = None,
    tentativas: Tentativas | None = None,
    canais_do_disparo: Callable[[], Canais | None] | None = None,
    disparo_automatico: bool | None = None,
    saidas_automaticas: bool | None = None,
    testadores: Testadores | None = None,
    buscar_ipca: BuscarIpca | None = None,
    leitores_de_anuncios: Callable[[], list] | None = None,
    enviadores_de_conversoes: Callable[[], list] | None = None,
    conversoes_automaticas: bool | None = None,
    busca_de_leads_do_meta: Callable[[], object] | None = None,
    leads_do_meta_automaticos: bool | None = None,
    busca_de_leads_do_google: Callable[[], object] | None = None,
    http_da_clicksign: Callable[[], object] | None = None,
    leitor_de_documentos: Leitor | None = None,
    respostas_automaticas: bool | None = None,
    ia_das_respostas: Callable[..., object] | None = None,
    envio_de_texto: Callable[[], object] | None = None,
    http_do_granola: Callable[[], object] | None = None,
    granola_automatico: bool | None = None,
) -> FastAPI:
    """Monta a aplicação. `fabrica` e `servicos` existem para o teste usar seu
    próprio banco e um agente falso, sem chave nem rede; `tentativas`, para o
    teste controlar o relógio do bloqueio de login; `buscar_ipca`, para o teste não ir ao Banco Central;
    `http_da_clicksign`, para o teste falar com uma Clicksign falsa; `http_do_granola`, com um Granola falso."""

    @asynccontextmanager
    async def ciclo_de_vida(_: FastAPI):
        global _fabrica
        _fabrica = fabrica or criar_fabrica_de_sessao(criar_engine(url_do_banco()))
        # Configuração pela tela (07/10/2026): o que está em Integrações vale mais que o ambiente.
        configuracao.registrar_fabrica(_fabrica)
        # Modo e-mail e senha: a conta de `CRM_ADMIN_EMAIL` nasce aqui, antes do primeiro pedido.
        # Falta de senha inicial ou senha curta impede a subida, com a frase do que falta.
        if isinstance(config_de_entrada, ConfiguracaoDeSenha):
            with _fabrica() as sessao:
                semear_administrador(sessao, config_de_entrada)
        # Busca automática dos questionários (02/10/2026): ligada no uso real; no teste, só se pedir.
        ligada = busca_automatica if busca_automatica is not None else fabrica is None
        tarefa = asyncio.create_task(
            laco_da_busca(_fabrica, fonte_de_questionarios or fonte_real, endereco)
        ) if ligada else None
        # Disparo do lembrete e do agradecimento do questionário (06/10/2026): o laço sobe no uso real e
        # só envia com CRM_DISPARO_DO_QUESTIONARIO=true; no teste, só se pedir.
        com_disparo = disparo_automatico if disparo_automatico is not None else fabrica is None
        disparo = asyncio.create_task(
            laco_do_disparo(_fabrica, canais_do_disparo or canais_reais)
        ) if com_disparo else None
        # Saída efetiva de contrato em aviso (10/10/2026): passa a Encerrado no dia anunciado, sem ninguém voltar ao CRM.
        com_saidas = saidas_automaticas if saidas_automaticas is not None else fabrica is None
        saidas = asyncio.create_task(laco_das_saidas(_fabrica)) if com_saidas else None
        # Devolução das conversões ao Meta e ao Google (14/10/2026): o laço sobe no uso real e só envia com a
        # devolução ligada em Configurações › Integrações; no teste, só se pedir.
        com_conversoes = conversoes_automaticas if conversoes_automaticas is not None else fabrica is None
        conversoes = asyncio.create_task(
            laco_das_conversoes(_fabrica, enviadores_de_conversoes or enviadores_reais)
        ) if com_conversoes else None
        # Leads do formulário do Meta (14/10/2026): o laço sobe no uso real e só busca com a entrada ligada em
        # Configurações › Integrações; no teste, só se pedir.
        com_leads_do_meta = leads_do_meta_automaticos if leads_do_meta_automaticos is not None else fabrica is None
        leads_do_meta = asyncio.create_task(
            laco_dos_leads_do_meta(_fabrica, busca_de_leads_do_meta or buscador_real)
        ) if com_leads_do_meta else None
        # Leads do formulário do Google Ads (14/10/2026): o mesmo laço, com o seu estado; liga junto com o do Meta.
        leads_do_google = asyncio.create_task(laco_dos_leads_do_meta(
            _fabrica, busca_de_leads_do_google or buscador_do_google, estado=ESTADO_DO_GOOGLE)
        ) if com_leads_do_meta else None
        # Respostas do SDR de IA no WhatsApp (23/10/2026): o laço sobe no uso real e só responde com o modo
        # ligado em Configurações › Integrações › Respostas do SDR; no teste, só se pedir.
        com_respostas = respostas_automaticas if respostas_automaticas is not None else fabrica is None
        respostas = asyncio.create_task(laco_das_respostas(
            _fabrica, ia_das_respostas or clientes_reais, envio_de_texto or envio_real)
        ) if com_respostas else None
        # Notas do Granola (23/10/2026): o laço sobe no uso real e só busca com a busca ligada em
        # Configurações › Integrações › Granola; no teste, só se pedir.
        com_granola = granola_automatico if granola_automatico is not None else fabrica is None
        granola = asyncio.create_task(laco_do_granola(_fabrica, http_granola)) if com_granola else None
        try:
            yield
        finally:
            for t in (tarefa, disparo, saidas, conversoes, leads_do_meta, leads_do_google, respostas, granola):
                if t is not None:
                    t.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await t
            configuracao.registrar_fabrica(None)

    # Entrada: no uso real, lida do `.env`; no teste (que passa a própria `fabrica`), só se o teste mandar.
    # `.env` que pede o modo senha sem segredo para aqui mesmo (`EntradaMalConfigurada`): a API não sobe.
    config_de_entrada = entrada if (entrada is not None or fabrica is not None) else ler_configuracao()
    http_granola = http_do_granola or http_real_do_granola
    # Com login, sem /docs, /redoc nem /openapi.json: na internet, o mapa das rotas não fica à vista
    # de quem não entrou (#89, 05/10/2026). Sem login (só na máquina), seguem para o desenvolvimento.
    com_login = config_de_entrada is not None
    api = FastAPI(
        title="Critério CRM",
        version="0.1.0",
        summary="Funil comercial. Entrada conforme o `.env` — ver o aviso no módulo.",
        lifespan=ciclo_de_vida,
        docs_url=None if com_login else "/docs",
        redoc_url=None if com_login else "/redoc",
        openapi_url=None if com_login else "/openapi.json",
    )
    @api.get("/health", include_in_schema=False)
    def saude() -> dict[str, str]:
        """Para o healthcheck do container (05/10/2026). Fora de `/api`: o login não o pega, e o
        proxy da tela não o repassa para fora. **Não consulta o banco, de propósito:** a API não sobe
        sem banco (o administrador é semeado ao subir) e a conexão perdida se refaz sozinha
        (`pool_pre_ping`); um soluço do PostgreSQL marcaria a API como doente sem nada nela a corrigir.
        Diz só que o processo está de pé e respondendo."""
        return {"status": "healthy"}

    @api.get("/api/versao", tags=["referência"])
    def versao() -> dict[str, str | None]:
        """O build que está no ar: commit publicado e data do build da API (`crm.versao`). A tela o mostra
        na barra lateral, ao lado do nome "Critério"."""
        return identidade()

    validador: list[Callable[[str], dict]] = [validar_token] if validar_token else []

    def _validar(token: str) -> dict:
        if not validador:
            validador.append(validador_da_microsoft(config_de_entrada))
        return validador[0](token)

    auditoria.ligar()
    modo_senha = isinstance(config_de_entrada, ConfiguracaoDeSenha)

    @api.middleware("http")
    async def exigir_entrada(request: Request, call_next):
        caminho, metodo = request.url.path, request.method
        if config_de_entrada is None or not caminho.startswith("/api") or metodo == "OPTIONS" or caminho in PUBLICAS:
            return await call_next(request)
        autorizacao = request.headers.get("authorization", "")
        if not autorizacao.lower().startswith("bearer "):
            pedido = "Entre com e-mail e senha para usar o CRM." if modo_senha else "Entre com a conta Microsoft para usar o CRM."
            return JSONResponse({"detail": pedido}, status_code=401)
        token = autorizacao[7:].strip()

        def identificar():
            # Modo senha: o token só diz o e-mail e o carimbo da senha; perfil, "ativo" e a senha
            # atual vêm do banco, a cada pedido.
            achar = (lambda s: pessoa_do_email(s, *(ler_sessao(token, config_de_entrada.segredo) or (None, None)))) \
                if modo_senha else (lambda s: pessoa_do_token(s, _validar(token), config_de_entrada))
            sessao = _fabrica()
            try:
                return achar(sessao)
            finally:
                sessao.close()

        try:
            quem = await run_in_threadpool(identificar)
        except EntradaRecusada as recusa:
            return JSONResponse({"detail": recusa.mensagem}, status_code=recusa.status)
        exigidas = permissoes_da_rota(metodo, caminho)
        if exigidas is None:
            return JSONResponse({"detail": "Esta ação não tem permissão definida: fale com quem administra o CRM."}, status_code=403)
        if not quem.pode(*exigidas):
            return JSONResponse({"detail": "O seu perfil não libera esta ação."}, status_code=403)
        marca = usuario_atual.set(replace(quem, rota=f"{metodo} {caminho}"[:200]))
        try:
            return await call_next(request)
        finally:
            usuario_atual.reset(marca)

    api.add_middleware(
        _CorsMenosOPublico,
        allow_origins=ORIGENS_PERMITIDAS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    _registrar(api)
    api.include_router(roteador_de_backup(lambda: _fabrica.kw["bind"]))
    # Migrar do CRM local para a nuvem (10/10/2026): o backup de antes vai para o volume de backups do servidor
    # (/app/backups) ou, fora dele, para ~/Backups-CRM.
    api.include_router(roteador_da_migracao(
        lambda: _fabrica.kw["bind"],
        lambda: Path("/app/backups") if Path("/app/backups").is_dir() else Path.home() / "Backups-CRM",
    ))
    api.include_router(
        roteador_de_abordagens(obter_sessao, lambda: _fabrica, servicos or servicos_reais)
    )
    api.include_router(roteador_de_contatos(obter_sessao))
    api.include_router(roteador_de_parceiros(obter_sessao))
    api.include_router(roteador_de_reajustes(obter_sessao, buscar_ipca))
    api.include_router(roteador_de_servicos_e_contratos(obter_sessao))
    api.include_router(roteador_do_documento_de_contrato(obter_sessao))
    api.include_router(roteador_de_documentos(obter_sessao, lambda: _fabrica, leitor_de_documentos))
    api.include_router(roteador_da_assinatura(obter_sessao, lambda: _fabrica, leitor_de_documentos, http_da_clicksign))
    api.include_router(roteador_de_carteira(obter_sessao, servicos_de_analise or servicos_de_analise_reais))
    api.include_router(roteador_de_empresas(obter_sessao))
    api.include_router(roteador_de_leads_do_meta(obter_sessao, busca_de_leads_do_meta or buscador_real))
    api.include_router(roteador_de_leads_do_meta(
        obter_sessao, busca_de_leads_do_google or buscador_do_google, ESTADO_DO_GOOGLE,
        prefixo="/api/sdr/leads-do-google", plataforma="Google"))
    api.include_router(roteador_de_conversoes(obter_sessao, enviadores_de_conversoes or enviadores_reais))
    api.include_router(roteador_do_sdr(obter_sessao, canais_do_disparo or canais_reais,
                                       **({"leitores": leitores_de_anuncios} if leitores_de_anuncios else {})))
    api.include_router(roteador_da_base(obter_sessao))
    # Endereço pelo CNPJ na importação do questionário: a BrasilAPI no uso real; no teste (que passa a
    # própria `fabrica`), só se o teste mandar uma busca — teste não sai para a rede.
    endereco = busca_de_endereco or (None if fabrica is not None else endereco_pelo_cnpj)
    api.include_router(roteador_de_questionarios(obter_sessao, fonte_de_questionarios or fonte_real, endereco))
    api.include_router(roteador_de_integracoes(
        obter_sessao, fonte_de_questionarios or fonte_real,
        testadores or Testadores(granola=lambda _: testar_granola(http_granola))))
    api.include_router(roteador_do_granola(obter_sessao, http_granola))
    api.include_router(roteador_do_whatsapp_recebido(obter_sessao))
    api.include_router(roteador_de_leads_do_site(obter_sessao))
    api.include_router(roteador_das_respostas(obter_sessao, envio_de_texto or envio_real))
    api.include_router(roteador_de_kpis(obter_sessao))
    api.include_router(roteador_de_lacunas(obter_sessao))
    api.include_router(roteador_de_recebimentos(obter_sessao))
    api.include_router(roteador_de_propostas(obter_sessao, servicos_da_ata or servicos_da_ata_reais))
    api.include_router(roteador_da_ficha(obter_sessao))
    api.include_router(roteador_de_metas(obter_sessao))
    api.include_router(roteador_de_inteligencia(obter_sessao))
    api.include_router(roteador_de_propostas_em_aberto(obter_sessao))
    api.include_router(roteador_da_exportacao_da_composicao(obter_sessao))
    api.include_router(roteador_de_regimes_da_carteira(obter_sessao))
    api.include_router(roteador_do_sucesso(obter_sessao, servicos_da_ata or servicos_da_ata_reais))
    api.include_router(roteador_de_ajustes(obter_sessao))
    api.include_router(roteador_do_acesso(obter_sessao, lambda: config_de_entrada, tentativas))
    return api


def _valores(enum) -> list[str]:
    return [membro.value for membro in enum]


def _resumo_de(oportunidade: Oportunidade, nome_do_grupo: str | None) -> e.OportunidadeResumo:
    resumo = e.OportunidadeResumo.model_validate(oportunidade)
    _empresa_no_resumo(resumo, oportunidade)
    resumo.grupo_nome = nome_do_grupo
    return resumo


def _empresa_no_resumo(saida: e.OportunidadeResumo, oportunidade: Oportunidade) -> None:
    """Razão social e CNPJ da empresa da oportunidade, para a tela mostrar sem outra consulta."""
    if oportunidade.empresa is not None:
        saida.empresa_razao_social = oportunidade.empresa.razao_social
        saida.empresa_cnpj = oportunidade.empresa.cnpj


def _trocar_parceiro(sessao: Session, oportunidade: Oportunidade, parceiro_id: int | None) -> None:
    """Liga (ou desliga) a oportunidade a um parceiro do Funil de Parceiros (19/10/2026). Ligar põe o nome do parceiro
    no canal e a originação como data da indicação; desligar não vale se já houver fee calculado."""
    if parceiro_id == oportunidade.parceiro_id:
        return
    if parceiro_id is None:
        if sessao.scalar(sa.select(sa.func.count()).select_from(FeeDeParceiro)
                         .where(FeeDeParceiro.oportunidade_id == oportunidade.id)):
            raise HTTPException(409, "esta indicação já tem fee calculado: recuse o fee no Funil de Parceiros antes")
        oportunidade.parceiro_id = None
        oportunidade.indicacao_validada_em = oportunidade.indicacao_recusada = None
        return
    parceiro = sessao.get(Parceiro, parceiro_id)
    if parceiro is None:
        raise HTTPException(404, "parceiro não encontrado")
    oportunidade.parceiro_id = parceiro.id
    oportunidade.canal = parceiro.nome
    if oportunidade.tipo_canal not in (TipoCanal.PARCEIROS, TipoCanal.ADVOGADOS):
        oportunidade.tipo_canal = TipoCanal.PARCEIROS
    oportunidade.indicacao_recebida_em = (oportunidade.indicacao_recebida_em or oportunidade.data_colocacao
                                          or date.today())


def _detalhe_de(oportunidade: Oportunidade, nome_do_grupo: str | None) -> e.OportunidadeDetalhe:
    """O detalhe, com a sugestão da régua de porte calculada na hora — ela
    nunca é gravada, então recalcula a cada leitura (ver `crm.domain.porte`)."""
    detalhe = e.OportunidadeDetalhe.model_validate(oportunidade)
    detalhe.grupo_nome = nome_do_grupo
    _empresa_no_resumo(detalhe, oportunidade)
    sessao = object_session(oportunidade)
    detalhe.tem_contrato = sessao is not None and oportunidade.id is not None and sessao.scalar(
        sa.select(Contrato.id).where(Contrato.oportunidade_id == oportunidade.id).limit(1)
    ) is not None
    if sessao is not None and oportunidade.id is not None:
        detalhe.reunioes_com_o_lead = sessao.scalar(
            sa.select(sa.func.count(ReuniaoComLead.id)).where(ReuniaoComLead.oportunidade_id == oportunidade.id)
        ) or 0
    volumetria = regras_de_porte.Volumetria(
        documentos_fiscais_mes=oportunidade.documentos_fiscais_mes,
        lancamentos_contabeis_mes=oportunidade.lancamentos_contabeis_mes,
        pagamentos_mes=oportunidade.pagamentos_mes,
        contas_bancarias=oportunidade.contas_bancarias,
        conciliacoes_cartao_mes=oportunidade.conciliacoes_cartao_mes,
        empregados_clt=oportunidade.empregados_clt,
        admissoes_desligamentos_mes=oportunidade.admissoes_desligamentos_mes,
        cnpjs_no_escopo=oportunidade.cnpjs_no_escopo,
        tomadores_de_servico=oportunidade.tomadores_de_servico,
        servicos_contratados_alem_do_primeiro=oportunidade.servicos_contratados_alem_do_primeiro,
        tem_consolidacao_de_grupo=oportunidade.tem_consolidacao_de_grupo,
        e_auditada=oportunidade.e_auditada,
    )
    sugestao = regras_de_porte.sugerir_porte(volumetria)
    detalhe.sugestao_de_porte = e.SugestaoDePorteResposta(
        calculavel=sugestao.calculavel,
        pontuacao=sugestao.pontuacao,
        porte=sugestao.porte.value if sugestao.porte else None,
        horas_base=sugestao.horas_base,
        direcionadores_aplicados=sugestao.direcionadores_aplicados,
    )
    return detalhe


def _resumo_de_contrato(contrato: Contrato, nome_do_grupo: str | None) -> e.ContratoResumo:
    resumo = e.ContratoResumo.model_validate(contrato)
    resumo.grupo_nome = nome_do_grupo
    if contrato.empresa is not None:
        resumo.empresa_nome = " · ".join(n for n in (contrato.empresa.razao_social, contrato.empresa.nome_fantasia) if n)
        resumo.empresa_cnpj = contrato.empresa.cnpj
    return resumo


def _pendente(sessao: Session, contrato_id: int) -> PedidoDeAprovacao | None:
    return sessao.scalar(
        sa.select(PedidoDeAprovacao).where(
            PedidoDeAprovacao.contrato_id == contrato_id,
            PedidoDeAprovacao.situacao == SituacaoDaAprovacao.AGUARDANDO,
        )
    )


def _detalhe_de_contrato(contrato: Contrato, nome_do_grupo: str | None) -> e.ContratoDetalhe:
    detalhe = e.ContratoDetalhe.model_validate(contrato)
    detalhe.grupo_nome = nome_do_grupo
    sessao = Session.object_session(contrato)
    pendente = _pendente(sessao, contrato.id) if sessao is not None else None
    if pendente is not None:
        detalhe.aprovacao_pendente = _resposta_da_aprovacao(pendente)
    return detalhe


def _aplicar_parcelas(registro: Oportunidade | Contrato, mudancas: dict, precos_antes: tuple) -> None:
    """Grava as parcelas que vieram (28/10/2026) e confere a soma contra o valor total, também quando só o preço
    mudou. Lista vazia apaga as parcelas."""
    if "parcelas" in mudancas:
        vindas = mudancas.pop("parcelas") or []
        registro.parcelas = regras_de_parcelas.gravar(
            regras_de_parcelas.Parcela(p["vencimento"], Decimal(p["valor"])) for p in vindas)
    elif (registro.preco_mensal, registro.preco_anual) == precos_antes:
        return
    problema = regras_de_parcelas.problema_nas_parcelas(
        regras_de_parcelas.ler(registro.parcelas),
        regras_de_parcelas.total_do_servico(registro.preco_anual, registro.preco_mensal))
    if problema:
        raise HTTPException(422, problema)


def _resposta_da_aprovacao(p: PedidoDeAprovacao) -> e.AprovacaoResposta:
    r = e.AprovacaoResposta.model_validate(p)
    r.grupo_nome = p.contrato.grupo.nome
    return r


def _gravar_evento(
    sessao: Session, contrato: Contrato, pedido: regras_de_eventos.Pedido, efeito: dict[str, object]
) -> EventoDeContrato:
    """Grava o evento com o antes e o depois e aplica o efeito no contrato."""
    evento = EventoDeContrato(
        contrato_id=contrato.id,
        tipo=pedido.tipo,
        data_do_evento=pedido.data_do_evento,
        descricao=pedido.descricao,
        motivo_categoria=pedido.motivo_categoria,
        iniciativa=pedido.iniciativa,
        preco_mensal_anterior=contrato.preco_mensal,
        preco_mensal_novo=efeito.get("preco_mensal"),
        preco_anual_anterior=contrato.preco_anual,
        preco_anual_novo=efeito.get("preco_anual"),
        escopo_anterior=contrato.escopo,
        escopo_novo=efeito.get("escopo"),
        data_fim_anterior=contrato.data_fim,
        data_fim_nova=efeito.get("data_fim"),
        data_da_saida=(pedido.data_da_saida or pedido.data_do_evento) if pedido.tipo is TipoDeEventoDeContrato.ENCERRAMENTO else None,
    )
    sessao.add(evento)
    for campo, valor in efeito.items():
        setattr(contrato, campo, valor)
    sessao.flush()
    return evento


def _registrar(api: FastAPI) -> None:
    # ------------------------------------------------------------------ listas
    @api.get("/api/listas", response_model=e.Listas, tags=["referência"])
    def listas(sessao: Session = Depends(obter_sessao, scope="function")) -> e.Listas:
        """As listas controladas, para a tela montar os seletores.

        `servicos` não é enum do domínio — é texto livre da planilha, então
        vem do banco, não de código. `crm.carga.planilha_2026` já registra os
        oito valores reais nas 155 propostas de 2026.
        """
        servicos = sessao.scalars(
            sa.select(Oportunidade.servico)
            .where(Oportunidade.servico.is_not(None))
            .distinct()
            .order_by(Oportunidade.servico)
        ).all()
        return e.Listas(
            situacoes=_valores(Situacao),
            situacoes_de_lead=_valores(SituacaoLead),
            temperaturas=_valores(Temperatura),
            tipos_de_canal=_valores(TipoCanal),
            tipos_de_canal_em_operacao=[c.value for c in TipoCanal if c.em_operacao],
            motivos_de_recusa=_valores(MotivoRecusa),
            motivos_de_encerramento=_valores(MotivoDeEncerramento),
            iniciativas_de_encerramento=_valores(IniciativaDoEncerramento),
            papeis_de_contato=_valores(PapelContato),
            linhas_de_servico=_valores(LinhaServico),
            situacoes_de_grupo=_valores(SituacaoGrupo),
            captadores=sorted(_CAPTADORES),
            portes=[p.value for p in regras_de_porte.Porte],
            servicos=list(servicos),
            motivos_de_descarte=_valores(MotivoDeDescarte),
            aderencias=_valores(AderenciaDaPromessa),
            temas_de_expectativa=_valores(TemaDaExpectativa),
            indices_de_reajuste=_valores(IndiceDeReajuste),
        )

    @api.get("/api/servicos", response_model=list[e.ServicoDoCatalogo], tags=["listas"])
    def catalogo_de_servicos() -> list[e.ServicoDoCatalogo]:
        """O catálogo do pop-up de serviços e do roteiro do SDR de IA. Sem preço."""
        return [
            e.ServicoDoCatalogo(
                nome=s.nome,
                nome_por_extenso=s.nome_por_extenso,
                linha=s.linha,
                recorrente=s.linha is LinhaServico.C1,
                meses_no_ano=s.meses_no_ano,
                para_quem=s.para_quem,
                perguntas=[e.PerguntaDoCatalogo(texto=p.texto, direcionador=p.direcionador) for p in s.perguntas],
                fora_do_perfil=list(s.fora_do_perfil),
                transbordo=s.transbordo,
                nomes_antigos=list(s.nomes_antigos),
                rascunho=s.rascunho,
                temas=[
                    e.TemaDoCatalogo(
                        nome=t.nome,
                        perguntas=[e.PerguntaDoCatalogo(texto=p.texto, direcionador=p.direcionador) for p in t.perguntas],
                    )
                    for t in s.temas
                ],
            )
            for s in CATALOGO_DE_SERVICOS
        ]

    @api.get("/api/servicos/pedidos", response_model=list[e.PedidoDeServicoNovo], tags=["listas"])
    def pedidos_de_servico_novo(sessao: Session = Depends(obter_sessao, scope="function")) -> list[e.PedidoDeServicoNovo]:
        """Todo "Outro" registrado, o mais recente primeiro — para decidir o que
        entra no catálogo."""
        pedidos = [
            e.PedidoDeServicoNovo(
                onde="Oportunidade", id=o.id, nome=o.nome, descricao=o.servico_descricao or "",
                registrado_em=o.criado_em,
            )
            for o in sessao.scalars(sa.select(Oportunidade).where(Oportunidade.servico == OUTRO))
        ] + [
            e.PedidoDeServicoNovo(
                onde="Lead", id=l.id, nome=l.nome, descricao=l.interesse_descricao or "",
                registrado_em=l.criado_em,
            )
            for l in sessao.scalars(sa.select(Lead).where(Lead.interesse == OUTRO))
        ]
        return sorted(pedidos, key=lambda p: p.registrado_em, reverse=True)

    # ------------------------------------------------------------------ grupos
    @api.get("/api/grupos", response_model=e.Pagina[e.GrupoResumo], tags=["grupos"])
    def listar_grupos(
        sessao: Session = Depends(obter_sessao, scope="function"),
        busca: str | None = None,
        incluir_fundidos: bool = False,
        limite: int = Query(default=50, le=500),
        salto: int = 0,
    ) -> e.Pagina[e.GrupoResumo]:
        quantas = (
            sa.select(sa.func.count(Oportunidade.id))
            .where(Oportunidade.grupo_id == GrupoEconomico.id)
            .scalar_subquery()
        )
        consulta = sa.select(GrupoEconomico, quantas)
        if not incluir_fundidos:
            consulta = consulta.where(GrupoEconomico.fundido_em_id.is_(None))
        if busca:
            consulta = consulta.where(GrupoEconomico.nome.ilike(f"%{busca}%"))

        total = sessao.scalar(
            sa.select(sa.func.count()).select_from(consulta.subquery())
        )
        linhas = sessao.execute(
            consulta.order_by(quantas.desc(), GrupoEconomico.nome)
            .offset(salto)
            .limit(limite)
        ).all()

        itens = []
        for grupo, quantidade in linhas:
            resumo = e.GrupoResumo.model_validate(grupo)
            resumo.quantas_oportunidades = quantidade or 0
            itens.append(resumo)
        return e.Pagina(total=total or 0, itens=itens)

    @api.get("/api/grupos/{grupo_id:int}", response_model=e.GrupoResumo, tags=["grupos"])
    def obter_grupo(grupo_id: int, sessao: Session = Depends(obter_sessao, scope="function")) -> e.GrupoResumo:
        """Um grupo pelo id (18/10/2026): o nome numa composição abre o card dele."""
        grupo = sessao.get(GrupoEconomico, grupo_id)
        if grupo is None:
            raise HTTPException(404, "grupo não encontrado")
        resumo = e.GrupoResumo.model_validate(grupo)
        resumo.quantas_oportunidades = sessao.scalar(
            sa.select(sa.func.count(Oportunidade.id)).where(Oportunidade.grupo_id == grupo.id)
        ) or 0
        return resumo

    @api.patch("/api/grupos/{grupo_id}", response_model=e.GrupoResumo, tags=["grupos"])
    def editar_grupo(
        grupo_id: int, corpo: e.GrupoEdicao, sessao: Session = Depends(obter_sessao, scope="function"),
    ) -> e.GrupoResumo:
        """Corrige nome, responsável CS e observação. Só o que vier no corpo muda."""
        grupo = sessao.get(GrupoEconomico, grupo_id)
        if grupo is None:
            raise HTTPException(404, "grupo não encontrado")
        for campo, valor in corpo.model_dump(exclude_unset=True).items():
            setattr(grupo, campo, valor)
        sessao.flush()
        resumo = e.GrupoResumo.model_validate(grupo)
        resumo.quantas_oportunidades = sessao.scalar(
            sa.select(sa.func.count(Oportunidade.id)).where(Oportunidade.grupo_id == grupo.id)
        ) or 0
        return resumo

    @api.get(
        "/api/grupos/sugestoes-de-fusao", response_model=list[e.SugestaoDeFusao], tags=["grupos"]
    )
    def sugestoes_de_fusao(sessao: Session = Depends(obter_sessao, scope="function")) -> list[e.SugestaoDeFusao]:
        """Blocos de grupos que parecem ser o mesmo cliente. **Não funde nada**:
        quem confirma é uma pessoa, pelo `POST /api/grupos/{id}/fundir`."""
        quantas = (
            sa.select(sa.func.count(Oportunidade.id))
            .where(Oportunidade.grupo_id == GrupoEconomico.id)
            .scalar_subquery()
        )
        linhas = sessao.execute(
            sa.select(GrupoEconomico, quantas).where(GrupoEconomico.fundido_em_id.is_(None))
        ).all()
        resumos: dict[int, e.GrupoResumo] = {}
        for grupo, quantidade in linhas:
            r = e.GrupoResumo.model_validate(grupo)
            r.quantas_oportunidades = quantidade or 0
            resumos[grupo.id] = r
        por_nome = list(sugerir_fusoes(resumos.values()))

        # Prospect que já é cliente: cruza pelo nome das empresas de cada grupo.
        empresas_do_grupo: dict[int, list[str]] = {}
        for gid, razao in sessao.execute(sa.select(Empresa.grupo_id, Empresa.razao_social)):
            empresas_do_grupo.setdefault(gid, []).append(razao)

        def com_empresas(r: e.GrupoResumo) -> SimpleNamespace:
            return SimpleNamespace(id=r.id, nome=r.nome, quantas_oportunidades=r.quantas_oportunidades,
                                   empresas=empresas_do_grupo.get(r.id, []))

        # Alvos: clientes da carteira (têm empresa cadastrada). Candidatos: grupos **sem** empresa,
        # sejam prospects ou clientes não recorrentes (proposta aceita, sem contrato): é onde ficam
        # os nomes digitados pelo comercial ("ASM retomada… - 3AW") que duplicam um cliente da carteira.
        todos = [com_empresas(r) for r in resumos.values()]
        clientes = [g for g, r in zip(todos, resumos.values()) if r.situacao is SituacaoGrupo.CLIENTE and g.empresas]
        prospects = [g for g, r in zip(todos, resumos.values())
                     if not g.empresas and r.situacao in (SituacaoGrupo.PROSPECT, SituacaoGrupo.CLIENTE)]
        ja_juntos = [set(s.ids) for s in por_nome]
        do_cliente = [
            s for s in sugerir_clientes(prospects, clientes)
            if not any(set(s.ids) <= bloco for bloco in ja_juntos)  # já veio numa sugestão por nome
        ]
        return [
            e.SugestaoDeFusao(
                confianca=s.confianca,
                motivo=s.motivo,
                principal_id=s.principal_id,
                grupos=[resumos[i] for i in s.ids],
            )
            for s in [*por_nome, *do_cliente]
        ]

    def _fusao_feita(f: FusaoDeGrupos, nomes: dict[int, str], absorvidos: dict[int, GrupoEconomico]) -> e.FusaoFeita:
        m = f.movidos or {}
        a = absorvidos.get(f.absorvido_id)
        return e.FusaoFeita(
            id=f.id, principal_id=f.principal_id, principal_nome=nomes.get(f.principal_id, "?"),
            absorvido_id=f.absorvido_id, absorvido_nome=nomes.get(f.absorvido_id, "?"),
            feita_em=f.feita_em, desfeita_em=f.desfeita_em, reconstruida=f.reconstruida,
            empresas=len(m.get("empresa", [])), oportunidades=len(m.get("oportunidade", [])),
            contatos=len(m.get("pessoa_contato", [])), contratos=len(m.get("contrato", [])),
            pode_desfazer=f.desfeita_em is None and a is not None and a.fundido_em_id == f.principal_id,
        )

    @api.get("/api/grupos/fusoes", response_model=list[e.FusaoFeita], tags=["grupos"])
    def listar_fusoes(
        sessao: Session = Depends(obter_sessao, scope="function"),
        incluir_desfeitas: bool = False,
        limite: int = Query(default=100, le=500),
    ) -> list[e.FusaoFeita]:
        """As fusões feitas, da mais recente para a mais antiga, para poderem ser desfeitas."""
        consulta = sa.select(FusaoDeGrupos).order_by(FusaoDeGrupos.id.desc()).limit(limite)
        if not incluir_desfeitas:
            consulta = consulta.where(FusaoDeGrupos.desfeita_em.is_(None))
        fusoes = list(sessao.scalars(consulta))
        ids = {i for f in fusoes for i in (f.principal_id, f.absorvido_id)}
        grupos = {g.id: g for g in sessao.scalars(sa.select(GrupoEconomico).where(GrupoEconomico.id.in_(ids)))} if ids else {}
        return [_fusao_feita(f, {i: g.nome for i, g in grupos.items()}, grupos) for f in fusoes]

    @api.post("/api/grupos/fusoes/{fusao_id}/desfazer", response_model=e.FusaoFeita, tags=["grupos"])
    def desfazer(fusao_id: int, sessao: Session = Depends(obter_sessao, scope="function")) -> e.FusaoFeita:
        """Desfaz a fusão: devolve ao grupo absorvido o que foi movido e o reabre."""
        f = sessao.get(FusaoDeGrupos, fusao_id)
        if f is None:
            raise HTTPException(404, "fusão não encontrada")
        try:
            desfazer_fusao(sessao, f)
        except FusaoInvalida as erro:
            raise HTTPException(409, str(erro)) from erro
        grupos = {g.id: g for g in sessao.scalars(sa.select(GrupoEconomico).where(GrupoEconomico.id.in_([f.principal_id, f.absorvido_id])))}
        return _fusao_feita(f, {i: g.nome for i, g in grupos.items()}, grupos)

    @api.post("/api/grupos/{grupo_id}/fundir", response_model=e.GrupoResumo, tags=["grupos"])
    def fundir(
        grupo_id: int, corpo: e.Fusao, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> e.GrupoResumo:
        """Absorve outro grupo neste. O absorvido **não é apagado**."""
        principal = sessao.get(GrupoEconomico, grupo_id)
        absorvido = sessao.get(GrupoEconomico, corpo.absorvido_id)
        if principal is None or absorvido is None:
            raise HTTPException(404, "grupo não encontrado")
        try:
            fundir_grupos(sessao, principal, absorvido)
        except FusaoInvalida as erro:
            raise HTTPException(409, str(erro)) from erro
        return e.GrupoResumo.model_validate(principal)

    # ----------------------------------------------------------- oportunidades
    def _consulta_de_oportunidades(
        situacao: list[Situacao] | None,
        captador: list[str] | None,
        tipo_canal: list[TipoCanal] | None,
        temperatura: list[Temperatura] | None,
        grupo_id: int | None,
        busca: str | None,
        data_tipo: Literal["colocacao", "aceite"] | None = None,
        data_de: date | None = None,
        data_ate: date | None = None,
        servico: list[str] | None = None,
    ):
        consulta = sa.select(Oportunidade, GrupoEconomico.nome).join(
            GrupoEconomico, Oportunidade.grupo_id == GrupoEconomico.id
        )
        if situacao:
            consulta = consulta.where(Oportunidade.situacao.in_(situacao))
        if captador:
            consulta = consulta.where(Oportunidade.captador.in_(captador))
        if tipo_canal:
            consulta = consulta.where(Oportunidade.tipo_canal.in_(tipo_canal))
        if temperatura:
            consulta = consulta.where(Oportunidade.temperatura.in_(temperatura))
        if servico:
            consulta = consulta.where(Oportunidade.servico.in_(servico))
        if grupo_id is not None:
            consulta = consulta.where(Oportunidade.grupo_id == grupo_id)
        if busca:
            consulta = consulta.where(
                sa.or_(
                    Oportunidade.nome.ilike(f"%{busca}%"),
                    GrupoEconomico.nome.ilike(f"%{busca}%"),
                )
            )
        if data_de or data_ate:
            # Corte de período, pedido por Eduardo em 22/09/2026 para medir o
            # efeito de um teste de prospecção num recorte de tempo. O campo é
            # escolhido por quem filtra: colocação (quando a proposta foi
            # enviada) é o padrão, aceite (quando foi decidida) é a opção —
            # os dois existem em `Oportunidade`, e cada um mede uma pergunta
            # diferente.
            campo = Oportunidade.data_aceite if data_tipo == "aceite" else Oportunidade.data_colocacao
            if data_de:
                consulta = consulta.where(campo >= data_de)
            if data_ate:
                consulta = consulta.where(campo <= data_ate)
        return consulta

    @api.get(
        "/api/oportunidades",
        response_model=e.Pagina[e.OportunidadeResumo],
        tags=["funil"],
    )
    def listar_oportunidades(
        sessao: Session = Depends(obter_sessao, scope="function"),
        situacao: list[Situacao] | None = Query(default=None),
        captador: list[str] | None = Query(default=None),
        tipo_canal: list[TipoCanal] | None = Query(default=None),
        temperatura: list[Temperatura] | None = Query(default=None),
        grupo_id: int | None = None,
        busca: str | None = None,
        data_tipo: Literal["colocacao", "aceite"] | None = None,
        data_de: date | None = None,
        data_ate: date | None = None,
        servico: list[str] | None = Query(default=None),
        limite: int = Query(default=100, le=1000),
        salto: int = 0,
    ) -> e.Pagina[e.OportunidadeResumo]:
        """A visão em lista, com os filtros que o funil precisa."""
        consulta = _consulta_de_oportunidades(
            situacao, captador, tipo_canal, temperatura, grupo_id, busca,
            data_tipo, data_de, data_ate, servico,
        )
        total = sessao.scalar(sa.select(sa.func.count()).select_from(consulta.subquery()))
        linhas = sessao.execute(
            consulta.order_by(
                Oportunidade.data_colocacao.desc().nulls_last(), Oportunidade.id.desc()
            )
            .offset(salto)
            .limit(limite)
        ).all()
        return e.Pagina(
            total=total or 0,
            itens=[_resumo_de(o, nome) for o, nome in linhas],
        )

    # Antes de `/api/oportunidades/{oportunidade_id}`: senão "exportar" seria lido como id.
    @api.get("/api/oportunidades/exportar", tags=["funil"])
    def exportar_oportunidades(
        sessao: Session = Depends(obter_sessao, scope="function"),
        situacao: list[Situacao] | None = Query(default=None),
        captador: list[str] | None = Query(default=None),
        tipo_canal: list[TipoCanal] | None = Query(default=None),
        temperatura: list[Temperatura] | None = Query(default=None),
        grupo_id: int | None = None,
        busca: str | None = None,
        data_tipo: Literal["colocacao", "aceite"] | None = None,
        data_de: date | None = None,
        data_ate: date | None = None,
        servico: list[str] | None = Query(default=None),
    ) -> Response:
        """A Grade em Excel: os mesmos filtros e a mesma ordem da lista, sem limite de página
        (`crm.relatorios.exportacao_do_funil`)."""
        consulta = _consulta_de_oportunidades(
            situacao, captador, tipo_canal, temperatura, grupo_id, busca,
            data_tipo, data_de, data_ate, servico,
        )
        linhas = sessao.execute(
            consulta.order_by(
                Oportunidade.data_colocacao.desc().nulls_last(), Oportunidade.id.desc()
            )
        ).all()
        empresas = EmpresasDosClientes(sessao, [o.grupo_id for o, _ in linhas])
        conteudo = gerar_planilha_do_funil([
            LinhaDoFunil(
                razao_social=razao or None,
                cnpj=cnpj or None,
                cliente=nome,
                oportunidade=o.nome,
                situacao=o.situacao.value,
                temperatura=o.temperatura.value if o.temperatura else None,
                captador=o.captador,
                originacao=o.data_colocacao,
                mensal=o.preco_mensal,
                anual=o.preco_anual,
            )
            for o, nome in linhas
            for razao, cnpj in empresas.do_grupo(o.grupo_id, nome)
        ])
        return Response(
            conteudo,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="funil-{date.today():%Y-%m-%d}.xlsx"'},
        )

    @api.post(
        "/api/oportunidades",
        response_model=e.OportunidadeDetalhe,
        status_code=201,
        tags=["funil"],
    )
    def criar_oportunidade(
        corpo: e.OportunidadeNova, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> e.OportunidadeDetalhe:
        """A proposta nasce direto no CRM — sem passar pela planilha nem por
        um lead. Decisão de Eduardo em 22/09/2026 (E4).

        O grupo existente é reaproveitado pelo nome; se não houver, nasce um
        novo — mesmo padrão de `converter_lead`.
        """
        problema = problema_na_descricao(corpo.servico, corpo.servico_descricao) or problema_no_tema(
            corpo.servico, corpo.servico_tema, exigir=True
        )
        if problema:
            raise HTTPException(422, problema)
        empresa = None
        if corpo.empresa_id is not None:
            # A empresa vem da base de empresas e manda no grupo (Karine, 01/10/2026).
            empresa = sessao.get(Empresa, corpo.empresa_id)
            if empresa is None:
                raise HTTPException(404, "empresa não encontrada")
            grupo = empresa.grupo
        elif corpo.grupo_id is not None:
            grupo = sessao.get(GrupoEconomico, corpo.grupo_id)
            if grupo is None:
                raise HTTPException(404, "grupo não encontrado")
        else:
            nome_do_grupo = corpo.nome_do_grupo or corpo.nome
            grupo = sessao.scalar(
                sa.select(GrupoEconomico).where(
                    sa.func.lower(GrupoEconomico.nome) == nome_do_grupo.casefold(),
                    GrupoEconomico.fundido_em_id.is_(None),
                )
            )
            if grupo is None:
                grupo = GrupoEconomico(
                    nome=nome_do_grupo, situacao=SituacaoGrupo.PROSPECT, origem=Origem.CRM
                )
                sessao.add(grupo)
                sessao.flush()

        # Recorrente (C1) com parcelas: o preço anual é mensal × parcelas e
        # não aceita ajuste à mão. Pedido de Karine em 30/09/2026. Fora do C1
        # a quantidade de parcelas não se aplica e é descartada.
        # Desde 03/10/2026 (Eduardo), contábil e DP têm 13 mensalidades no ano e financeiro 12:
        # nesses serviços as parcelas saem do serviço, e o anual digitado é ignorado.
        linha = linha_do_servico(corpo.servico)
        meses = meses_no_ano(corpo.servico)
        parcelas = meses or (corpo.quantidade_parcelas if linha is LinhaServico.C1 else None)
        preco_anual = corpo.preco_anual
        if meses is not None:
            preco_anual = corpo.preco_mensal * meses if corpo.preco_mensal is not None else None
        elif parcelas is not None:
            if corpo.preco_mensal is None:
                raise HTTPException(422, "informe o preço mensal para calcular o preço anual pelas parcelas")
            preco_anual = corpo.preco_mensal * parcelas

        oportunidade = Oportunidade(
            grupo_id=grupo.id,
            empresa_id=empresa.id if empresa else None,
            nome=corpo.nome,
            servico=corpo.servico,
            tipo_servico=corpo.tipo_servico,
            servico_descricao=(corpo.servico_descricao or "").strip() or None,
            servico_tema=(corpo.servico_tema or "").strip() or None,
            linha_servico=linha,
            situacao=Situacao.ENVIAR_PROPOSTA,
            temperatura=corpo.temperatura,
            tipo_canal=corpo.tipo_canal,
            canal=corpo.canal,
            captador=corpo.captador,
            data_colocacao=corpo.data_colocacao or date.today(),
            preco_mensal=corpo.preco_mensal,
            preco_anual=preco_anual,
            quantidade_parcelas=parcelas,
            reajuste=corpo.reajuste,
            origem=Origem.CRM,
        )
        sessao.add(oportunidade)
        sessao.flush()
        if corpo.parceiro_id is not None:
            _trocar_parceiro(sessao, oportunidade, corpo.parceiro_id)
            sessao.flush()

        return _detalhe_de(oportunidade, grupo.nome)

    @api.get("/api/funil", response_model=list[e.ColunaDoFunil], tags=["funil"])
    def funil(
        sessao: Session = Depends(obter_sessao, scope="function"),
        captador: list[str] | None = Query(default=None),
        tipo_canal: list[TipoCanal] | None = Query(default=None),
        temperatura: list[Temperatura] | None = Query(default=None),
        busca: str | None = None,
        data_tipo: Literal["colocacao", "aceite"] | None = None,
        data_de: date | None = None,
        data_ate: date | None = None,
        servico: list[str] | None = Query(default=None),
    ) -> list[e.ColunaDoFunil]:
        """O kanban: uma coluna por situação, na ordem do funil.

        Devolve **todas** as situações, inclusive as vazias. Coluna que some
        quando zera faz a tela dançar e esconde que o estado existe.
        """
        consulta = _consulta_de_oportunidades(
            None, captador, tipo_canal, temperatura, None, busca,
            data_tipo, data_de, data_ate, servico,
        )
        linhas = sessao.execute(
            consulta.order_by(Oportunidade.data_colocacao.desc().nulls_last())
        ).all()

        por_situacao: dict[Situacao, list] = {s: [] for s in Situacao}
        for oportunidade, nome in linhas:
            por_situacao[oportunidade.situacao].append((oportunidade, nome))

        def pontual(o: Oportunidade) -> bool:
            """C2: consultoria e legalização, valor único (a linha vem do serviço quando não foi gravada)."""
            return (o.linha_servico or linha_do_servico(o.servico)) is LinhaServico.C2

        colunas = []
        for situacao, itens in por_situacao.items():
            colunas.append(
                e.ColunaDoFunil(
                    situacao=situacao,
                    quantas=len(itens),
                    valor_mensal=sum((o.preco_mensal or 0) for o, _ in itens),
                    valor_anual=sum((o.preco_anual or 0) for o, _ in itens),
                    mensal_recorrente=sum(
                        (regras_de_mrr.mensalizar(o.preco_mensal) for o, _ in itens
                         if not pontual(o) and o.preco_mensal), Decimal("0")),
                    pontual=sum(((o.preco_anual or 0) for o, _ in itens if pontual(o)), Decimal("0")),
                    recorrentes_sem_parcela=sum(1 for o, _ in itens if not pontual(o) and not o.preco_mensal and o.preco_anual),
                    oportunidades=[_resumo_de(o, nome) for o, nome in itens],
                )
            )
        return colunas

    @api.get("/api/indicadores", response_model=e.IndicadoresResposta, tags=["funil"])
    def indicadores(
        sessao: Session = Depends(obter_sessao, scope="function"),
        captador: list[str] | None = Query(default=None),
        tipo_canal: list[TipoCanal] | None = Query(default=None),
        temperatura: list[Temperatura] | None = Query(default=None),
        busca: str | None = None,
        data_tipo: Literal["colocacao", "aceite"] | None = None,
        data_de: date | None = None,
        data_ate: date | None = None,
        servico: list[str] | None = Query(default=None),
    ) -> e.IndicadoresResposta:
        """Os números do funil, com os mesmos filtros do kanban.

        Só entra o que os dados sustentam sem definição pendente. O que não dá
        para calcular volta com o motivo e o que falta — ver
        `crm.domain.indicadores`.
        """
        consulta = _consulta_de_oportunidades(
            None, captador, tipo_canal, temperatura, None, busca,
            data_tipo, data_de, data_ate, servico,
        )
        oportunidades = [linha[0] for linha in sessao.execute(consulta).all()]
        meta_conv, alerta_conv = metas_vigentes(sessao)["conversao"]
        resultado = regras_de_indicadores.calcular(oportunidades, meta_conv, alerta_conv)

        def recorte(r: regras_de_indicadores.Recorte) -> e.RecorteResposta:
            return e.RecorteResposta(
                quantas=r.quantas,
                valor_mensal=r.valor_mensal,
                valor_anual=r.valor_anual,
                sem_preco_mensal=r.sem_preco_mensal,
                com_preco_mensal=r.com_preco_mensal,
            )

        return e.IndicadoresResposta(
            em_aberto=recorte(resultado.em_aberto),
            aceitas=recorte(resultado.aceitas),
            aceitas_com_data_de_aceite=resultado.aceitas_com_data_de_aceite,
            ciclo_medio=e.CicloMedioDeVendasResposta.model_validate(resultado.ciclo_medio),
            prazo_ate_o_envio=e.PrazoAteOEnvioResposta.model_validate(resultado.prazo_ate_o_envio),
            taxa_de_conversao=e.TaxaDeConversaoResposta.model_validate(
                resultado.taxa_de_conversao
            ),
            cobertura=e.CoberturaResposta.model_validate(resultado.cobertura),
            motivos_de_perda=list(resultado.motivos_de_perda),
            dependencia_de_canal=e.DependenciaDeCanalResposta.model_validate(
                resultado.dependencia_de_canal
            ),
            ticket_recorrente=e.TicketRecorrenteResposta.model_validate(
                resultado.ticket_recorrente
            ),
        )

    def _filtradas(
        sessao: Session,
        captador, tipo_canal, temperatura, busca, data_tipo, data_de, data_ate, servico,
    ) -> list[Oportunidade]:
        consulta = _consulta_de_oportunidades(
            None, captador, tipo_canal, temperatura, None, busca,
            data_tipo, data_de, data_ate, servico,
        )
        return [linha[0] for linha in sessao.execute(consulta).all()]

    @api.get("/api/mrr", response_model=e.MrrResposta, tags=["contratos"])
    def mrr(
        sessao: Session = Depends(obter_sessao, scope="function"),
        de: date | None = None,
        ate: date | None = None,
        hoje: date | None = None,
    ) -> e.MrrResposta:
        """MRR dos contratos registrados no CRM e o que o moveu no período.

        Sem `de`/`ate`, vale o mês corrente até hoje. `hoje` existe para teste.
        **Parcial** enquanto a carteira anterior ao CRM não for carregada; com ela, vem
        a comparação com a meta e o alerta de Configurações › Metas. Ver `crm.domain.mrr`.
        """
        dia = hoje or date.today()
        fim = ate or dia
        inicio = de or fim.replace(day=1)
        if fim > dia:
            raise HTTPException(422, "só há MRR até hoje")
        if inicio > fim:
            raise HTTPException(422, "o início do período não pode ser depois do fim")
        efetivar_saidas(sessao, dia)
        registrados = list(sessao.scalars(sa.select(Contrato)))
        da_carteira = sum(1 for c in registrados if c.anterior_ao_crm)
        # Sempre em bruto (02/10/2026): o líquido entra com o imposto dos Parâmetros de cálculo.
        imposto = parametros_vigentes(sessao)[1].imposto
        contratos = regras_de_mrr.em_bruto(registrados, imposto)
        somados = [c for c in registrados if c.situacao in (SituacaoContrato.ATIVO, SituacaoContrato.SUSPENSO)
                   and c.preco_mensal and c.preco_mensal > 0]
        mov = regras_de_mrr.movimento(contratos, inicio, fim, dia)
        atual = regras_de_mrr.mrr_atual(contratos, dia)
        completa = da_carteira > 0
        meta, alerta = metas_vigentes(sessao)["mrr"]
        return e.MrrResposta(
            meta=meta,
            alerta=alerta,
            contra_a_meta=regras_de_mrr.contra_a_meta(atual.valor, meta, alerta) if completa else None,
            falta_para_a_meta=max(meta - atual.valor, Decimal("0")) if completa else None,
            atual=e.MrrAtualResposta.model_validate(atual),
            movimento=e.MovimentoDeMrrResposta(
                de=mov.de, ate=mov.ate, mrr_inicio=mov.mrr_inicio, novo=mov.novo,
                expansao=mov.expansao, reajuste=mov.reajuste, contracao=mov.contracao,
                churn_cliente=mov.churn_cliente, churn_criterio=mov.churn_criterio,
                churn=mov.churn, mrr_fim=mov.mrr_fim, variacao=mov.variacao,
                nrr=mov.nrr, grr=mov.grr,
            ),
            contratos_registrados=len(registrados),
            contratos_da_carteira_anterior=da_carteira,
            imposto=imposto,
            contratos_liquidos=sum(1 for c in somados if c.base_do_valor == "liquido"),
            contratos_sem_base=sum(1 for c in somados if c.base_do_valor is None),
            cobertura_completa=completa,
            aviso=(
                "Inclui a carteira anterior ao CRM, carregada da planilha de saúde da carteira "
                f"({da_carteira} contratos, sem data de assinatura), mais o que foi registrado depois. "
                "Confira contra o MRR oficial antes de comparar com a meta: a fonte é outra."
                if da_carteira
                else "Só entram os contratos registrados no CRM. A carteira anterior ao CRM ainda "
                "não foi carregada (Etapa 3): este MRR é parcial e não se compara com a meta."
            ),
        )

    @api.get("/api/agenda", response_model=e.AgendaResposta, tags=["follow-up"])
    def agenda(
        sessao: Session = Depends(obter_sessao, scope="function"),
        captador: list[str] | None = Query(default=None),
        hoje: date | None = None,
    ) -> e.AgendaResposta:
        """A fila de follow-up: oportunidades em aberto e leads no funil, por
        urgência. `hoje` existe para teste; sem ele vale a data do servidor."""
        dia = hoje or date.today()
        consulta = _consulta_de_oportunidades(None, captador, None, None, None, None)
        em_aberto = [
            (linha[0], linha[1])
            for linha in sessao.execute(consulta).all()
            if not linha[0].situacao.decidida
        ]
        consulta_de_leads = sa.select(Lead).where(
            Lead.situacao.in_([s for s in SituacaoLead if s.aberto])
        )
        if captador:
            consulta_de_leads = consulta_de_leads.where(Lead.captador.in_(captador))
        leads = list(sessao.scalars(consulta_de_leads))
        # Contrato em vigor com data de fim: o vencimento é a hora de decidir a renovação.
        # Sem `captador`: contrato não tem captador, e o filtro é "só as minhas".
        em_vigor = [] if captador else [
            (c, c.grupo.nome)
            for c in sessao.scalars(
                sa.select(Contrato).where(
                    Contrato.situacao == SituacaoContrato.ATIVO, Contrato.data_fim.is_not(None)
                )
            )
        ]
        # Pendência da proposta com prazo (E4): só enquanto a proposta não foi enviada (Eduardo, 10/10/2026:
        # depois do envio a Agenda não cobra o que faltava para montá-la), e a automática só enquanto a regra
        # continuar aberta. Sem `captador`, como o contrato: o dono é o responsável.
        pendentes = []
        if not captador:
            com_prazo = sessao.scalars(
                sa.select(Oportunidade).join(PendenciaDaProposta, PendenciaDaProposta.oportunidade_id == Oportunidade.id)
                .where(PendenciaDaProposta.prazo.is_not(None), PendenciaDaProposta.feita_em.is_(None)).distinct()
            )
            for o in com_prazo:
                if o.situacao is Situacao.ENVIAR_PROPOSTA and o.data_envio_proposta is None:
                    pendentes += [(i, o, o.grupo.nome) for i in pendencias_de(sessao, o)]
        # Parceiros com follow-up marcado (19/10/2026): só para quem vê o Funil de Parceiros, e sem o filtro "só as
        # minhas" do captador — o dono do parceiro é o sócio responsável.
        quem = usuario_atual.get()
        com_follow_up = []
        if not captador and (quem is None or quem.pode("parceiros.ver")):
            por = defaultdict(list)
            for o in sessao.scalars(sa.select(Oportunidade).where(Oportunidade.parceiro_id.is_not(None))):
                por[o.parceiro_id].append(o)
            com_follow_up = [
                (p, regras_de_parceiros.etapa_do_parceiro(p.etapa_manual, p.acordo, por.get(p.id, []), dia).value)
                for p in sessao.scalars(sa.select(Parceiro).where(
                    sa.or_(Parceiro.proximo_follow_up_em.is_not(None), Parceiro.proximo_follow_up.is_not(None))))
            ]
        itens = regras_da_agenda.montar(
            oportunidades=em_aberto, leads=leads, hoje=dia, contratos=em_vigor,
            pendencias=[(n, *t) for n, t in enumerate(pendentes, start=1)],
            parceiros=com_follow_up,
        )
        contagens = {b: 0 for b in regras_da_agenda.BALDES}
        for i in itens:
            contagens[i.balde] += 1
        return e.AgendaResposta(
            hoje=dia,
            contagens=contagens,
            itens=[e.ItemDaAgendaResposta.model_validate(i) for i in itens],
        )

    @api.get(
        "/api/indicadores/recortes",
        response_model=list[e.LinhaDeRecorteResposta],
        tags=["funil"],
    )
    def recortes(
        dimensao: Literal["servico", "tipo_canal", "captador"],
        sessao: Session = Depends(obter_sessao, scope="function"),
        captador: list[str] | None = Query(default=None),
        tipo_canal: list[TipoCanal] | None = Query(default=None),
        temperatura: list[Temperatura] | None = Query(default=None),
        busca: str | None = None,
        data_tipo: Literal["colocacao", "aceite"] | None = None,
        data_de: date | None = None,
        data_ate: date | None = None,
        servico: list[str] | None = Query(default=None),
    ) -> list[e.LinhaDeRecorteResposta]:
        """Propostas, conversão e ticket por serviço, canal ou captador, com os
        mesmos filtros do funil."""
        itens = _filtradas(sessao, captador, tipo_canal, temperatura, busca, data_tipo, data_de, data_ate, servico)
        return [e.LinhaDeRecorteResposta.model_validate(l) for l in regras_de_recortes.recortar(itens, dimensao)]

    @api.get("/api/indicadores/composicao", response_model=e.ComposicaoDoFunilResposta, tags=["funil"])
    def composicao_do_funil(
        indicador: Literal[regras_de_indicadores.INDICADORES_COM_COMPOSICAO],  # type: ignore[valid-type]
        sessao: Session = Depends(obter_sessao, scope="function"),
        captador: list[str] | None = Query(default=None),
        tipo_canal: list[TipoCanal] | None = Query(default=None),
        temperatura: list[Temperatura] | None = Query(default=None),
        busca: str | None = None,
        data_tipo: Literal["colocacao", "aceite"] | None = None,
        data_de: date | None = None,
        data_ate: date | None = None,
        servico: list[str] | None = Query(default=None),
        recorte: Literal["servico", "tipo_canal", "captador"] | None = None,
        chave: str | None = None,
    ) -> e.ComposicaoDoFunilResposta:
        """A lista de oportunidades que compõe um número do funil (10/10/2026), com os mesmos filtros e da
        mesma conta (`crm.domain.indicadores.composicao`). Com `recorte` e `chave`, só a linha do recorte."""
        consulta = _consulta_de_oportunidades(
            None, captador, tipo_canal, temperatura, None, busca, data_tipo, data_de, data_ate, servico,
        )
        linhas = sessao.execute(consulta).all()
        nomes = {o.id: nome for o, nome in linhas}
        oportunidades = [o for o, _ in linhas]
        if recorte is not None:
            oportunidades = [o for o in oportunidades if regras_de_recortes.valor_do_recorte(o, recorte) == chave]
        itens = regras_de_indicadores.composicao(oportunidades, indicador)
        return e.ComposicaoDoFunilResposta(indicador=indicador, itens=[
            e.ItemDaComposicaoResposta(
                id=i.oportunidade.id, nome=i.oportunidade.nome, grupo=nomes[i.oportunidade.id],
                grupo_id=i.oportunidade.grupo_id,
                servico=i.oportunidade.servico, situacao=i.oportunidade.situacao.value,
                captador=i.oportunidade.captador,
                tipo_canal=i.oportunidade.tipo_canal.value if i.oportunidade.tipo_canal else None,
                data_colocacao=i.oportunidade.data_colocacao, data_aceite=i.oportunidade.data_aceite,
                data_envio_proposta=i.oportunidade.data_envio_proposta,
                proxima_acao=i.oportunidade.proxima_acao,
                entra=i.entra, parte=i.parte, valor=i.valor, anual=i.anual, falta=list(i.falta),
            )
            for i in itens
        ])

    @api.get(
        "/api/indicadores/cenarios-de-ticket",
        response_model=e.CenariosDeTicketResposta | None,
        tags=["funil"],
    )
    def cenarios_de_ticket(
        sessao: Session = Depends(obter_sessao, scope="function"),
        captador: list[str] | None = Query(default=None),
        tipo_canal: list[TipoCanal] | None = Query(default=None),
        temperatura: list[Temperatura] | None = Query(default=None),
        busca: str | None = None,
        data_tipo: Literal["colocacao", "aceite"] | None = None,
        data_de: date | None = None,
        data_ate: date | None = None,
        servico: list[str] | None = Query(default=None),
    ) -> e.CenariosDeTicketResposta | None:
        """Ticket conservador, base e otimista dos contratos recorrentes, com o
        atípico à parte. `null` quando há menos de 4 contratos: sem base."""
        itens = _filtradas(sessao, captador, tipo_canal, temperatura, busca, data_tipo, data_de, data_ate, servico)
        c = regras_de_recortes.cenarios_de_ticket(itens)
        return e.CenariosDeTicketResposta.model_validate(c) if c else None

    @api.get(
        "/api/oportunidades/{oportunidade_id}",
        response_model=e.OportunidadeDetalhe,
        tags=["funil"],
    )
    def ver_oportunidade(
        oportunidade_id: int, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> e.OportunidadeDetalhe:
        oportunidade = sessao.get(Oportunidade, oportunidade_id)
        if oportunidade is None:
            raise HTTPException(404, "oportunidade não encontrada")
        return _detalhe_de(oportunidade, oportunidade.grupo.nome)

    @api.patch(
        "/api/oportunidades/{oportunidade_id}",
        response_model=e.OportunidadeDetalhe,
        tags=["funil"],
    )
    def editar_oportunidade(
        oportunidade_id: int,
        corpo: e.OportunidadeEdicao,
        sessao: Session = Depends(obter_sessao, scope="function"),
    ) -> e.OportunidadeDetalhe:
        """Altera só o que veio no corpo. Campo ausente não é campo vazio."""
        oportunidade = sessao.get(Oportunidade, oportunidade_id)
        if oportunidade is None:
            raise HTTPException(404, "oportunidade não encontrada")

        mudancas = corpo.model_dump(exclude_unset=True)
        if mudancas.get("nome") is None:
            mudancas.pop("nome", None)
        else:
            mudancas["nome"] = " ".join(mudancas["nome"].split())
        for campo in ("captador", "canal"):
            if campo in mudancas:
                mudancas[campo] = (mudancas[campo] or "").strip() or None
        # Trocar a empresa leva o grupo junto; quem já virou contrato não troca
        # (o contrato ficaria noutra empresa). Karine, 01/10/2026.
        if "empresa_id" in mudancas:
            nova = mudancas.pop("empresa_id")
            if nova != oportunidade.empresa_id:
                if nova is None:
                    raise HTTPException(422, "escolha a empresa da oportunidade")
                empresa = sessao.get(Empresa, nova)
                if empresa is None:
                    raise HTTPException(404, "empresa não encontrada")
                if sessao.scalar(sa.select(Contrato.id).where(Contrato.oportunidade_id == oportunidade.id).limit(1)):
                    raise HTTPException(409, "esta oportunidade já virou contrato e não troca de empresa")
                oportunidade.empresa = empresa
                oportunidade.grupo = empresa.grupo
        # O parceiro do Funil de Parceiros (19/10/2026): escolhido na lista, liga a indicação e dá nome ao canal.
        if "parceiro_id" in mudancas:
            _trocar_parceiro(sessao, oportunidade, mudancas.pop("parceiro_id"))
            if oportunidade.parceiro_id is not None:
                mudancas["canal"] = oportunidade.canal
        # Estes dois não são colunas da oportunidade que se copiam por `setattr`:
        # o motivo vai para a linha do histórico, e a origem tem validação própria.
        motivo_do_preco = mudancas.pop("motivo_do_preco", None)
        origem_da_volumetria = mudancas.pop("origem_da_volumetria", None)
        # As parcelas do não recorrente (28/10/2026) conferem a soma com o preço final, depois do recálculo do anual.
        parcelas_vindas = {"parcelas": mudancas.pop("parcelas")} if "parcelas" in mudancas else {}
        preco_antes = (oportunidade.preco_mensal, oportunidade.preco_anual)
        servico_antes = oportunidade.servico
        situacao_antes = oportunidade.situacao

        # Lembra o que foi mudado AQUI e a planilha também controla, para a
        # recarga não desfazer. Só conta o que de fato mudou de valor: abrir o
        # painel e salvar sem alterar nada não deve travar o campo.
        editados = {
            campo
            for campo, valor in mudancas.items()
            if campo in CAMPOS_DA_CARGA and getattr(oportunidade, campo) != valor
        }
        # Mesma disciplina para o porte: a tela manda o rascunho inteiro a
        # cada salvar, `porte` incluso mesmo sem ninguém ter mexido nele — só
        # carimba o servidor quando o valor realmente mudou.
        porte_mudou = "porte" in mudancas and oportunidade.porte != mudancas["porte"]

        for campo, valor in mudancas.items():
            setattr(oportunidade, campo, valor)
        # A linha acompanha o serviço (C1 recorrente, C2 não recorrente).
        # Serviço fora do catálogo não mexe na linha que já estava.
        # "Outro" exige a descrição; os serviços do catálogo não levam. Trocar
        # de "Outro" para um serviço do catálogo apaga a descrição antiga.
        if "servico" in mudancas and oportunidade.servico != OUTRO and "servico_descricao" not in mudancas:
            oportunidade.servico_descricao = None
        if "servico" in mudancas or "servico_descricao" in mudancas:
            oportunidade.servico_descricao = (oportunidade.servico_descricao or "").strip() or None
            problema = problema_na_descricao(oportunidade.servico, oportunidade.servico_descricao)
            if problema:
                raise HTTPException(422, problema)
        # O tema é obrigatório para quem escolhe Consultoria agora. A proposta
        # antiga que já era Consultoria sem tema continua editável.
        if "servico" in mudancas or "servico_tema" in mudancas:
            oportunidade.servico_tema = (oportunidade.servico_tema or "").strip() or None
            servico_mudou = oportunidade.servico != servico_antes
            if servico_mudou and "servico_tema" not in mudancas:
                oportunidade.servico_tema = None
            problema = problema_no_tema(
                oportunidade.servico, oportunidade.servico_tema, exigir=servico_mudou
            )
            if problema:
                raise HTTPException(422, problema)
        if "servico" in mudancas:
            nova_linha = linha_do_servico(oportunidade.servico)
            if nova_linha is not None and nova_linha is not oportunidade.linha_servico:
                oportunidade.linha_servico = nova_linha
                editados.add("linha_servico")
        # Contábil e DP: anual = mensal × 13; financeiro: × 12 (Eduardo, 03/10/2026). O anual não
        # se digita nesses serviços. Só se recalcula quando o mensal ou o serviço mudou: salvar
        # outro campo não mexe no anual que já estava gravado.
        meses = meses_no_ano(oportunidade.servico)
        if meses is not None:
            if oportunidade.preco_mensal != preco_antes[0] or oportunidade.servico != servico_antes:
                mensal = oportunidade.preco_mensal
                oportunidade.preco_anual = mensal * meses if mensal is not None else None
                oportunidade.quantidade_parcelas = meses
            else:
                oportunidade.preco_anual = preco_antes[1]
            if "preco_anual" in CAMPOS_DA_CARGA and oportunidade.preco_anual != preco_antes[1]:
                editados.add("preco_anual")
            else:
                editados.discard("preco_anual")
        # Histórico de preço: só quando o valor mudou de fato (a tela manda o
        # rascunho inteiro a cada salvar). Guarda antes e depois; nada é apagado.
        preco_depois = (oportunidade.preco_mensal, oportunidade.preco_anual)
        if preco_depois != preco_antes:
            sessao.add(
                HistoricoDePreco(
                    oportunidade_id=oportunidade.id,
                    origem=ORIGEM_DA_MUDANCA_NO_CRM,
                    motivo=(motivo_do_preco or "").strip() or None,
                    preco_mensal_anterior=preco_antes[0],
                    preco_mensal_novo=preco_depois[0],
                    preco_anual_anterior=preco_antes[1],
                    preco_anual_novo=preco_depois[1],
                )
            )

        # Origem da volumetria: só para direcionador da régua e só para campo
        # preenchido. A origem de um campo que voltou a ficar vazio é descartada.
        campos_validos = {d.campo for d in DIRECIONADORES_DA_VOLUMETRIA}
        if origem_da_volumetria is not None:
            invalidos = sorted(set(origem_da_volumetria) - campos_validos)
            if invalidos:
                raise HTTPException(422, f"origem só vale para direcionadores da volumetria: {', '.join(invalidos)}")
            oportunidade.origem_da_volumetria = {k: v.value for k, v in origem_da_volumetria.items()}
        if origem_da_volumetria is not None or any(c in mudancas for c in campos_validos):
            oportunidade.origem_da_volumetria = {
                k: v
                for k, v in (oportunidade.origem_da_volumetria or {}).items()
                if getattr(oportunidade, k, None) is not None
            }

        if editados:
            # Nova lista, não mutação: o SQLAlchemy não enxerga alteração no
            # lugar de um valor JSON.
            oportunidade.campos_do_crm = sorted(
                set(oportunidade.campos_do_crm or []) | editados
            )

        # O instante da confirmação/sobreposição de porte é do servidor, não
        # do navegador de quem preenche — é este par (quem + quando) que vira
        # material para recalibrar a régua depois.
        if porte_mudou:
            oportunidade.porte_definido_em = agora()

        # Data de envio da proposta (10/10/2026): sair de "Enviar proposta" para "Em avaliação" é enviar.
        if (
            "situacao" in mudancas
            and situacao_antes is Situacao.ENVIAR_PROPOSTA
            and oportunidade.situacao is Situacao.EM_AVALIACAO
            and oportunidade.data_envio_proposta is None
        ):
            raise HTTPException(422, "para mover para Em avaliação, informe a data de envio da proposta")
        if oportunidade.data_envio_proposta is not None and "data_envio_proposta" in mudancas:
            if oportunidade.data_envio_proposta > date.today():
                raise HTTPException(422, "a data de envio da proposta não pode ser no futuro")
            if oportunidade.data_colocacao and oportunidade.data_envio_proposta < oportunidade.data_colocacao:
                raise HTTPException(422, "a data de envio da proposta não pode ser antes da originação")

        # Perdida pede o motivo (aprovado por Eduardo em 10/10/2026); "Outro" pede a descrição.
        if "motivo_recusa_detalhe" in mudancas:
            oportunidade.motivo_recusa_detalhe = (oportunidade.motivo_recusa_detalhe or "").strip() or None
        if "situacao" in mudancas and oportunidade.situacao is Situacao.PERDIDA and situacao_antes is not Situacao.PERDIDA:
            if oportunidade.motivo_recusa is None:
                raise HTTPException(422, "para marcar como perdida, escolha o motivo da perda")
            if oportunidade.motivo_recusa is MotivoRecusa.OUTRO and len(oportunidade.motivo_recusa_detalhe or "") < 3:
                raise HTTPException(422, "motivo da perda “Outro”: descreva o motivo")

        # Aceita sem data de aceite é o defeito mais comum da planilha de 2026.
        # Aqui não se repete: a API recusa, em vez de deixar passar e virar
        # indicador errado depois.
        if (
            oportunidade.situacao is Situacao.ACEITA
            and oportunidade.data_aceite is None
            and "situacao" in mudancas
        ):
            raise HTTPException(422, "para marcar como aceita, informe a data do aceite")

        # Proposta aceita faz do grupo um cliente — recorrente (contrato) ou não (consultoria
        # pontual). Decisão de Eduardo, 26/09/2026.
        if oportunidade.situacao is Situacao.ACEITA and oportunidade.grupo.situacao is SituacaoGrupo.PROSPECT:
            oportunidade.grupo.situacao = SituacaoGrupo.CLIENTE
        _aplicar_parcelas(oportunidade, parcelas_vindas, preco_antes)
        sessao.flush()
        return _detalhe_de(oportunidade, oportunidade.grupo.nome)

    @api.get(
        "/api/oportunidades/{oportunidade_id}/exclusao",
        response_model=e.ExclusaoDaOportunidade,
        tags=["funil"],
    )
    def ver_exclusao(oportunidade_id: int, sessao: Session = Depends(obter_sessao, scope="function")) -> e.ExclusaoDaOportunidade:
        """O que a exclusão leva junto, para a tela confirmar antes (04/10/2026)."""
        oportunidade = sessao.get(Oportunidade, oportunidade_id)
        if oportunidade is None:
            raise HTTPException(404, "oportunidade não encontrada")
        return e.ExclusaoDaOportunidade(**vars(regras_da_exclusao.o_que_sai(sessao, oportunidade)))

    @api.post("/api/oportunidades/{oportunidade_id}/excluir", status_code=204, tags=["funil"])
    def excluir_oportunidade(
        oportunidade_id: int, corpo: e.PedidoDeExclusao, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> None:
        """Apaga a oportunidade com o motivo (`crm.db.excluir_oportunidade`). Irreversível: a tela
        mostra o que sai e pede o motivo antes."""
        oportunidade = sessao.get(Oportunidade, oportunidade_id)
        if oportunidade is None:
            raise HTTPException(404, "oportunidade não encontrada")
        try:
            regras_da_exclusao.excluir(sessao, oportunidade, corpo.motivo)
        except regras_da_exclusao.ExclusaoRecusada as recusa:
            raise HTTPException(409, str(recusa)) from recusa

    @api.post(
        "/api/oportunidades/{oportunidade_id}/converter-em-contrato",
        response_model=e.ContratoDetalhe,
        status_code=201,
        tags=["contratos"],
    )
    def converter_em_contrato(
        oportunidade_id: int,
        corpo: e.ConversaoEmContrato,
        sessao: Session = Depends(obter_sessao, scope="function"),
    ) -> e.ContratoDetalhe:
        """Fecha o ciclo: a oportunidade aceita vira contrato — começo da
        Etapa 2 (23/09/2026). Só o registro; sem Clicksign, sem renovação
        automática (decisão de Eduardo — ver `crm.db.modelos.Contrato`).
        """
        oportunidade = sessao.get(Oportunidade, oportunidade_id)
        if oportunidade is None:
            raise HTTPException(404, "oportunidade não encontrada")
        if oportunidade.situacao is not Situacao.ACEITA:
            raise HTTPException(422, "só uma oportunidade aceita vira contrato")

        contrato_existente = sessao.scalar(
            sa.select(Contrato).where(Contrato.oportunidade_id == oportunidade_id)
        )
        if contrato_existente is not None:
            raise HTTPException(409, "esta oportunidade já tem contrato")

        # Recorrente ou não (13/10/2026): a tela pergunta, com o tipo do serviço como sugestão. Sem resposta, vale a
        # sugestão; serviço sem tipo ("Outro") exige a resposta.
        sugestao = linha_do_servico(oportunidade.servico) or oportunidade.linha_servico
        recorrente = corpo.recorrente if corpo.recorrente is not None else (
            sugestao is LinhaServico.C1 if sugestao is not None else None)
        if recorrente is None:
            raise HTTPException(422, "informe se o contrato é recorrente ou não recorrente: o serviço não define")

        contrato = Contrato(
            grupo_id=oportunidade.grupo_id,
            empresa_id=oportunidade.empresa_id,
            oportunidade_id=oportunidade.id,
            recorrente=recorrente,
            escopo=corpo.escopo or oportunidade.servico,
            preco_mensal=corpo.preco_mensal or oportunidade.preco_mensal,
            preco_anual=corpo.preco_anual or oportunidade.preco_anual,
            # A proposta do CRM grava o líquido no preço da oportunidade (01/10/2026): o contrato
            # que nasce dela é líquido. Sem proposta, ninguém sabe: fica para a pessoa dizer.
            base_do_valor="liquido" if sessao.scalar(
                sa.select(Proposta.id).where(Proposta.oportunidade_id == oportunidade.id,
                                             Proposta.valor_liquido.is_not(None)).limit(1)) else None,
            # A vigência começa na assinatura (decisão de 25/09/2026): o contrato
            # nasce sem data de início; quem assina é que a preenche.
            data_inicio=corpo.data_inicio,
            # Datas e parcelas da proposta (28/10/2026): o que foi combinado vai junto; dá para ajustar no contrato.
            data_competencia=corpo.data_competencia or oportunidade.data_competencia,
            data_inicio_pagamento=corpo.data_inicio_pagamento or oportunidade.data_inicio_pagamento,
            signatario=corpo.signatario,
            situacao=SituacaoContrato.AGUARDANDO_ASSINATURA,
        )
        # As parcelas só vão se ainda somam o valor do contrato (o preço pode ter sido ajustado na conversão).
        if oportunidade.parcelas and recorrente is False and not regras_de_parcelas.problema_nas_parcelas(
                regras_de_parcelas.ler(oportunidade.parcelas),
                regras_de_parcelas.total_do_servico(contrato.preco_anual, contrato.preco_mensal)):
            contrato.parcelas = list(oportunidade.parcelas)
        sessao.add(contrato)
        sessao.flush()

        return _detalhe_de_contrato(contrato, oportunidade.grupo.nome)

    @api.get("/api/contratos", response_model=e.Pagina[e.ContratoResumo], tags=["contratos"])
    def listar_contratos(
        sessao: Session = Depends(obter_sessao, scope="function"),
        situacao: list[SituacaoContrato] | None = Query(default=None),
        grupo_id: int | None = None,
        limite: int = Query(default=100, le=1000),
        salto: int = 0,
    ) -> e.Pagina[e.ContratoResumo]:
        efetivar_saidas(sessao, date.today())
        consulta = sa.select(Contrato, GrupoEconomico.nome).join(
            GrupoEconomico, Contrato.grupo_id == GrupoEconomico.id
        )
        if situacao:
            consulta = consulta.where(Contrato.situacao.in_(situacao))
        if grupo_id is not None:
            consulta = consulta.where(Contrato.grupo_id == grupo_id)

        total = sessao.scalar(sa.select(sa.func.count()).select_from(consulta.subquery()))
        linhas = sessao.execute(
            consulta.options(selectinload(Contrato.empresa))
            .order_by(Contrato.data_inicio.desc().nulls_last(), Contrato.id.desc())
            .offset(salto)
            .limit(limite)
        ).all()
        return e.Pagina(
            total=total or 0,
            itens=[_resumo_de_contrato(c, nome) for c, nome in linhas],
        )

    # Antes de `/api/contratos/{contrato_id}`: senão "exportar" seria lido como id.
    @api.get("/api/contratos/exportar", tags=["contratos"])
    def exportar_contratos(
        sessao: Session = Depends(obter_sessao, scope="function"),
        situacao: list[SituacaoContrato] | None = Query(default=None),
        id: list[int] | None = Query(default=None),
    ) -> Response:
        """A Gestão de contratos em Excel (`crm.relatorios.exportacao_de_contratos`). A pesquisa da tela
        roda no navegador, então a tela manda os `id` que está mostrando, na ordem em que mostra; sem `id`,
        vão todos os da situação."""
        efetivar_saidas(sessao, date.today())
        consulta = sa.select(Contrato, GrupoEconomico.nome).join(
            GrupoEconomico, Contrato.grupo_id == GrupoEconomico.id
        )
        if situacao:
            consulta = consulta.where(Contrato.situacao.in_(situacao))
        if id:
            consulta = consulta.where(Contrato.id.in_(id))
        linhas = sessao.execute(
            consulta.options(selectinload(Contrato.empresa))
            .order_by(Contrato.data_inicio.desc().nulls_last(), Contrato.id.desc())
        ).all()
        resumos = [_resumo_de_contrato(c, nome) for c, nome in linhas]
        if id:
            posicao = {i: n for n, i in enumerate(id)}
            resumos.sort(key=lambda r: posicao.get(r.id, len(posicao)))
        conteudo = gerar_planilha_de_contratos([
            LinhaDeContrato(
                grupo=r.grupo_nome, empresa=r.empresa_nome, cnpj=r.empresa_cnpj, escopo=r.escopo,
                situacao=r.situacao.value, recorrente=r.recorrente, preco_mensal=r.preco_mensal,
                preco_anual=r.preco_anual, parcelas_no_ano=r.parcelas_no_ano, assinatura=r.data_inicio,
                anterior_ao_crm=r.anterior_ao_crm, data_competencia=r.data_competencia,
                data_inicio_pagamento=r.data_inicio_pagamento, data_fim=r.data_fim,
                saida_em=r.saida_em, signatario=r.signatario,
            )
            for r in resumos
        ])
        return Response(
            conteudo,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="contratos-{date.today():%Y-%m-%d}.xlsx"'},
        )

    @api.get(
        "/api/contratos/{contrato_id}", response_model=e.ContratoDetalhe, tags=["contratos"]
    )
    def ver_contrato(
        contrato_id: int, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> e.ContratoDetalhe:
        contrato = sessao.get(Contrato, contrato_id)
        if contrato is None:
            raise HTTPException(404, "contrato não encontrado")
        return _detalhe_de_contrato(contrato, contrato.grupo.nome)

    @api.get("/api/contratos/{contrato_id}/exclusao", response_model=e.ExclusaoDoContrato, tags=["contratos"])
    def ver_exclusao_do_contrato(
        contrato_id: int, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> e.ExclusaoDoContrato:
        """O que a exclusão leva junto, para a tela confirmar antes (30/10/2026)."""
        contrato = sessao.get(Contrato, contrato_id)
        if contrato is None:
            raise HTTPException(404, "contrato não encontrado")
        return e.ExclusaoDoContrato(**vars(regras_da_exclusao_do_contrato.o_que_sai(sessao, contrato)))

    @api.post("/api/contratos/{contrato_id}/excluir", status_code=204, tags=["contratos"])
    def excluir_contrato(
        contrato_id: int, corpo: e.PedidoDeExclusao, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> None:
        """Apaga o contrato com o motivo (`crm.db.excluir_contrato`). Irreversível: a tela mostra o que
        sai e pede o motivo antes."""
        contrato = sessao.get(Contrato, contrato_id)
        if contrato is None:
            raise HTTPException(404, "contrato não encontrado")
        try:
            regras_da_exclusao_do_contrato.excluir(sessao, contrato, corpo.motivo)
        except regras_da_exclusao_do_contrato.ExclusaoRecusada as recusa:
            raise HTTPException(409, str(recusa)) from recusa

    @api.patch(
        "/api/contratos/{contrato_id}", response_model=e.ContratoDetalhe, tags=["contratos"]
    )
    def editar_contrato(
        contrato_id: int,
        corpo: e.ContratoEdicao,
        sessao: Session = Depends(obter_sessao, scope="function"),
    ) -> e.ContratoDetalhe:
        contrato = sessao.get(Contrato, contrato_id)
        if contrato is None:
            raise HTTPException(404, "contrato não encontrado")

        mudancas = corpo.model_dump(exclude_unset=True)
        # As regras por situação (encerrado, assinado) valem igual na conferência do PDF (18/10/2026).
        problema = problema_na_edicao(contrato, mudancas)
        if problema:
            raise HTTPException(422, problema)

        precos_antes = (contrato.preco_mensal, contrato.preco_anual)
        parcelas_vindas = {"parcelas": mudancas.pop("parcelas")} if "parcelas" in mudancas else {}
        for campo, valor in mudancas.items():
            setattr(contrato, campo, valor)
        _aplicar_parcelas(contrato, parcelas_vindas, precos_antes)
        # A vigência começa na assinatura: sem a data, o contrato não vira Ativo.
        # (Contrato da carteira anterior ao CRM não tem a data e não precisa dela.)
        if (
            "situacao" in mudancas
            and contrato.situacao is SituacaoContrato.ATIVO
            and contrato.data_inicio is None
            and not contrato.anterior_ao_crm
        ):
            raise HTTPException(422, "para ativar o contrato, informe a data da assinatura (início da vigência)")
        sessao.flush()
        return _detalhe_de_contrato(contrato, contrato.grupo.nome)

    @api.post(
        "/api/contratos/{contrato_id}/eventos",
        response_model=e.ContratoDetalhe,
        status_code=201,
        tags=["contratos"],
    )
    def registrar_evento_de_contrato(
        contrato_id: int,
        corpo: e.EventoDeContratoNovo,
        resposta: Response,
        sessao: Session = Depends(obter_sessao, scope="function"),
    ) -> e.ContratoDetalhe:
        """Registra um aditivo, reajuste, expansão, contração, renovação ou
        encerramento. Valida, grava o evento com o antes e o depois e aplica o
        efeito no contrato — tudo na mesma transação. Não há rota para editar
        nem apagar um evento: errou, registra outro.

        **Alçada (02/10/2026):** acima dela, e para quem não aprova, o evento vira
        pedido de aprovação (202) e o contrato só muda quando alguém aprovar."""
        contrato = sessao.get(Contrato, contrato_id)
        if contrato is None:
            raise HTTPException(404, "contrato não encontrado")
        if _pendente(sessao, contrato.id) is not None:
            raise HTTPException(409, "este contrato tem um evento aguardando aprovação: espere a decisão antes de registrar outro")
        pedido = regras_de_eventos.Pedido(
            tipo=corpo.tipo,
            data_do_evento=corpo.data_do_evento or date.today(),
            descricao=(corpo.descricao or "").strip() or None,
            motivo_categoria=corpo.motivo_categoria,
            iniciativa=corpo.iniciativa,
            escopo_novo=corpo.escopo_novo,
            preco_mensal_novo=corpo.preco_mensal_novo,
            preco_anual_novo=corpo.preco_anual_novo,
            data_fim_nova=corpo.data_fim_nova,
            data_da_saida=corpo.data_da_saida,
        )
        if corpo.data_da_saida is not None and corpo.tipo is not TipoDeEventoDeContrato.ENCERRAMENTO:
            raise HTTPException(422, "a data da saída efetiva só vale no Encerramento")
        if (corpo.motivo_categoria is not None or corpo.iniciativa is not None) and corpo.tipo is not TipoDeEventoDeContrato.ENCERRAMENTO:
            raise HTTPException(422, "a categoria do motivo e a iniciativa só valem no Encerramento")
        try:
            efeito = regras_de_eventos.efeito_do_evento(contrato, pedido)
        except regras_de_eventos.ErroDeEvento as erro:
            raise HTTPException(erro.status, str(erro)) from erro

        quem = usuario_atual.get()
        motivo = motivo_da_alcada(contrato, pedido.tipo, efeito)
        if motivo and quem is not None and not quem.pode("contratos.aprovar"):
            sessao.add(PedidoDeAprovacao(
                contrato_id=contrato.id, tipo=pedido.tipo, data_do_evento=pedido.data_do_evento,
                descricao=pedido.descricao,
                preco_mensal_anterior=contrato.preco_mensal, preco_mensal_novo=efeito.get("preco_mensal"),
                preco_anual_anterior=contrato.preco_anual, preco_anual_novo=efeito.get("preco_anual"),
                escopo_anterior=contrato.escopo, escopo_novo=efeito.get("escopo"),
                motivo=motivo[:300], pedido_por=quem_fez("")[:200],
            ))
            sessao.flush()
            resposta.status_code = 202
            return _detalhe_de_contrato(contrato, contrato.grupo.nome)

        _gravar_evento(sessao, contrato, pedido, efeito)
        sessao.refresh(contrato)
        return _detalhe_de_contrato(contrato, contrato.grupo.nome)

    # ------------------------------------------------------------- aprovações
    @api.get("/api/aprovacoes", response_model=list[e.AprovacaoResposta], tags=["contratos"])
    def listar_aprovacoes(
        sessao: Session = Depends(obter_sessao, scope="function"),
        situacao: SituacaoDaAprovacao = SituacaoDaAprovacao.AGUARDANDO,
        limite: int = Query(default=100, le=500),
    ) -> list[e.AprovacaoResposta]:
        """Os pedidos de evento acima da alçada; por padrão, os que esperam decisão (mais antigos primeiro)."""
        ordem = PedidoDeAprovacao.pedido_em.asc() if situacao is SituacaoDaAprovacao.AGUARDANDO else PedidoDeAprovacao.decidido_em.desc()
        pedidos = sessao.scalars(
            sa.select(PedidoDeAprovacao).where(PedidoDeAprovacao.situacao == situacao).order_by(ordem, PedidoDeAprovacao.id).limit(limite)
        ).all()
        return [_resposta_da_aprovacao(p) for p in pedidos]

    def _aguardando(sessao: Session, aprovacao_id: int) -> PedidoDeAprovacao:
        p = sessao.get(PedidoDeAprovacao, aprovacao_id)
        if p is None:
            raise HTTPException(404, "pedido de aprovação não encontrado")
        if p.situacao is not SituacaoDaAprovacao.AGUARDANDO:
            quem = f" por {p.decidido_por}" if p.decidido_por else ""
            raise HTTPException(409, f"este pedido já foi decidido ({p.situacao.value.lower()}{quem})")
        return p

    @api.post("/api/aprovacoes/{aprovacao_id}/aprovar", response_model=e.AprovacaoResposta, tags=["contratos"])
    def aprovar(aprovacao_id: int, sessao: Session = Depends(obter_sessao, scope="function")) -> e.AprovacaoResposta:
        """Aplica o evento com a data pedida. Revalida contra o contrato de agora: se ele mudou (por
        exemplo, foi encerrado), recusa com o motivo e o pedido continua esperando."""
        p = _aguardando(sessao, aprovacao_id)
        contrato = p.contrato
        pedido = regras_de_eventos.Pedido(
            tipo=p.tipo, data_do_evento=p.data_do_evento, descricao=p.descricao, escopo_novo=p.escopo_novo,
            preco_mensal_novo=p.preco_mensal_novo, preco_anual_novo=p.preco_anual_novo,
        )
        try:
            efeito = regras_de_eventos.efeito_do_evento(contrato, pedido)
        except regras_de_eventos.ErroDeEvento as erro:
            raise HTTPException(409, f"não dá para aprovar: {erro}") from erro
        evento = _gravar_evento(sessao, contrato, pedido, efeito)
        p.situacao = SituacaoDaAprovacao.APROVADO
        p.decidido_por = quem_fez("")[:200] or None
        p.decidido_em = agora()
        p.evento_id = evento.id
        sessao.flush()
        return _resposta_da_aprovacao(p)

    @api.post("/api/aprovacoes/{aprovacao_id}/recusar", response_model=e.AprovacaoResposta, tags=["contratos"])
    def recusar(aprovacao_id: int, corpo: e.Recusa, sessao: Session = Depends(obter_sessao, scope="function")) -> e.AprovacaoResposta:
        """O contrato não muda; o pedido fica guardado com o porquê."""
        p = _aguardando(sessao, aprovacao_id)
        p.situacao = SituacaoDaAprovacao.RECUSADO
        p.decidido_por = quem_fez("")[:200] or None
        p.decidido_em = agora()
        p.motivo_da_recusa = corpo.motivo.strip()
        sessao.flush()
        return _resposta_da_aprovacao(p)

    # ------------------------------------------------------------- conferência
    def _contagens(sessao: Session, ids: list[int]) -> dict[int, dict[TipoDeOcorrencia, int]]:
        """Quantas ocorrências de cada tipo, por rodada, numa consulta só."""
        contagem: dict[int, dict[TipoDeOcorrencia, int]] = {i: {} for i in ids}
        if not ids:
            return contagem
        linhas = sessao.execute(
            sa.select(
                OcorrenciaDeCarga.execucao_id, OcorrenciaDeCarga.tipo, sa.func.count()
            )
            .where(OcorrenciaDeCarga.execucao_id.in_(ids))
            .group_by(OcorrenciaDeCarga.execucao_id, OcorrenciaDeCarga.tipo)
        ).all()
        for execucao_id, tipo, quantas in linhas:
            contagem[execucao_id][tipo] = quantas
        return contagem

    def _resumo_da_execucao(
        execucao: ExecucaoDeCarga, contagem: dict[TipoDeOcorrencia, int]
    ) -> dict:
        dados = e.ExecucaoResumo.model_validate(execucao).model_dump()
        dados["pendencias"] = contagem.get(TipoDeOcorrencia.PENDENCIA, 0)
        dados["ajustes"] = contagem.get(TipoDeOcorrencia.AJUSTE, 0)
        dados["mudancas"] = contagem.get(TipoDeOcorrencia.MUDANCA, 0)
        return dados

    @api.get("/api/cargas", response_model=list[e.ExecucaoResumo], tags=["conferência"])
    def listar_cargas(
        sessao: Session = Depends(obter_sessao, scope="function"),
        limite: int = Query(default=50, le=200),
    ) -> list[e.ExecucaoResumo]:
        """As rodadas da carga, da mais recente para a mais antiga."""
        execucoes = sessao.scalars(
            sa.select(ExecucaoDeCarga)
            .order_by(ExecucaoDeCarga.executada_em.desc(), ExecucaoDeCarga.id.desc())
            .limit(limite)
        ).all()
        contagens = _contagens(sessao, [x.id for x in execucoes])
        return [
            e.ExecucaoResumo(**_resumo_da_execucao(x, contagens[x.id])) for x in execucoes
        ]

    @api.get("/api/cargas/{carga_id}", response_model=e.ExecucaoDetalhe, tags=["conferência"])
    def ver_carga(carga_id: int, sessao: Session = Depends(obter_sessao, scope="function")) -> e.ExecucaoDetalhe:
        execucao = sessao.get(ExecucaoDeCarga, carga_id)
        if execucao is None:
            raise HTTPException(404, "carga não encontrada")
        contagem = _contagens(sessao, [carga_id])[carga_id]
        por_campo = sessao.execute(
            sa.select(
                OcorrenciaDeCarga.tipo, OcorrenciaDeCarga.campo, sa.func.count().label("q")
            )
            .where(OcorrenciaDeCarga.execucao_id == carga_id)
            .group_by(OcorrenciaDeCarga.tipo, OcorrenciaDeCarga.campo)
            .order_by(sa.desc("q"))
        ).all()
        return e.ExecucaoDetalhe(
            **_resumo_da_execucao(execucao, contagem),
            por_campo=[
                e.ResumoPorCampo(tipo=tipo, campo=campo, quantas=quantas)
                for tipo, campo, quantas in por_campo
            ],
        )

    @api.get(
        "/api/cargas/{carga_id}/ocorrencias",
        response_model=e.Pagina[e.OcorrenciaResposta],
        tags=["conferência"],
    )
    def listar_ocorrencias(
        carga_id: int,
        sessao: Session = Depends(obter_sessao, scope="function"),
        tipo: TipoDeOcorrencia | None = None,
        campo: str | None = None,
        limite: int = Query(default=200, le=1000),
        salto: int = 0,
    ) -> e.Pagina[e.OcorrenciaResposta]:
        """As linhas do relatório, na ordem da planilha, para ir direto ao lugar."""
        if sessao.get(ExecucaoDeCarga, carga_id) is None:
            raise HTTPException(404, "carga não encontrada")
        consulta = sa.select(OcorrenciaDeCarga).where(
            OcorrenciaDeCarga.execucao_id == carga_id
        )
        if tipo is not None:
            consulta = consulta.where(OcorrenciaDeCarga.tipo == tipo)
        if campo is not None:
            consulta = consulta.where(OcorrenciaDeCarga.campo == campo)
        total = sessao.scalar(sa.select(sa.func.count()).select_from(consulta.subquery()))
        itens = sessao.scalars(
            consulta.order_by(
                OcorrenciaDeCarga.linha.asc().nulls_last(), OcorrenciaDeCarga.id
            )
            .offset(salto)
            .limit(limite)
        ).all()
        # O nome de cada linha, pela oportunidade que a última carga deixou nela. Só na rodada
        # mais recente: em rodada antiga a linha pode ter mudado de lugar, e nome errado é pior
        # que nome nenhum. Linha com mais de uma oportunidade também fica sem nome.
        mais_recente = sessao.scalar(
            sa.select(ExecucaoDeCarga.id).order_by(
                ExecucaoDeCarga.executada_em.desc(), ExecucaoDeCarga.id.desc()
            ).limit(1)
        )
        por_linha: dict[int, list[tuple[Oportunidade, str]]] = {}
        linhas = {i.linha for i in itens if i.linha is not None}
        if carga_id == mais_recente and linhas:
            for o, nome_do_grupo in sessao.execute(
                sa.select(Oportunidade, GrupoEconomico.nome)
                .join(GrupoEconomico, GrupoEconomico.id == Oportunidade.grupo_id)
                .where(Oportunidade.linha_planilha.in_(linhas))
            ):
                por_linha.setdefault(o.linha_planilha, []).append((o, nome_do_grupo))

        def resposta(i: OcorrenciaDeCarga) -> e.OcorrenciaResposta:
            r = e.OcorrenciaResposta.model_validate(i)
            achadas = por_linha.get(i.linha) if i.linha is not None else None
            if achadas and len(achadas) == 1:
                o, nome_do_grupo = achadas[0]
                r.oportunidade_id, r.oportunidade_nome = o.id, o.nome
                r.grupo_nome, r.data_aceite = nome_do_grupo, o.data_aceite
            return r

        return e.Pagina(total=total or 0, itens=[resposta(i) for i in itens])

    # ------------------------------------------------------------------- leads
    @api.get("/api/leads", response_model=e.Pagina[e.LeadResumo], tags=["leads"])
    def listar_leads(
        sessao: Session = Depends(obter_sessao, scope="function"),
        situacao: list[SituacaoLead] | None = Query(default=None),
        tipo_canal: list[TipoCanal] | None = Query(default=None),
        apenas_abertos: bool = False,
        busca: str | None = None,
        limite: int = Query(default=100, le=1000),
        salto: int = 0,
    ) -> e.Pagina[e.LeadResumo]:
        consulta = sa.select(Lead)
        if situacao:
            consulta = consulta.where(Lead.situacao.in_(situacao))
        if tipo_canal:
            consulta = consulta.where(Lead.tipo_canal.in_(tipo_canal))
        if apenas_abertos:
            consulta = consulta.where(
                Lead.situacao.in_([s for s in SituacaoLead if s.aberto])
            )
        if busca:
            consulta = consulta.where(
                sa.or_(
                    Lead.nome.ilike(f"%{busca}%"), Lead.empresa_texto.ilike(f"%{busca}%")
                )
            )
        total = sessao.scalar(sa.select(sa.func.count()).select_from(consulta.subquery()))
        itens = sessao.scalars(
            consulta.order_by(
                Lead.proxima_acao_em.asc().nulls_last(), Lead.id.desc()
            )
            .offset(salto)
            .limit(limite)
        ).all()
        return e.Pagina(
            total=total or 0, itens=[e.LeadResumo.model_validate(i) for i in itens]
        )

    @api.post("/api/leads", response_model=e.LeadResumo, status_code=201, tags=["leads"])
    def criar_lead(corpo: e.LeadNovo, sessao: Session = Depends(obter_sessao, scope="function")) -> e.LeadResumo:
        """Cadastra um lead. É a porta de entrada que a planilha nunca teve."""
        problema = problema_na_descricao(corpo.interesse, corpo.interesse_descricao) or problema_no_tema(
            corpo.interesse, corpo.interesse_tema, exigir=True
        )
        if problema:
            raise HTTPException(422, problema)
        lead = Lead(**corpo.model_dump(exclude_unset=True))
        # Sem campanha digitada, vale a do anúncio (utm_campaign): é o nome que liga ao investimento.
        if not (lead.campanha or "").strip() and (lead.utm_campaign or "").strip():
            lead.campanha = lead.utm_campaign.strip()[:120]
        sessao.add(lead)
        sessao.flush()
        return e.LeadResumo.model_validate(lead)

    @api.patch("/api/leads/{lead_id}", response_model=e.LeadResumo, tags=["leads"])
    def editar_lead(
        lead_id: int, corpo: e.LeadEdicao, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> e.LeadResumo:
        lead = sessao.get(Lead, lead_id)
        if lead is None:
            raise HTTPException(404, "lead não encontrado")

        mudancas = corpo.model_dump(exclude_unset=True)
        interesse_antes = lead.interesse

        # "Convertido" significa que existe uma oportunidade apontada por este
        # lead. Marcá-lo à mão deixaria o estado sem a oportunidade que o
        # sustenta — e a origem, que viaja na conversão, nunca chegaria ao funil.
        if mudancas.get("situacao") is SituacaoLead.CONVERTIDO:
            raise HTTPException(
                422, "para converter um lead, use a conversão em oportunidade"
            )
        # E um lead já convertido tem a situação decidida pela oportunidade.
        if lead.convertido_em_id is not None and "situacao" in mudancas:
            raise HTTPException(409, "este lead já virou oportunidade")

        situacao = mudancas.pop("situacao", None)
        porte = mudancas.pop("porte_estimado", None)
        motivo = mudancas.pop("motivo_descarte", None)
        nao_contatar = mudancas.pop("nao_contatar", None)
        if "aderencia_sobre" in mudancas and mudancas["aderencia_sobre"] is not None:
            # Guarda o texto legível (como as listas), sem repetir item.
            mudancas["aderencia_sobre"] = list(dict.fromkeys(t.value for t in corpo.aderencia_sobre or []))
        if "aderencia_esperava" in mudancas:
            mudancas["aderencia_esperava"] = (mudancas["aderencia_esperava"] or "").strip() or None
        try:
            if porte is not None:
                lead.porte_estimado = regras_do_lead.validar_porte(porte)
            for campo, valor in mudancas.items():
                setattr(lead, campo, valor)

            if situacao is SituacaoLead.QUALIFICADO:
                regras_do_lead.qualificar(lead)
            elif situacao is SituacaoLead.DESCARTADO:
                regras_do_lead.descartar(lead, motivo)
            elif situacao is not None:
                regras_do_lead.reabrir(lead, situacao)
            elif motivo is not None:
                # Trocar o motivo de um lead já descartado.
                if lead.situacao is not SituacaoLead.DESCARTADO:
                    raise regras_do_lead.RegraDoLead("o motivo de descarte só vale para lead descartado")
                regras_do_lead.descartar(lead, motivo)

            if nao_contatar is True:
                regras_do_lead.marcar_nao_contatar(lead)
            elif nao_contatar is False:
                lead.nao_contatar, lead.nao_contatar_em = False, None
        except regras_do_lead.RegraDoLead as problema:
            raise HTTPException(problema.status, str(problema)) from problema

        if "interesse" in mudancas and lead.interesse != OUTRO and "interesse_descricao" not in mudancas:
            lead.interesse_descricao = None
        if "interesse" in mudancas or "interesse_descricao" in mudancas:
            lead.interesse_descricao = (lead.interesse_descricao or "").strip() or None
            problema = problema_na_descricao(lead.interesse, lead.interesse_descricao)
            if problema:
                raise HTTPException(422, problema)
        if "interesse" in mudancas or "interesse_tema" in mudancas:
            lead.interesse_tema = (lead.interesse_tema or "").strip() or None
            interesse_mudou = lead.interesse != interesse_antes
            if interesse_mudou and "interesse_tema" not in mudancas:
                lead.interesse_tema = None
            problema = problema_no_tema(lead.interesse, lead.interesse_tema, exigir=interesse_mudou)
            if problema:
                raise HTTPException(422, problema)

        if lead.aderencia is not AderenciaDaPromessa.EM_PARTE and lead.aderencia is not AderenciaDaPromessa.NAO_BATE:
            # "Bate" (ou sem resposta) não tem "sobre o quê" nem "o que esperava".
            lead.aderencia_sobre, lead.aderencia_esperava = None, None

        sessao.flush()
        return e.LeadResumo.model_validate(lead)

    @api.post(
        "/api/leads/{lead_id}/converter",
        response_model=e.OportunidadeDetalhe,
        status_code=201,
        tags=["leads"],
    )
    def converter_lead(
        lead_id: int, corpo: e.ConversaoDeLead, sessao: Session = Depends(obter_sessao, scope="function")
    ) -> e.OportunidadeDetalhe:
        """Transforma o lead em oportunidade, carregando a origem consigo.

        A origem viaja de propósito: é ela que responde de onde vêm os negócios
        que fecham, e sem isso o indicador de canal mede só a entrada.
        """
        lead = sessao.get(Lead, lead_id)
        if lead is None:
            raise HTTPException(404, "lead não encontrado")
        if lead.convertido_em_id is not None:
            raise HTTPException(409, "este lead já virou oportunidade")
        # Só o lead qualificado vira oportunidade (decisão de Eduardo em
        # 27/09/2026): o funil e a conversão continuam medindo proposta, não
        # contato. O trabalho de antes da qualificação fica no painel do SDR.
        if lead.situacao is not SituacaoLead.QUALIFICADO:
            raise HTTPException(
                422, "só lead qualificado vira oportunidade: qualifique o lead, com o porte estimado, antes"
            )
        problema = problema_na_descricao(corpo.servico, corpo.servico_descricao) or problema_no_tema(
            corpo.servico, corpo.servico_tema, exigir=True
        )
        if problema:
            raise HTTPException(422, problema)

        if corpo.grupo_id is not None:
            grupo = sessao.get(GrupoEconomico, corpo.grupo_id)
            if grupo is None:
                raise HTTPException(404, "grupo não encontrado")
        else:
            grupo = GrupoEconomico(
                nome=corpo.nome_do_grupo or lead.empresa_texto or lead.nome,
                situacao=SituacaoGrupo.PROSPECT,
                origem=Origem.CRM,
            )
            sessao.add(grupo)
            sessao.flush()

        oportunidade = Oportunidade(
            grupo_id=grupo.id,
            nome=corpo.nome or lead.nome,
            servico=corpo.servico,
            tipo_servico=corpo.tipo_servico,
            servico_descricao=(corpo.servico_descricao or "").strip() or None,
            servico_tema=(corpo.servico_tema or "").strip() or None,
            linha_servico=linha_do_servico(corpo.servico),
            situacao=Situacao.ENVIAR_PROPOSTA,
            temperatura=lead.temperatura,
            tipo_canal=lead.tipo_canal,
            canal=lead.canal,
            captador=lead.captador,
            origem=Origem.CRM,
        )
        sessao.add(oportunidade)
        sessao.flush()

        lead.convertido_em_id = oportunidade.id
        lead.situacao = SituacaoLead.CONVERTIDO
        sessao.flush()

        return _detalhe_de(oportunidade, grupo.nome)


app = criar_app()

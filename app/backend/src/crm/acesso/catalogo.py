"""Menus, funcionalidades e o que cada rota da API exige (E1, 02/10/2026).

Pedido de Eduardo: perfis que liberam **funcionalidades dentro de cada menu**, com a opção de
liberar o menu inteiro. A permissão é `"menu.funcionalidade"` (ex. `"funil.converter"`); o perfil
Administrador tem tudo, inclusive o que for criado depois.

Toda rota da API está no mapa `ROTAS`. Rota fora do mapa é **recusada** (teste garante que nenhuma
fica de fora): esquecer uma rota nunca a deixa aberta.
"""

from __future__ import annotations

import re

__all__ = ["MENUS", "PERMISSOES", "PUBLICAS", "ROTAS", "permissoes_da_rota", "permissoes_do_comercial"]

MENUS: tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...] = (
    ("agenda", "Agenda", (("ver", "ver"),)),
    ("contatos", "Contatos", (("ver", "ver"), ("editar", "criar e editar"), ("excluir", "excluir"))),
    ("funil", "Funil comercial", (
        ("ver", "ver"),
        ("editar", "criar e editar oportunidade e lead"),
        ("proposta", "montar e gerar proposta"),
        ("enviar_proposta", "marcar proposta enviada"),
        ("converter", "converter em contrato"),
        ("exportar", "exportar para Excel"),
        ("questionarios", "buscar e resolver questionários do site"),
        ("excluir", "excluir oportunidade"),
    )),
    ("questionarios", "Questionários", (("ver", "ver"),)),
    ("grupos", "Grupos", (("ver", "ver"), ("editar", "editar"), ("fundir", "fundir e desfazer fusão"))),
    ("contratos", "Gestão de contratos", (
        ("ver", "ver"), ("editar", "editar"), ("eventos", "registrar evento"),
        ("aprovar", "aprovar eventos acima da alçada"),
        ("documentos", "anexar e conferir PDF assinado e documentos antigos"),
        ("baixar", "baixar PDF assinado (contrato, proposta, aditivo)"),
        ("exportar", "exportar para Excel"),
        ("excluir", "excluir contrato"),
    )),
    ("carteira", "Saúde da carteira", (
        ("ver", "ver"), ("avaliar", "avaliar e calcular"), ("parametros", "parâmetros"), ("exportar", "exportar"),
    )),
    ("sucesso", "Funil do Sucesso do Cliente", (("ver", "ver"), ("editar", "marcar etapas e registrar reuniões"))),
    ("ajustes", "Ajustes da área técnica", (("ver", "ver os de todos"), ("concluir", "ver os seus e marcar feito"))),
    ("abordagens", "Abordagens", (("ver", "ver"), ("editar", "preparar, editar e descartar"), ("aprovar", "aprovar e marcar enviada"))),
    ("sdr", "SDR da IA", (
        ("ver", "ver"), ("editar", "registrar conversas"), ("parametros", "parâmetros e custos"),
        ("base", "base de conhecimento: criar e editar fichas"), ("base_aprovar", "base de conhecimento: aprovar fichas"),
    )),
    ("parceiros", "Funil de Parceiros", (
        ("ver", "ver"), ("editar", "cadastrar, editar e ligar indicações"),
        ("aprovar_fee", "aprovar e marcar pago o fee (sócio da conta)"), ("exportar", "exportar para Excel"),
        ("excluir", "excluir parceiro"),
    )),
    ("conferencia", "Conferência", (("ver", "ver"),)),
    ("configuracoes", "Configurações", (
        ("propostas", "matrizes e numeração das propostas"), ("backup", "backup"),
        ("perfis", "perfis e acesso"), ("historico", "histórico de alterações"), ("metas", "metas dos indicadores"),
        ("integracoes", "integrações: chaves, testes e envio de teste"),
        ("servicos", "serviços e contratos: modelo e reajuste por serviço"),
    )),
)
PERMISSOES: frozenset[str] = frozenset(f"{m}.{f}" for m, _, fs in MENUS for f, _ in fs)


def permissoes_do_comercial() -> list[str]:
    """O perfil inicial da Karine (decisão de Eduardo, 02/10/2026): o comercial inteiro, sem converter
    em contrato, sem Carteira e sem Configurações; contratos e grupos só para ver. O menu Questionários
    entrou em 02/10/2026, também para ver. Excluir oportunidade (04/10/2026) começa só no Administrador;
    excluir contrato (30/10/2026, decisão de Karine) já nasce aqui, e excluir parceiro (01/12/2026, decisão de
    Karine) também."""
    return sorted(
        {"agenda.ver", "questionarios.ver", "contatos.ver", "contatos.editar", "contatos.excluir", "grupos.ver", "contratos.ver",
         "contratos.excluir", "parceiros.excluir", "abordagens.ver", "abordagens.editar", "sdr.ver", "sdr.editar", "conferencia.ver"}
        | {f"funil.{f}" for m, _, fs in MENUS if m == "funil" for f, _ in fs if f not in ("converter", "excluir")}
    )


PUBLICAS: tuple[str, ...] = ("/api/acesso/entrada", "/api/acesso/login", "/api/whatsapp/webhook", "/api/clicksign/webhook",
                            "/api/questionario/envio", "/api/publico/leads-do-site")
"""Sem entrada nenhuma: a tela precisa saber como entrar, e entrar, antes de ter entrado. O webhook do
WhatsApp (14/10/2026) é chamado pela Meta, não por uma pessoa: a trava é a assinatura da entrega
(`crm.api.whatsapp_recebido`). O da Clicksign (18/10/2026), o mesmo: a trava é o `Content-Hmac`
(`crm.api.assinatura_de_contrato`). O envio do questionário (11/11/2026) é o do cliente, pelo link único: a rota só
grava, com limite por IP e campo-armadilha contra robô (`crm.api.questionarios.receber_envio`). O formulário do
site (15/11/2026) é chamado pelo navegador de quem visita a landing page: as travas são a origem permitida (CORS,
salva na tela de Integrações), o limite por IP e o campo isca (`crm.api.leads_do_site`). Só o caminho exato fica
aberto: qualquer outro endereço em `/api/publico/` continua exigindo login."""

_TODOS = ()  # qualquer pessoa que entrou
_CARD_DO_GRUPO = ("grupos.ver", "funil.ver", "contatos.ver", "contratos.ver", "carteira.ver", "sucesso.ver",
                  "configuracoes.metas")

# (métodos, padrão do caminho, permissões — basta ter uma). Ordem importa: a primeira que casa vale.
ROTAS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    # comuns a quem entrou
    ("GET", r"/api/eu", _TODOS),
    ("GET", r"/api/versao", _TODOS),
    ("GET", r"/api/listas", _TODOS),
    ("GET", r"/api/servicos(/pedidos)?", _TODOS),
    # acesso e histórico
    ("GET", r"/api/acesso/catalogo", ("configuracoes.perfis",)),
    ("GET|PUT|POST", r"/api/configuracoes/integracoes(/[a-z_]+(/(testar|enviar-teste))?)?", ("configuracoes.integracoes",)),
    # Notas do Granola (23/10/2026): a busca e a fila "Precisa de você" ficam em Integrações
    ("GET", r"/api/granola(/pastas)?", ("configuracoes.integracoes",)),
    ("POST", r"/api/granola/(buscar|notas/\d+/(destino|descartar))", ("configuracoes.integracoes",)),
    ("GET", r"/api/oportunidades/\d+/granola", ("funil.proposta",)),
    ("POST", r"/api/oportunidades/\d+/granola/\d+/descartar", ("funil.proposta",)),
    ("GET", r"/api/sucesso/grupos/\d+/granola", ("sucesso.editar",)),
    ("POST", r"/api/sucesso/grupos/\d+/granola/\d+/descartar", ("sucesso.editar",)),
    ("GET|POST|PATCH", r"/api/acesso/(perfis|usuarios)(/\d+)?", ("configuracoes.perfis",)),
    ("DELETE", r"/api/acesso/perfis/\d+", ("configuracoes.perfis",)),
    ("POST", r"/api/acesso/usuarios/\d+/senha", ("configuracoes.perfis",)),  # redefinir a senha de alguém
    ("POST", r"/api/acesso/senha", _TODOS),  # trocar a própria senha
    ("GET", r"/api/historico", _TODOS),  # a rota confere: geral pede configuracoes.historico
    # agenda
    ("GET", r"/api/agenda", ("agenda.ver",)),
    # contatos e empresas
    ("GET", r"/api/contatos/pessoas/busca", ("contatos.ver", "funil.ver")),
    ("GET", r"/api/contatos/(pessoas|empresas)", ("contatos.ver",)),
    ("POST", r"/api/contatos/pessoas", ("contatos.editar",)),
    ("PATCH", r"/api/contatos/pessoas/\d+", ("contatos.editar",)),
    ("DELETE", r"/api/contatos/pessoas/\d+", ("contatos.excluir",)),
    ("GET", r"/api/empresas/busca", ("contatos.ver", "funil.ver", "grupos.ver", "parceiros.editar")),
    ("POST", r"/api/empresas", ("contatos.editar",)),
    ("PATCH", r"/api/empresas/\d+", ("contatos.editar",)),
    ("DELETE", r"/api/empresas/\d+", ("contatos.excluir",)),
    ("POST|PATCH|DELETE", r"/api/empresas/\d+/contatos(/\d+)?", ("contatos.editar",)),
    # funil: oportunidades, leads, propostas, questionários, números
    ("GET", r"/api/oportunidades/exportar", ("funil.exportar",)),
    ("GET", r"/api/(oportunidades|funil|indicadores(/recortes|/cenarios-de-ticket|/composicao)?)", ("funil.ver",)),
    ("GET", r"/api/mrr(/carteira|/movimento)?", ("funil.ver", "contratos.ver", "carteira.ver")),
    # Recebimentos (10/10/2026): importar é só do Administrador — a rota confere; aqui, o nível das metas
    ("POST", r"/api/recebimentos/(previa|importar)", ("configuracoes.metas",)),
    ("GET", r"/api/recebimentos/importacoes", ("contratos.ver",)),
    ("GET", r"/api/inteligencia/(plano|plano/realizado|cenarios-de-ticket|fases|fases/composicao|propostas-em-aberto|propostas-em-aberto/planilha)", ("funil.ver",)),
    ("PUT", r"/api/inteligencia/plano", ("configuracoes.metas",)),  # só o Administrador (03/10/2026)
    # KPIs da liderança (09/10/2026): só o Administrador — a rota confere; aqui, o mesmo nível das metas
    ("GET", r"/api/inteligencia/kpis-lideranca", ("configuracoes.metas",)),
    # contexto para o planejamento estratégico em Markdown (17/12/2026); a rota exige o Administrador
    ("GET", r"/api/inteligencia/contexto-estrategico", ("configuracoes.metas",)),
    ("GET", r"/api/inteligencia/integralidade/planilha", ("configuracoes.metas",)),
    ("POST", r"/api/oportunidades", ("funil.editar",)),
    ("GET", r"/api/oportunidades/\d+(/(ficha|pendencias|proposta|questionario))?", ("funil.ver", "agenda.ver")),
    ("PATCH", r"/api/oportunidades/\d+", ("funil.editar",)),
    ("POST", r"/api/oportunidades/\d+/converter-em-contrato", ("funil.converter",)),
    ("GET", r"/api/oportunidades/\d+/exclusao", ("funil.excluir",)),
    ("POST", r"/api/oportunidades/\d+/excluir", ("funil.excluir",)),
    ("PUT", r"/api/oportunidades/\d+/ficha/[^/]+", ("funil.editar", "funil.proposta")),
    ("POST|PATCH", r"/api/oportunidades/\d+/pendencias(/[^/]+)?", ("funil.editar", "funil.proposta")),
    ("POST", r"/api/oportunidades/\d+/proposta", ("funil.proposta",)),
    # A reunião com o lead pelo Granola alimenta a proposta (10/10/2026)
    ("POST", r"/api/oportunidades/\d+/proposta/reuniao-com-lead(/sugestao)?", ("funil.proposta",)),
    ("GET", r"/api/propostas/\d+/pptx", ("funil.ver",)),
    ("POST", r"/api/propostas/\d+/enviada", ("funil.enviar_proposta",)),
    ("GET", r"/api/propostas/(matrizes|configuracao)", ("funil.proposta", "configuracoes.propostas")),
    ("GET", r"/api/propostas/matrizes/\d+/pptx", ("funil.proposta", "configuracoes.propostas")),
    ("POST", r"/api/propostas/matrizes/[^/]+", ("configuracoes.propostas",)),
    ("PUT", r"/api/propostas/configuracao", ("configuracoes.propostas",)),
    ("GET", r"/api/leads", ("funil.ver",)),
    ("POST", r"/api/leads(/\d+/converter)?", ("funil.editar",)),
    ("PATCH", r"/api/leads/\d+", ("funil.editar",)),
    ("GET", r"/api/questionarios/painel", ("questionarios.ver",)),
    ("GET", r"/api/questionarios/busca", ("questionarios.ver", "funil.ver")),
    ("GET", r"/api/questionarios/\d+/respostas", ("questionarios.ver", "funil.ver")),
    ("GET", r"/api/questionarios(/\d+/pdf)?", ("funil.ver", "questionarios.ver")),
    ("POST", r"/api/questionarios/(buscar|\d+/resolver|\d+/mesclar|\d+/combinar|\d+/descartar)", ("funil.questionarios",)),
    ("GET", r"/api/questionarios/\d+/(sugestoes|mescla|envios)", ("funil.questionarios",)),
    # grupos
    ("GET", r"/api/grupos(/sugestoes-de-fusao|/fusoes)?", ("grupos.ver", "funil.ver")),
    # o card do grupo e as lacunas do cadastro (18/10/2026): abrem de qualquer composição de indicador
    ("GET", r"/api/grupos/\d+", _CARD_DO_GRUPO),
    ("GET", r"/api/lacunas", _CARD_DO_GRUPO),
    ("PATCH", r"/api/grupos/\d+", ("grupos.editar",)),
    ("POST", r"/api/grupos/\d+/empresas", ("grupos.editar", "contatos.editar")),
    ("POST", r"/api/grupos/(\d+/fundir|fusoes/\d+/desfazer)", ("grupos.fundir",)),
    # contratos
    ("GET", r"/api/contratos/exportar", ("contratos.exportar",)),
    ("GET", r"/api/contratos/\d+/exclusao", ("contratos.excluir",)),
    ("POST", r"/api/contratos/\d+/excluir", ("contratos.excluir",)),
    ("GET", r"/api/contratos(/\d+)?", ("contratos.ver",)),
    ("PATCH", r"/api/contratos/\d+", ("contratos.editar",)),
    ("POST", r"/api/contratos/\d+/eventos", ("contratos.eventos",)),
    ("GET", r"/api/aprovacoes", ("contratos.aprovar",)),
    ("POST", r"/api/aprovacoes/\d+/(aprovar|recusar)", ("contratos.aprovar",)),
    ("GET", r"/api/(reajustes|ipca)", ("contratos.ver",)),
    ("GET", r"/api/servicos/contratos", ("configuracoes.servicos", "contratos.ver", "funil.converter")),
    ("PUT", r"/api/servicos/contratos", ("configuracoes.servicos",)),
    # documento do contrato (14/10/2026)
    ("GET", r"/api/contratos/\d+/documento", ("contratos.ver",)),
    ("POST", r"/api/contratos/\d+/documento", ("contratos.editar",)),
    ("GET", r"/api/documentos-de-contrato/\d+/docx", ("contratos.ver",)),
    ("GET", r"/api/contratos/\d+/assinatura", ("contratos.ver",)),
    ("POST", r"/api/contratos/\d+/assinatura(/conferir|/lembrete|/cancelar)?", ("contratos.editar",)),
    ("GET", r"/api/documentos-de-contrato/matriz(/\d+/docx)?", ("configuracoes.servicos", "contratos.ver")),
    ("POST", r"/api/documentos-de-contrato/matriz", ("configuracoes.servicos",)),
    ("GET", r"/api/documentos-de-contrato/configuracao", ("configuracoes.servicos", "contratos.ver")),
    ("PUT", r"/api/documentos-de-contrato/configuracao", ("configuracoes.servicos",)),
    # PDF assinado e documentos antigos (18/10/2026): ver a lista e a conferência; baixar o arquivo tem permissão própria
    ("GET", r"/api/documentos/\d+/pdf", ("contratos.baixar",)),
    ("GET", r"/api/documentos(/\d+)?", ("contratos.ver", "funil.ver")),
    ("POST", r"/api/documentos(/\d+/(ler|conferir))?", ("contratos.documentos",)),
    ("PATCH", r"/api/documentos/\d+", ("contratos.documentos",)),
    ("POST", r"/api/reajustes/aprovar", ("contratos.aprovar",)),
    ("POST", r"/api/ipca/atualizar", ("contratos.ver",)),
    # carteira
    ("GET", r"/api/carteira/exportar", ("carteira.exportar",)),
    ("GET", r"/api/carteira/.+", ("carteira.ver",)),
    ("POST|PATCH", r"/api/carteira/(parametros|periodo/janela)", ("carteira.parametros",)),
    ("POST|PUT|PATCH", r"/api/carteira/.+", ("carteira.avaliar",)),
    # funil do sucesso do cliente
    ("GET", r"/api/sucesso/cadencia", ("sucesso.ver", "configuracoes.metas")),
    ("PUT", r"/api/sucesso/cadencia", ("configuracoes.metas",)),
    ("GET", r"/api/sucesso/(funil|grupos/\d+/reunioes|carteira)", ("sucesso.ver",)),
    ("POST", r"/api/sucesso/carteira/reunioes", ("sucesso.editar",)),
    ("PATCH|POST", r"/api/sucesso/grupos/\d+/(itens|concluir-etapa|reunioes|ata)", ("sucesso.editar",)),
    # ajustes da área técnica (a rota confere: quem só marca feito vê os seus)
    ("GET", r"/api/ajustes/responsaveis", ("sucesso.editar",)),
    ("GET", r"/api/ajustes", ("ajustes.ver", "ajustes.concluir", "sucesso.ver")),
    ("POST", r"/api/ajustes/\d+/(feito|reabrir)", ("ajustes.concluir",)),
    # abordagens do agente SDR
    ("GET", r"/api/abordagens(/resumo|/\d+)?", ("abordagens.ver",)),
    ("POST", r"/api/abordagens/\d+/(aprovar|marcar-enviada)", ("abordagens.aprovar",)),
    ("POST|PATCH", r"/api/abordagens(/\d+(/[a-z-]+)?)?", ("abordagens.editar",)),
    # SDR da IA
    ("GET", r"/api/sdr/.+", ("sdr.ver",)),
    ("PUT", r"/api/sdr/(parametros|midia)", ("sdr.parametros",)),
    ("POST", r"/api/sdr/conversas(/\d+/(encerrar|mensagens|nota|responder|devolver))?", ("sdr.editar",)),
    # respostas do SDR de IA (23/10/2026): a equipe envia ou descarta o rascunho da IA
    ("POST", r"/api/sdr/mensagens/\d+/(enviar|descartar)", ("sdr.editar",)),
    # disparo do lembrete e do agradecimento do questionário (06/10/2026): envia mensagem de verdade
    ("POST", r"/api/sdr/questionario/disparar", ("sdr.parametros",)),
    # custo por campanha (13/10/2026): ler o Meta Ads e lançar ou tirar o investimento de uma campanha
    ("POST", r"/api/sdr/campanhas/atualizar", ("sdr.parametros",)),
    # devolução das conversões ao Meta e ao Google (14/10/2026); o GET está na linha "/api/sdr/.+"
    ("POST", r"/api/sdr/conversoes/enviar", ("sdr.parametros",)),
    # leads do formulário do Meta (14/10/2026): buscar agora cria leads, como o cadastro
    ("POST", r"/api/sdr/leads-do-(meta|google)/buscar", ("funil.editar",)),
    ("PUT", r"/api/sdr/midia/campanha", ("sdr.parametros",)),
    ("DELETE", r"/api/sdr/midia/campanha/\d+", ("sdr.parametros",)),
    # base de conhecimento do SDR de IA (03/10/2026); o GET está na linha "/api/sdr/.+"
    ("POST", r"/api/sdr/base/fichas/\d+/aprovar", ("sdr.base_aprovar",)),
    ("POST|PATCH", r"/api/sdr/base/(carga-inicial|fichas(/\d+(/(revisao|arquivar|reabrir))?)?)", ("sdr.base",)),
    # parceiros (19/10/2026): menu próprio; o fee é do sócio da conta
    ("GET", r"/api/parceiros/exportar", ("parceiros.exportar",)),
    ("GET", r"/api/parceiros/\d+/exclusao", ("parceiros.excluir",)),
    ("POST", r"/api/parceiros/\d+/excluir", ("parceiros.excluir",)),
    ("GET", r"/api/parceiros/nomes", ("parceiros.ver", "funil.ver", "funil.editar")),
    ("GET", r"/api/parceiros(/indicadores(/composicao)?|/conferencia|/fees|/oportunidades|/relatorios|/\d+(/relatorio|/alertas)?)?", ("parceiros.ver",)),
    ("POST", r"/api/parceiros/fees/\d+/(aprovar|recusar|pago)", ("parceiros.aprovar_fee",)),
    ("POST", r"/api/parceiros/fees/calcular", ("parceiros.editar", "parceiros.aprovar_fee")),
    ("POST", r"/api/parceiros(/conferencia|/\d+/(etapa|indicacoes|indicacoes/registrar|follow-ups)|/indicacoes/\d+/desligar)?", ("parceiros.editar",)),
    ("PATCH", r"/api/parceiros/(\d+|indicacoes/\d+)", ("parceiros.editar",)),
    # conferência da carga
    ("GET", r"/api/cargas(/\d+(/ocorrencias)?)?", ("conferencia.ver",)),
    # metas dos indicadores
    ("GET|PUT", r"/api/metas", ("configuracoes.metas",)),
    # backup
    ("GET|POST", r"/api/backup/(exportar|importar|verificar)", ("configuracoes.backup",)),
    # migrar do CRM local para a nuvem (10/10/2026): só o Administrador — a rota confere
    ("POST", r"/api/migracao/(previa|migrar)", ("configuracoes.backup",)),
    # Exportar a composição de um indicador (08/12/2026): só formata o que a tela já mostrou, sem ler o banco
    ("POST", r"/api/exportacao/composicao", ()),
)
_COMPILADAS = [(set(m.split("|")), re.compile(p + r"/?"), ps) for m, p, ps in ROTAS]


def permissoes_da_rota(metodo: str, caminho: str) -> tuple[str, ...] | None:
    """As permissões que a rota aceita (basta uma); `()` = qualquer um que entrou; `None` = rota fora
    do mapa, que deve ser recusada."""
    for metodos, padrao, permissoes in _COMPILADAS:
        if metodo in metodos and padrao.fullmatch(caminho):
            return permissoes
    return None

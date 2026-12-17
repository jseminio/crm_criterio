"""O contexto do CRM para o planejamento estratégico, em Markdown (17/12/2026)."""

from __future__ import annotations

import sys
from datetime import date, datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from crm.acesso.entrada import ConfiguracaoDeEntrada
from crm.api.app import criar_app

from crm import configuracao
from crm.contexto_estrategico import Opcoes, gerar, meses_do_periodo
from crm.db.modelos import (
    ClassificacaoDoGrupo, Contrato, FollowUpDeParceiro, GrupoEconomico, Lead, Oportunidade, Parceiro, Perfil, Usuario,
)
from crm.domain.listas import (
    LinhaServico, MotivoRecusa, ResultadoDoFollowUp, Situacao, SituacaoContrato, SituacaoGrupo, TipoCanal,
)

REPO = Path(__file__).resolve().parents[3]
HOJE = date(2026, 12, 17)


@pytest.fixture
def fabrica(engine):
    f = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    configuracao.registrar_fabrica(f)
    yield f
    configuracao.registrar_fabrica(None)


@pytest.fixture
def base(engine):
    with Session(engine) as s:
        g = GrupoEconomico(nome="Cliente Secreto SA", situacao=SituacaoGrupo.CLIENTE)
        p = Parceiro(nome="Parceiro Secreto Ltda")
        s.add_all([g, p])
        s.flush()
        s.add(Contrato(grupo_id=g.id, situacao=SituacaoContrato.ATIVO, preco_mensal=D("2400"), recorrente=True,
                       data_inicio=date(2026, 3, 1)))
        s.add_all([
            Oportunidade(grupo_id=g.id, nome="BPO para o Cliente Secreto", servico="BPO Financeiro",
                         linha_servico=LinhaServico.C1, situacao=Situacao.ACEITA, captador="KN",
                         tipo_canal=TipoCanal.PARCEIROS, parceiro_id=p.id, data_colocacao=date(2026, 2, 10),
                         data_envio_proposta=date(2026, 2, 15), data_aceite=date(2026, 3, 1),
                         preco_anual=D("31200"), valor_mensalizado=D("2600")),
            Oportunidade(grupo_id=g.id, nome="Auditoria perdida", servico="Auditoria", linha_servico=LinhaServico.C2,
                         situacao=Situacao.PERDIDA, motivo_recusa=MotivoRecusa.PRECO, captador="EL",
                         data_colocacao=date(2026, 4, 2)),
        ])
        s.add(Lead(nome="Lead Secreto", tipo_canal=TipoCanal.TRAFEGO_PAGO,
                   criado_em=datetime(2026, 5, 6, 12, tzinfo=timezone.utc)))
        um = D("3")
        s.add(ClassificacaoDoGrupo(
            grupo_id=g.id, referencia=date(2026, 9, 1), revisao=1, fonte="teste", versao_dos_parametros="v1",
            receita_mensal=D("2400"), nota_receita=um, nota_rentabilidade=um, complexidade=um, disciplina=um,
            risco_tecnico=um, cross_sell=um, adimplencia=um, semaforo=1, score=D("0.5"), classe="A",
            classe_efetiva="A", eixo_de_acao="Manter"))
        s.add(FollowUpDeParceiro(parceiro_id=p.id, feito_em=date(2026, 11, 3),
                                 resultado=ResultadoDoFollowUp.RECEBEU_INDICACAO))
        s.commit()


def _gerar(fabrica, com_nomes=False) -> str:
    return gerar(fabrica, Opcoes(ano=2026, ate=date(2026, 12, 1), hoje=HOJE, com_nomes=com_nomes))


def test_meses_do_periodo():
    assert meses_do_periodo(2026, date(2026, 3, 9)) == ["2026-01", "2026-02", "2026-03"]
    assert len(meses_do_periodo(2025, date(2026, 3, 1))) == 12


def test_todas_as_secoes_saem_com_os_numeros_das_telas(fabrica, base):
    texto = _gerar(fabrica)
    for titulo in ("## 1. A Critério", "## 2. Metas", "## 3. Plano de MRR", "## 4. KPIs da liderança",
                   "## 5. Funil comercial", "### 5.4 Propostas em aberto", "## 6. As quatro fases",
                   "## 7. Leads e SDR de IA", "## 8. Carteira", "## 9. Funil de parceiros",
                   "## 10. O que falta registrar"):
        assert titulo in texto, titulo
    assert "Não deu para calcular" not in texto and "não pôde ser calculada" not in texto
    # funil: a aceita entra em março, com o valor anual e o mensalizado
    assert "| mar/26 | 0 | 0 | 1 | R$ 31.200,00 | R$ 2.600,00 | 0 |" in texto
    assert "| abr/26 | 1 | 0 | 0 | R$ 0,00 | R$ 0,00 | 1 |" in texto
    assert "| Preço | 1 |" in texto
    assert "| KN | 1 | 0 | 1 | 0 | 100,0% | R$ 2.600,00 |" in texto
    assert "| A | 1 | R$ 2.400,00 |" in texto
    assert "MRR novo no mês" in texto  # os KPIs da liderança vêm da rota da tela
    assert "| nov/26 | 1 |" in texto  # o follow-up do parceiro


def test_sem_nomes_por_padrao(fabrica, base):
    texto = _gerar(fabrica)
    assert "Secreto" not in texto
    assert "Sem nomes de clientes e de parceiros." in texto


def test_com_nomes_quando_pedido(fabrica, base):
    texto = _gerar(fabrica, com_nomes=True)
    assert "Cliente Secreto SA" in texto and "Parceiro Secreto Ltda" in texto


def test_banco_vazio_tambem_sai(fabrica):
    texto = _gerar(fabrica)
    assert "## 10. O que falta registrar" in texto and "Não deu para calcular" not in texto


class TestScript:
    @pytest.fixture
    def script(self):
        sys.path.insert(0, str(REPO / "app" / "backend" / "scripts"))
        import contexto_estrategico as modulo
        return modulo

    def test_banco_desligado_nao_grava_nada(self, script, monkeypatch, tmp_path, capsys):
        monkeypatch.setenv("CRM_DATABASE_URL", "postgresql+psycopg://crm@127.0.0.1:1/crm?connect_timeout=2")
        assert script.main([str(tmp_path / "contexto.md")]) == 2
        assert "O banco do CRM não respondeu" in capsys.readouterr().err
        assert not (tmp_path / "contexto.md").exists()

    def test_no_container_sem_git_grava_onde_pedir(self, script, monkeypatch, tmp_path, capsys):
        """No servidor a pasta do código fica em /app e a "raiz" calculada é a /: sem .git, não é repositório."""
        monkeypatch.setattr(script, "REPO", tmp_path)
        monkeypatch.setenv("CRM_DATABASE_URL", "postgresql+psycopg://crm@127.0.0.1:1/crm?connect_timeout=2")
        assert script.main([str(tmp_path / "saida" / "contexto.md")]) == 2
        assert "O banco do CRM não respondeu" in capsys.readouterr().err  # passou da trava do repositório

    def test_recusa_gravar_dentro_do_repositorio(self, script, capsys):
        assert script.main([str(REPO / "contexto.md")]) == 2
        assert "fora do repositório" in capsys.readouterr().err


# ------------------------------------------------------------------ o botão da Inteligência de Conversão
CONFIG = ConfiguracaoDeEntrada("t", "c", frozenset({"eduardo@grupocriterio.com.br"}))
ADMIN = {"Authorization": "Bearer eduardo@grupocriterio.com.br|Eduardo Luiz"}
KARINE = {"Authorization": "Bearer karine@grupocriterio.com.br|Karine N"}


def _validar(token: str) -> dict:
    email, nome = token.split("|", 1)
    return {"preferred_username": email, "name": nome}


@pytest.fixture
def com_login(engine, base):
    with Session(engine) as s:
        s.add(Perfil(nome="Administrador", administrador=True, permissoes=[]))
        comercial = Perfil(nome="Comercial", permissoes=["funil.ver", "configuracoes.metas"])
        s.add(comercial)
        s.flush()
        s.add(Usuario(email="karine@grupocriterio.com.br", perfil_id=comercial.id))
        s.commit()
    f = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with TestClient(criar_app(f, entrada=CONFIG, validar_token=_validar)) as c:
        yield c
    configuracao.registrar_fabrica(None)


class TestBotao:
    def test_o_administrador_baixa_o_markdown(self, com_login):
        r = com_login.get("/api/inteligencia/contexto-estrategico", params={"ate": "2026-12"}, headers=ADMIN)
        assert r.status_code == 200, r.text
        assert r.headers["content-type"].startswith("text/markdown")
        assert 'filename="contexto-crm-2026-ate-2026-12.md"' in r.headers["content-disposition"]
        texto = r.text
        assert "## 4. KPIs da liderança" in texto and "MRR novo no mês" in texto
        assert "Não deu para calcular" not in texto and "Secreto" not in texto
        assert "| mar/26 | 0 | 0 | 1 | R$ 31.200,00 | R$ 2.600,00 | 0 |" in texto

    def test_com_nomes_e_outro_ano(self, com_login):
        r = com_login.get("/api/inteligencia/contexto-estrategico",
                          params={"ate": "2026-03", "ano": 2026, "com_nomes": "true"}, headers=ADMIN)
        assert r.status_code == 200 and "Cliente Secreto SA" in r.text and "mar/26" in r.text and "abr/26" not in r.text
        assert "-com-nomes.md" in r.headers["content-disposition"]

    def test_o_crm_continua_de_pe_depois(self, com_login):
        """O gerador usa o CRM no ar, sem montar outro: a configuração da tela segue registrada."""
        com_login.get("/api/inteligencia/contexto-estrategico", params={"ate": "2026-12"}, headers=ADMIN)
        assert configuracao._fabrica is not None
        assert com_login.get("/api/configuracoes/integracoes", headers=ADMIN).status_code == 200

    def test_so_o_administrador(self, com_login):
        r = com_login.get("/api/inteligencia/contexto-estrategico", params={"ate": "2026-12"}, headers=KARINE)
        assert r.status_code == 403

    def test_sem_login_recusa(self, com_login):
        assert com_login.get("/api/inteligencia/contexto-estrategico", params={"ate": "2026-12"}).status_code == 401

    @pytest.mark.parametrize("params", [{"ate": "2026-13"}, {"ate": "2026-12", "ano": 2027}, {}])
    def test_periodo_invalido(self, com_login, params):
        assert com_login.get("/api/inteligencia/contexto-estrategico", params=params, headers=ADMIN).status_code == 422

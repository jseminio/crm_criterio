"""Excluir parceiro pela tela, com motivo (01/12/2026, amostra aprovada por Karine)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from crm.acesso.catalogo import permissoes_da_rota, permissoes_do_comercial
from crm.api.app import criar_app
from crm.db.modelos import (
    FeeDeParceiro, FollowUpDeParceiro, GrupoEconomico, Oportunidade, Parceiro, RegistroDeAlteracao,
)
from crm.domain.listas import RegraDoFee, ResultadoDoFollowUp, Situacao


@pytest.fixture
def cliente(engine):
    with TestClient(criar_app(sessionmaker(bind=engine, expire_on_commit=False, future=True))) as c:
        yield c


@pytest.fixture
def ids(engine) -> dict:
    with Session(engine) as s:
        g = GrupoEconomico(nome="Grupo Delta")
        sem_fee = Parceiro(nome="Jefferson Souza", textos_do_canal=[])
        com_fee = Parceiro(nome="Escritório Alfa", textos_do_canal=[])
        s.add_all([g, sem_fee, com_fee])
        s.flush()
        indicada = Oportunidade(grupo_id=g.id, nome="BPO", situacao=Situacao.ENVIAR_PROPOSTA, canal="Jefferson",
                                parceiro_id=sem_fee.id, indicacao_validada_em=date(2026, 11, 2))
        com_fee_op = Oportunidade(grupo_id=g.id, nome="DP", situacao=Situacao.ACEITA, parceiro_id=com_fee.id)
        s.add_all([indicada, com_fee_op])
        s.flush()
        s.add_all([
            FollowUpDeParceiro(parceiro_id=sem_fee.id, feito_em=date(2026, 11, 20),
                               resultado=ResultadoDoFollowUp.PEDIU_INDICACAO),
            FollowUpDeParceiro(parceiro_id=sem_fee.id, feito_em=date(2026, 11, 27),
                               resultado=ResultadoDoFollowUp.PEDIU_INDICACAO),
            FollowUpDeParceiro(parceiro_id=com_fee.id, feito_em=date(2026, 11, 27),
                               resultado=ResultadoDoFollowUp.PEDIU_INDICACAO),
            FeeDeParceiro(parceiro_id=com_fee.id, oportunidade_id=com_fee_op.id, regra=RegraDoFee.PRIMEIRA_PARCELA,
                          competencia=date(2026, 11, 1), base=D("1000"), calculado=D("1000")),
        ])
        s.commit()
        return {"sem_fee": sem_fee.id, "com_fee": com_fee.id, "indicada": indicada.id}


def test_mostra_o_que_sai_e_o_que_fica(cliente, ids):
    r = cliente.get(f"/api/parceiros/{ids['sem_fee']}/exclusao")
    assert r.status_code == 200
    assert r.json() == {"follow_ups": 2, "indicacoes": 1, "fees": 0}
    assert cliente.get(f"/api/parceiros/{ids['com_fee']}/exclusao").json()["fees"] == 1


def test_exclui_com_motivo_e_desliga_as_indicacoes(cliente, engine, ids):
    r = cliente.post(f"/api/parceiros/{ids['sem_fee']}/excluir", json={"motivo": "  Não é parceiro   "})
    assert r.status_code == 204, r.text
    with Session(engine) as s:
        assert s.get(Parceiro, ids["sem_fee"]) is None
        op = s.get(Oportunidade, ids["indicada"])
        assert (op.parceiro_id, op.indicacao_validada_em, op.canal) == (None, None, "Jefferson")
        assert [f.parceiro_id for f in s.scalars(sa.select(FollowUpDeParceiro))] == [ids["com_fee"]]
        reg = s.scalar(sa.select(RegistroDeAlteracao).where(RegistroDeAlteracao.campo == "motivo"))
        assert (reg.acao, reg.tabela, reg.registro_id, reg.descricao, reg.depois, reg.usuario_email) == (
            "excluiu", "parceiro", ids["sem_fee"], "Jefferson Souza", "Não é parceiro", "sem login")
    assert all(p["id"] != ids["sem_fee"] for p in cliente.get("/api/parceiros").json())


def test_parceiro_com_fee_nao_se_exclui(cliente, engine, ids):
    r = cliente.post(f"/api/parceiros/{ids['com_fee']}/excluir", json={"motivo": "teste"})
    assert r.status_code == 409
    assert "fee" in r.json()["detail"]
    with Session(engine) as s:
        assert s.get(Parceiro, ids["com_fee"]) is not None
        assert s.scalar(sa.select(sa.func.count(FeeDeParceiro.id))) == 1


@pytest.mark.parametrize("motivo", ["", "   "])
def test_sem_motivo_nao_exclui(cliente, engine, ids, motivo):
    r = cliente.post(f"/api/parceiros/{ids['sem_fee']}/excluir", json={"motivo": motivo})
    assert r.status_code in (409, 422)
    with Session(engine) as s:
        assert s.get(Parceiro, ids["sem_fee"]) is not None


def test_parceiro_que_nao_existe(cliente):
    assert cliente.get("/api/parceiros/999/exclusao").status_code == 404
    assert cliente.post("/api/parceiros/999/excluir", json={"motivo": "x"}).status_code == 404


def test_permissao_vale_para_o_comercial():
    assert permissoes_da_rota("POST", "/api/parceiros/5/excluir") == ("parceiros.excluir",)
    assert permissoes_da_rota("GET", "/api/parceiros/5/exclusao") == ("parceiros.excluir",)
    assert "parceiros.excluir" in permissoes_do_comercial()

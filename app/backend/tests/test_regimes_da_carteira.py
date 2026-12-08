"""Regimes tributários da carteira (pedido de Karine, amostra aprovada em 08/12/2026): clientes, CNPJs e MRR por
regime, só da carteira ativa; MRR dividido pelo regime do CNPJ do contrato; cliente com mais de um regime conta no de
maior MRR; o total bate com o MRR da carteira."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from crm.api.app import criar_app
from crm.api.recebimentos import carteira
from crm.api.regimes_da_carteira import CONTRATO_SEM_CNPJ, SEM_REGIME, montar
from crm.db.modelos import Contrato, Empresa, GrupoEconomico
from crm.domain.listas import SituacaoContrato

HOJE = date(2026, 12, 8)


@pytest.fixture
def base(engine):
    with Session(engine) as s:
        alfa, beta, gama, delta = (GrupoEconomico(nome=n) for n in ("Grupo Alfa", "Beta", "Gama", "Delta"))
        s.add_all([alfa, beta, gama, delta])
        s.flush()
        real = Empresa(grupo_id=alfa.id, razao_social="Alfa Indústria", regime_tributario="Lucro Real")
        simples = Empresa(grupo_id=alfa.id, razao_social="Alfa Loja", regime_tributario=" Simples  Nacional ")
        presumido = Empresa(grupo_id=beta.id, razao_social="Beta Serviços", regime_tributario="Lucro Presumido")
        vazio = Empresa(grupo_id=beta.id, razao_social="Beta Holding", regime_tributario="")
        delta_emp = Empresa(grupo_id=delta.id, razao_social="Delta", regime_tributario="Lucro Presumido")
        s.add_all([real, simples, presumido, vazio, delta_emp])
        s.flush()

        def ativo(grupo, empresa, preco):
            return Contrato(grupo_id=grupo.id, empresa_id=empresa.id if empresa else None, anterior_ao_crm=True,
                            situacao=SituacaoContrato.ATIVO, preco_mensal=D(preco), escopo="Contábil")

        s.add_all([
            ativo(alfa, real, "10000"), ativo(alfa, simples, "2000"), ativo(alfa, None, "500"),
            ativo(beta, presumido, "3000"), ativo(beta, vazio, "1000"),
            ativo(gama, None, "600"),
            Contrato(grupo_id=delta.id, empresa_id=delta_emp.id, situacao=SituacaoContrato.ENCERRADO,
                     preco_mensal=D("9000"), data_inicio=date(2025, 1, 1), escopo="Contábil"),
        ])
        s.commit()


def test_regimes_por_cliente_cnpj_e_mrr(engine, base):
    with Session(engine) as s:
        r = montar(s, HOJE)
        mrr_da_carteira = carteira(s, HOJE.replace(day=1), HOJE).mrr
    assert r.mrr == mrr_da_carteira and r.clientes == 3 and r.cnpjs == 4
    assert [l.regime for l in r.linhas] == ["Lucro Real", "Lucro Presumido", "Simples Nacional", SEM_REGIME, CONTRATO_SEM_CNPJ]
    linha = {l.regime: l for l in r.linhas}
    # Alfa conta no Lucro Real (maior MRR); Beta no Presumido; Gama só tem contrato sem CNPJ.
    assert (linha["Lucro Real"].clientes, linha["Lucro Presumido"].clientes, linha["Simples Nacional"].clientes) == (1, 1, 0)
    assert linha[CONTRATO_SEM_CNPJ].clientes == 1 and linha[CONTRATO_SEM_CNPJ].cnpjs == 0
    assert linha["Lucro Real"].pct_clientes == D("33.3")
    assert sum(l.mrr for l in r.linhas) == r.mrr
    assert (linha["Lucro Real"].mrr, linha["Simples Nacional"].mrr) == (D("10833.33"), D("2166.67"))  # × 13 ÷ 12
    assert linha["Lucro Real"].pct_mrr == (linha["Lucro Real"].mrr * 100 / r.mrr).quantize(D("0.1"))
    assert r.clientes_em_mais_de_um_regime == 2
    alfa = next(i for i in r.itens if i.grupo == "Grupo Alfa")
    assert alfa.regime == "Lucro Real" and alfa.outros_regimes == [CONTRATO_SEM_CNPJ, "Simples Nacional"] and alfa.cnpjs == 2
    assert [i.grupo for i in r.itens] == ["Grupo Alfa", "Beta", "Gama"]
    assert "Delta" not in {i.grupo for i in r.itens}


def test_carteira_vazia_nao_divide_por_zero(engine):
    with Session(engine) as s:
        r = montar(s, HOJE)
    assert (r.mrr, r.clientes, r.cnpjs, r.linhas, r.itens) == (0, 0, 0, [], [])


def test_rota(engine, base):
    fabrica = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with TestClient(criar_app(fabrica)) as c:
        resposta = c.get("/api/carteira/regimes", params={"hoje": HOJE.isoformat()})
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["clientes"] == 3 and corpo["linhas"][0]["regime"] == "Lucro Real"

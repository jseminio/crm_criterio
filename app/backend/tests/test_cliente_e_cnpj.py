"""Cliente (razão social) e CNPJ no começo de todo relatório exportado (pedido de Karine, 09/12/2026): uma linha por
CNPJ quando a linha é do cliente inteiro; o CNPJ da empresa quando a linha já é dela; nome do grupo e CNPJ vazio sem
empresa; em branco quando a linha não é de cliente."""

from __future__ import annotations

import io
from datetime import date
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session, sessionmaker

from crm.api.app import criar_app
from crm.db.modelos import Empresa, GrupoEconomico, Oportunidade
from crm.domain.listas import LinhaServico, Situacao, SituacaoGrupo
from crm.relatorios.cliente_e_cnpj import EmpresasDosClientes, formatar_cnpj


@pytest.fixture
def ids(engine):
    with Session(engine) as s:
        alfa = GrupoEconomico(nome="Grupo Alfa", situacao=SituacaoGrupo.CLIENTE)
        beta = GrupoEconomico(nome="Beta Consultoria", situacao=SituacaoGrupo.CLIENTE)
        s.add_all([alfa, beta])
        s.flush()
        loja = Empresa(grupo_id=alfa.id, razao_social="Alfa Loja Ltda", cnpj="11222333000181")
        industria = Empresa(grupo_id=alfa.id, razao_social="Alfa Indústria S.A.", cnpj="44555666000199")
        s.add_all([loja, industria])
        s.flush()
        s.add_all([
            Oportunidade(grupo_id=alfa.id, nome="BPO Fiscal", situacao=Situacao.ENVIAR_PROPOSTA, linha_servico=LinhaServico.C1,
                         preco_mensal=D("1000"), data_colocacao=date(2026, 12, 1)),
            Oportunidade(grupo_id=beta.id, nome="Diagnóstico", situacao=Situacao.ENVIAR_PROPOSTA, linha_servico=LinhaServico.C2,
                         preco_anual=D("5000"), data_colocacao=date(2026, 12, 2)),
        ])
        s.commit()
        return {"alfa": alfa.id, "beta": beta.id, "loja": loja.id, "industria": industria.id}


def test_formatar_cnpj():
    assert formatar_cnpj("11222333000181") == "11.222.333/0001-81"
    assert formatar_cnpj("11.222.333/0001-81") == "11.222.333/0001-81"
    assert formatar_cnpj(None) == "" and formatar_cnpj("123") == "123"


def test_uma_linha_por_cnpj_a_empresa_da_linha_e_os_vazios(engine, ids):
    with Session(engine) as s:
        e = EmpresasDosClientes(s, [ids["alfa"], ids["beta"]], [ids["loja"]])
    assert e.do_grupo(ids["alfa"]) == [("Alfa Indústria S.A.", "44.555.666/0001-99"), ("Alfa Loja Ltda", "11.222.333/0001-81")]
    assert e.da_linha(ids["alfa"], ids["loja"]) == [("Alfa Loja Ltda", "11.222.333/0001-81")]
    assert e.do_grupo(ids["beta"]) == [("Beta Consultoria", "")]
    assert e.do_grupo(None) == [("", "")]


def test_composicao_exportada_ganha_cliente_e_cnpj_e_repete_por_cnpj(engine, ids):
    corpo = {
        "titulo": "MRR novo no mês",
        "tabelas": [{
            "cabecalho": ["Cliente", "Valor"],
            "linhas": [["Grupo Alfa", "R$ 1.000,00"], ["Beta Consultoria", "R$ 500,00"], ["Lead solto", "R$ 10,00"]],
            "rodape": [["Total", "R$ 1.510,00"]],
            "grupos": [ids["alfa"], ids["beta"], None],
        }, {"cabecalho": ["Faixa", "Qtd"], "linhas": [["A", "3"]]}],
    }
    fabrica = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with TestClient(criar_app(fabrica)) as c:
        x = c.post("/api/exportacao/composicao", json=corpo)
        p = c.post("/api/exportacao/composicao", params={"formato": "pdf"}, json=corpo)
    assert x.status_code == 200 and p.status_code == 200 and p.content.startswith(b"%PDF")
    linhas = list(load_workbook(io.BytesIO(x.content))["Composição"].iter_rows(values_only=True))
    assert linhas[0][:4] == ("Cliente (razão social)", "CNPJ", "Cliente", "Valor")
    assert [l[:3] for l in linhas[1:5]] == [
        ("Alfa Indústria S.A.", "44.555.666/0001-99", "Grupo Alfa"),
        ("Alfa Loja Ltda", "11.222.333/0001-81", "Grupo Alfa"),
        ("Beta Consultoria", None, "Beta Consultoria"),
        (None, None, "Lead solto"),
    ]
    assert linhas[5][:4] == (None, None, "Total", 1510)
    # A tabela sem cliente fica como a tela mostrou.
    assert ("Faixa", "Qtd") in [l[:2] for l in linhas[6:]]
    resumo = [r[0] for r in load_workbook(io.BytesIO(x.content))["Resumo"].iter_rows(values_only=True)]
    assert any(t and "uma linha por CNPJ" in t for t in resumo)


def test_funil_e_propostas_em_aberto_com_cliente_e_cnpj(engine, ids):
    fabrica = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with TestClient(criar_app(fabrica)) as c:
        funil = c.get("/api/oportunidades/exportar")
        propostas = c.get("/api/inteligencia/propostas-em-aberto/planilha", params={"hoje": "2026-12-09"})
    ws = load_workbook(io.BytesIO(funil.content))["Funil"]
    assert [c.value for c in ws[1]][:4] == ["Cliente (razão social)", "CNPJ", "Grupo no CRM", "Oportunidade"]
    linhas = [r[:4] for r in ws.iter_rows(min_row=2, values_only=True)]
    assert ("Alfa Loja Ltda", "11.222.333/0001-81", "Grupo Alfa", "BPO Fiscal") in linhas
    assert ("Alfa Indústria S.A.", "44.555.666/0001-99", "Grupo Alfa", "BPO Fiscal") in linhas
    assert ("Beta Consultoria", None, "Beta Consultoria", "Diagnóstico") in linhas and len(linhas) == 3
    wp = load_workbook(io.BytesIO(propostas.content))["Propostas"]
    assert [c.value for c in wp[1]][:3] == ["Cliente (razão social)", "CNPJ", "Grupo no CRM"]
    assert wp.max_row == 4  # cabeçalho + 2 CNPJs do Alfa + 1 do Beta
    assert wp["I2"].number_format == "R$ #,##0.00"

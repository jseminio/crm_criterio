"""Exportar a composição de um indicador (pedido de Karine, 08/12/2026): o que o painel "Ver composição"
mostra vira Excel (aba Resumo e aba Composição, com dinheiro, percentual e data como número/data) ou PDF."""

from __future__ import annotations

import io
from datetime import date, datetime
from decimal import Decimal as D

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import sessionmaker

from crm.api.app import criar_app
from crm.relatorios.exportacao_da_composicao import (
    ComposicaoExportada, gerar_pdf, gerar_planilha, interpretar, nome_do_arquivo,
)

QUANDO = datetime(2026, 12, 8, 10, 30)
COMPOSICAO = {
    "titulo": "Consultoria vendida no mês",
    "subtitulo": "O que compõe o indicador no mês",
    "card": ["Consultoria vendida no mês", "R$ 5.300,00", "2 serviço(s) pontual(is) aceito(s) no mês · 2 grupo(s)"],
    "textos": ["R$ 5.300,00 · 2 serviço(s) no mês ≥ meta → ok"],
    "tabelas": [{
        "titulo": "Entram na conta (2)",
        "cabecalho": ["Cliente", "O quê", "Aceite", "Valor", "Peso"],
        "linhas": [
            ["Alfa Comércio", "Diagnóstico", "02/12/2026", "R$ 1.300,00", "24,5%"],
            ["Beta Serviços", "Revisão fiscal", "02/12/2026", "R$ 4.000,00", "75,5%"],
        ],
        "rodape": [["Total", "", "", "R$ 5.300,00", "100%"]],
    }],
}


def test_interpreta_dinheiro_percentual_inteiro_decimal_e_data():
    assert interpretar("R$ 1.234,56") == (D("1234.56"), 'R$ #,##0.00;-R$ #,##0.00')
    assert interpretar("-R$ 15.210,38")[0] == D("-15210.38")
    assert interpretar("R$ -10,00")[0] == D("-10.00")
    assert interpretar("12,9%") == (D("0.129"), "0.0%")
    assert interpretar("1.234") == (1234, "#,##0")
    assert interpretar("17,4") == (D("17.4"), "#,##0.00")
    assert interpretar("02/12/2026") == (date(2026, 12, 2), "DD/MM/YYYY")
    assert interpretar("—") == (None, None)
    assert interpretar("  Grupo   Gama ") == ("Grupo Gama", None)
    assert interpretar("4 de 31 grupos") == ("4 de 31 grupos", None)


def test_nome_do_arquivo_sem_caracteres_que_o_windows_recusa():
    assert nome_do_arquivo("Churn: base/ano?", "pdf", date(2026, 12, 8)) == "Churn base ano - 2026-12-08.pdf"
    assert nome_do_arquivo('"*"', "xlsx", date(2026, 12, 8)) == "Composição - 2026-12-08.xlsx"


def test_planilha_com_resumo_e_composicao_em_numero():
    wb = load_workbook(io.BytesIO(gerar_planilha(ComposicaoExportada(**COMPOSICAO), QUANDO, "Pessoa Teste")))
    assert wb.sheetnames == ["Resumo", "Composição"]
    resumo = [r[0] for r in wb["Resumo"].iter_rows(values_only=True)]
    assert resumo[0] == "Consultoria vendida no mês" and "R$ 5.300,00" in resumo
    assert resumo[-1] == "Exportado do CRM em 08/12/2026 10:30 por Pessoa Teste"
    ws = wb["Composição"]
    linhas = list(ws.iter_rows(values_only=True))
    assert linhas[0][0] == "Entram na conta (2)"
    assert linhas[1] == ("Cliente", "O quê", "Aceite", "Valor", "Peso")
    assert linhas[2][2] == datetime(2026, 12, 2) and linhas[2][3] == 1300 and float(linhas[2][4]) == 0.245
    assert linhas[4][0] == "Total" and linhas[4][3] == 5300 and ws.cell(5, 1).font.bold
    assert ws.cell(3, 4).number_format.startswith("R$") and ws.freeze_panes == "A3"


def test_planilha_sem_tabela_explica_e_abre_no_resumo():
    wb = load_workbook(io.BytesIO(gerar_planilha(ComposicaoExportada(titulo="Cobertura", textos=["Nada no mês."]), QUANDO)))
    assert wb["Composição"]["A1"].value.startswith("O painel não tinha tabela")
    assert wb.active.title == "Resumo"


def test_pdf_com_tabela_larga_e_simbolos_fora_da_fonte():
    larga = dict(COMPOSICAO, tabelas=[{"cabecalho": [f"Col {i}" for i in range(8)],
                                       "linhas": [[f"<b>x{i}</b> ✓ & →"] * 8 for i in range(120)]}])
    pdf = gerar_pdf(ComposicaoExportada(**larga), QUANDO, "Pessoa Teste")
    assert pdf.startswith(b"%PDF") and pdf.count(b"/Type /Page\n") + pdf.count(b"/Type /Page ") >= 2
    assert gerar_pdf(ComposicaoExportada(titulo="Vazio"), QUANDO).startswith(b"%PDF")


def test_rota_devolve_xlsx_e_pdf_com_o_nome_do_indicador(engine):
    fabrica = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with TestClient(criar_app(fabrica)) as c:
        x = c.post("/api/exportacao/composicao", json=COMPOSICAO)
        p = c.post("/api/exportacao/composicao", params={"formato": "pdf"}, json=COMPOSICAO)
        ruim = c.post("/api/exportacao/composicao", params={"formato": "doc"}, json=COMPOSICAO)
        sem_titulo = c.post("/api/exportacao/composicao", json={"titulo": ""})
    assert x.status_code == 200 and x.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "filename*=UTF-8''Consultoria%20vendida%20no%20m%C3%AAs%20-%20" in x.headers["content-disposition"]
    assert load_workbook(io.BytesIO(x.content)).sheetnames == ["Resumo", "Composição"]
    assert p.status_code == 200 and p.headers["content-type"] == "application/pdf" and p.content.startswith(b"%PDF")
    assert ".pdf" in p.headers["content-disposition"]
    assert ruim.status_code == 422 and sem_titulo.status_code == 422

"""Exporta a composição de um indicador para Excel e PDF (pedido de Karine, 08/12/2026).

O botão "Exportar" fica dentro do painel "Ver composição" de cada card. A tela manda o que a pessoa
está vendo — o resumo do card, as frases do painel e as tabelas, célula por célula, como texto — e aqui
isso vira arquivo. Nada é buscado no banco: o arquivo é o retrato do que a tela mostrou, então serve
para qualquer indicador, inclusive os que ainda vão ser criados.

Valores que a tela mostra como dinheiro ("R$ 1.234,56"), percentual ("12,5%"), número inteiro ("1.234")
ou data ("02/12/2026") viram número e data na planilha, para somar e ordenar. O resto fica texto.

- **Excel**: aba "Resumo" (título, card, frases, quem exportou e quando) e aba "Composição" (as tabelas,
  uma embaixo da outra, cada uma com o seu título).
- **PDF**: A4 (deitado quando a tabela é larga), cabeçalho com o título, o card, as tabelas e o rodapé
  com a data, quem exportou e a página.
"""

from __future__ import annotations

import io
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as canvas_pdf
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from crm.relatorios.cliente_e_cnpj import COLUNA_CLIENTE, COLUNA_CNPJ, EmpresasDosClientes

__all__ = [
    "ComposicaoExportada", "TabelaExportada", "acrescentar_cliente_e_cnpj", "gerar_pdf", "gerar_planilha", "interpretar",
    "nome_do_arquivo",
]

LIMITE_DE_TEXTO = 2000
LIMITE_DE_LINHAS = 10000
_CINZA_CLARO = "F2F2F2"
_DINHEIRO = 'R$ #,##0.00;-R$ #,##0.00'
_PERCENTUAL = "0.0%"
_INTEIRO = "#,##0"
_DATA = "DD/MM/YYYY"


class TabelaExportada(BaseModel):
    """Uma tabela do painel: título (a seção, quando há), cabeçalho, linhas e rodapé (o total)."""

    titulo: str | None = Field(default=None, max_length=LIMITE_DE_TEXTO)
    cabecalho: list[str] = Field(default_factory=list, max_length=40)
    linhas: list[list[str]] = Field(default_factory=list, max_length=LIMITE_DE_LINHAS)
    rodape: list[list[str]] = Field(default_factory=list, max_length=20)
    grupos: list[int | None] = Field(default_factory=list, max_length=LIMITE_DE_LINHAS)
    """O cliente (grupo) de cada linha, na ordem de `linhas`, quando a tela sabe: vira Cliente e CNPJ no arquivo."""


class ComposicaoExportada(BaseModel):
    """O que o painel "Ver composição" mostrava quando a pessoa clicou em Exportar."""

    titulo: str = Field(min_length=1, max_length=300)
    subtitulo: str | None = Field(default=None, max_length=LIMITE_DE_TEXTO)
    card: list[str] = Field(default_factory=list, max_length=40)
    """As linhas do card: o nome do indicador, o número e as linhas de apoio."""
    textos: list[str] = Field(default_factory=list, max_length=200)
    """As frases do painel fora das tabelas (o resumo, os avisos)."""
    tabelas: list[TabelaExportada] = Field(default_factory=list, max_length=40)


# --- Valores -------------------------------------------------------------------------------------

_RE_DINHEIRO = re.compile(r"^(-)?\s*R\$\s*(-)?\s*([\d.]+(?:,\d+)?)$")
_RE_PERCENTUAL = re.compile(r"^(-?[\d.]+(?:,\d+)?)\s*%$")
_RE_INTEIRO = re.compile(r"^-?\d{1,3}(?:\.\d{3})*$|^-?\d+$")
_RE_DECIMAL = re.compile(r"^-?\d{1,3}(?:\.\d{3})*,\d+$|^-?\d+,\d+$")
_RE_DATA = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_VAZIOS = {"", "—", "–", "-"}


def _numero(texto: str) -> Decimal:
    return Decimal(texto.replace(".", "").replace(",", "."))


def interpretar(texto: str) -> tuple[object, str | None]:
    """O valor da célula como a planilha deve guardar e o formato: dinheiro, percentual, inteiro, decimal
    e data viram número/data; o resto continua texto (formato `None`)."""
    t = " ".join((texto or "").split())
    if t in _VAZIOS:
        return None, None
    try:
        if m := _RE_DINHEIRO.match(t):
            valor = _numero(m.group(3))
            return (-valor if (m.group(1) or m.group(2)) else valor), _DINHEIRO
        if m := _RE_PERCENTUAL.match(t):
            return _numero(m.group(1)) / 100, _PERCENTUAL
        if _RE_INTEIRO.match(t):
            return int(_numero(t)), _INTEIRO
        if _RE_DECIMAL.match(t):
            return _numero(t), "#,##0.00"
        if m := _RE_DATA.match(t):
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1))), _DATA
    except (InvalidOperation, ValueError):
        pass
    return t, None


def _e_numero(texto: str) -> bool:
    valor, formato = interpretar(texto)
    return formato is not None and formato != _DATA and valor is not None


def nome_do_arquivo(titulo: str, extensao: str, hoje: date) -> str:
    """"<título> - AAAA-MM-DD.<extensão>", sem os caracteres que o Windows recusa em nome de arquivo."""
    limpo = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", titulo)
    limpo = " ".join(limpo.split())[:120].strip(" .") or "Composição"
    return f"{limpo} - {hoje:%Y-%m-%d}.{extensao}"


def _carimbo(quando: datetime, quem: str | None) -> str:
    return f"Exportado do CRM em {quando:%d/%m/%Y %H:%M}" + (f" por {quem}" if quem else "")


def _largura_de_colunas(tabelas: list[TabelaExportada]) -> int:
    return max([len(t.cabecalho) for t in tabelas] + [len(l) for t in tabelas for l in [*t.linhas, *t.rodape]] + [1])


# --- Cliente e CNPJ (09/12/2026) ----------------------------------------------------------------

def acrescentar_cliente_e_cnpj(c: ComposicaoExportada, empresas: EmpresasDosClientes) -> ComposicaoExportada:
    """Cliente (razão social) e CNPJ no começo de cada tabela que tem linhas de cliente; a linha de um cliente com
    vários CNPJs se repete uma vez por CNPJ (`crm.relatorios.cliente_e_cnpj`). O total fica como a tela mostra."""
    tabelas: list[TabelaExportada] = []
    repetiu = False
    for t in c.tabelas:
        if not any(g is not None for g in t.grupos):
            tabelas.append(t)
            continue
        linhas: list[list[str]] = []
        for n, linha in enumerate(t.linhas):
            grupo = t.grupos[n] if n < len(t.grupos) else None
            pares = empresas.do_grupo(grupo)
            repetiu = repetiu or len(pares) > 1
            linhas += [[razao, cnpj, *linha] for razao, cnpj in pares]
        tabelas.append(t.model_copy(update={
            "cabecalho": [COLUNA_CLIENTE, COLUNA_CNPJ, *t.cabecalho] if t.cabecalho else [],
            "linhas": linhas, "rodape": [["", "", *r] for r in t.rodape], "grupos": [],
        }))
    textos = c.textos
    if repetiu:
        textos = [*textos, "Cliente com mais de um CNPJ aparece numa linha por CNPJ, com os mesmos valores: somar a "
                           "coluna conta o cliente mais de uma vez. O total é o da tela."]
    return c.model_copy(update={"tabelas": tabelas, "textos": textos})


# --- Excel ---------------------------------------------------------------------------------------

def gerar_planilha(c: ComposicaoExportada, quando: datetime, quem: str | None = None) -> bytes:
    """Os bytes do `.xlsx`: aba Resumo e aba Composição."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Resumo"
    ws.append([c.titulo])
    ws["A1"].font = Font(bold=True, size=13)
    if c.subtitulo:
        ws.append([c.subtitulo])
    if c.card:
        ws.append([])
        ws.append(["O card"])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        for linha in c.card:
            ws.append([linha])
    if c.textos:
        ws.append([])
        ws.append(["No painel"])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        for linha in c.textos:
            ws.append([linha])
    ws.append([])
    ws.append([_carimbo(quando, quem)])
    ws.cell(ws.max_row, 1).font = Font(italic=True, color="666666")
    ws.column_dimensions["A"].width = 110
    for linha in ws.iter_rows():
        for celula in linha:
            celula.alignment = Alignment(wrap_text=True, vertical="top")

    wc = wb.create_sheet("Composição")
    larguras: dict[int, int] = {}

    def escrever(valores: list[str], negrito: bool = False, cabecalho: bool = False) -> None:
        linha = wc.max_row + 1 if wc.max_row > 1 or wc.cell(1, 1).value is not None else 1
        for col, texto in enumerate(valores, start=1):
            valor, formato = (texto, None) if cabecalho else interpretar(texto)
            celula = wc.cell(row=linha, column=col, value=valor)
            if formato:
                celula.number_format = formato
            if negrito or cabecalho:
                celula.font = Font(bold=True)
            if cabecalho:
                celula.fill = PatternFill("solid", fgColor=_CINZA_CLARO)
            larguras[col] = max(larguras.get(col, 8), min(len(" ".join((texto or "").split())) + 2, 60))

    if not c.tabelas:
        escrever(["O painel não tinha tabela: o que ele mostrava está na aba Resumo."])
    for n, t in enumerate(c.tabelas):
        if n > 0:
            wc.append([])
        if t.titulo:
            escrever([t.titulo], negrito=True)
        if t.cabecalho:
            escrever(t.cabecalho, cabecalho=True)
        for linha in t.linhas:
            escrever(linha)
        for linha in t.rodape:
            escrever(linha, negrito=True)
    for col, largura in larguras.items():
        wc.column_dimensions[get_column_letter(col)].width = largura
    if len(c.tabelas) == 1 and c.tabelas[0].cabecalho:
        linha_do_cabecalho = 2 if c.tabelas[0].titulo else 1
        wc.freeze_panes = f"A{linha_do_cabecalho + 1}"
        fim = linha_do_cabecalho + len(c.tabelas[0].linhas)
        wc.auto_filter.ref = f"A{linha_do_cabecalho}:{get_column_letter(len(c.tabelas[0].cabecalho))}{fim}"

    wb.active = 1 if c.tabelas else 0
    saida = io.BytesIO()
    wb.save(saida)
    return saida.getvalue()


# --- PDF -----------------------------------------------------------------------------------------

_TROCAS = {"≥": ">=", "≤": "<=", "→": "->", "←": "<-", "↑": "^", "↓": "v", "✓": "v", "✔": "v", "✗": "x",
           "×": "x", "−": "-", " ": " ", " ": " ", "…": "..."}


def _desenhavel(texto: str) -> str:
    """O texto que a fonte padrão do PDF desenha (WinAnsi): troca os símbolos que ela não tem."""
    saida = []
    for ch in texto or "":
        ch = _TROCAS.get(ch, ch)
        try:
            ch.encode("cp1252")
        except UnicodeEncodeError:
            ch = unicodedata.normalize("NFKD", ch).encode("cp1252", "ignore").decode("cp1252") or "?"
        saida.append(ch)
    return " ".join("".join(saida).split())


def _seguro(texto: str) -> str:
    """`_desenhavel` com o XML escapado, para o `Paragraph`."""
    return escape(_desenhavel(texto))


_TINTA = colors.HexColor("#1F2A44")
_CINZA = colors.HexColor("#666666")
_LINHA = colors.HexColor("#D9D9D9")
_FUNDO = colors.HexColor("#F2F2F2")
_ESTILOS = {
    "titulo": ParagraphStyle("titulo", fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=_TINTA),
    "subtitulo": ParagraphStyle("subtitulo", fontName="Helvetica", fontSize=9.5, leading=12, textColor=_CINZA),
    "card_rotulo": ParagraphStyle("card_rotulo", fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=_TINTA),
    "card_valor": ParagraphStyle("card_valor", fontName="Times-Bold", fontSize=17, leading=21, textColor=_TINTA),
    "card": ParagraphStyle("card", fontName="Helvetica", fontSize=8.5, leading=11, textColor=_CINZA),
    "texto": ParagraphStyle("texto", fontName="Helvetica", fontSize=9, leading=12),
    "secao": ParagraphStyle("secao", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=_TINTA,
                            spaceBefore=8, spaceAfter=4),
    "celula": ParagraphStyle("celula", fontName="Helvetica", fontSize=8, leading=10),
    "celula_num": ParagraphStyle("celula_num", fontName="Helvetica", fontSize=8, leading=10, alignment=2),
    "cabeca": ParagraphStyle("cabeca", fontName="Helvetica-Bold", fontSize=8, leading=10),
    "cabeca_num": ParagraphStyle("cabeca_num", fontName="Helvetica-Bold", fontSize=8, leading=10, alignment=2),
}


def _paginado(rodape: str):
    """Canvas que escreve "página X de Y" no rodapé: guarda as páginas e desenha o total no fim."""

    class Canvas(canvas_pdf.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._paginas: list[dict] = []

        def showPage(self):  # noqa: N802 (nome da reportlab)
            self._paginas.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._paginas)
            for estado in self._paginas:
                self.__dict__.update(estado)
                largura, _ = self._pagesize
                self.setFont("Helvetica", 7.5)
                self.setFillColor(_CINZA)
                self.drawString(15 * mm, 9 * mm, _desenhavel(rodape))
                self.drawRightString(largura - 15 * mm, 9 * mm, f"Página {self._pageNumber} de {total}")
                super().showPage()
            super().save()

    return Canvas


def _tabela_pdf(t: TabelaExportada, largura_util: float) -> Table:
    colunas = max([len(t.cabecalho)] + [len(l) for l in [*t.linhas, *t.rodape]] + [1])
    corpo = [l + [""] * (colunas - len(l)) for l in t.linhas]
    rodape = [l + [""] * (colunas - len(l)) for l in t.rodape]
    numericas = [
        bool(corpo) and all(_e_numero(l[i]) or l[i].strip() in _VAZIOS for l in corpo)
        and any(_e_numero(l[i]) for l in corpo)
        for i in range(colunas)
    ]
    # Largura de cada coluna pelo tamanho do texto (com teto), para o nome do cliente ganhar espaço.
    pesos = []
    for i in range(colunas):
        textos = [l[i] for l in corpo[:300]] + ([t.cabecalho[i]] if i < len(t.cabecalho) else [])
        maior = max((len(" ".join(x.split())) for x in textos), default=4)
        pesos.append(min(max(maior, 6), 45 if not numericas[i] else 16))
    soma = sum(pesos)
    larguras = [largura_util * p / soma for p in pesos]

    def celula(texto: str, i: int, negrito: bool = False) -> Paragraph:
        estilo = _ESTILOS["celula_num" if numericas[i] else "celula"]
        conteudo = _seguro(texto)
        return Paragraph(f"<b>{conteudo}</b>" if negrito else conteudo, estilo)

    dados = []
    if t.cabecalho:
        cab = t.cabecalho + [""] * (colunas - len(t.cabecalho))
        dados.append([Paragraph(_seguro(x), _ESTILOS["cabeca_num" if numericas[i] else "cabeca"]) for i, x in enumerate(cab)])
    dados += [[celula(x, i) for i, x in enumerate(l)] for l in corpo]
    dados += [[celula(x, i, negrito=True) for i, x in enumerate(l)] for l in rodape]
    if not dados:
        dados = [[Paragraph("Sem linhas.", _ESTILOS["celula"])]]
        larguras = [largura_util]
    tabela = Table(dados, colWidths=larguras, repeatRows=1 if t.cabecalho else 0)
    estilo = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, _LINHA),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if t.cabecalho:
        estilo += [("BACKGROUND", (0, 0), (-1, 0), _FUNDO), ("LINEBELOW", (0, 0), (-1, 0), 0.8, _TINTA)]
    if rodape:
        estilo.append(("LINEABOVE", (0, len(dados) - len(rodape)), (-1, len(dados) - len(rodape)), 0.8, _TINTA))
    tabela.setStyle(TableStyle(estilo))
    return tabela


def gerar_pdf(c: ComposicaoExportada, quando: datetime, quem: str | None = None) -> bytes:
    """Os bytes do PDF: título, o card em destaque, as frases do painel e as tabelas."""
    deitado = _largura_de_colunas(c.tabelas) > 5
    pagina = landscape(A4) if deitado else A4
    saida = io.BytesIO()
    doc = SimpleDocTemplate(saida, pagesize=pagina, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                            bottomMargin=16 * mm, title=c.titulo, author="Critério CRM")
    largura_util = pagina[0] - 30 * mm
    partes: list = [Paragraph("CRITÉRIO · CRM", _ESTILOS["subtitulo"]), Paragraph(_seguro(c.titulo), _ESTILOS["titulo"])]
    if c.subtitulo:
        partes.append(Paragraph(_seguro(c.subtitulo), _ESTILOS["subtitulo"]))
    partes.append(Spacer(1, 6))

    if c.card:
        rotulo, *resto = c.card
        valor, *apoio = resto or [""]
        caixa = [[Paragraph(_seguro(rotulo), _ESTILOS["card_rotulo"])]]
        if valor:
            caixa.append([Paragraph(_seguro(valor), _ESTILOS["card_valor"])])
        caixa += [[Paragraph(_seguro(x), _ESTILOS["card"])] for x in apoio]
        quadro = Table(caixa, colWidths=[min(largura_util, 110 * mm)], hAlign="LEFT")
        quadro.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _FUNDO),
            ("LINEABOVE", (0, 0), (-1, 0), 2.5, _TINTA),
            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, 0), 7), ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
        ]))
        partes += [quadro, Spacer(1, 8)]

    for texto in c.textos:
        partes.append(Paragraph(_seguro(texto), _ESTILOS["texto"]))
    if c.textos:
        partes.append(Spacer(1, 4))

    for t in c.tabelas:
        tabela = _tabela_pdf(t, largura_util)
        if t.titulo:
            partes.append(KeepTogether([Paragraph(_seguro(t.titulo), _ESTILOS["secao"]), tabela])
                          if len(t.linhas) <= 8 else Paragraph(_seguro(t.titulo), _ESTILOS["secao"]))
            if len(t.linhas) > 8:
                partes.append(tabela)
        else:
            partes += [Spacer(1, 4), tabela]
    if not c.tabelas and not c.textos and not c.card:
        partes.append(Paragraph("O painel estava vazio.", _ESTILOS["texto"]))

    doc.build(partes, canvasmaker=_paginado(_carimbo(quando, quem)))
    return saida.getvalue()

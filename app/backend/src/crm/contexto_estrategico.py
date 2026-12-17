"""O contexto do CRM para o planejamento estratégico, em Markdown (pedido de Eduardo, 17/12/2026).

Um arquivo só, para levar a outra IA: o que a Critério vende, as metas, o plano de MRR, os KPIs da liderança mês
a mês, o funil comercial, as quatro fases, os leads e o SDR de IA, a carteira e o funil de parceiros.

**Os números são os das telas.** O que a tela já calcula é pedido às rotas do próprio CRM, dentro do processo (sem
rede e sem login): KPIs da liderança, plano de MRR, quatro fases, propostas em aberto, painel do SDR, indicadores de
parceiros e metas. O resto são contagens simples no banco, com a regra escrita ao lado de cada tabela.

**Sem nome de cliente nem de parceiro por padrão** (`com_nomes=False`): o arquivo vai para fora do CRM. Captador
(as iniciais da equipe) fica. Uma seção que falha não derruba o arquivo: ela diz que não deu para calcular.
"""

from __future__ import annotations

import asyncio
import json
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

import sqlalchemy as sa
from sqlalchemy.orm import Session, sessionmaker

from crm.db.modelos import (
    ClassificacaoDoGrupo, Contrato, FollowUpDeParceiro, GrupoEconomico, Lead, Oportunidade,
)
from crm.domain.listas import Situacao
from crm.domain.servicos import CATALOGO, linha_do_servico

__all__ = ["Opcoes", "Rotas", "gerar", "meses_do_periodo", "montar"]

MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


@dataclass(frozen=True)
class Opcoes:
    ano: int
    ate: date
    """O último mês do período (qualquer dia dele)."""
    hoje: date
    com_nomes: bool = False


def meses_do_periodo(ano: int, ate: date) -> list[str]:
    fim = ate.month if ate.year == ano else 12
    return [f"{ano}-{m:02d}" for m in range(1, fim + 1)]


def _rotulo(mes: str) -> str:
    ano, m = mes.split("-")
    return f"{MESES[int(m) - 1]}/{ano[2:]}"


# ------------------------------------------------------------------ formato
def _reais(v: Any) -> str:
    if v is None:
        return "—"
    n = Decimal(str(v))
    return "R$ " + f"{n:,.2f}".replace(",", "@").replace(".", ",").replace("@", ".")


def _num(v: Any, casas: int = 0) -> str:
    if v is None:
        return "—"
    n = Decimal(str(v))
    return f"{n:,.{casas}f}".replace(",", "@").replace(".", ",").replace("@", ".")


def _pct(v: Any) -> str:
    return "—" if v is None else f"{_num(v, 1)}%"


def _valor(v: Any, unidade: str | None) -> str:
    if unidade in ("R$", "reais"):
        return _reais(v)
    if unidade in ("%", "pct"):
        return _pct(v)
    if v is None:
        return "—"
    return f"{_num(v, 1 if Decimal(str(v)) % 1 else 0)}" + (f" {unidade}" if unidade and unidade not in ("numero",) else "")


def _tabela(cabecalho: list[str], linhas: list[list[Any]]) -> list[str]:
    if not linhas:
        return ["_Sem registro no período._", ""]
    texto = [f"| {' | '.join(cabecalho)} |", f"|{'|'.join('---' for _ in cabecalho)}|"]
    texto += [f"| {' | '.join(str(c).replace('|', '/') for c in l)} |" for l in linhas]
    return texto + [""]


def _texto(v: Any) -> str:
    return " ".join(str(v or "").split())


# ------------------------------------------------------------------ as rotas do CRM, dentro do processo
class Rotas:
    """Chama as rotas GET do CRM sem rede: a mesma conta das telas, na mesma versão do código. No botão da tela,
    é o próprio CRM no ar, com o login de quem pediu (`cabecalhos`); no script, um CRM montado só para isso."""

    def __init__(self, app: Any, cabecalhos: list[tuple[bytes, bytes]] | None = None) -> None:
        self.app = app
        self.cabecalhos = cabecalhos or []

    async def get(self, caminho: str, **params: Any) -> Any:
        partes: dict[str, Any] = {k: v for k, v in params.items() if v is not None}
        escopo = {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http",
            "path": caminho, "raw_path": caminho.encode(), "query_string": urlencode(partes, doseq=True).encode(),
            "root_path": "", "headers": [(b"host", b"localhost"), *self.cabecalhos], "client": ("127.0.0.1", 0),
            "server": ("localhost", 80),
        }
        corpo: list[bytes] = []
        estado: dict[str, int] = {}

        async def receber() -> dict:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def enviar(m: dict) -> None:
            if m["type"] == "http.response.start":
                estado["status"] = m["status"]
            elif m["type"] == "http.response.body":
                corpo.append(m.get("body", b""))

        await self.app(escopo, receber, enviar)
        if estado.get("status") != 200:
            raise RuntimeError(f"{caminho} respondeu {estado.get('status')}")
        return json.loads(b"".join(corpo) or b"null")




# ------------------------------------------------------------------ as seções
@dataclass
class _Dados:
    rotas: dict[str, Any]
    """O que as rotas devolveram, pela chave da seção; uma exceção no lugar quando a rota falhou."""


async def _ler_rotas(r: Rotas, o: Opcoes) -> _Dados:
    meses = meses_do_periodo(o.ano, o.ate)
    dados: dict[str, Any] = {}

    async def guardar(chave: str, caminho: str, **params: Any) -> None:
        try:
            dados[chave] = await r.get(caminho, **params)
        except Exception as falha:  # noqa: BLE001 — a seção diz que falhou; o arquivo sai
            dados[chave] = falha

    hoje = o.hoje.isoformat()
    await guardar("metas", "/api/metas")
    await guardar("plano", "/api/inteligencia/plano", hoje=hoje)
    await guardar("propostas", "/api/inteligencia/propostas-em-aberto", hoje=hoje)
    await guardar("parceiros_indicadores", "/api/parceiros/indicadores", hoje=hoje)
    await guardar("parceiros", "/api/parceiros", hoje=hoje)
    for mes in meses:
        await guardar(f"kpis:{mes}", "/api/inteligencia/kpis-lideranca", mes=mes, hoje=hoje)
        await guardar(f"fases:{mes}", "/api/inteligencia/fases", mes=f"{mes}-01", hoje=hoje)
        await guardar(f"sdr:{mes}", "/api/sdr/painel", mes=mes)
    return _Dados(dados)


def _falhou(v: Any) -> str | None:
    return f"_Não deu para calcular esta parte ({type(v).__name__}: {_texto(v)[:160]})._" if isinstance(v, Exception) else None


def _cabecalho(o: Opcoes) -> list[str]:
    meses = meses_do_periodo(o.ano, o.ate)
    return [
        "# Critério Consultores · contexto do CRM para o planejamento estratégico",
        "",
        f"> Gerado em {o.hoje:%d/%m/%Y} a partir do CRM da Critério. Período: {_rotulo(meses[0])} a "
        f"{_rotulo(meses[-1])}. {'Com' if o.com_nomes else 'Sem'} nomes de clientes e de parceiros.",
        "",
        "## Como usar este arquivo",
        "",
        "Você é a IA que vai apoiar o planejamento estratégico da Critério Consultores. Este arquivo traz tudo o que o "
        "CRM registra: metas, plano de MRR, indicadores mês a mês, funil comercial, leads, SDR de IA, carteira e "
        "parceiros. Os números saem das mesmas contas das telas do CRM; cada tabela diz a regra. Onde aparece **—**, "
        "não há registro para calcular: não é zero. A seção \"O que falta registrar\" diz onde o dado é incompleto. "
        "Use os números como estão e diga quando uma conclusão depender de dado que falta.",
        "",
    ]


def _negocio() -> list[str]:
    linhas = [[s.nome, s.linha.value, "sim" if s.linha.value == "C1" else "não", s.transbordo.value] for s in CATALOGO]
    return [
        "## 1. A Critério e o que ela vende",
        "",
        "Consultoria do Rio de Janeiro: contabilidade, BPO (financeiro, fiscal, departamento pessoal) e consultoria. "
        "Vende **tempo e capacidade de decisão** ao empresário (\"Tempo para Crescer\": de Empresário Operador a "
        "Empresário Gestor). **Linha C1** = serviço recorrente (mensalidade); **C2** = serviço pontual (projeto). "
        "MRR é a receita recorrente mensal: a parcela × parcelas no ano ÷ 12, em bruto.",
        "",
        "Catálogo de serviços do CRM (a linha sai do serviço; o destino é a equipe que conduz a venda):",
        "",
        *_tabela(["Serviço", "Linha", "Recorrente", "Equipe que conduz"], linhas),
    ]


def _metas(d: _Dados) -> list[str]:
    v = d.rotas.get("metas")
    texto = ["## 2. Metas cadastradas no CRM", ""]
    if (f := _falhou(v)) or v is None:
        return texto + [f or "_Sem metas cadastradas._", ""]
    return texto + _tabela(["Meta", "Valor", "Alerta abaixo de"], [
        ["MRR novo por mês", _reais(v["mrr"]["meta"]), _reais(v["mrr"]["alerta"])],
        ["Conversão (aceitas ÷ decididas)", _pct(v["conversao"]["meta"]), _pct(v["conversao"]["alerta"])],
    ])


def _plano(d: _Dados) -> list[str]:
    v = d.rotas.get("plano")
    texto = ["## 3. Plano de MRR (Inteligência de Conversão)", ""]
    if f := _falhou(v):
        return texto + [f, ""]
    meta = v["meta"]
    inicio, fim = v["premissas"].get("inicio"), v["premissas"].get("fim")
    prazo = f"de {date.fromisoformat(inicio):%d/%m/%Y} a {date.fromisoformat(fim):%d/%m/%Y}" if inicio and fim else ""
    texto += [
        f"- Prazo do plano: {prazo or 'não informado'}.",
        f"- Meta líquida de MRR do plano: **{_reais(meta['meta_liquida'])}**; realizado até hoje: "
        f"**{_reais(meta['realizado'])}** ({_pct(meta['percentual_da_meta'])} da meta).",
        f"- Previsto até hoje: {_reais(meta['previsto_ate_hoje'])}; linha de alerta até hoje: "
        f"{_reais(meta['alerta_ate_hoje'])}; situação: **{meta['situacao']['chave'].replace('_', ' ')}**.",
        f"- Meses restantes: {meta['meses_restantes']}; ritmo necessário por mês: {_reais(meta.get('ritmo_necessario'))}.",
    ]
    if v.get("aviso"):
        texto.append(f"- Aviso do CRM: {_texto(v['aviso'])}")
    texto += ["", "Premissas do plano:", ""]
    premissas = {k: x for k, x in v["premissas"].items() if k not in ("alterado_por", "alterado_em")}
    texto += [f"- `{k}`: {json.dumps(x, ensure_ascii=False) if isinstance(x, (dict, list)) else x}"
              for k, x in premissas.items()] + [""]
    texto += ["Cenários (MRR no fim do plano):", ""]
    texto += _tabela(["Cenário", "Contábil", "BPO", "Escada (upsell)", "Churn", "Bruto", "Líquido", "% da meta"], [
        [c["nome"], _reais(c["contabil"]), _reais(c["bpo"]), _reais(c["escada"]), _reais(c["churn"]),
         _reais(c["bruto"]), _reais(c["liquido"]), _pct(c["percentual_da_meta"])] for c in v["cenarios"]])
    texto += ["Os motores do MRR (previsto × realizado):", ""]
    texto += _tabela(["Motor", "Previsto no plano", "Previsto até hoje", "Realizado", "Situação", "O que ajustar"], [
        [m["rotulo"], _reais(m["previsto_no_plano"]), _reais(m["previsto_ate_hoje"]), _reais(m["realizado"]),
         (m.get("situacao") or {}).get("chave", "—"), _texto(m["ajuste"])] for m in v["motores"]])
    texto += ["MRR realizado mês a mês, desde o início do plano (movimento da carteira):", ""]
    texto += _tabela(["Mês", "Novo contábil", "Novo BPO", "Escada", "Outros", "Perdas", "Acumulado",
                      "Contratos contábil", "Contratos BPO"], [
        [_rotulo(l["mes"][:7]), _reais(l["novo_contabil"]), _reais(l["novo_bpo"]), _reais(l["escada"]),
         _reais(l["outros"]), _reais(l["perdas"]), _reais(l["acumulado"]), l["contratos_contabil"],
         l["contratos_bpo"]] for l in v["realizado"]])
    return texto


def _kpis(d: _Dados, o: Opcoes) -> tuple[list[str], list[str]]:
    meses = meses_do_periodo(o.ano, o.ate)
    texto = ["## 4. KPIs da liderança, mês a mês", "",
             "Os indicadores da planilha \"CRITÉRIO — KPIs de mercado\", calculados pelo CRM. Valor em MRR bruto.", ""]
    faltas: list[str] = []
    validos = {m: d.rotas.get(f"kpis:{m}") for m in meses}
    exemplos = next((v for v in reversed(list(validos.values())) if v and not isinstance(v, Exception)), None)
    if exemplos is None:
        return texto + [_falhou(validos.get(meses[-1])) or "_Sem dado._", ""], faltas
    chaves = [(k["chave"], k["titulo"], k["unidade"]) for k in exemplos["kpis"]]
    linhas = []
    for m, v in validos.items():
        if isinstance(v, Exception) or v is None:
            linhas.append([_rotulo(m)] + ["(erro)"] * len(chaves))
            continue
        por = {k["chave"]: k for k in v["kpis"]}
        linhas.append([_rotulo(m)] + [_valor(por[c]["valor"], u) if c in por else "—" for c, _, u in chaves])
    texto += _tabela(["Mês", *[t for _, t, _ in chaves]], linhas)
    texto += [f"Como cada KPI é calculado, e a leitura de {_rotulo(meses[-1])}:", ""]
    for k in exemplos["kpis"]:
        texto.append(f"- **{k['titulo']}** ({_valor(k['valor'], k['unidade'])}"
                     + (f"; meta: {_texto(k['meta'])}" if k.get("meta") else "") + f"): {_texto(k['resumo'])}")
        if k.get("explicacao"):
            texto.append(f"  - Regra: {_texto(k['explicacao'])}")
        extras = {x: y for x, y in (k.get("extras") or {}).items() if y not in (None, "")}
        if extras:
            texto.append("  - Detalhes: " + "; ".join(f"{x} = {y}" for x, y in extras.items()))
        faltas += [f"{k['titulo']}: {_texto(f)}" for f in k.get("falta") or []]
    return texto + [""], faltas


def _fases(d: _Dados, o: Opcoes) -> list[str]:
    meses = meses_do_periodo(o.ano, o.ate)
    texto = ["## 6. As quatro fases do funil (atração, engajamento, conversão, pós-venda)", "",
             "O indicador principal de cada fase, realizado no mês (previsto pelo plano entre parênteses), e o gargalo "
             "que o CRM aponta.", ""]
    linhas, titulos = [], None
    for m in meses:
        v = d.rotas.get(f"fases:{m}")
        if isinstance(v, Exception) or v is None:
            continue
        fases = v["fases"]
        titulos = titulos or [f"{f['titulo']}: {f['kpi']['rotulo']}" for f in fases]
        celulas = []
        for f in fases:
            k = f["kpi"]
            celulas.append(_valor(k["realizado"], k["unidade"]) +
                           (f" ({_valor(k['previsto'], k['unidade'])})" if k.get("previsto") is not None else ""))
        linhas.append([_rotulo(m), *celulas, _texto(v.get("gargalo_texto")) or "—"])
    if not titulos:
        return texto + [_falhou(d.rotas.get(f"fases:{meses[-1]}")) or "_Sem dado._", ""]
    return texto + _tabela(["Mês", *titulos, "Gargalo"], linhas)


def _propostas(d: _Dados) -> list[str]:
    v = d.rotas.get("propostas")
    texto = ["### 5.4 Propostas em aberto hoje", ""]
    if f := _falhou(v):
        return texto + [f, ""]
    texto += _tabela(["Etapa", "Quantas", "Valor anual", "Mensalizado", "Recorrente", "Pontual", "Quente", "Morno",
                      "Frio"], [
        [l["etapa"], l["quantas"], _reais(l["anual"]), _reais(l["mensalizado"]), _reais(l["recorrente"]),
         _reais(l["pontual"]), _reais(l["quente"]), _reais(l["morno"]), _reais(l["frio"])]
        for l in [*v["linhas"], v["total"]]])
    for c in (v["conversao_do_ano"], v["conversao_12_meses"]):
        texto.append(f"- {c['rotulo']}: {c['aceitas']} aceitas de {c['decididas']} decididas "
                     f"({_pct(c['percentual'])}).")
    texto.append(f"- Enviadas em {v['mes_das_enviadas']}: {v['enviadas_no_mes']}, das quais "
                 f"{_reais(v['enviadas_no_mes_em_aberto'])} (valor anual) seguem em aberto.")
    texto.append(f"- On hold há mais de 60 dias: {v['on_hold_antigas']} ({_reais(v['on_hold_antigas_mensalizado'])} "
                 "mensalizado).")
    return texto + [""]


def _funil(sessao: Session, o: Opcoes) -> list[str]:
    meses = meses_do_periodo(o.ano, o.ate)
    oportunidades = list(sessao.scalars(sa.select(Oportunidade)))

    def mes_de(d: date | None) -> str | None:
        return f"{d.year}-{d.month:02d}" if d else None

    por_mes: dict[str, Counter] = defaultdict(Counter)
    valor: dict[str, Decimal] = defaultdict(Decimal)
    for op in oportunidades:
        if (m := mes_de(op.data_colocacao)) in meses:
            por_mes[m]["originadas"] += 1
            if op.situacao is Situacao.PERDIDA:
                por_mes[m]["perdidas"] += 1
        if (m := mes_de(op.data_envio_proposta)) in meses:
            por_mes[m]["enviadas"] += 1
        if op.situacao is Situacao.ACEITA and (m := mes_de(op.data_aceite)) in meses:
            por_mes[m]["aceitas"] += 1
            valor[f"{m}:anual"] += op.preco_anual or Decimal(0)
            valor[f"{m}:mensal"] += op.valor_mensalizado or Decimal(0)
    texto = [
        "## 5. Funil comercial (oportunidades)", "",
        "### 5.1 Movimento mês a mês", "",
        "Originadas pela data de colocação; enviadas pela data de envio da proposta; aceitas pela data de aceite "
        "(com o valor anual e o mensalizado da proposta). \"Perdidas hoje\" são as originadas no mês que estão "
        "perdidas agora (a perda não tem data própria).", "",
    ]
    texto += _tabela(["Mês", "Originadas", "Enviadas", "Aceitas", "Valor anual aceito", "Mensalizado aceito",
                      "Perdidas hoje (das originadas)"], [
        [_rotulo(m), por_mes[m]["originadas"], por_mes[m]["enviadas"], por_mes[m]["aceitas"],
         _reais(valor[f"{m}:anual"]), _reais(valor[f"{m}:mensal"]), por_mes[m]["perdidas"]] for m in meses])

    do_ano = [op for op in oportunidades if mes_de(op.data_colocacao) in meses]

    def recorte(chave: Callable[[Oportunidade], str]) -> list[list[Any]]:
        grupos: dict[str, Counter] = defaultdict(Counter)
        aceito: dict[str, Decimal] = defaultdict(Decimal)
        for op in do_ano:
            g = chave(op) or "não informado"
            grupos[g]["total"] += 1
            if op.situacao is Situacao.ACEITA:
                grupos[g]["aceitas"] += 1
                aceito[g] += op.valor_mensalizado or Decimal(0)
            elif op.situacao is Situacao.PERDIDA:
                grupos[g]["perdidas"] += 1
            else:
                grupos[g]["abertas"] += 1
        linhas = []
        for g, c in sorted(grupos.items(), key=lambda x: -x[1]["total"]):
            decididas = c["aceitas"] + c["perdidas"]
            linhas.append([g, c["total"], c["abertas"], c["aceitas"], c["perdidas"],
                           _pct(Decimal(100) * c["aceitas"] / decididas if decididas else None), _reais(aceito[g])])
        return linhas

    cab = ["", "Originadas no período", "Em aberto", "Aceitas", "Perdidas", "Conversão (aceitas ÷ decididas)",
           "Mensalizado aceito"]
    texto += ["### 5.2 Por origem, serviço, linha e captador (originadas no período, situação de hoje)", ""]
    texto += ["**Por tipo de canal (origem)**", "", *_tabela(["Tipo de canal", *cab[1:]],
                                                             recorte(lambda op: op.tipo_canal.value if op.tipo_canal else ""))]
    texto += ["**Por serviço**", "", *_tabela(["Serviço", *cab[1:]], recorte(lambda op: op.servico or ""))]
    texto += ["**Por linha**", "", *_tabela(["Linha", *cab[1:]], recorte(
        lambda op: (op.linha_servico.value if op.linha_servico else (lambda l: l.value if l else "")(linha_do_servico(op.servico)))))]
    texto += ["**Por captador** (iniciais de quem trouxe)", "", *_tabela(["Captador", *cab[1:]],
                                                                       recorte(lambda op: op.captador or ""))]
    motivos = Counter(op.motivo_recusa.value for op in do_ano if op.situacao is Situacao.PERDIDA and op.motivo_recusa)
    sem_motivo = sum(1 for op in do_ano if op.situacao is Situacao.PERDIDA and not op.motivo_recusa)
    texto += ["### 5.3 Motivos de perda (originadas no período)", ""]
    texto += _tabela(["Motivo", "Quantas"], [[m, q] for m, q in motivos.most_common()] +
                     ([["sem motivo registrado", sem_motivo]] if sem_motivo else []))
    return texto


def _leads_e_sdr(sessao: Session, d: _Dados, o: Opcoes) -> list[str]:
    meses = meses_do_periodo(o.ano, o.ate)
    leads = list(sessao.scalars(sa.select(Lead)))
    por: dict[str, Counter] = defaultdict(Counter)
    canais: set[str] = set()
    for l in leads:
        if not l.criado_em:
            continue
        m = f"{l.criado_em.year}-{l.criado_em.month:02d}"
        if m in meses:
            c = l.tipo_canal.value if l.tipo_canal else "não informado"
            canais.add(c)
            por[m][c] += 1
            por[m]["_total"] += 1
            por[m][f"_situacao:{l.situacao.value}"] += 1
    ordem = sorted(canais)
    texto = ["## 7. Leads e SDR de IA", "", "### 7.1 Leads que entraram, por mês e origem", ""]
    texto += _tabela(["Mês", "Total", *ordem], [[_rotulo(m), por[m]["_total"], *[por[m][c] for c in ordem]] for m in meses])
    situacoes = Counter(l.situacao.value for l in leads
                        if l.criado_em and f"{l.criado_em.year}-{l.criado_em.month:02d}" in meses)
    texto += ["Situação de hoje dos leads que entraram no período: "
              + ("; ".join(f"{s}: {q}" for s, q in situacoes.most_common()) or "nenhum") + ".", ""]
    texto += ["### 7.2 Painel do SDR de IA, mês a mês", "",
              "A coorte do mês: leads criados no mês e o que aconteceu com eles. Taxas em %.", ""]
    linhas = []
    for m in meses:
        v = d.rotas.get(f"sdr:{m}")
        if isinstance(v, Exception) or v is None:
            continue
        linhas.append([_rotulo(m), v["leads"], v["responderam"], v["qualificados"], v["fora_do_perfil"], v["reunioes"],
                       _pct(v["qualificados_sobre_leads"]["valor"]), _pct(v["transbordo"]["valor"]),
                       _pct(v["reunioes_sobre_qualificados"]["valor"])])
    texto += _tabela(["Mês", "Leads", "Responderam", "Qualificados", "Fora do perfil", "Reuniões",
                      "Qualificados ÷ leads", "Passou para a equipe", "Reuniões ÷ qualificados"], linhas)
    return texto


def _carteira(sessao: Session, o: Opcoes) -> list[str]:
    meses = meses_do_periodo(o.ano, o.ate)
    grupos = Counter(g.situacao.value for g in sessao.scalars(sa.select(GrupoEconomico)))
    texto = ["## 8. Carteira de clientes", "",
             "Grupos econômicos (a unidade de cliente) por situação: "
             + "; ".join(f"{s}: {q}" for s, q in grupos.most_common()) + ".", ""]
    ultimas: dict[int, ClassificacaoDoGrupo] = {}
    for c in sessao.scalars(sa.select(ClassificacaoDoGrupo).order_by(ClassificacaoDoGrupo.referencia,
                                                                    ClassificacaoDoGrupo.revisao, ClassificacaoDoGrupo.id)):
        ultimas[c.grupo_id] = c
    if ultimas:
        por_classe: dict[str, list] = defaultdict(lambda: [0, Decimal(0)])
        eixos, alertas = Counter(), Counter()
        for c in ultimas.values():
            por_classe[c.classe][0] += 1
            por_classe[c.classe][1] += c.receita_mensal or Decimal(0)
            eixos[c.eixo_de_acao] += 1
            if c.alerta_de_churn:
                alertas[c.alerta_de_churn] += 1
        referencia = max(c.referencia for c in ultimas.values())
        texto += [f"### 8.1 Classificação da carteira (última de cada grupo; a mais recente é de {referencia:%d/%m/%Y})", ""]
        texto += _tabela(["Classe", "Grupos", "Receita mensal"], [[k, v[0], _reais(v[1])] for k, v in sorted(por_classe.items())])
        texto += ["Eixos de ação: " + "; ".join(f"{e}: {q}" for e, q in eixos.most_common()) + ".",
                  "Alerta de churn: " + ("; ".join(f"{a}: {q}" for a, q in alertas.most_common()) or "nenhum") + ".", ""]
    contratos = list(sessao.scalars(sa.select(Contrato)))
    inicio: dict[str, Counter] = defaultdict(Counter)
    for c in contratos:
        tipo = "recorrentes" if c.recorrente else "pontuais"
        if c.data_inicio and (m := f"{c.data_inicio.year}-{c.data_inicio.month:02d}") in meses:
            inicio[m][f"inicio:{tipo}"] += 1
        if c.data_fim and (m := f"{c.data_fim.year}-{c.data_fim.month:02d}") in meses:
            inicio[m][f"fim:{tipo}"] += 1
    texto += ["### 8.2 Contratos que começaram e terminaram, por mês", "",
              "Pela data de início e de fim do contrato. O valor desse movimento está no MRR mês a mês (seção 3).", ""]
    texto += _tabela(["Mês", "Começaram (recorrentes)", "Começaram (pontuais)", "Terminaram (recorrentes)",
                      "Terminaram (pontuais)"], [
        [_rotulo(m), inicio[m]["inicio:recorrentes"], inicio[m]["inicio:pontuais"], inicio[m]["fim:recorrentes"],
         inicio[m]["fim:pontuais"]] for m in meses])
    return texto


def _parceiros(sessao: Session, d: _Dados, o: Opcoes) -> list[str]:
    meses = meses_do_periodo(o.ano, o.ate)
    texto = ["## 9. Funil de parceiros", ""]
    ind = d.rotas.get("parceiros_indicadores")
    if f := _falhou(ind):
        texto += [f, ""]
    elif ind:
        texto += _tabela(["Indicador", "Valor", "Como é calculado"], [
            ["Parceiros ativos", ind["ativos"], _texto(ind["explicacoes"].get("ativos"))],
            ["Indicações", ind["indicacoes"], _texto(ind["explicacoes"].get("indicacoes"))],
            ["Conversão das indicações", _pct(ind["conversao"]), _texto(ind["explicacoes"].get("conversao"))],
            ["MRR vindo de parceiros", _reais(ind["mrr"]), _texto(ind["explicacoes"].get("mrr"))],
            ["Parceiros sem contrato assinado", ind["sem_contrato"], _texto(ind["explicacoes"].get("sem_contrato"))],
            ["Fees a aprovar", f"{_reais(ind['fees'])} ({ind['fees_quantos']})", _texto(ind["explicacoes"].get("fees"))],
            ["Sem follow-up marcado", ind["sem_follow_up"], _texto(ind["explicacoes"].get("sem_follow_up"))],
            ["Follow-up atrasado", ind["follow_up_atrasado"], ""],
        ])
    lista = d.rotas.get("parceiros")
    if isinstance(lista, list) and lista:
        for titulo, chave in (("nível", "nivel"), ("etapa", "etapa"), ("acordo", "acordo")):
            grupos: dict[str, list] = defaultdict(lambda: [0, 0, 0, 0, Decimal(0), Decimal(0)])
            for p in lista:
                g = grupos[p[chave]]
                g[0] += 1
                g[1] += p["indicacoes"]
                g[2] += p["abertas"]
                g[3] += p["fechadas"]
                g[4] += Decimal(str(p["mrr"]))
                g[5] += Decimal(str(p["pontual"]))
            texto += [f"**Por {titulo}**", ""]
            texto += _tabela([titulo.capitalize(), "Parceiros", "Indicações", "Abertas", "Fechadas", "MRR", "Pontual"], [
                [k, *v[:4], _reais(v[4]), _reais(v[5])] for k, v in sorted(grupos.items(), key=lambda x: -x[1][0])])
        if o.com_nomes:
            texto += ["**Parceiros, um a um**", ""]
            texto += _tabela(["Parceiro", "Nível", "Etapa", "Acordo", "Indicações", "Fechadas", "MRR", "Próximo follow-up"], [
                [p["nome"], p["nivel"], p["etapa"], p["acordo"], p["indicacoes"], p["fechadas"], _reais(p["mrr"]),
                 _texto(p.get("proximo_follow_up")) or "—"] for p in sorted(lista, key=lambda p: -Decimal(str(p["mrr"])))])
    follow = list(sessao.scalars(sa.select(FollowUpDeParceiro)))
    por: dict[str, Counter] = defaultdict(Counter)
    resultados: set[str] = set()
    for f in follow:
        if (m := f"{f.feito_em.year}-{f.feito_em.month:02d}") in meses:
            por[m][f.resultado.value] += 1
            resultados.add(f.resultado.value)
    ordem = sorted(resultados)
    texto += ["**Follow-ups feitos com parceiros, por mês e resultado**", ""]
    texto += _tabela(["Mês", *ordem], [[_rotulo(m), *[por[m][r] for r in ordem]] for m in meses] if ordem else [])
    return texto


def _clientes(sessao: Session, o: Opcoes) -> list[str]:
    """Só com nomes: os maiores clientes pela última classificação."""
    if not o.com_nomes:
        return []
    ultimas: dict[int, ClassificacaoDoGrupo] = {}
    for c in sessao.scalars(sa.select(ClassificacaoDoGrupo).order_by(ClassificacaoDoGrupo.referencia,
                                                                    ClassificacaoDoGrupo.revisao, ClassificacaoDoGrupo.id)):
        ultimas[c.grupo_id] = c
    nomes = {g.id: g.nome for g in sessao.scalars(sa.select(GrupoEconomico))}
    maiores = sorted(ultimas.values(), key=lambda c: -(c.receita_mensal or 0))[:30]
    return ["### 8.3 Os 30 maiores clientes (última classificação)", "",
            *_tabela(["Cliente", "Classe", "Receita mensal", "Eixo de ação", "Alerta de churn"], [
                [nomes.get(c.grupo_id, "?"), c.classe, _reais(c.receita_mensal), c.eixo_de_acao, c.alerta_de_churn or "—"]
                for c in maiores])]


def _faltas(faltas: list[str]) -> list[str]:
    unicas = list(dict.fromkeys(faltas))
    return ["## 10. O que falta registrar (qualidade dos dados)", "",
            *([f"- {f}" for f in unicas] or ["- Os KPIs do último mês não apontaram falta de registro."]), ""]


def _escrever(sessao: Session, dados: _Dados, opcoes: Opcoes) -> str:
    partes = [*_cabecalho(opcoes), *_negocio(), *_metas(dados), *_plano(dados)]
    kpis, faltas = _kpis(dados, opcoes)
    partes += kpis
    for secao in (lambda: _funil(sessao, opcoes), lambda: _propostas(dados), lambda: _fases(dados, opcoes),
                  lambda: _leads_e_sdr(sessao, dados, opcoes), lambda: _carteira(sessao, opcoes),
                  lambda: _clientes(sessao, opcoes), lambda: _parceiros(sessao, dados, opcoes)):
        try:
            partes += secao()
        except Exception as falha:  # noqa: BLE001 — a seção diz que falhou; o arquivo sai
            sessao.rollback()
            partes += [f"_Uma parte não pôde ser calculada ({type(falha).__name__})._", ""]
    partes += _faltas(faltas)
    return "\n".join(partes).rstrip() + "\n"


async def montar(rotas: Rotas, fabrica: Callable[[], Session], opcoes: Opcoes) -> str:
    """O Markdown inteiro, com as rotas de um CRM já no ar. Não grava nada no banco."""
    dados = await _ler_rotas(rotas, opcoes)

    def escrever() -> str:
        with fabrica() as sessao:
            return _escrever(sessao, dados, opcoes)

    return await asyncio.to_thread(escrever)


def gerar(fabrica: sessionmaker[Session], opcoes: Opcoes) -> str:
    """Para o script: monta um CRM só para isto (sem login e sem os laços automáticos) e devolve o Markdown.
    **Não use dentro do CRM no ar:** ao terminar, este CRM desliga a configuração da tela; lá, use `montar`."""
    from crm.api.app import criar_app

    async def trabalho() -> str:
        app = criar_app(fabrica)
        async with app.router.lifespan_context(app):
            return await montar(Rotas(app), fabrica, opcoes)

    return asyncio.run(trabalho())

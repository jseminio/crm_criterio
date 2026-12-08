"""`GET /api/carteira/regimes`: a carteira por regime tributário (pedido de Karine, amostra aprovada em 08/12/2026).

Quadro da Saúde da carteira: quantos clientes, quantos CNPJs e quanto MRR em cada regime tributário, com o
percentual da carteira. Decisões de Karine:

- **Universo:** só a carteira ativa, os clientes com contrato somado no MRR de hoje. A conta é a mesma do card
  "MRR atual da carteira" (`recebimentos.carteira`), então o total bate com ele.
- **MRR:** dividido contrato a contrato, pelo regime da empresa (CNPJ) do contrato. Contrato sem empresa fica na
  linha "Contrato sem CNPJ".
- **Cliente com CNPJs em mais de um regime:** conta uma vez, no regime de maior MRR (o "regime principal"); os
  outros regimes aparecem na composição.

O regime vem do cadastro da empresa (`Empresa.regime_tributario`); vazio vira "Sem regime no cadastro".
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterator
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import sqlalchemy as sa
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from crm.api.recebimentos import carteira
from crm.db.modelos import Contrato, Empresa

__all__ = ["CONTRATO_SEM_CNPJ", "SEM_REGIME", "RegimesDaCarteira", "montar", "roteador_de_regimes_da_carteira"]

SEM_REGIME = "Sem regime no cadastro"
CONTRATO_SEM_CNPJ = "Contrato sem CNPJ"
ZERO = Decimal("0")


class LinhaDoRegime(BaseModel):
    regime: str
    clientes: int
    """Clientes cujo regime principal (o de maior MRR) é este."""
    pct_clientes: Decimal
    cnpjs: int
    """CNPJs com contrato somado no MRR neste regime."""
    mrr: Decimal
    pct_mrr: Decimal


class ClienteDoRegime(BaseModel):
    grupo_id: int
    grupo: str
    regime: str
    """O regime principal: o de maior MRR entre os CNPJs com contrato."""
    outros_regimes: list[str]
    cnpjs: int
    mrr: Decimal


class RegimesDaCarteira(BaseModel):
    mrr: Decimal
    clientes: int
    cnpjs: int
    clientes_em_mais_de_um_regime: int
    linhas: list[LinhaDoRegime]
    """Do maior MRR para o menor; "Contrato sem CNPJ" no fim."""
    itens: list[ClienteDoRegime]


def _pct(parte: Decimal | int, total: Decimal | int) -> Decimal:
    if not total:
        return ZERO
    return (Decimal(parte) * 100 / Decimal(total)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _regime(texto: str | None) -> str:
    limpo = " ".join((texto or "").split())
    return limpo or SEM_REGIME


def montar(sessao: Session, hoje: date) -> RegimesDaCarteira:
    retrato = carteira(sessao, hoje.replace(day=1), hoje)
    somados = [(g, c) for g in retrato.itens for c in g.itens if c.parte == "somado" and c.mrr]
    empresa_do_contrato = dict(sessao.execute(
        sa.select(Contrato.id, Contrato.empresa_id).where(Contrato.id.in_([c.id for _, c in somados]))
    ).all()) if somados else {}
    regime_da_empresa = dict(sessao.execute(
        sa.select(Empresa.id, Empresa.regime_tributario)
        .where(Empresa.id.in_([e for e in empresa_do_contrato.values() if e is not None]))
    ).all()) if empresa_do_contrato else {}

    mrr_do_regime: dict[str, Decimal] = defaultdict(lambda: ZERO)
    cnpjs_do_regime: dict[str, set[int]] = defaultdict(set)
    por_grupo: dict[int, dict[str, Decimal]] = defaultdict(lambda: defaultdict(lambda: ZERO))
    cnpjs_do_grupo: dict[int, set[int]] = defaultdict(set)
    nomes: dict[int, str] = {}
    for g, c in somados:
        empresa_id = empresa_do_contrato.get(c.id)
        regime = CONTRATO_SEM_CNPJ if empresa_id is None else _regime(regime_da_empresa.get(empresa_id))
        mrr_do_regime[regime] += c.mrr
        por_grupo[g.grupo_id][regime] += c.mrr
        nomes[g.grupo_id] = g.grupo
        if empresa_id is not None:
            cnpjs_do_regime[regime].add(empresa_id)
            cnpjs_do_grupo[g.grupo_id].add(empresa_id)

    itens: list[ClienteDoRegime] = []
    clientes_do_regime: dict[str, int] = defaultdict(int)
    for grupo_id, regimes in por_grupo.items():
        # O regime principal é o de maior MRR; "Contrato sem CNPJ" só vale quando o cliente não tem outro.
        com_cnpj = {r: v for r, v in regimes.items() if r != CONTRATO_SEM_CNPJ} or regimes
        principal = sorted(com_cnpj, key=lambda r: (-com_cnpj[r], r))[0]
        clientes_do_regime[principal] += 1
        itens.append(ClienteDoRegime(
            grupo_id=grupo_id, grupo=nomes[grupo_id], regime=principal,
            outros_regimes=sorted(r for r in regimes if r != principal),
            cnpjs=len(cnpjs_do_grupo[grupo_id]), mrr=sum(regimes.values(), ZERO),
        ))
    itens.sort(key=lambda i: (-i.mrr, i.grupo))

    total = sum(mrr_do_regime.values(), ZERO)
    clientes = len(itens)
    linhas = [
        LinhaDoRegime(regime=r, clientes=clientes_do_regime.get(r, 0), pct_clientes=_pct(clientes_do_regime.get(r, 0), clientes),
                      cnpjs=len(cnpjs_do_regime[r]), mrr=v, pct_mrr=_pct(v, total))
        for r, v in mrr_do_regime.items()
    ]
    linhas.sort(key=lambda l: (l.regime == CONTRATO_SEM_CNPJ, -l.mrr, l.regime))
    return RegimesDaCarteira(
        mrr=total, clientes=clientes, cnpjs=len(set().union(*cnpjs_do_regime.values())) if cnpjs_do_regime else 0,
        clientes_em_mais_de_um_regime=sum(1 for i in itens if i.outros_regimes),
        linhas=linhas, itens=itens,
    )


def roteador_de_regimes_da_carteira(obter_sessao: Callable[[], Iterator[Session]]) -> APIRouter:
    r = APIRouter(tags=["carteira"])

    @r.get("/api/carteira/regimes", response_model=RegimesDaCarteira)
    def ver(hoje: date | None = None, sessao: Session = Depends(obter_sessao, scope="function")) -> RegimesDaCarteira:
        """A carteira ativa por regime tributário. `hoje` existe para teste."""
        return montar(sessao, hoje or date.today())

    return r

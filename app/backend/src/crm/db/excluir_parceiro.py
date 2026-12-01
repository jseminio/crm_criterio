"""Excluir um parceiro pela tela (01/12/2026, amostra aprovada por Karine).

Sai junto o que só existe por causa dele: os follow-ups registrados. As oportunidades que ele indicou
continuam no funil, só sem o parceiro ligado (o texto de `canal` fica como estava), como no "Desligar" da
indicação.

Parceiro com fee (em qualquer situação) **não se exclui** (decisão de Karine): o fee é registro financeiro
e não se apaga, e ele guarda o vínculo com o parceiro.

O motivo vai para o histórico de alterações numa linha própria, mesmo sem login: a exclusão não se
desfaz pela tela, e o porquê é o que sobra dela.
"""

from __future__ import annotations

from dataclasses import dataclass

import sqlalchemy as sa
from sqlalchemy.orm import Session

from crm.acesso.auditoria import usuario_atual
from crm.db.modelos import FeeDeParceiro, FollowUpDeParceiro, Oportunidade, Parceiro, RegistroDeAlteracao

__all__ = ["ExclusaoRecusada", "OQueSai", "o_que_sai", "excluir"]


class ExclusaoRecusada(ValueError):
    """O pedido de exclusão não fecha; a mensagem diz o que falta."""


@dataclass(frozen=True)
class OQueSai:
    follow_ups: int
    indicacoes: int
    """Ficam, sem apontar para ele."""
    fees: int
    """Com algum, a exclusão é recusada."""


def _contar(sessao: Session, coluna, *onde) -> int:
    return sessao.scalar(sa.select(sa.func.count(coluna)).where(*onde)) or 0


def o_que_sai(sessao: Session, parceiro: Parceiro) -> OQueSai:
    return OQueSai(
        follow_ups=_contar(sessao, FollowUpDeParceiro.id, FollowUpDeParceiro.parceiro_id == parceiro.id),
        indicacoes=_contar(sessao, Oportunidade.id, Oportunidade.parceiro_id == parceiro.id),
        fees=_contar(sessao, FeeDeParceiro.id, FeeDeParceiro.parceiro_id == parceiro.id),
    )


def excluir(sessao: Session, parceiro: Parceiro, motivo: str) -> None:
    """Apaga o parceiro e os follow-ups dele; desliga as indicações. Não faz commit."""
    motivo = " ".join((motivo or "").split())
    if not motivo:
        raise ExclusaoRecusada("Diga o motivo da exclusão.")
    if _contar(sessao, FeeDeParceiro.id, FeeDeParceiro.parceiro_id == parceiro.id):
        raise ExclusaoRecusada("Este parceiro tem fee registrado e não pode ser excluído.")
    sessao.execute(
        sa.update(Oportunidade).where(Oportunidade.parceiro_id == parceiro.id)
        .values(parceiro_id=None, indicacao_validada_em=None, indicacao_recusada=None)
        .execution_options(synchronize_session="fetch")
    )
    for f in sessao.scalars(sa.select(FollowUpDeParceiro).where(FollowUpDeParceiro.parceiro_id == parceiro.id)):
        sessao.delete(f)
    sessao.flush()
    quem = usuario_atual.get()
    sessao.add(RegistroDeAlteracao(
        usuario_email=quem.email if quem else "sem login", usuario_nome=quem.nome if quem else None,
        acao="excluiu", tabela="parceiro", registro_id=parceiro.id, descricao=parceiro.nome[:200],
        campo="motivo", depois=motivo[:1000], rota=quem.rota if quem else None,
    ))
    sessao.delete(parceiro)
    sessao.flush()

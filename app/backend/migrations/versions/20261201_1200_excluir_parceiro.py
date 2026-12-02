"""permissão de excluir parceiro no perfil Comercial

Amostra aprovada por Karine em 01/12/2026: excluir parceiro vale para Administrador e Comercial. Só
acrescenta "parceiros.excluir" ao perfil Comercial já gravado; o Administrador já tem tudo.

Revisão: a3d5e7f9b1c2
Revisão anterior: a3d5f7b9c1e2
Criada em: 2026-12-01 12:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision: str = 'a3d5e7f9b1c2'
down_revision: str | None = 'a3d5f7b9c1e2'
branch_labels: str | None = None
depends_on: str | None = None

_NOVA = "parceiros.excluir"


def _permissoes_do_comercial(mudar) -> None:
    conexao = op.get_bind()
    perfil = sa.table("perfil", sa.column("id", sa.Integer), sa.column("nome", sa.String),
                      sa.column("permissoes", sa.JSON))
    linha = conexao.execute(sa.select(perfil.c.id, perfil.c.permissoes).where(perfil.c.nome == "Comercial")).first()
    if linha is None:
        return
    novas = mudar(list(linha.permissoes or []))
    conexao.execute(perfil.update().where(perfil.c.id == linha.id).values(permissoes=novas))


def upgrade() -> None:
    _permissoes_do_comercial(lambda ps: sorted(set(ps) | {_NOVA}))


def downgrade() -> None:
    _permissoes_do_comercial(lambda ps: [p for p in ps if p != _NOVA])

"""O contexto do CRM para o planejamento estratégico, num Markdown só (17/12/2026).

    contexto_estrategico.py <arquivo.md> [--ano 2026] [--ate 2026-12] [--com-nomes]

Junta metas, plano de MRR, KPIs da liderança mês a mês, funil comercial, quatro fases, leads, SDR de IA, carteira
e funil de parceiros, com as mesmas contas das telas (`crm.contexto_estrategico`). Para levar a outra IA.

- Lê o banco do `.env` (no Mac) ou de `CRM_DATABASE_URL` (no servidor). Não grava nada no banco.
- **Sem nome de cliente nem de parceiro**, salvo com `--com-nomes`.
- ⚠️ O arquivo traz números de clientes: grave **fora do repositório** (o script recusa dentro dele) e não o
  publique.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REPO = RAIZ.parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import sqlalchemy as sa  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from crm import configuracao  # noqa: E402
from crm.contexto_estrategico import Opcoes, gerar  # noqa: E402
from crm.db.sessao import BancoNaoConfigurado, criar_engine, criar_fabrica_de_sessao  # noqa: E402


def _mes(texto: str) -> date:
    ano, mes = texto.split("-")
    return date(int(ano), int(mes), 1)


def main(argv: list[str] | None = None) -> int:
    hoje = date.today()
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("saida", type=Path, help="o arquivo .md a gravar, fora do repositório")
    p.add_argument("--ano", type=int, default=hoje.year, help="o ano do planejamento (padrão: o atual)")
    p.add_argument("--ate", type=_mes, default=None, help="o último mês, AAAA-MM (padrão: o mês atual)")
    p.add_argument("--com-nomes", action="store_true", help="inclui os nomes de clientes e parceiros")
    a = p.parse_args(argv)

    saida = a.saida.resolve()
    # Só é repositório onde há .git: no container do servidor, a "raiz" calculada é a / do sistema.
    if (REPO / ".git").exists() and (saida == REPO or REPO in saida.parents):
        print("✗ Grave fora do repositório: o arquivo traz números de clientes.", file=sys.stderr)
        return 2
    try:
        fabrica = criar_fabrica_de_sessao(criar_engine())
    except BancoNaoConfigurado as falha:
        print(f"✗ {falha}", file=sys.stderr)
        return 2
    try:
        with fabrica() as sessao:
            sessao.execute(sa.text("SELECT 1"))
    except OperationalError:
        print("✗ O banco do CRM não respondeu. Ligue o PostgreSQL e rode de novo. Nada foi gravado.", file=sys.stderr)
        return 2
    configuracao.registrar_fabrica(fabrica)
    ate = a.ate or date(hoje.year, hoje.month, 1)
    texto = gerar(fabrica, Opcoes(ano=a.ano, ate=ate, hoje=hoje, com_nomes=a.com_nomes))
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(texto, encoding="utf-8")
    print(f"✓ Gravado em {saida} ({len(texto.splitlines())} linhas, "
          f"{'com' if a.com_nomes else 'sem'} nomes de clientes e parceiros).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

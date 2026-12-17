"""Cliente e CNPJ no começo de todo relatório exportado (pedido de Karine, 09/12/2026).

Decisões de Karine:

- A coluna **Cliente** traz a **razão social** da empresa; a seguinte, o **CNPJ**.
- Quando a linha é do cliente inteiro (o grupo) e ele tem vários CNPJs, a linha **se repete uma vez por CNPJ**,
  com os mesmos valores. Somar uma coluna de valor depois disso conta o cliente mais de uma vez; a linha de total
  do relatório continua a da tela.
- Quando a linha já é de uma empresa (o contrato, o registro de cadastro), vale só aquele CNPJ.
- Cliente sem empresa cadastrada (consultoria pontual, prospect) sai numa linha só, com o nome do grupo e o CNPJ
  em branco. Linha que não é de cliente sai com as duas colunas em branco.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

import sqlalchemy as sa
from sqlalchemy.orm import Session

from crm.db.modelos import Empresa, GrupoEconomico

__all__ = ["COLUNA_CLIENTE", "COLUNA_CNPJ", "EmpresasDosClientes", "formatar_cnpj"]

COLUNA_CLIENTE = "Cliente (razão social)"
COLUNA_CNPJ = "CNPJ"


def formatar_cnpj(cnpj: str | None) -> str:
    """"12345678000190" → "12.345.678/0001-90"; o que não for CNPJ de 14 dígitos sai como está."""
    c = (cnpj or "").strip()
    digitos = "".join(ch for ch in c if ch.isdigit())
    if len(digitos) == 14:
        return f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:]}"
    return c


def formatar_cpf_ou_cnpj(documento: str | None) -> str:
    """CPF de 11 dígitos → "123.456.789-01"; CNPJ como em `formatar_cnpj`; o resto sai como está (parceiro, 14/12/2026)."""
    c = (documento or "").strip()
    digitos = "".join(ch for ch in c if ch.isdigit())
    if len(digitos) == 11:
        return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"
    return formatar_cnpj(c)


class EmpresasDosClientes:
    """Razão social e CNPJ das empresas dos grupos pedidos, lidas uma vez do banco."""

    def __init__(self, sessao: Session, grupo_ids: Iterable[int | None] = (), empresa_ids: Iterable[int | None] = ()):
        grupos = {g for g in grupo_ids if g is not None}
        empresas = {e for e in empresa_ids if e is not None}
        self._do_grupo: dict[int, list[tuple[str, str]]] = defaultdict(list)
        self._da_empresa: dict[int, tuple[str, str]] = {}
        self._nome_do_grupo: dict[int, str] = {}
        if grupos or empresas:
            condicao = sa.or_(Empresa.grupo_id.in_(grupos), Empresa.id.in_(empresas))
            for e in sessao.scalars(sa.select(Empresa).where(condicao).order_by(Empresa.razao_social, Empresa.id)):
                par = ((e.razao_social or e.nome_fantasia or "").strip(), formatar_cnpj(e.cnpj))
                self._da_empresa[e.id] = par
                if e.grupo_id in grupos:
                    self._do_grupo[e.grupo_id].append(par)
        if grupos:
            self._nome_do_grupo = dict(sessao.execute(
                sa.select(GrupoEconomico.id, GrupoEconomico.nome).where(GrupoEconomico.id.in_(grupos))
            ).all())

    def do_grupo(self, grupo_id: int | None, nome: str | None = None) -> list[tuple[str, str]]:
        """Um par (razão social, CNPJ) por empresa do grupo; sem empresa, um par com o nome do grupo e CNPJ
        vazio; sem grupo, um par vazio."""
        if grupo_id is None:
            return [("", "")]
        return list(self._do_grupo.get(grupo_id, [])) or [((nome or self._nome_do_grupo.get(grupo_id) or "").strip(), "")]

    def da_linha(self, grupo_id: int | None = None, empresa_id: int | None = None,
                 nome: str | None = None) -> list[tuple[str, str]]:
        """A empresa da linha, se ela tem uma; senão, todas as do grupo."""
        if empresa_id is not None and empresa_id in self._da_empresa:
            return [self._da_empresa[empresa_id]]
        return self.do_grupo(grupo_id, nome)

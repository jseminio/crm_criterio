"""`POST /api/exportacao/composicao?formato=xlsx|pdf`: o painel "Ver composição" em Excel ou PDF (08/12/2026).

A tela manda o que o painel está mostrando e recebe o arquivo. A rota só formata o que a pessoa já viu, por isso
basta ter entrado no CRM (a permissão de ver cada indicador é da tela que o mostra). Do banco ela lê só a razão social
e o CNPJ das empresas dos clientes das linhas (09/12/2026: Cliente e CNPJ no começo de todo relatório).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from crm.acesso.auditoria import usuario_atual
from crm.relatorios.cliente_e_cnpj import EmpresasDosClientes
from crm.relatorios.exportacao_da_composicao import (
    ComposicaoExportada, acrescentar_cliente_e_cnpj, gerar_pdf, gerar_planilha, nome_do_arquivo,
)

__all__ = ["roteador_da_exportacao_da_composicao"]

_TIPOS = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def roteador_da_exportacao_da_composicao(obter_sessao: Callable[[], Iterator[Session]]) -> APIRouter:
    r = APIRouter(tags=["indicadores"])

    @r.post("/api/exportacao/composicao")
    def exportar(
        corpo: ComposicaoExportada, formato: Literal["xlsx", "pdf"] = "xlsx",
        sessao: Session = Depends(obter_sessao, scope="function"),
    ) -> Response:
        """O arquivo da composição. `formato`: `xlsx` (padrão) ou `pdf`."""
        empresas = EmpresasDosClientes(sessao, [g for t in corpo.tabelas for g in t.grupos])
        corpo = acrescentar_cliente_e_cnpj(corpo, empresas)
        quando = datetime.now()
        pessoa = usuario_atual.get()
        quem = (pessoa.nome or pessoa.email) if pessoa else None
        conteudo = (gerar_pdf if formato == "pdf" else gerar_planilha)(corpo, quando, quem)
        nome = nome_do_arquivo(corpo.titulo, formato, quando.date())
        simples = nome.encode("ascii", "ignore").decode().replace('"', "") or f"composicao.{formato}"
        return Response(
            conteudo, media_type=_TIPOS[formato],
            headers={"Content-Disposition": f"attachment; filename=\"{simples}\"; filename*=UTF-8''{quote(nome)}"},
        )

    return r

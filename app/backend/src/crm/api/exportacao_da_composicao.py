"""`POST /api/exportacao/composicao?formato=xlsx|pdf`: o painel "Ver composição" em Excel ou PDF (08/12/2026).

A tela manda o que o painel está mostrando e recebe o arquivo. A rota não lê o banco: só formata o que a
pessoa já viu, por isso basta ter entrado no CRM (a permissão de ver cada indicador é da tela que o mostra).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Response

from crm.acesso.auditoria import usuario_atual
from crm.relatorios.exportacao_da_composicao import ComposicaoExportada, gerar_pdf, gerar_planilha, nome_do_arquivo

__all__ = ["roteador_da_exportacao_da_composicao"]

_TIPOS = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def roteador_da_exportacao_da_composicao() -> APIRouter:
    r = APIRouter(tags=["indicadores"])

    @r.post("/api/exportacao/composicao")
    def exportar(corpo: ComposicaoExportada, formato: Literal["xlsx", "pdf"] = "xlsx") -> Response:
        """O arquivo da composição. `formato`: `xlsx` (padrão) ou `pdf`."""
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

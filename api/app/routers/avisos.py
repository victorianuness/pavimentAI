"""Avisos do cidadão: lista, marcar um como lido e marcar todos.

Qualquer pessoa logada vê só os próprios avisos. Quem cria os avisos é o gestor, ao mudar o
status de uma ocorrência (veja avisos_cidadao.py e o gestao.py).
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from ..db import get_conn
from ..deps import usuario_atual
from ..paginacao import paginar
from ..schemas import MarcadasOut, NotificacaoOut, PaginaNotificacoes

router = APIRouter(prefix="/notificacoes", tags=["Notificações do cidadão"])

IdBigint = Annotated[int, Path(ge=1, le=2**63 - 1)]


@router.get("", response_model=PaginaNotificacoes)
def listar_notificacoes(
    apenas_nao_lidas: Annotated[bool, Query(description="Só os que ainda não foram lidos")] = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    deslocamento: Annotated[int, Query(ge=0)] = 0,
    u=Depends(usuario_atual),
    conn=Depends(get_conn),
):
    """Avisos de mudança de status das ocorrências da pessoa logada, do mais novo para o mais antigo."""
    pagina = paginar(
        conn,
        """
        SELECT id_notificacao, id_ocorrencia, status_anterior, status_novo, mensagem,
               lida_em, criado_em, count(*) OVER () AS total
        FROM notificacoes
        WHERE id_usuario = %(usuario)s
          AND (NOT %(so_nao_lidas)s::boolean OR lida_em IS NULL)
        ORDER BY criado_em DESC, id_notificacao DESC
        LIMIT %(limite)s OFFSET %(desloc)s
        """,
        {"usuario": u["id_usuario"], "so_nao_lidas": apenas_nao_lidas},
        limite,
        deslocamento,
    )
    pagina["nao_lidas"] = conn.execute(
        "SELECT count(*) AS n FROM notificacoes WHERE id_usuario = %s AND lida_em IS NULL",
        (u["id_usuario"],),
    ).fetchone()["n"]
    return pagina


@router.post("/lidas", response_model=MarcadasOut)
def marcar_todas_como_lidas(u=Depends(usuario_atual), conn=Depends(get_conn)):
    """Marca todos os avisos pendentes da pessoa logada como lidos."""
    cur = conn.execute(
        "UPDATE notificacoes SET lida_em = now() WHERE id_usuario = %s AND lida_em IS NULL",
        (u["id_usuario"],),
    )
    return {"marcadas": cur.rowcount}


@router.post("/{id_notificacao}/lida", response_model=NotificacaoOut)
def marcar_como_lida(id_notificacao: IdBigint, u=Depends(usuario_atual), conn=Depends(get_conn)):
    """Marca um aviso como lido. Repetir a chamada não muda a data da primeira leitura."""
    n = conn.execute(
        """
        UPDATE notificacoes SET lida_em = COALESCE(lida_em, now())
        WHERE id_notificacao = %s AND id_usuario = %s
        RETURNING id_notificacao, id_ocorrencia, status_anterior, status_novo, mensagem, lida_em, criado_em
        """,
        (id_notificacao, u["id_usuario"]),
    ).fetchone()
    if n is None:
        # Aviso de outra pessoa responde igual a "não existe", para não revelar que ele existe.
        raise HTTPException(404, "Notificação não encontrada")
    return n
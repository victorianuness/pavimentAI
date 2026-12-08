"""Avisos ao cidadão quando o andamento de uma ocorrência muda (item 6).

Não confundir com notificacoes.py, que cuida dos alertas de cluster enviados à secretaria.

Regras:
  - o aviso vai para quem registrou a ocorrência (id_usuario_criador);
  - só existe aviso quando o status MUDA (confirmar só a gravidade não gera aviso);
  - quem fez a mudança não recebe aviso da própria ação;
  - ocorrência sem dono (por exemplo, enviada por um dispositivo) não gera aviso.

A função grava na mesma conexão da rota, então o aviso entra na mesma transação da mudança
de status: se a rota falhar e der ROLLBACK, o aviso também some.
"""

_FRASES = {
    "resolvida": "foi resolvida pela prefeitura",
    "descartada": "foi descartada",
    "duplicada": "foi marcada como duplicada de outra ocorrência já registrada",
    "aberta": "foi reaberta e voltou para a fila de atendimento",
}


def montar_mensagem(id_ocorrencia: int, tipo: str, status_novo: str, justificativa: str | None = None) -> str:
    texto = f"Sua ocorrência nº {id_ocorrencia} ({tipo}) {_FRASES[status_novo]}."
    if status_novo == "descartada" and justificativa:
        texto += f" Motivo: {justificativa}"
    return texto


def avisar_mudanca_status(
    conn,
    *,
    id_ocorrencia: int,
    tipo: str,
    id_destinatario: int | None,
    id_autor: int,
    status_anterior: str,
    status_novo: str,
    justificativa: str | None = None,
) -> bool:
    """Grava o aviso. Devolve True se gravou e False se não era caso de avisar."""
    if status_anterior == status_novo:
        return False
    if id_destinatario is None or id_destinatario == id_autor:
        return False

    conn.execute(
        """
        INSERT INTO notificacoes (id_usuario, id_ocorrencia, status_anterior, status_novo, mensagem)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            id_destinatario,
            id_ocorrencia,
            status_anterior,
            status_novo,
            montar_mensagem(id_ocorrencia, tipo, status_novo, justificativa),
        ),
    )
    return True
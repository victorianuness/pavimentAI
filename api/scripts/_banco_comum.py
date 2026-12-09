"""Funções comuns aos scripts de backup e restauração do banco (item 9)."""
import getpass
import os
import shutil
import sys
from pathlib import Path

from psycopg import sql

RAIZ_API = Path(__file__).resolve().parents[1]
RAIZ_PROJETO = RAIZ_API.parent

# Tabelas cujo número de linhas é conferido depois da restauração
TABELAS_CONFERENCIA = (
    "areas_atendimento",
    "usuarios",
    "ocorrencias",
    "midias",
    "ocorrencia_midias",
    "historico_status",
    "sinalizacoes",
    "deteccoes_ia",
    "notificacoes",
    "auditoria",
)


def carregar_env() -> None:
    """Lê variáveis básicas do api/.env caso não estejam exportadas no terminal."""
    env_path = RAIZ_API / ".env"
    if not env_path.is_file():
        return
    for linha in env_path.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, _, valor = linha.partition("=")
        os.environ.setdefault(chave.strip(), valor.strip().strip("'\""))


def conexao(dbname: str | None = None) -> dict:
    """Dados de conexão como superusuário (o mesmo do inicializar_banco.py)."""
    return dict(
        host=os.getenv("PGHOST") or os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("PGPORT") or os.getenv("DB_PORT", "5432")),
        dbname=dbname or os.getenv("PGDATABASE") or os.getenv("DB_NAME", "pavimentai"),
        user=os.getenv("PGUSER", "postgres"),
    )


def pedir_senha(usuario: str) -> str:
    return os.getenv("PGPASSWORD") or getpass.getpass(f"Senha do usuário {usuario}: ")


def achar_programa(nome: str) -> str:
    """Acha o pg_dump / pg_restore: variável PG_BIN, depois o PATH, depois a pasta padrão do Windows."""
    exe = nome + (".exe" if os.name == "nt" else "")
    pasta = os.getenv("PG_BIN")
    if pasta and (Path(pasta) / exe).is_file():
        return str(Path(pasta) / exe)
    achado = shutil.which(nome)
    if achado:
        return achado
    if os.name == "nt":
        candidatos = sorted(Path("C:/Program Files/PostgreSQL").glob(f"*/bin/{exe}"), reverse=True)
        if candidatos:
            return str(candidatos[0])
    sys.exit(f"Não achei o {nome}. Instale o PostgreSQL ou aponte a pasta bin dele na variável PG_BIN.")


def pasta_uploads() -> Path:
    return Path(os.getenv("UPLOADS_DIR") or RAIZ_API / "uploads")


def contar_tabelas(conn) -> dict[str, int]:
    """Número de linhas de cada tabela de conferência (as que ainda não existem são puladas)."""
    contagens = {}
    for tabela in TABELAS_CONFERENCIA:
        existe = conn.execute("SELECT to_regclass(%s) IS NOT NULL", (f"public.{tabela}",)).fetchone()[0]
        if existe:
            contagens[tabela] = conn.execute(
                sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(tabela))
            ).fetchone()[0]
    return contagens
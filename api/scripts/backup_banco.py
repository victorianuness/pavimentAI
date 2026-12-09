"""Faz o backup do PavimentAI: o banco de dados e as fotos.

Cria uma pasta  backups/<banco>_<data>_<hora>/  na raiz do projeto, com:
    banco.dump       o banco inteiro (formato do pg_dump, restaurado com pg_restore)
    uploads.zip      as fotos que ficam na pasta de uploads da API
    manifesto.json   quantas linhas cada tabela tinha e quantas fotos existiam (para conferir depois)

Uso (dentro da pasta api, com a venv ativa):
    python scripts/backup_banco.py

Usa as mesmas variáveis do inicializar_banco.py: PGPASSWORD, DB_NAME (padrão: pavimentai), DB_HOST,
DB_PORT, PGUSER. Se o pg_dump não estiver no PATH, aponte a pasta bin do PostgreSQL em PG_BIN.
Cuidado: o backup contém dados pessoais dos usuários. Não suba a pasta backups/ para o GitHub.
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

import psycopg

from _banco_comum import (
    RAIZ_PROJETO,
    achar_programa,
    carregar_env,
    conexao,
    contar_tabelas,
    pasta_uploads,
    pedir_senha,
)


def main() -> int:
    carregar_env()
    con = conexao()
    senha = pedir_senha(con["user"])
    pg_dump = achar_programa("pg_dump")
    pg_restore = achar_programa("pg_restore")
    env = {**os.environ, "PGPASSWORD": senha}

    agora = datetime.now()
    destino = RAIZ_PROJETO / "backups" / f"{con['dbname']}_{agora:%Y%m%d_%H%M%S}"
    destino.mkdir(parents=True)
    print(f"Backup em: {destino}\n")

    # 1. O banco
    print("1/4 Salvando o banco...")
    dump = destino / "banco.dump"
    r = subprocess.run(
        [pg_dump, "-h", con["host"], "-p", str(con["port"]), "-U", con["user"],
         "-d", con["dbname"], "-Fc", "-f", str(dump)],
        env=env, capture_output=True, text=True, errors="replace",
    )
    if r.returncode != 0:
        print(f"O pg_dump falhou:\n{r.stderr}")
        return 1

    # 2. Confere se o arquivo gerado consegue ser lido
    print("2/4 Conferindo o arquivo do banco...")
    r = subprocess.run([pg_restore, "--list", str(dump)], env=env, capture_output=True, text=True, errors="replace")
    if r.returncode != 0 or not r.stdout.strip():
        print(f"O arquivo do backup não pôde ser lido:\n{r.stderr}")
        return 1

    # 3. As fotos
    print("3/4 Guardando as fotos...")
    uploads = pasta_uploads()
    qtd_fotos = 0
    if uploads.is_dir():
        qtd_fotos = sum(1 for p in uploads.rglob("*") if p.is_file())
        shutil.make_archive(str(destino / "uploads"), "zip", root_dir=uploads)
    else:
        print(f"    (a pasta {uploads} não existe, então nenhuma foto foi guardada)")

    # 4. O que deveria voltar na restauração
    print("4/4 Registrando o que existe hoje...")
    with psycopg.connect(**con, password=senha) as conn:
        contagens = contar_tabelas(conn)
    manifesto = {
        "banco": con["dbname"],
        "criado_em": agora.isoformat(timespec="seconds"),
        "tabelas": contagens,
        "fotos": qtd_fotos,
    }
    (destino / "manifesto.json").write_text(json.dumps(manifesto, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\nBackup pronto.")
    for tabela, n in contagens.items():
        print(f"    {tabela}: {n}")
    print(f"    fotos: {qtd_fotos}")
    print(f"\nPara restaurar:  python scripts/restaurar_banco.py \"{destino}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
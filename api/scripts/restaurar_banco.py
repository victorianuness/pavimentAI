"""Restaura um backup feito pelo backup_banco.py e confere se tudo voltou.

Por segurança, por padrão NÃO mexe no banco de verdade: restaura num banco novo chamado
<banco>_restaurado e as fotos na pasta api/uploads_restaurado.

Uso (dentro da pasta api, com a venv ativa):
    python scripts/restaurar_banco.py ..\\backups\\pavimentai_20261208_210000
    python scripts/restaurar_banco.py <pasta> --banco pavimentai_restaurado --recriar

Opções:
    --banco NOME          banco de destino (padrão: <banco do backup>_restaurado)
    --recriar             se o banco de destino já existir, apaga e cria de novo
    --uploads-destino P   onde colocar as fotos (padrão: api/uploads_restaurado)
    --forcar              permite restaurar por cima do banco que a API usa agora (recuperação de desastre)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql

from _banco_comum import (
    RAIZ_API,
    achar_programa,
    carregar_env,
    conexao,
    contar_tabelas,
    pedir_senha,
)


def main() -> int:
    ap = argparse.ArgumentParser(description="Restaura um backup do PavimentAI e confere o resultado.")
    ap.add_argument("pasta", type=Path, help="pasta do backup (a que tem o banco.dump)")
    ap.add_argument("--banco", help="banco de destino")
    ap.add_argument("--recriar", action="store_true", help="apaga o banco de destino se ele já existir")
    ap.add_argument("--uploads-destino", type=Path, help="pasta onde as fotos serão colocadas")
    ap.add_argument("--forcar", action="store_true", help="permite restaurar no banco em uso pela API")
    args = ap.parse_args()

    pasta = args.pasta.resolve()
    dump = pasta / "banco.dump"
    manifesto_arq = pasta / "manifesto.json"
    if not dump.is_file() or not manifesto_arq.is_file():
        print(f"A pasta {pasta} não parece um backup (faltou banco.dump ou manifesto.json).")
        return 1
    manifesto = json.loads(manifesto_arq.read_text(encoding="utf-8"))

    carregar_env()
    em_uso = os.getenv("DB_NAME", "pavimentai")
    destino_db = args.banco or f"{manifesto['banco']}_restaurado"
    if destino_db == em_uso and not args.forcar:
        print(f"O banco {destino_db} é o que a API usa agora. Para restaurar nele, acrescente --forcar.")
        return 1

    uploads_destino = (args.uploads_destino or RAIZ_API / "uploads_restaurado").resolve()
    if uploads_destino.exists() and any(uploads_destino.iterdir()):
        if not args.recriar:
            print(f"A pasta {uploads_destino} já tem arquivos. Use --recriar para esvaziá-la, ou escolha outra com --uploads-destino.")
            return 1
        if uploads_destino == (RAIZ_API / "uploads").resolve() and not args.forcar:
            print("Essa é a pasta de fotos em uso pela API. Para restaurar nela, acrescente --forcar.")
            return 1
        shutil.rmtree(uploads_destino)

    con = conexao("postgres")  # conecta num banco neutro para poder criar/apagar o de destino
    senha = pedir_senha(con["user"])
    pg_restore = achar_programa("pg_restore")
    env = {**os.environ, "PGPASSWORD": senha}

    # 1. Banco de destino vazio
    print(f"1/4 Preparando o banco {destino_db}...")
    with psycopg.connect(**con, password=senha, autocommit=True) as conn:
        existe = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (destino_db,)).fetchone()
        if existe and not args.recriar:
            print(f"O banco {destino_db} já existe. Use --recriar para apagar e criar de novo, ou escolha outro nome com --banco.")
            return 1
        if existe:
            conn.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(destino_db)))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(destino_db)))

    # 2. Dados
    print("2/4 Restaurando os dados (pode demorar um pouco)...")
    r = subprocess.run(
        [pg_restore, "-h", con["host"], "-p", str(con["port"]), "-U", con["user"],
         "-d", destino_db, "--no-owner", str(dump)],
        env=env, capture_output=True, text=True, errors="replace",
    )
    if r.returncode != 0:
        # O pg_restore devolve erro até por avisos sem importância; o que decide é a conferência abaixo.
        print("    O pg_restore avisou sobre alguns itens (a conferência abaixo diz se importa):")
        for linha in r.stderr.strip().splitlines()[-8:]:
            print(f"    {linha}")

    # 3. Fotos
    print("3/4 Restaurando as fotos...")
    zip_fotos = pasta / "uploads.zip"
    fotos_restauradas = 0
    if zip_fotos.is_file():
        shutil.unpack_archive(str(zip_fotos), str(uploads_destino))
        fotos_restauradas = sum(1 for p in uploads_destino.rglob("*") if p.is_file())
    else:
        print("    (o backup não tem fotos)")

    # 4. Conferência
    print("4/4 Conferindo...\n")
    with psycopg.connect(**conexao(destino_db), password=senha) as conn:
        restauradas = contar_tabelas(conn)

    tudo_certo = True
    print(f"    {'tabela':<22}{'no backup':>10}{'restaurado':>12}")
    for tabela, esperado in manifesto["tabelas"].items():
        obtido = restauradas.get(tabela)
        ok = obtido == esperado
        tudo_certo &= ok
        print(f"    {tabela:<22}{esperado:>10}{str(obtido):>12}   {'ok' if ok else 'DIFERENTE'}")
    ok_fotos = fotos_restauradas == manifesto["fotos"]
    tudo_certo &= ok_fotos
    print(f"    {'fotos':<22}{manifesto['fotos']:>10}{fotos_restauradas:>12}   {'ok' if ok_fotos else 'DIFERENTE'}")

    if not tudo_certo:
        print("\nA restauração NÃO bateu com o backup. Veja as linhas marcadas como DIFERENTE.")
        return 1

    print("\nRestauração conferida: tudo voltou.")
    print("Para rodar a API em cima dela (PowerShell):")
    print(f'    $env:DB_NAME="{destino_db}"')
    print(f'    $env:UPLOADS_DIR="{uploads_destino}"')
    print("    python -m uvicorn app.main:app")
    return 0


if __name__ == "__main__":
    sys.exit(main())
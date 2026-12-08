"""Testes do item 6: avisos ao cidadão quando o status da ocorrência muda.

Como rodar (dentro da pasta api):
    python -m pytest tests/test_avisos_status.py -v

Nome do arquivo: precisa vir ANTES de test_contrato_dia1.py na ordem alfabética (veja o aviso
no conftest.py sobre o pool de conexões).
"""
from uuid import uuid4

import pytest

from app.seguranca import gerar_hash_senha

SENHA = "Senha#12345"
CIDADE_UM = (-23.72, -23.62, -46.51, -46.41)    # lat_min, lat_max, lon_min, lon_max
CIDADE_DOIS = (-23.57, -23.53, -46.65, -46.61)


def _poligono(lat_min, lat_max, lon_min, lon_max) -> str:
    return (
        f"SRID=4326;MULTIPOLYGON((({lon_min} {lat_min},{lon_max} {lat_min},{lon_max} {lat_max},"
        f"{lon_min} {lat_max},{lon_min} {lat_min})))"
    )


_contador_pontos = 0


def _proximo_ponto() -> tuple[float, float]:
    """Cada ocorrência usa um ponto ~110 m distante da anterior (evita a regra de duplicada)."""
    global _contador_pontos
    _contador_pontos += 1
    return round(-23.650 - _contador_pontos * 0.001, 6), -46.460


def _telefone() -> str:
    return f"119{uuid4().int % 10**8:08d}"


@pytest.fixture(scope="module")
def mundo(admin_conn, client_api):
    """2 cidades e 1 gestor em cada uma. Os cidadãos são criados em cada teste."""
    c = admin_conn
    c.execute("TRUNCATE limites_requisicoes_ip")
    c.execute(
        "TRUNCATE notificacoes, ocorrencia_midias, midias, deteccoes_ia, historico_status, "
        "sinalizacoes, ocorrencias, usuarios, areas_atendimento RESTART IDENTITY CASCADE"
    )
    area1 = c.execute(
        "INSERT INTO areas_atendimento (nome, codigo_ibge, geometria) VALUES ('Cidade Um', '9999991', %s) "
        "RETURNING id_area", (_poligono(*CIDADE_UM),)).fetchone()[0]
    area2 = c.execute(
        "INSERT INTO areas_atendimento (nome, codigo_ibge, geometria) VALUES ('Cidade Dois', '9999992', %s) "
        "RETURNING id_area", (_poligono(*CIDADE_DOIS),)).fetchone()[0]

    for nome, area in (("gestor1", area1), ("gestor2", area2)):
        c.execute(
            """INSERT INTO usuarios (nome, email, telefone, hash_senha, papel, status_conta,
                                     email_verificado, id_area_gestao)
               VALUES (%s, %s, %s, %s, 'gestor', 'ativa', true, %s)""",
            (nome, f"{nome}@teste.com", _telefone(), gerar_hash_senha(SENHA), area),
        )

    tokens = {}
    for nome in ("gestor1", "gestor2"):
        r = client_api.post("/auth/login", data={"username": f"{nome}@teste.com", "password": SENHA})
        assert r.status_code == 200, r.text
        tokens[nome] = {"Authorization": f"Bearer {r.json()['access_token']}"}

    yield {"client": client_api, "tokens": tokens}

    c.execute("TRUNCATE limites_requisicoes_ip")
    c.execute(
        "TRUNCATE notificacoes, ocorrencia_midias, midias, deteccoes_ia, historico_status, "
        "sinalizacoes, ocorrencias, usuarios, areas_atendimento RESTART IDENTITY CASCADE"
    )


def H(mundo, nome):
    return mundo["tokens"][nome]


def _cidadao_novo(mundo, admin_conn) -> dict:
    """Cria um cidadão só para o teste e devolve o cabeçalho de login dele."""
    email = f"cid-{uuid4().hex[:10]}@teste.com"
    admin_conn.execute(
        """INSERT INTO usuarios (nome, email, telefone, hash_senha, status_conta, email_verificado)
           VALUES ('Cidadao Teste', %s, %s, %s, 'ativa', true)""",
        (email, _telefone(), gerar_hash_senha(SENHA)),
    )
    admin_conn.execute("TRUNCATE limites_requisicoes_ip")  # evita bater no limite de logins por IP
    r = mundo["client"].post("/auth/login", data={"username": email, "password": SENHA})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _registrar(mundo, cidadao, tipo="acessibilidade", categoria="piso_tatil") -> int:
    lat, lon = _proximo_ponto()
    r = mundo["client"].post(
        "/ocorrencias",
        json={"tipo": tipo, "categoria": categoria, "latitude": lat, "longitude": lon},
        headers=cidadao,
    )
    assert r.status_code == 201, r.text
    return r.json()["id_ocorrencia"]


def _mudar_status(mundo, id_oc, status, gestor="gestor1", **extra):
    return mundo["client"].post(
        f"/gestao/ocorrencias/{id_oc}/status",
        json={"status": status, **extra},
        headers=H(mundo, gestor),
    )


def _avisos(mundo, cidadao, **params) -> dict:
    r = mundo["client"].get("/notificacoes", params=params, headers=cidadao)
    assert r.status_code == 200, r.text
    return r.json()


def _em_triagem(mundo, admin_conn, cidadao) -> int:
    """Cria uma ocorrência e a deixa na fila de triagem da IA."""
    id_oc = _registrar(mundo, cidadao, tipo="buraco", categoria=None)
    admin_conn.execute(
        "UPDATE ocorrencias SET situacao_ia = 'triagem', triagem_decisao = NULL WHERE id_ocorrencia = %s",
        (id_oc,),
    )
    return id_oc


# ------------------------------------------------------------------ quando o aviso é criado
def test_resolver_avisa_quem_registrou(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    id_oc = _registrar(mundo, ana)

    assert _mudar_status(mundo, id_oc, "resolvida").status_code == 200

    pagina = _avisos(mundo, ana)
    assert pagina["total"] == 1
    assert pagina["nao_lidas"] == 1
    aviso = pagina["itens"][0]
    assert aviso["id_ocorrencia"] == id_oc
    assert aviso["status_anterior"] == "aberta"
    assert aviso["status_novo"] == "resolvida"
    assert "resolvida" in aviso["mensagem"]
    assert aviso["lida_em"] is None


def test_descartar_avisa_com_o_motivo(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    id_oc = _registrar(mundo, ana)

    r = _mudar_status(mundo, id_oc, "descartada", justificativa="Foto não mostra o problema")
    assert r.status_code == 200, r.text

    aviso = _avisos(mundo, ana)["itens"][0]
    assert aviso["status_novo"] == "descartada"
    assert "Foto não mostra o problema" in aviso["mensagem"]


def test_reabrir_gera_outro_aviso_e_o_mais_novo_vem_primeiro(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    id_oc = _registrar(mundo, ana)

    assert _mudar_status(mundo, id_oc, "resolvida").status_code == 200
    assert _mudar_status(mundo, id_oc, "aberta").status_code == 200

    pagina = _avisos(mundo, ana)
    assert pagina["total"] == 2
    assert pagina["itens"][0]["status_novo"] == "aberta"       # o mais novo primeiro
    assert pagina["itens"][1]["status_novo"] == "resolvida"


def test_triagem_recusada_avisa_o_cidadao(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    id_oc = _em_triagem(mundo, admin_conn, ana)

    r = mundo["client"].post(
        f"/gestao/ocorrencias/{id_oc}/triagem",
        json={"decisao": "recusada", "motivo": "A foto não mostra um buraco"},
        headers=H(mundo, "gestor1"),
    )
    assert r.status_code == 200, r.text

    aviso = _avisos(mundo, ana)["itens"][0]
    assert aviso["status_novo"] == "descartada"
    assert "A foto não mostra um buraco" in aviso["mensagem"]


def test_triagem_aprovada_nao_avisa_porque_o_status_nao_mudou(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    id_oc = _em_triagem(mundo, admin_conn, ana)

    r = mundo["client"].post(
        f"/gestao/ocorrencias/{id_oc}/triagem", json={"decisao": "aprovada"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 200, r.text

    assert _avisos(mundo, ana)["total"] == 0


def test_mudanca_recusada_nao_gera_aviso(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    id_oc = _registrar(mundo, ana)

    assert _mudar_status(mundo, id_oc, "aberta").status_code == 409                 # já estava aberta
    assert _mudar_status(mundo, id_oc, "resolvida", gestor="gestor2").status_code == 403   # outra cidade
    assert _mudar_status(mundo, id_oc, "descartada").status_code == 422             # sem justificativa

    assert _avisos(mundo, ana)["total"] == 0


# ------------------------------------------------------------------ quem pode ver
def test_cada_pessoa_ve_so_os_proprios_avisos(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    bia = _cidadao_novo(mundo, admin_conn)
    id_oc = _registrar(mundo, ana)
    assert _mudar_status(mundo, id_oc, "resolvida").status_code == 200

    assert _avisos(mundo, ana)["total"] == 1
    assert _avisos(mundo, bia)["total"] == 0


def test_listar_avisos_sem_login_da_401(mundo):
    assert mundo["client"].get("/notificacoes").status_code == 401


# ------------------------------------------------------------------ marcar como lido
def test_marcar_como_lida(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    id_oc = _registrar(mundo, ana)
    assert _mudar_status(mundo, id_oc, "resolvida").status_code == 200
    id_aviso = _avisos(mundo, ana)["itens"][0]["id_notificacao"]

    r = mundo["client"].post(f"/notificacoes/{id_aviso}/lida", headers=ana)
    assert r.status_code == 200, r.text
    primeira_leitura = r.json()["lida_em"]
    assert primeira_leitura is not None

    pagina = _avisos(mundo, ana)
    assert pagina["nao_lidas"] == 0
    assert _avisos(mundo, ana, apenas_nao_lidas=True)["total"] == 0

    # Repetir não muda a data da primeira leitura
    r = mundo["client"].post(f"/notificacoes/{id_aviso}/lida", headers=ana)
    assert r.status_code == 200
    assert r.json()["lida_em"] == primeira_leitura


def test_nao_marca_como_lido_o_aviso_de_outra_pessoa(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    bia = _cidadao_novo(mundo, admin_conn)
    id_oc = _registrar(mundo, ana)
    assert _mudar_status(mundo, id_oc, "resolvida").status_code == 200
    id_aviso = _avisos(mundo, ana)["itens"][0]["id_notificacao"]

    r = mundo["client"].post(f"/notificacoes/{id_aviso}/lida", headers=bia)
    assert r.status_code == 404
    assert _avisos(mundo, ana)["nao_lidas"] == 1   # o da Ana continua não lido


def test_marcar_aviso_que_nao_existe_da_404(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    assert mundo["client"].post("/notificacoes/99999999/lida", headers=ana).status_code == 404


def test_marcar_todas_como_lidas(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    for _ in range(2):
        assert _mudar_status(mundo, _registrar(mundo, ana), "resolvida").status_code == 200
    assert _avisos(mundo, ana)["nao_lidas"] == 2

    r = mundo["client"].post("/notificacoes/lidas", headers=ana)
    assert r.status_code == 200, r.text
    assert r.json() == {"marcadas": 2}
    assert _avisos(mundo, ana)["nao_lidas"] == 0

    # Chamar de novo não tem mais o que marcar
    assert mundo["client"].post("/notificacoes/lidas", headers=ana).json() == {"marcadas": 0}


# ------------------------------------------------------------------ listas
def test_paginacao_dos_avisos(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    for _ in range(3):
        assert _mudar_status(mundo, _registrar(mundo, ana), "resolvida").status_code == 200

    p1 = _avisos(mundo, ana, limite=2)
    assert p1["total"] == 3
    assert len(p1["itens"]) == 2

    p2 = _avisos(mundo, ana, limite=2, deslocamento=2)
    assert p2["total"] == 3
    assert len(p2["itens"]) == 1

    ids = [i["id_notificacao"] for i in p1["itens"]] + [i["id_notificacao"] for i in p2["itens"]]
    assert ids == sorted(ids, reverse=True)   # do mais novo para o mais antigo


def test_filtro_apenas_nao_lidas(mundo, admin_conn):
    ana = _cidadao_novo(mundo, admin_conn)
    for _ in range(2):
        assert _mudar_status(mundo, _registrar(mundo, ana), "resolvida").status_code == 200
    itens = _avisos(mundo, ana)["itens"]
    mundo["client"].post(f"/notificacoes/{itens[0]['id_notificacao']}/lida", headers=ana)

    so_pendentes = _avisos(mundo, ana, apenas_nao_lidas=True)
    assert so_pendentes["total"] == 1
    assert so_pendentes["itens"][0]["id_notificacao"] == itens[1]["id_notificacao"]
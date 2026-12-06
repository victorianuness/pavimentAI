"""Testes do fluxo principal da API (item 3 do Nível 1).

Cobre, de ponta a ponta e usando o banco de teste de verdade:
  1. Autenticação: cadastro, confirmação de e-mail, login e bloqueio por senhas erradas.
  2. Criação de ocorrências: cidadão logado, sem login, fora da cidade, duplicada.
  3. Triagem: gestor aprova ou recusa; cidadão e gestor de outra cidade não podem.
  4. Mudança de status: resolver, descartar, reabrir e as regras de cada caso.

Como rodar (dentro da pasta api):
    python -m pytest tests/test_ciclo_ocorrencia.py -v
    python -m pytest tests --cov=app --cov-report=term-missing      (mede a cobertura)

Sobre o nome do arquivo: ele precisa ficar ANTES de test_contrato_dia1.py na ordem alfabética.
Aquele arquivo fecha o pool de conexões da API ao terminar (veja o aviso no conftest.py), e este
usa o `client_api` compartilhado. Por isso não renomeie para algo que venha depois de "test_co...".
"""
from uuid import uuid4

import pytest

from app.config import settings
from app.seguranca import gerar_hash_senha, hash_codigo

SENHA = "Senha#12345"

# Cidade de mentira (retângulo em graus), a mesma ideia do test_contrato_dia1.py
CIDADE_UM = (-23.72, -23.62, -46.51, -46.41)    # lat_min, lat_max, lon_min, lon_max
CIDADE_DOIS = (-23.57, -23.53, -46.65, -46.61)


def _poligono(lat_min, lat_max, lon_min, lon_max) -> str:
    return (
        f"SRID=4326;MULTIPOLYGON((({lon_min} {lat_min},{lon_max} {lat_min},{lon_max} {lat_max},"
        f"{lon_min} {lat_max},{lon_min} {lat_min})))"
    )


# Cada ocorrência nova usa um ponto diferente (a ~110 m do anterior), para a regra de
# "duplicada" (raio de 15 m) não atrapalhar os testes que não são sobre duplicidade.
_contador_pontos = 0


def _proximo_ponto() -> tuple[float, float]:
    global _contador_pontos
    _contador_pontos += 1
    return round(-23.650 - _contador_pontos * 0.001, 6), -46.460


def _telefone() -> str:
    return f"119{uuid4().int % 10**8:08d}"


# ----------------------------------------------------------------------------- preparação
@pytest.fixture(scope="module")
def mundo(admin_conn, client_api):
    """Cria 2 cidades e os usuários de cada papel, e já deixa todos logados."""
    c = admin_conn
    limite_original = settings.limite_ocorrencias_hora
    settings.limite_ocorrencias_hora = 1000
    c.execute("TRUNCATE limites_requisicoes_ip")  # zera o limite de login/cadastro por IP
    c.execute(
        "TRUNCATE ocorrencia_midias, midias, deteccoes_ia, historico_status, sinalizacoes, "
        "ocorrencias, usuarios, areas_atendimento RESTART IDENTITY CASCADE"
    )
    area1 = c.execute(
        "INSERT INTO areas_atendimento (nome, codigo_ibge, geometria) VALUES ('Cidade Um', '9999991', %s) "
        "RETURNING id_area", (_poligono(*CIDADE_UM),)).fetchone()[0]
    area2 = c.execute(
        "INSERT INTO areas_atendimento (nome, codigo_ibge, geometria) VALUES ('Cidade Dois', '9999992', %s) "
        "RETURNING id_area", (_poligono(*CIDADE_DOIS),)).fetchone()[0]

    def usuario(nome, papel, id_area_gestao=None):
        c.execute(
            """INSERT INTO usuarios (nome, email, telefone, hash_senha, papel, status_conta,
                                     email_verificado, id_area_gestao)
               VALUES (%s, %s, %s, %s, %s, 'ativa', true, %s)""",
            (nome, f"{nome}@teste.com", _telefone(), gerar_hash_senha(SENHA), papel, id_area_gestao),
        )

    usuario("ana", "cidadao")
    usuario("gestor1", "gestor", area1)
    usuario("gestor2", "gestor", area2)

    tokens = {}
    for nome in ("ana", "gestor1", "gestor2"):
        r = client_api.post("/auth/login", data={"username": f"{nome}@teste.com", "password": SENHA})
        assert r.status_code == 200, r.text
        tokens[nome] = {"Authorization": f"Bearer {r.json()['access_token']}"}

    yield {"client": client_api, "tokens": tokens, "area1": area1, "area2": area2}
    settings.limite_ocorrencias_hora = limite_original

    # Deixa o banco limpo para os próximos arquivos de teste
    c.execute("TRUNCATE limites_requisicoes_ip")
    c.execute(
        "TRUNCATE ocorrencia_midias, midias, deteccoes_ia, historico_status, sinalizacoes, "
        "ocorrencias, usuarios, areas_atendimento RESTART IDENTITY CASCADE"
    )


def H(mundo, nome):
    """Cabeçalho de autenticação do usuário (ana, gestor1 ou gestor2)."""
    return mundo["tokens"][nome]


def _criar_ocorrencia(
    mundo, dono="ana", tipo="acessibilidade", categoria="piso_tatil", descricao=None
) -> int:
    """Registra uma ocorrência em Cidade Um, num ponto exclusivo, e devolve o id."""
    lat, lon = _proximo_ponto()
    r = mundo["client"].post(
        "/ocorrencias",
        json={
            "tipo": tipo,
            "categoria": categoria,
            "descricao": descricao,
            "latitude": lat,
            "longitude": lon,
        },
        headers=H(mundo, dono),
    )
    assert r.status_code == 201, r.text
    return r.json()["id_ocorrencia"]


def _ocorrencia_aguardando_triagem(mundo, admin_conn) -> int:
    """Cria uma ocorrência e a deixa na fila de triagem (IA ficou na dúvida)."""
    id_oc = _criar_ocorrencia(mundo, tipo="buraco", categoria=None)
    admin_conn.execute(
        "UPDATE ocorrencias SET situacao_ia = 'triagem', triagem_decisao = NULL WHERE id_ocorrencia = %s",
        (id_oc,),
    )
    return id_oc


def _usuario_ativo(admin_conn) -> str:
    """Cria um usuário só para um teste (para não misturar o bloqueio de login com os outros)."""
    email = f"avulso-{uuid4().hex[:10]}@teste.com"
    admin_conn.execute(
        """INSERT INTO usuarios (nome, email, telefone, hash_senha, status_conta, email_verificado)
           VALUES ('Usuario Avulso', %s, %s, %s, 'ativa', true)""",
        (email, _telefone(), gerar_hash_senha(SENHA)),
    )
    return email


# ============================================================================ 1. AUTENTICAÇÃO
def test_cadastro_confirmacao_de_email_e_login(mundo, admin_conn):
    client = mundo["client"]
    email = f"novo-{uuid4().hex[:10]}@teste.com"

    r = client.post("/auth/cadastro", json={
        "nome": "Maria Teste", "email": email, "telefone": _telefone(), "senha": SENHA})
    assert r.status_code == 201, r.text

    # Conta criada, mas ainda pendente: não entra antes de confirmar o e-mail
    r = client.post("/auth/login", data={"username": email, "password": SENHA})
    assert r.status_code == 403

    # O código de verdade foi por e-mail e só existe como hash no banco; aqui trocamos por um conhecido
    id_usuario = admin_conn.execute("SELECT id_usuario FROM usuarios WHERE email = %s", (email,)).fetchone()[0]
    admin_conn.execute(
        "UPDATE verificacoes_contato SET token_hash = %s "
        "WHERE id_usuario = %s AND canal = 'email' AND usado_em IS NULL",
        (hash_codigo(id_usuario, "123456"), id_usuario),
    )

    # Código errado é recusado
    r = client.post("/auth/verificar-email", json={"email": email, "codigo": "654321"})
    assert r.status_code == 400

    # Código certo ativa a conta, e aí o login funciona
    r = client.post("/auth/verificar-email", json={"email": email, "codigo": "123456"})
    assert r.status_code == 200, r.text
    r = client.post("/auth/login", data={"username": email, "password": SENHA})
    assert r.status_code == 200, r.text
    assert r.json()["access_token"]


def test_cadastro_com_email_repetido_da_409(mundo):
    client = mundo["client"]
    email = f"repetido-{uuid4().hex[:10]}@teste.com"
    dados = {"nome": "Primeira Pessoa", "email": email, "telefone": _telefone(), "senha": SENHA}
    assert client.post("/auth/cadastro", json=dados).status_code == 201

    dados["telefone"] = _telefone()  # telefone diferente: o que repete é só o e-mail
    r = client.post("/auth/cadastro", json=dados)
    assert r.status_code == 409


@pytest.mark.parametrize("campo, valor", [
    ("senha", "123"),                 # senha curta demais (mínimo de 8)
    ("telefone", "12345"),            # telefone sem DDD
    ("email", "isso-nao-e-email"),    # e-mail inválido
    ("nome", "A"),                    # nome curto demais
])
def test_cadastro_com_dados_invalidos_da_422(mundo, campo, valor):
    dados = {"nome": "Pessoa Valida", "email": f"v-{uuid4().hex[:8]}@teste.com",
             "telefone": _telefone(), "senha": SENHA}
    dados[campo] = valor
    r = mundo["client"].post("/auth/cadastro", json=dados)
    assert r.status_code == 422


def test_login_correto_devolve_os_dois_tokens(mundo):
    r = mundo["client"].post("/auth/login", data={"username": "ana@teste.com", "password": SENHA})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["access_token"] and corpo["refresh_token"]


def test_login_com_senha_errada_da_401(mundo, admin_conn):
    email = _usuario_ativo(admin_conn)
    r = mundo["client"].post("/auth/login", data={"username": email, "password": "SenhaErrada#1"})
    assert r.status_code == 401


def test_login_com_email_que_nao_existe_da_401(mundo):
    r = mundo["client"].post("/auth/login", data={"username": "ninguem@teste.com", "password": SENHA})
    assert r.status_code == 401


def test_varias_senhas_erradas_bloqueiam_ate_a_senha_certa(mundo, admin_conn):
    admin_conn.execute("TRUNCATE limites_requisicoes_ip")  # este teste faz muitos logins seguidos
    client = mundo["client"]
    email = _usuario_ativo(admin_conn)

    for _ in range(settings.max_falhas_login):
        assert client.post("/auth/login", data={"username": email, "password": "Errada#123"}).status_code == 401

    # Depois do limite, nem a senha certa entra (429 = tentativas demais)
    r = client.post("/auth/login", data={"username": email, "password": SENHA})
    assert r.status_code == 429


def test_rota_protegida_sem_token_da_401(mundo):
    assert mundo["client"].get("/auth/eu").status_code == 401


def test_token_valido_acessa_rota_protegida(mundo):
    r = mundo["client"].get("/auth/eu", headers=H(mundo, "ana"))
    assert r.status_code == 200
    assert r.json()["email"] == "ana@teste.com"


# ============================================================================ 2. CRIAR OCORRÊNCIA
def test_cidadao_cria_ocorrencia_na_sua_cidade(mundo):
    lat, lon = _proximo_ponto()
    r = mundo["client"].post(
        "/ocorrencias",
        json={"tipo": "acessibilidade", "categoria": "piso_tatil", "descricao": "Piso tátil quebrado",
              "latitude": lat, "longitude": lon},
        headers=H(mundo, "ana"),
    )
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["status"] == "aberta"
    assert corpo["tipo"] == "acessibilidade"
    assert corpo["id_area"] == mundo["area1"]  # caiu na cidade certa, pelas coordenadas


def test_criar_ocorrencia_sem_login_da_401(mundo):
    lat, lon = _proximo_ponto()
    r = mundo["client"].post("/ocorrencias", json={"tipo": "acessibilidade", "latitude": lat, "longitude": lon})
    assert r.status_code == 401


def test_criar_ocorrencia_fora_da_area_de_atendimento_da_422(mundo):
    r = mundo["client"].post(
        "/ocorrencias",
        json={"tipo": "acessibilidade", "categoria": "piso_tatil", "latitude": -10.0, "longitude": -50.0},
        headers=H(mundo, "ana"),
    )
    assert r.status_code == 422


def test_criar_ocorrencia_com_tipo_inexistente_e_recusada(mundo):
    lat, lon = _proximo_ponto()
    r = mundo["client"].post(
        "/ocorrencias",
        json={"tipo": "tipo_que_nao_existe", "latitude": lat, "longitude": lon},
        headers=H(mundo, "ana"),
    )
    assert r.status_code in (400, 404, 422)


def test_ocorrencia_duplicada_por_perto_da_409_e_criar_mesmo_assim_permite(mundo):
    client = mundo["client"]
    lat, lon = _proximo_ponto()
    dados = {"tipo": "acessibilidade", "categoria": "travessia", "latitude": lat, "longitude": lon}

    assert client.post("/ocorrencias", json=dados, headers=H(mundo, "ana")).status_code == 201

    # Mesmo tipo, mesma categoria e mesmo ponto: a API avisa que já existe uma igual
    assert client.post("/ocorrencias", json=dados, headers=H(mundo, "ana")).status_code == 409

    # Com criar_mesmo_assim, registra
    r = client.post("/ocorrencias", json={**dados, "criar_mesmo_assim": True}, headers=H(mundo, "ana"))
    assert r.status_code == 201


# ============================================================================ 3. TRIAGEM
def test_gestor_aprova_triagem(mundo, admin_conn):
    id_oc = _ocorrencia_aguardando_triagem(mundo, admin_conn)

    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/triagem",
                             json={"decisao": "aprovada"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 200, r.text

    decisao, status = admin_conn.execute(
        "SELECT triagem_decisao, status FROM ocorrencias WHERE id_ocorrencia = %s", (id_oc,)).fetchone()
    assert decisao == "aprovada"
    assert status == "aberta"  # aprovada continua aberta e vai para o mapa


def test_gestor_recusa_triagem_com_motivo(mundo, admin_conn):
    id_oc = _ocorrencia_aguardando_triagem(mundo, admin_conn)

    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/triagem",
                             json={"decisao": "recusada", "motivo": "A foto não mostra um buraco"},
                             headers=H(mundo, "gestor1"))
    assert r.status_code == 200, r.text

    decisao, status = admin_conn.execute(
        "SELECT triagem_decisao, status FROM ocorrencias WHERE id_ocorrencia = %s", (id_oc,)).fetchone()
    assert decisao == "recusada"
    assert status == "descartada"


def test_recusar_triagem_sem_motivo_da_422(mundo, admin_conn):
    id_oc = _ocorrencia_aguardando_triagem(mundo, admin_conn)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/triagem",
                             json={"decisao": "recusada"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 422


def test_triagem_com_decisao_invalida_da_422(mundo, admin_conn):
    id_oc = _ocorrencia_aguardando_triagem(mundo, admin_conn)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/triagem",
                             json={"decisao": "talvez"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 422


def test_cidadao_nao_faz_triagem(mundo, admin_conn):
    id_oc = _ocorrencia_aguardando_triagem(mundo, admin_conn)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/triagem",
                             json={"decisao": "aprovada"}, headers=H(mundo, "ana"))
    assert r.status_code == 403


def test_gestor_de_outra_cidade_nao_faz_triagem(mundo, admin_conn):
    id_oc = _ocorrencia_aguardando_triagem(mundo, admin_conn)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/triagem",
                             json={"decisao": "aprovada"}, headers=H(mundo, "gestor2"))
    assert r.status_code == 403

    # E nada mudou no banco
    decisao = admin_conn.execute(
        "SELECT triagem_decisao FROM ocorrencias WHERE id_ocorrencia = %s", (id_oc,)).fetchone()[0]
    assert decisao is None


def test_triagem_so_vale_uma_vez(mundo, admin_conn):
    id_oc = _ocorrencia_aguardando_triagem(mundo, admin_conn)
    url = f"/gestao/ocorrencias/{id_oc}/triagem"
    assert mundo["client"].post(url, json={"decisao": "aprovada"}, headers=H(mundo, "gestor1")).status_code == 200
    assert mundo["client"].post(url, json={"decisao": "aprovada"}, headers=H(mundo, "gestor1")).status_code == 409


def test_triagem_de_ocorrencia_que_nao_esta_na_fila_da_409(mundo):
    id_oc = _criar_ocorrencia(mundo)  # acessibilidade: não passa pela triagem da IA
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/triagem",
                             json={"decisao": "aprovada"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 409


def test_triagem_de_ocorrencia_inexistente_da_404(mundo):
    r = mundo["client"].post("/gestao/ocorrencias/99999999/triagem",
                             json={"decisao": "aprovada"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 404


# ============================================================================ 4. MUDANÇA DE STATUS
def test_gestor_resolve_ocorrencia_e_o_historico_registra(mundo, admin_conn):
    id_oc = _criar_ocorrencia(mundo)

    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status",
                             json={"status": "resolvida"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "resolvida"

    # O histórico tem 2 linhas: a abertura (feita ao criar) e a mudança para resolvida
    n = admin_conn.execute("SELECT count(*) FROM historico_status WHERE id_ocorrencia = %s", (id_oc,)).fetchone()[0]
    assert n == 2


def test_gestor_descarta_com_justificativa(mundo):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status",
                             json={"status": "descartada", "justificativa": "Foto não mostra o problema"},
                             headers=H(mundo, "gestor1"))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "descartada"


def test_descartar_sem_justificativa_da_422(mundo):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status",
                             json={"status": "descartada"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 422


def test_marcar_duplicada_sem_informar_a_principal_da_422(mundo):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status",
                             json={"status": "duplicada"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 422


def test_status_invalido_da_422(mundo):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status",
                             json={"status": "inventado"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 422


def test_mudar_para_o_status_que_ja_tem_da_409(mundo):
    id_oc = _criar_ocorrencia(mundo)  # nasce aberta
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status",
                             json={"status": "aberta"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 409


def test_para_mudar_de_status_primeiro_precisa_reabrir(mundo):
    client = mundo["client"]
    id_oc = _criar_ocorrencia(mundo)
    url = f"/gestao/ocorrencias/{id_oc}/status"
    gestor = H(mundo, "gestor1")

    assert client.post(url, json={"status": "resolvida"}, headers=gestor).status_code == 200

    # resolvida -> descartada direto não pode
    r = client.post(url, json={"status": "descartada", "justificativa": "Foi um engano"}, headers=gestor)
    assert r.status_code == 409

    # reabrindo antes, aí pode
    assert client.post(url, json={"status": "aberta"}, headers=gestor).status_code == 200
    r = client.post(url, json={"status": "descartada", "justificativa": "Foi um engano"}, headers=gestor)
    assert r.status_code == 200


def test_cidadao_nao_muda_status(mundo):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status",
                             json={"status": "resolvida"}, headers=H(mundo, "ana"))
    assert r.status_code == 403


def test_gestor_de_outra_cidade_nao_muda_status(mundo, admin_conn):
    id_oc = _criar_ocorrencia(mundo)  # é de Cidade Um; gestor2 cuida de Cidade Dois
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status",
                             json={"status": "resolvida"}, headers=H(mundo, "gestor2"))
    assert r.status_code == 403

    status = admin_conn.execute("SELECT status FROM ocorrencias WHERE id_ocorrencia = %s", (id_oc,)).fetchone()[0]
    assert status == "aberta"


def test_mudar_status_sem_login_da_401(mundo):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].post(f"/gestao/ocorrencias/{id_oc}/status", json={"status": "resolvida"})
    assert r.status_code == 401


def test_mudar_status_de_ocorrencia_inexistente_da_404(mundo):
    r = mundo["client"].post("/gestao/ocorrencias/99999999/status",
                             json={"status": "resolvida"}, headers=H(mundo, "gestor1"))
    assert r.status_code == 404


def test_fila_de_gestao_inclui_autor_descricao_e_local(mundo):
    id_oc = _criar_ocorrencia(mundo, descricao="Buraco perto da faixa de pedestres")
    r = mundo["client"].get(
        "/gestao/ocorrencias?status=todas",
        headers=H(mundo, "gestor1"),
    )
    assert r.status_code == 200, r.text
    ocorrencia = next(o for o in r.json()["itens"] if o["id_ocorrencia"] == id_oc)
    assert ocorrencia["criador_nome"] == "ana"
    assert ocorrencia["descricao"] == "Buraco perto da faixa de pedestres"
    assert ocorrencia["latitude"] != 0
    assert ocorrencia["longitude"] != 0


def test_gestao_edita_descricao_com_put(mundo):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].put(
        f"/gestao/ocorrencias/{id_oc}",
        json={"descricao": "  Reparo necessário na faixa da direita  "},
        headers=H(mundo, "gestor1"),
    )
    assert r.status_code == 200, r.text
    assert r.json()["descricao"] == "Reparo necessário na faixa da direita"

    detalhe = mundo["client"].get(
        f"/gestao/ocorrencias/{id_oc}",
        headers=H(mundo, "gestor1"),
    )
    assert detalhe.json()["descricao"] == "Reparo necessário na faixa da direita"


def test_gestor_de_outra_cidade_nao_edita_ocorrencia(mundo):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].put(
        f"/gestao/ocorrencias/{id_oc}",
        json={"descricao": "Alteração não autorizada"},
        headers=H(mundo, "gestor2"),
    )
    assert r.status_code == 403


def test_delete_cancela_sem_apagar_ocorrencia_ou_historico(mundo, admin_conn):
    id_oc = _criar_ocorrencia(mundo)
    r = mundo["client"].delete(
        f"/gestao/ocorrencias/{id_oc}",
        headers=H(mundo, "gestor1"),
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "descartada"

    preservada = admin_conn.execute(
        "SELECT status FROM ocorrencias WHERE id_ocorrencia = %s",
        (id_oc,),
    ).fetchone()
    historico = admin_conn.execute(
        "SELECT status_novo, justificativa FROM historico_status WHERE id_ocorrencia = %s "
        "ORDER BY id_historico DESC LIMIT 1",
        (id_oc,),
    ).fetchone()
    assert preservada["status"] == "descartada"
    assert historico["status_novo"] == "descartada"
    assert historico["justificativa"] == "Cancelada pela gestão"

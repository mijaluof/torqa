import base64
import hashlib
import urllib.parse

import pytest

import cofre
import db
import estoque
import mercado_livre
import vendas


@pytest.fixture(autouse=True)
def _limpar_pkce():
    mercado_livre._PKCE_PENDENTE.clear()
    yield
    mercado_livre._PKCE_PENDENTE.clear()


class FakeForm:
    """Substitui o POST do /oauth/token: registra os campos e devolve fixo."""

    def __init__(self, status=200, dados=None):
        self.chamadas = []
        self.status = status
        self.dados = dados if dados is not None else {
            'access_token': 'tok', 'refresh_token': 'ref',
            'expires_in': 21600, 'user_id': '999',
        }

    def __call__(self, url, campos):
        self.chamadas.append({'url': url, 'campos': dict(campos)})
        return self.status, self.dados


def _query(url):
    return {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}


class FakeHTTP:
    """Substitui o HTTP real: registra as chamadas e devolve pedidos fixos."""

    def __init__(self):
        self.chamadas = []
        self.pedidos = []

    def __call__(self, metodo, url, corpo=None, token=''):
        self.chamadas.append({'metodo': metodo, 'url': url, 'corpo': corpo, 'token': token})
        if '/orders/search' in url:
            return 200, {
                'results': self.pedidos,
                'paging': {'total': len(self.pedidos), 'offset': 0, 'limit': 50},
            }
        return 200, {}

    def puts(self):
        return [c for c in self.chamadas if c['metodo'] == 'PUT']


def _conectar(con, fake, monkeypatch):
    mercado_livre.salvar_app(con, '123456', 'segredo-app', 'https://exemplo.test/cb')
    mercado_livre._gravar_tokens(con, {
        'access_token': 'tok', 'refresh_token': 'ref',
        'expires_in': 21600, 'user_id': '999',
    })
    monkeypatch.setattr(mercado_livre, '_http', fake)


def _pedido(order_id, sku, qtd=1, preco=100.0, status='paid', item_id='MLB1234567890'):
    return {
        'id': order_id,
        'status': status,
        'date_created': '2026-12-01T10:00:00.000-03:00',
        'order_items': [{
            'quantity': qtd,
            'unit_price': preco,
            'item': {'id': item_id, 'seller_sku': sku},
        }],
    }


@pytest.fixture()
def ml(con, monkeypatch):
    fake = FakeHTTP()
    _conectar(con, fake, monkeypatch)
    return fake


def test_segredo_e_tokens_ficam_cifrados_e_auth_url(con):
    mercado_livre.salvar_app(con, '123456', 'segredo-app', 'https://exemplo.test/cb')
    linha = con.execute('SELECT * FROM ml_config WHERE id=1').fetchone()
    assert linha['client_secret_cifrado'] and 'segredo-app' not in linha['client_secret_cifrado']
    assert cofre.decifrar(linha['client_secret_cifrado']) == 'segredo-app'
    mercado_livre._gravar_tokens(con, {'access_token': 'tok', 'refresh_token': 'ref',
                                      'expires_in': 600, 'user_id': '999'})
    linha = con.execute('SELECT * FROM ml_config WHERE id=1').fetchone()
    assert 'tok' not in linha['access_token_cifrado']
    assert 'ref' not in linha['refresh_token_cifrado']
    url = mercado_livre.auth_url(con)
    assert url.startswith(mercado_livre.AUTH + '?')
    assert 'client_id=123456' in url and 'response_type=code' in url
    assert mercado_livre.status(con)['conectado'] is True


def test_venda_local_zera_estoque_e_pausa_anuncio(con, dados, ml):
    pid = dados['produto']
    estoque.entrada(con, pid, 1, 5000)
    mercado_livre.vincular_produto(con, pid, 'MLB1234567890')
    vendas.finalizar_venda(con, [{'produto_id': pid, 'qtd': 1}],
                           [{'forma': 'pix', 'valor': '100,00'}])
    assert db.saldo(con, pid) == 0

    r = mercado_livre.push_stock(con, pid)
    assert r['status'] == 'pausado'
    ultimo = ml.puts()[-1]
    assert ultimo['url'].endswith('/items/MLB1234567890')
    assert ultimo['corpo'] == {'status': 'paused'}
    assert con.execute('SELECT ml_status FROM produtos WHERE id=?', (pid,)).fetchone()[0] == 'pausado'


def test_estoque_volta_e_reativa_com_quantidade(con, dados, ml):
    pid = dados['produto']
    mercado_livre.vincular_produto(con, pid, 'MLB1234567890')
    estoque.entrada(con, pid, 3, 5000)
    r = mercado_livre.push_stock(con, pid)
    assert r['status'] == 'ativo'
    assert ml.puts()[-1]['corpo'] == {'status': 'active', 'available_quantity': 3}
    assert con.execute('SELECT ml_status FROM produtos WHERE id=?', (pid,)).fetchone()[0] == 'ativo'


def test_venda_ml_baixa_uma_vez_e_nao_duplica(con, dados, ml):
    pid = dados['produto']
    estoque.entrada(con, pid, 2, 5000)
    mercado_livre.vincular_produto(con, pid, 'MLB1234567890')
    ml.pedidos = [_pedido(2000001, 'P1')]

    r1 = mercado_livre.pull_orders(con)
    assert r1['importados'] == 1
    assert db.saldo(con, pid) == 1
    vendas_ml = con.execute("SELECT * FROM vendas WHERE canal='ml'").fetchall()
    assert len(vendas_ml) == 1
    assert vendas_ml[0]['venda_externa_id'] == '2000001'
    assert vendas_ml[0]['total_centavos'] == 10000
    assert con.execute('SELECT importado_em FROM ml_pedidos WHERE order_id=?',
                       ('2000001',)).fetchone()['importado_em']

    r2 = mercado_livre.pull_orders(con)
    assert r2['importados'] == 0
    assert db.saldo(con, pid) == 1
    assert con.execute("SELECT COUNT(*) AS n FROM vendas WHERE canal='ml'").fetchone()['n'] == 1


def test_pedido_sem_estoque_espera_e_importa_depois(con, dados, ml):
    pid = dados['produto']
    mercado_livre.vincular_produto(con, pid, 'MLB1234567890')
    ml.pedidos = [_pedido(2000002, 'P1')]

    r = mercado_livre.pull_orders(con)
    assert r['sem_estoque'] == 1
    assert con.execute("SELECT COUNT(*) AS n FROM vendas WHERE canal='ml'").fetchone()['n'] == 0
    assert con.execute('SELECT status FROM ml_pedidos WHERE order_id=?',
                       ('2000002',)).fetchone()['status'] == 'sem_estoque'

    estoque.entrada(con, pid, 1, 5000)
    r = mercado_livre.pull_orders(con)
    assert r['importados'] == 1
    assert db.saldo(con, pid) == 0
    assert con.execute("SELECT COUNT(*) AS n FROM vendas WHERE canal='ml'").fetchone()['n'] == 1


def test_sync_all_puxa_pedido_e_envia_estoque_sem_publicar(con, dados, ml):
    pid = dados['produto']
    estoque.entrada(con, pid, 5, 5000)
    mercado_livre.vincular_produto(con, pid, 'MLB1234567890')
    ml.pedidos = [_pedido(2000003, 'P1', qtd=2)]

    r = mercado_livre.sync_all(con)
    assert r['importados'] == 1
    assert r['estoque'] == 1
    assert db.saldo(con, pid) == 3
    assert ml.puts()[-1]['corpo'] == {'status': 'active', 'available_quantity': 3}
    # nenhum anúncio novo é criado: nada de POST /items
    assert not any(c['metodo'] == 'POST' for c in ml.chamadas)
    assert mercado_livre.status(con)['ultima_sync']


def test_vinculo_recusa_codigo_invalido_e_anuncio_duplicado(con, dados, ml):
    pid = dados['produto']
    with pytest.raises(ValueError):
        mercado_livre.vincular_produto(con, pid, 'ABC123')
    mercado_livre.vincular_produto(con, pid, 'MLB1234567890')
    con.execute(
        "INSERT INTO produtos (id, nome, sku, criado_em) VALUES ('p2', 'Outra peça', 'P2', ?)",
        (db.agora(),))
    with pytest.raises(ValueError):
        mercado_livre.vincular_produto(con, 'p2', 'MLB1234567890')


def test_sem_conexao_nao_chama_api(con, dados):
    with pytest.raises(mercado_livre.NaoConectado):
        mercado_livre.sync_all(con)


# --------------------------------------------------------------------------
# OAuth com PKCE (S256): a URL leva o desafio, a troca leva o verificador.
# --------------------------------------------------------------------------

def test_auth_url_gera_pkce_s256_e_state_sem_expor_verifier(con):
    mercado_livre.salvar_app(con, '123456', 'segredo-app', 'https://www.google.com/')
    url = mercado_livre.auth_url(con)
    q = _query(url)
    assert url.startswith(mercado_livre.AUTH + '?')
    assert q['response_type'] == 'code'
    assert q['client_id'] == '123456'
    assert q['redirect_uri'] == 'https://www.google.com/'
    assert q['code_challenge_method'] == 'S256'
    assert len(q['code_challenge']) == 43
    assert '=' not in q['code_challenge']
    assert len(q['state']) >= 32
    assert 'code_verifier' not in q and 'segredo-app' not in url

    verifier = mercado_livre._PKCE_PENDENTE['verifier']
    assert 43 <= len(verifier) <= 128
    assert verifier not in url
    esperado = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode('ascii')).digest()).decode('ascii').rstrip('=')
    assert q['code_challenge'] == esperado
    assert mercado_livre._PKCE_PENDENTE['state'] == q['state']

    # Cada "Gerar URL" cria um par novo; o anterior deixa de valer.
    q2 = _query(mercado_livre.auth_url(con))
    assert q2['code_challenge'] != q['code_challenge']
    assert q2['state'] != q['state']
    assert mercado_livre._PKCE_PENDENTE['verifier'] != verifier

    # Salvar o aplicativo de novo invalida a tentativa em andamento.
    mercado_livre.salvar_app(con, '123456', '', 'https://www.google.com/')
    assert mercado_livre._PKCE_PENDENTE == {}


def test_exchange_code_envia_code_verifier_e_limpa_tentativa(con, monkeypatch):
    mercado_livre.salvar_app(con, '123456', 'segredo-app', 'https://www.google.com/')
    q = _query(mercado_livre.auth_url(con))
    verifier = mercado_livre._PKCE_PENDENTE['verifier']
    fake = FakeForm()
    monkeypatch.setattr(mercado_livre, '_http_form', fake)

    retorno = f'https://www.google.com/?code=TG-teste-123&state={q["state"]}'
    dados = mercado_livre.exchange_code(con, retorno)
    assert dados['access_token'] == 'tok'
    assert len(fake.chamadas) == 1
    chamada = fake.chamadas[0]
    assert chamada['url'] == mercado_livre.API + '/oauth/token'
    assert chamada['campos'] == {
        'grant_type': 'authorization_code',
        'client_id': '123456',
        'client_secret': 'segredo-app',
        'code': 'TG-teste-123',
        'redirect_uri': 'https://www.google.com/',
        'code_verifier': verifier,
    }
    assert mercado_livre._PKCE_PENDENTE == {}
    assert mercado_livre.status(con)['conectado'] is True
    linha = con.execute('SELECT * FROM ml_config WHERE id=1').fetchone()
    assert cofre.decifrar(linha['access_token_cifrado']) == 'tok'
    assert cofre.decifrar(linha['refresh_token_cifrado']) == 'ref'
    assert linha['user_id'] == '999'

    # Repetir o mesmo retorno não chama o ML de novo: a tentativa já foi consumida.
    with pytest.raises(mercado_livre.ErroML, match='gere a URL'):
        mercado_livre.exchange_code(con, retorno)
    assert len(fake.chamadas) == 1


def test_exchange_code_aceita_code_puro_e_bloqueia_state_de_outra_tentativa(con, monkeypatch):
    mercado_livre.salvar_app(con, '123456', 'segredo-app', 'https://www.google.com/')
    fake = FakeForm()
    monkeypatch.setattr(mercado_livre, '_http_form', fake)

    # Sem "Gerar URL" não existe verificador PKCE para esta tentativa.
    with pytest.raises(mercado_livre.ErroML, match='gere a URL'):
        mercado_livre.exchange_code(con, 'TG-sem-url')
    assert fake.chamadas == []

    mercado_livre.auth_url(con)
    verifier = mercado_livre._PKCE_PENDENTE['verifier']
    with pytest.raises(mercado_livre.ErroML, match='outra tentativa'):
        mercado_livre.exchange_code(
            con, 'https://www.google.com/?code=TG-bom&state=state-de-outra-url')
    assert fake.chamadas == []

    # O verificador continua valendo para quem colou só o code, com espaços em volta.
    mercado_livre.exchange_code(con, '  TG-puro-456  ')
    assert len(fake.chamadas) == 1
    assert fake.chamadas[0]['campos']['code'] == 'TG-puro-456'
    assert fake.chamadas[0]['campos']['code_verifier'] == verifier


def test_exchange_code_falha_nao_grava_tokens_nem_vaza_segredo(con, monkeypatch):
    mercado_livre.salvar_app(con, '123456', 'segredo-app', 'https://www.google.com/')
    q = _query(mercado_livre.auth_url(con))
    verifier = mercado_livre._PKCE_PENDENTE['verifier']
    fake = FakeForm(400, {'error': 'invalid_grant', 'message': 'Error validating grant'})
    monkeypatch.setattr(mercado_livre, '_http_form', fake)

    retorno = f'https://www.google.com/?code=TG-codigo-secreto&state={q["state"]}'
    with pytest.raises(mercado_livre.ErroML) as erro:
        mercado_livre.exchange_code(con, retorno)
    texto = str(erro.value)
    assert '400' in texto and 'Error validating grant' in texto
    assert 'segredo-app' not in texto
    assert verifier not in texto
    assert 'TG-codigo-secreto' not in texto
    assert mercado_livre.status(con)['conectado'] is False
    # A tentativa continua de pé para o dono colar o código certo.
    assert mercado_livre._PKCE_PENDENTE.get('verifier') == verifier


@pytest.mark.parametrize('entrada, esperado', [
    ('TG-61828b7fffcc9a001b4bc890-314029626', ('TG-61828b7fffcc9a001b4bc890-314029626', '')),
    ('  TG-abc  ', ('TG-abc', '')),
    ('https://www.google.com/?code=TG-abc-1&state=xyz', ('TG-abc-1', 'xyz')),
    ('https://www.google.com/?state=xyz&code=TG-abc-2', ('TG-abc-2', 'xyz')),
    ('code=TG-abc-3&state=ok', ('TG-abc-3', 'ok')),
    ('?code=TG-abc%2D4&state=ok', ('TG-abc-4', 'ok')),
])
def test_extrair_code_aceita_codigo_puro_trecho_ou_url(entrada, esperado):
    assert mercado_livre.extrair_code(entrada) == esperado


@pytest.mark.parametrize('entrada', [
    '', '   ', 'https://www.google.com/', 'https://www.google.com/?state=x',
    'https://www.google.com/?code=', 'code=&state=x', 'https://www.google.com/?code=%20%20',
])
def test_extrair_code_recusa_endereco_sem_code(entrada):
    with pytest.raises(ValueError):
        mercado_livre.extrair_code(entrada)

"""Núcleo da integração com o Mercado Livre.

O que este módulo faz:

* autoriza a conta por OAuth (o dono cola o `code` uma vez);
* envia o saldo real do livro de movimentações para o anúncio já existente
  (`pausado` sem estoque, `ativo` com a quantidade disponível);
* importa pedidos pagos, mapeando `seller_sku` para o produto local, registra a
  venda com `canal='ml'` e baixa o estoque **uma única vez** (idempotência por
  `ml_pedidos.order_id` e por `vendas.venda_externa_id`).

O que ele nunca faz:

* publicar anúncio novo (não existe POST /items aqui);
* guardar token em texto: tudo passa pelo cofre (DPAPI);
* vender sem estoque local: pedido sem saldo fica em `sem_estoque` e é tentado
  de novo na próxima sincronização.

Sem credenciais reais, o módulo só responde "não conectado"; os testes usam HTTP
mockado.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import caminhos
import cofre
import db
import estoque
import nucleo

API = 'https://api.mercadolibre.com'
AUTH = 'https://auth.mercadolivre.com.br/authorization'

INTERVALO_SYNC = 120  # 2 minutos; sem webhook público, a checagem frequente é o aviso possível

# PKCE fica só na memória: vale para a tentativa atual e é descartado ao
# conectar, ao salvar o aplicativo ou ao fechar o Oficina 360.
_PKCE_PENDENTE: dict[str, str] = {}


class ErroML(Exception):
    """Falha de comunicação ou resposta inesperada do Mercado Livre."""


class NaoConectado(ErroML):
    """A conta ainda não foi autorizada (ou o token não pode ser lido)."""


# --------------------------------------------------------------------------
# HTTP (isolado para os testes trocarem por um fake)
# --------------------------------------------------------------------------

def _http(metodo: str, url: str, corpo=None, token: str = '') -> tuple[int, dict]:
    dados = json.dumps(corpo).encode('utf-8') if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method=metodo)
    req.add_header('Content-Type', 'application/json')
    req.add_header('Accept', 'application/json')
    if token:
        req.add_header('Authorization', f'Bearer {token}')
    return _executar(req)


def _http_form(url: str, campos: dict) -> tuple[int, dict]:
    dados = urllib.parse.urlencode(campos).encode('utf-8')
    req = urllib.request.Request(url, data=dados, method='POST')
    req.add_header('Content-Type', 'application/x-www-form-urlencoded')
    req.add_header('Accept', 'application/json')
    return _executar(req)


def _executar(req) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            texto = resp.read().decode('utf-8')
            return resp.status, (json.loads(texto) if texto else {})
    except urllib.error.HTTPError as erro:
        texto = erro.read().decode('utf-8', errors='replace')
        try:
            return erro.code, json.loads(texto)
        except (ValueError, TypeError):
            return erro.code, {'message': texto[:300]}
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        raise ErroML(f'sem conexão com o Mercado Livre: {erro}') from erro


# --------------------------------------------------------------------------
# Configuração e tokens
# --------------------------------------------------------------------------

def _config(con):
    row = con.execute('SELECT * FROM ml_config WHERE id=1').fetchone()
    if row:
        return row
    con.execute('INSERT OR IGNORE INTO ml_config (id) VALUES (1)')
    return con.execute('SELECT * FROM ml_config WHERE id=1').fetchone()


def _segredo(cfg, campo: str) -> str:
    try:
        return cofre.decifrar(cfg[campo] or '')
    except Exception:
        return ''


def conectado(con) -> bool:
    cfg = _config(con)
    return bool(_segredo(cfg, 'access_token_cifrado'))


def salvar_app(con, client_id: str, client_secret: str = '', redirect_uri: str = '') -> None:
    """Guarda App ID, Secret e Redirect URI. O Secret vai cifrado pelo cofre."""
    nucleo.exigir('marketplace')
    cfg = _config(con)
    app_id = nucleo.texto(client_id, 'App ID', 80, True)
    redirect = nucleo.texto(redirect_uri, 'Redirect URI', 300)
    if not redirect:
        redirect = (cfg['redirect_uri'] or '').strip()
    if not redirect:
        raise ValueError('informe a Redirect URI cadastrada no aplicativo')
    if client_secret:
        secret = cofre.cifrar(client_secret.strip())
    else:
        secret = cfg['client_secret_cifrado'] or ''
        if not secret:
            raise ValueError('informe o Secret Key do aplicativo')
    with db.transacao(con):
        con.execute(
            'UPDATE ml_config SET client_id=?, client_secret_cifrado=?, redirect_uri=?, '
            'atualizado_em=? WHERE id=1',
            (app_id, secret, redirect, db.agora()),
        )
        nucleo.auditar(con, 'ml_app_configurado', 'ml_config', '1', app_id)
    _PKCE_PENDENTE.clear()


def _pkce_desafio(verifier: str) -> str:
    """S256: BASE64URL(SHA-256(ASCII(code_verifier))) sem o '=' do final."""
    resumo = hashlib.sha256(verifier.encode('ascii')).digest()
    return base64.urlsafe_b64encode(resumo).decode('ascii').rstrip('=')


def extrair_code(valor: str) -> tuple[str, str]:
    """Aceita o code puro (TG-...), um trecho `code=...` ou a URL de retorno inteira.

    Devolve (code, state). O state só vem preenchido quando o dono colou um
    endereço ou trecho com `state=`; o ML não valida esse campo, nós conferimos.
    """
    bruto = ('' if valor is None else str(valor)).strip().strip('"\'')
    if not bruto:
        raise ValueError('cole o código que apareceu depois de "code="')
    if len(bruto) > 2000:
        raise ValueError('o texto colado é longo demais para ser um código ou endereço de retorno')
    estado = ''
    consulta = ''
    if '://' in bruto:
        consulta = urllib.parse.urlsplit(bruto).query
    elif 'code=' in bruto:
        consulta = bruto[bruto.find('code='):]
    if consulta or bruto.startswith('?') or '://' in bruto:
        parametros = urllib.parse.parse_qs(consulta, keep_blank_values=False)
        valores = (parametros.get('code') or [''])[0].strip()
        if not valores:
            raise ValueError('não encontrei o parâmetro code= no endereço colado; '
                             'copie a barra de endereços inteira')
        bruto = valores
        estado = (parametros.get('state') or [''])[0].strip()
    codigo = nucleo.texto(bruto, 'code', 500, True)
    if re.search(r'\s', codigo):
        raise ValueError('o código veio com espaços; copie novamente o valor de code=')
    return codigo, estado


def auth_url(con) -> str:
    """URL que o dono abre logado como administrador para autorizar o app.

    Gera um par PKCE novo (S256) e um state por tentativa. O aplicativo do
    Mercado Livre precisa estar com PKCE habilitado (no DevCenter aparece
    "PKCE necessário"); nesse caso o ML exige code_challenge na autorização e
    code_verifier na troca do code.
    """
    cfg = _config(con)
    if not cfg['client_id']:
        raise ErroML('salve o App ID e o Secret antes de gerar a URL')
    redirect = (cfg['redirect_uri'] or '').strip()
    if not redirect:
        raise ErroML('salve a Redirect URI antes de gerar a URL')
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(32)
    _PKCE_PENDENTE.clear()
    _PKCE_PENDENTE.update({
        'verifier': verifier,
        'state': state,
        'client_id': cfg['client_id'],
        'redirect_uri': redirect,
    })
    params = {
        'response_type': 'code',
        'client_id': cfg['client_id'],
        'redirect_uri': redirect,
        'state': state,
        'code_challenge': _pkce_desafio(verifier),
        'code_challenge_method': 'S256',
    }
    return AUTH + '?' + urllib.parse.urlencode(params)


def _gravar_tokens(con, dados: dict) -> None:
    expira = ''
    try:
        expira = (datetime.now() + timedelta(seconds=int(dados.get('expires_in') or 21600) - 60)
                  ).replace(microsecond=0).isoformat(sep=' ')
    except (TypeError, ValueError):
        expira = ''
    with db.transacao(con):
        con.execute(
            'UPDATE ml_config SET access_token_cifrado=?, refresh_token_cifrado=?, expira_em=?, '
            'user_id=?, conectado_em=COALESCE(conectado_em, ?), atualizado_em=? WHERE id=1',
            (
                cofre.cifrar(dados.get('access_token') or ''),
                cofre.cifrar(dados.get('refresh_token') or ''),
                expira,
                str(dados.get('user_id') or ''),
                db.agora(),
                db.agora(),
            ),
        )


def exchange_code(con, code: str) -> dict:
    """Troca o `code` copiado da URL de retorno pelos tokens de acesso.

    Aceita o code puro, `code=TG-...` ou a URL de retorno inteira. Envia o
    code_verifier da última URL gerada; sem ele o ML recusa o code quando o
    aplicativo exige PKCE. O verificador nunca vai para log ou mensagem de erro
    e é descartado depois do sucesso.
    """
    nucleo.exigir('marketplace')
    codigo, state = extrair_code(code)
    cfg = _config(con)
    if not cfg['client_id'] or not _segredo(cfg, 'client_secret_cifrado'):
        raise ErroML('salve o App ID e o Secret antes de conectar')
    redirect = (cfg['redirect_uri'] or '').strip()
    pendente = dict(_PKCE_PENDENTE)
    if (not pendente.get('verifier')
            or pendente.get('client_id') != cfg['client_id']
            or pendente.get('redirect_uri') != redirect):
        raise ErroML('gere a URL de autorização novamente neste aplicativo antes de conectar '
                     '(se fechou o Oficina 360 ou salvou o aplicativo, a tentativa anterior foi perdida)')
    if (state and pendente.get('state')
            and not hmac.compare_digest(state.encode('utf-8'),
                                        pendente['state'].encode('utf-8'))):
        raise ErroML('o endereço colado é de outra tentativa; gere a URL de novo e copie o '
                     'retorno dela')
    status, dados = _http_form(API + '/oauth/token', {
        'grant_type': 'authorization_code',
        'client_id': cfg['client_id'],
        'client_secret': _segredo(cfg, 'client_secret_cifrado'),
        'code': codigo,
        'redirect_uri': redirect,
        'code_verifier': pendente['verifier'],
    })
    if status >= 400 or not dados.get('access_token'):
        raise ErroML(f'autorização recusada ({status}): '
                     f"{dados.get('message') or dados.get('error') or 'código inválido'}")
    _gravar_tokens(con, dados)
    _PKCE_PENDENTE.clear()
    with db.transacao(con):
        nucleo.auditar(con, 'ml_conectado', 'ml_config', '1', f'usuário {dados.get("user_id", "")}')
    return dados


def refresh(con) -> dict:
    """Renova o access token. O refresh token do ML é de uso único."""
    cfg = _config(con)
    rt = _segredo(cfg, 'refresh_token_cifrado')
    if not rt:
        raise NaoConectado('conecte a conta do Mercado Livre em Marketplace')
    if not cfg['client_id'] or not _segredo(cfg, 'client_secret_cifrado'):
        raise NaoConectado('faltam App ID/Secret para renovar a autorização')
    status, dados = _http_form(API + '/oauth/token', {
        'grant_type': 'refresh_token',
        'client_id': cfg['client_id'],
        'client_secret': _segredo(cfg, 'client_secret_cifrado'),
        'refresh_token': rt,
    })
    if status >= 400 or not dados.get('access_token'):
        raise NaoConectado(
            'a autorização expirou ou foi revogada; gere a URL e conecte de novo'
        )
    _gravar_tokens(con, dados)
    return dados


def _token(con) -> str:
    cfg = _config(con)
    token = _segredo(cfg, 'access_token_cifrado')
    if not token:
        raise NaoConectado('conecte a conta do Mercado Livre em Marketplace')
    expira = cfg['expira_em'] or ''
    if expira:
        try:
            if datetime.fromisoformat(expira) <= datetime.now():
                token = refresh(con)['access_token']
        except ValueError:
            pass
    return token


def api(con, metodo: str, caminho: str, corpo=None, params: dict | None = None) -> dict:
    """Chamada autenticada. Em 401, renova o token uma vez e repete."""
    url = caminho if caminho.startswith('http') else API + caminho
    if params:
        url += ('&' if '?' in url else '?') + urllib.parse.urlencode(params)
    token = _token(con)
    status, dados = _http(metodo.upper(), url, corpo, token)
    if status == 401:
        token = refresh(con)['access_token']
        status, dados = _http(metodo.upper(), url, corpo, token)
    if status >= 400:
        detalhe = dados.get('message') if isinstance(dados, dict) else ''
        raise ErroML(f'Mercado Livre respondeu {status}: {detalhe or "erro"}')
    return dados if isinstance(dados, dict) else {}


# --------------------------------------------------------------------------
# Produtos e estoque
# --------------------------------------------------------------------------

def vincular_produto(con, produto_id: str, ml_item_id: str,
                     ml_variation_id: str = '') -> None:
    """Liga um produto a um anúncio que já existe. Não cria anúncio."""
    nucleo.exigir('marketplace')
    item = nucleo.texto(ml_item_id, 'anúncio (MLB)', 40, True).upper()
    if not item.startswith('MLB') or not item[3:].isdigit():
        raise ValueError('o código do anúncio deve ser assim: MLB1234567890')
    variacao = nucleo.texto(ml_variation_id, 'variação', 40)
    p = con.execute('SELECT * FROM produtos WHERE id=?', (produto_id,)).fetchone()
    if not p:
        raise ValueError('produto não encontrado')
    outro = con.execute(
        'SELECT nome FROM produtos WHERE ml_item_id=? AND ml_variation_id=? AND id<>?',
        (item, variacao, produto_id),
    ).fetchone()
    if outro:
        raise ValueError(f'este anúncio já está vinculado a "{outro["nome"]}"')
    with db.transacao(con):
        con.execute(
            'UPDATE produtos SET ml_item_id=?, ml_variation_id=? WHERE id=?',
            (item, variacao, produto_id),
        )
        nucleo.auditar(con, 'ml_produto_vinculado', 'produto', produto_id,
                       f'{item}{" / " + variacao if variacao else ""}')


def desvincular_produto(con, produto_id: str) -> None:
    nucleo.exigir('marketplace')
    with db.transacao(con):
        con.execute(
            "UPDATE produtos SET ml_item_id='', ml_variation_id='', ml_status='' WHERE id=?",
            (produto_id,),
        )
        nucleo.auditar(con, 'ml_produto_desvinculado', 'produto', produto_id, '')


def push_stock(con, produto_id: str) -> dict:
    """Publica no anúncio o saldo do livro de movimentações."""
    p = con.execute('SELECT * FROM produtos WHERE id=?', (produto_id,)).fetchone()
    if not p:
        raise ValueError('produto não encontrado')
    item = (p['ml_item_id'] or '').strip()
    if not item:
        raise ErroML(f'"{p["nome"]}" não tem anúncio vinculado')
    variacao = (p['ml_variation_id'] or '').strip()
    saldo = db.saldo(con, produto_id)

    if saldo <= 0:
        if variacao:
            api(con, 'PUT', f'/items/{item}/variations/{variacao}', {'available_quantity': 0})
        api(con, 'PUT', f'/items/{item}', {'status': 'paused'})
        estado, enviado = 'pausado', 0
    else:
        if variacao:
            api(con, 'PUT', f'/items/{item}/variations/{variacao}',
                {'available_quantity': saldo})
            api(con, 'PUT', f'/items/{item}', {'status': 'active'})
        else:
            api(con, 'PUT', f'/items/{item}',
                {'status': 'active', 'available_quantity': saldo})
        estado, enviado = 'ativo', saldo

    with db.transacao(con):
        con.execute('UPDATE produtos SET ml_status=? WHERE id=?', (estado, produto_id))
        nucleo.auditar(con, 'ml_estoque_enviado', 'produto', produto_id,
                       f'{item}: {estado} ({enviado})')
    return {'produto_id': produto_id, 'item': item, 'saldo': saldo,
            'status': estado, 'enviado': enviado}


# --------------------------------------------------------------------------
# Pedidos
# --------------------------------------------------------------------------

def _data_local(valor: str) -> str:
    """Converte a data ISO do ML (com fuso) para o padrão local do banco."""
    if not valor:
        return db.agora()
    try:
        d = datetime.fromisoformat(str(valor).replace('Z', '+00:00'))
        if d.tzinfo is not None:
            d = d.astimezone().replace(tzinfo=None)
        return d.replace(microsecond=0).isoformat(sep=' ')
    except ValueError:
        return db.agora()


def _salvar_pedido(con, order_id: str, status: str, payload: str, erro: str = '') -> None:
    con.execute(
        'INSERT INTO ml_pedidos (order_id, status, payload, ultimo_erro) VALUES (?, ?, ?, ?) '
        'ON CONFLICT(order_id) DO UPDATE SET status=excluded.status, '
        'payload=excluded.payload, ultimo_erro=excluded.ultimo_erro '
        'WHERE ml_pedidos.importado_em IS NULL',
        (order_id, status, payload, erro),
    )


def _mapear_itens(con, pedido: dict):
    linhas = []
    for item in pedido.get('order_items') or []:
        info = item.get('item') or {}
        qtd = nucleo.inteiro(item.get('quantity'), 'quantidade', 1, 1_000_000)
        sku = str(info.get('seller_sku') or '').strip()
        item_id = str(info.get('id') or '').strip()
        p = None
        if sku:
            p = con.execute(
                'SELECT * FROM produtos WHERE sku = ? COLLATE NOCASE AND ativo=1', (sku,)
            ).fetchone()
        if not p and item_id:
            p = con.execute(
                'SELECT * FROM produtos WHERE ml_item_id=? AND ativo=1', (item_id,)
            ).fetchone()
        if not p:
            return [], f'produto não encontrado para SKU "{sku or item_id or "?"}"'
        preco = int(round(float(item.get('unit_price') or 0) * 100))
        if preco <= 0:
            preco = int(p['preco_centavos'])
        if preco <= 0:
            return [], f'"{p["nome"]}" está sem preço'
        linhas.append({'produto': p, 'qtd': qtd, 'preco': preco,
                       'custo': int(p['custo_centavos'])})
    if not linhas:
        return [], 'pedido sem itens'
    return linhas, ''


def _importar_pedido(con, pedido: dict) -> str:
    """Importa um pedido pago. Devolve o estado final (importado / sem_estoque...)."""
    order_id = str(pedido.get('id') or '')
    if not order_id:
        return 'ignorado'
    registro = con.execute(
        'SELECT importado_em FROM ml_pedidos WHERE order_id=?', (order_id,)
    ).fetchone()
    if registro and registro['importado_em']:
        return 'ja_importado'
    status_ml = str(pedido.get('status') or '')
    payload = json.dumps(pedido, ensure_ascii=False)[:1_000_000]
    if status_ml != 'paid':
        _salvar_pedido(con, order_id, status_ml, payload)
        return 'ignorado'

    linhas, erro = _mapear_itens(con, pedido)
    if erro:
        _salvar_pedido(con, order_id, 'sem_produto', payload, erro)
        return 'sem_produto'
    for linha in linhas:
        if db.saldo(con, linha['produto']['id']) < linha['qtd']:
            erro = f'estoque insuficiente para "{linha["produto"]["nome"]}"'
            _salvar_pedido(con, order_id, 'sem_estoque', payload, erro)
            return 'sem_estoque'

    total = sum(linha['preco'] * linha['qtd'] for linha in linhas)
    with db.transacao(con):
        atual = con.execute(
            'SELECT importado_em FROM ml_pedidos WHERE order_id=?', (order_id,)
        ).fetchone()
        if atual and atual['importado_em']:
            return 'ja_importado'
        vid = db.novo_id()
        numero = db.proximo_numero(con, 'vendas')
        quando = _data_local(pedido.get('date_created'))
        con.execute(
            'INSERT INTO vendas (id, numero, cliente_id, subtotal_centavos, desconto_centavos, '
            'total_centavos, status, caixa_id, operador, criada_em, fechada_em, '
            'chave_idempotencia, canal, venda_externa_id) '
            'VALUES (?, ?, NULL, ?, 0, ?, ?, NULL, ?, ?, ?, NULL, ?, ?)',
            (vid, numero, total, total, 'fechada', 'Mercado Livre', quando, quando,
             'ml', order_id),
        )
        for linha in linhas:
            p = linha['produto']
            con.execute(
                'INSERT INTO venda_itens (id, venda_id, produto_id, descricao, qtd, '
                'preco_unit_centavos, custo_unit_centavos, desconto_centavos) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, 0)',
                (db.novo_id(), vid, p['id'], p['nome'], linha['qtd'], linha['preco'],
                 linha['custo']),
            )
            estoque.reservar_para_venda(con, p['id'], linha['qtd'], vid, linha['custo'])
        con.execute(
            "INSERT INTO pagamentos (id, venda_id, forma, valor_centavos, quando) "
            "VALUES (?, ?, 'outros', ?, ?)",
            (db.novo_id(), vid, total, quando),
        )
        _salvar_pedido(con, order_id, status_ml, payload)
        con.execute(
            'UPDATE ml_pedidos SET importado_em=?, venda_id=?, ultimo_erro=? WHERE order_id=?',
            (db.agora(), vid, '', order_id),
        )
        nucleo.auditar(con, 'ml_venda_importada', 'venda', vid,
                       f'pedido {order_id} {nucleo.reais(total)} ({len(linhas)} itens)')
    return 'importado'


def pull_orders(con, dias: int = 7) -> dict:
    """Busca os pedidos do período e importa cada um uma única vez."""
    dias = nucleo.inteiro(dias, 'dias', 1, 30)
    cfg = _config(con)
    seller = str(cfg['user_id'] or '').strip()
    if not seller:
        seller = str(api(con, 'GET', '/users/me').get('id') or '')
        if not seller:
            raise ErroML('não foi possível identificar o vendedor')
        con.execute('UPDATE ml_config SET user_id=? WHERE id=1', (seller,))
    agora = datetime.now(timezone.utc)
    de = (agora - timedelta(days=dias)).strftime('%Y-%m-%dT%H:%M:%S.000+00:00')
    ate = agora.strftime('%Y-%m-%dT%H:%M:%S.000+00:00')

    resultado = {'pedidos': 0, 'importados': 0, 'sem_estoque': 0,
                 'sem_produto': 0, 'ignorados': 0, 'novos_pedidos': []}
    offset = 0
    total = None
    while True:
        dados = api(con, 'GET', '/orders/search', params={
            'seller': seller,
            'order.status': 'paid',
            'order.date_created.from': de,
            'order.date_created.to': ate,
            'sort': 'date_desc',
            'limit': 50,
            'offset': offset,
        })
        pedidos = dados.get('results') or []
        if total is None:
            try:
                total = int((dados.get('paging') or {}).get('total', len(pedidos)))
            except (TypeError, ValueError):
                total = len(pedidos)
        for pedido in pedidos:
            resultado['pedidos'] += 1
            estado = _importar_pedido(con, pedido)
            if estado == 'importado':
                resultado['importados'] += 1
                try:
                    oid = str(pedido.get('id') or '')
                    info = con.execute(
                        'SELECT v.id AS venda_id, v.numero, v.total_centavos, COALESCE(c.nome, \'\') AS cliente '
                        'FROM ml_pedidos p JOIN vendas v ON v.id=p.venda_id '
                        'LEFT JOIN clientes c ON c.id=v.cliente_id WHERE p.order_id=?', (oid,)
                    ).fetchone()
                    if info:
                        novo = dict(info)
                        novo['order_id'] = oid
                        resultado['novos_pedidos'].append(novo)
                except Exception:
                    pass
            elif estado == 'sem_estoque':
                resultado['sem_estoque'] += 1
            elif estado == 'sem_produto':
                resultado['sem_produto'] += 1
            elif estado == 'ignorado':
                resultado['ignorados'] += 1
        offset += 50
        if offset >= total or not pedidos:
            break
    return resultado


def sync_all(con) -> dict:
    """Puxa pedidos e, em seguida, envia o saldo de todos os produtos vinculados."""
    nucleo.exigir('marketplace')
    if not conectado(con):
        raise NaoConectado('conecte a conta do Mercado Livre em Marketplace')
    resultado = {'pedidos': 0, 'importados': 0, 'sem_estoque': 0,
                 'sem_produto': 0, 'ignorados': 0, 'estoque': 0, 'erros': [],
                 'novos_pedidos': []}
    try:
        r = pull_orders(con)
        for chave, valor in r.items():
            if chave == 'novos_pedidos':
                resultado['novos_pedidos'].extend(valor or [])
            else:
                resultado[chave] += valor
    except Exception as erro:
        resultado['erros'].append(f'pedidos: {erro}')
    for p in con.execute(
            "SELECT id, nome FROM produtos WHERE ativo=1 AND ml_item_id<>'' ORDER BY nome"
    ).fetchall():
        try:
            push_stock(con, p['id'])
            resultado['estoque'] += 1
        except Exception as erro:
            resultado['erros'].append(f'{p["nome"]}: {erro}')
    _config(con)
    with db.transacao(con):
        con.execute(
            'UPDATE ml_config SET ultima_sync=?, ultimo_erro=? WHERE id=1',
            (db.agora(), '; '.join(resultado['erros'])[:1000]),
        )
    return resultado


def sincronizar_em_segundo_plano() -> dict | None:
    """Uma rodada da thread de 2 min, com conexão própria (thread-safe)."""
    con = db.abrir(caminhos.banco())
    try:
        if not conectado(con):
            return None
        return sync_all(con)
    finally:
        con.close()


# --------------------------------------------------------------------------
# Consultas para a tela
# --------------------------------------------------------------------------

def status(con) -> dict:
    cfg = _config(con)
    vinculados = con.execute(
        "SELECT COUNT(*) AS n FROM produtos WHERE ativo=1 AND ml_item_id<>''"
    ).fetchone()['n']
    pausados = con.execute(
        "SELECT COUNT(*) AS n FROM produtos WHERE ativo=1 AND ml_status='pausado'"
    ).fetchone()['n']
    pendentes = con.execute(
        'SELECT COUNT(*) AS n FROM ml_pedidos WHERE importado_em IS NULL '
        "AND status IN ('paid','sem_estoque','sem_produto')"
    ).fetchone()['n']
    return {
        'configurado': bool(cfg['client_id'] and _segredo(cfg, 'client_secret_cifrado')),
        'conectado': bool(_segredo(cfg, 'access_token_cifrado')),
        'client_id': cfg['client_id'] or '',
        'redirect_uri': cfg['redirect_uri'] or '',
        'user_id': cfg['user_id'] or '',
        'ultima_sync': cfg['ultima_sync'] or '',
        'ultimo_erro': cfg['ultimo_erro'] or '',
        'vinculados': int(vinculados),
        'pausados': int(pausados),
        'pendentes': int(pendentes),
    }


def produtos_para_mapear(con):
    return con.execute(
        'SELECT p.id, p.nome, p.sku, p.preco_centavos, p.ml_item_id, '
        'p.ml_variation_id, p.ml_status, '
        'COALESCE((SELECT SUM(m.delta) FROM movimentos m WHERE m.produto_id=p.id), 0) AS saldo '
        'FROM produtos p WHERE p.ativo=1 ORDER BY p.nome'
    ).fetchall()


def pedidos_recentes(con, limite: int = 50):
    return con.execute(
        'SELECT order_id, status, importado_em, venda_id, ultimo_erro FROM ml_pedidos '
        'ORDER BY COALESCE(importado_em, "") DESC, order_id DESC LIMIT ?', (int(limite),)
    ).fetchall()

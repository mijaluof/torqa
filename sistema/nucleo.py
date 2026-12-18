"""Regras básicas: dinheiro, validação, permissões, auditoria e sessão.

Este módulo é compartilhado pela interface e pelos módulos de negócio. É a única
fonte de verdade para "quem pode o quê" e para conversão de valores.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from datetime import datetime, timedelta

import db

# --------------------------------------------------------------------------
# Dinheiro
# --------------------------------------------------------------------------

def para_centavos(valor) -> int:
    """Converte '1.234,56', '1234.56', 1234.56 em centavos (inteiro)."""
    if valor is None or valor == '':
        return 0
    if isinstance(valor, int):
        return valor * 100
    if isinstance(valor, float):
        return int(round(valor * 100))
    texto = str(valor).strip().replace('R$', '').replace(' ', '')
    if ',' in texto:
        texto = texto.replace('.', '').replace(',', '.')
    try:
        return int(round(float(texto) * 100))
    except ValueError:
        raise ValueError(f'valor inválido: {valor!r}')


def reais(centavos: int) -> str:
    sinal = '-' if centavos < 0 else ''
    centavos = abs(int(centavos))
    inteiro, resto = divmod(centavos, 100)
    milhar = f'{inteiro:,}'.replace(',', '.')
    return f'{sinal}R$ {milhar},{resto:02d}'


def margem(custo: int, preco: int) -> float:
    """Margem sobre o preço de venda (%). Markup seria sobre o custo."""
    if preco <= 0:
        return 0.0
    return (preco - custo) / preco * 100.0


def markup(custo: int, preco: int) -> float:
    if custo <= 0:
        return 0.0
    return (preco - custo) / custo * 100.0


# --------------------------------------------------------------------------
# Validação
# --------------------------------------------------------------------------

LIMITES = {
    'nome': 120,
    'documento': 20,
    'telefone': 25,
    'email': 160,
    'endereco': 200,
    'observacao': 2000,
    'placa': 10,
    'categoria': 60,
    'codigo': 40,
}


def texto(valor, campo: str = 'texto', limite: int = 200, obrigatorio: bool = False) -> str:
    s = '' if valor is None else str(valor)
    s = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', s).strip()
    if obrigatorio and not s:
        raise ValueError(f'{campo} é obrigatório')
    if len(s) > limite:
        raise ValueError(f'{campo} deve ter no máximo {limite} caracteres')
    return s


def inteiro(valor, campo: str = 'número', minimo: int = 0, maximo: int = 10**9) -> int:
    if valor is None or valor == '':
        return minimo
    try:
        n = int(str(valor).strip())
    except (TypeError, ValueError):
        raise ValueError(f'{campo} deve ser um número inteiro')
    if n < minimo or n > maximo:
        raise ValueError(f'{campo} deve ficar entre {minimo} e {maximo}')
    return n


def somente_digitos(valor) -> str:
    return re.sub(r'\D', '', '' if valor is None else str(valor))


def cpf_valido(doc: str) -> bool:
    n = somente_digitos(doc)
    if len(n) != 11 or n == n[0] * 11:
        return False
    for i in (9, 10):
        soma = sum(int(n[j]) * ((i + 1) - j) for j in range(i))
        dig = (soma * 10) % 11 % 10
        if int(n[i]) != dig:
            return False
    return True


def cnpj_valido(doc: str) -> bool:
    n = somente_digitos(doc)
    if len(n) != 14 or n == n[0] * 14:
        return False
    pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma = sum(int(n[i]) * pesos[i] for i in range(12))
    d1 = 11 - soma % 11
    d1 = 0 if d1 >= 10 else d1
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma2 = sum(int(n[i]) * pesos2[i] for i in range(12)) + d1 * 2
    d2 = 11 - soma2 % 11
    d2 = 0 if d2 >= 10 else d2
    return int(n[12]) == d1 and int(n[13]) == d2


def documento_valido(doc: str) -> bool:
    """Aceita vazio (cliente sem documento), CPF ou CNPJ."""
    n = somente_digitos(doc)
    if not n:
        return True
    if len(n) == 11:
        return cpf_valido(n)
    if len(n) == 14:
        return cnpj_valido(n)
    return False


def placa_normalizada(placa: str) -> str:
    p = re.sub(r'[^A-Za-z0-9]', '', (placa or '')).upper()
    if not p:
        return ''
    padrao_antigo = re.fullmatch(r'[A-Z]{3}[0-9]{4}', p)
    padrao_mercosul = re.fullmatch(r'[A-Z]{3}[0-9][A-Z][0-9]{2}', p)
    if not (padrao_antigo or padrao_mercosul):
        raise ValueError('placa deve estar no formato ABC1234 ou ABC1D23')
    return p


def email_valido(email: str) -> bool:
    if not email:
        return True
    return bool(re.fullmatch(r'[^@\s]+@[^@\s]+\.[A-Za-z]{2,}', email))


# --------------------------------------------------------------------------
# Permissões e sessão
# --------------------------------------------------------------------------

PAPEIS = {
    'dono': 'Dono(a)',
    'gerente': 'Gerente',
    'atendente': 'Atendente',
    'mecanico': 'Mecânico(a)',
    'financeiro': 'Financeiro',
    'estoquista': 'Estoquista',
}

# Ações e papéis autorizados. A interface esconde, o módulo de negócio recusa.
ACOES = {
    'ver_custo': ('dono', 'gerente', 'estoquista'),
    'ver_financeiro': ('dono', 'gerente', 'financeiro'),
    'vender': ('dono', 'gerente', 'atendente'),
    'cancelar_venda': ('dono', 'gerente'),
    'desconto': ('dono', 'gerente', 'atendente'),
    'estoque_mov': ('dono', 'gerente', 'estoquista'),
    'produto_editar': ('dono', 'gerente', 'estoquista'),
    'cliente_editar': ('dono', 'gerente', 'atendente'),
    'os_criar': ('dono', 'gerente', 'atendente', 'mecanico'),
    'os_aprovar': ('dono', 'gerente', 'atendente'),
    'os_executar': ('dono', 'gerente', 'mecanico'),
    'os_cancelar': ('dono', 'gerente'),
    'agenda': ('dono', 'gerente', 'atendente', 'mecanico'),
    'financeiro': ('dono', 'gerente', 'financeiro'),
    'compras': ('dono', 'gerente', 'estoquista'),
    'marketplace': ('dono', 'gerente'),
    'relatorios': ('dono', 'gerente', 'financeiro'),
    'config': ('dono', 'gerente'),
    'usuarios': ('dono',),
    'auditoria': ('dono', 'gerente'),
    'backup': ('dono', 'gerente'),
}

_sessao: dict | None = None


class SemPermissao(Exception):
    pass


def entrar(usuario: dict | None) -> None:
    global _sessao
    _sessao = dict(usuario) if usuario else None


def usuario() -> dict | None:
    return dict(_sessao) if _sessao else None


def nome_usuario() -> str:
    return (_sessao or {}).get('nome', '')


def papel() -> str:
    return (_sessao or {}).get('papel', '')


def pode(acao: str, papel_atual: str | None = None) -> bool:
    p = papel() if papel_atual is None else papel_atual
    if not p:
        # Instalação sem login: assume dono para não travar quem já usa.
        return True
    return p in ACOES.get(acao, ())


def exigir(acao: str) -> None:
    if not pode(acao):
        raise SemPermissao(
            f'Seu perfil ({PAPEIS.get(papel(), papel())}) não tem permissão para esta ação'
        )


# --------------------------------------------------------------------------
# Usuários
# --------------------------------------------------------------------------

ITERACOES = 200_000
TENTATIVAS_MAX = 5
BLOQUEIO_MINUTOS = 5


def _hash(senha: str, sal: str) -> str:
    return hashlib.pbkdf2_hmac(
        'sha256', senha.encode('utf-8'), bytes.fromhex(sal), ITERACOES
    ).hex()


def criar_usuario(con, nome: str, login: str, senha: str, papel_novo: str) -> str:
    exigir('usuarios')
    nome = texto(nome, 'nome', LIMITES['nome'], True)
    login_txt = texto(login, 'login', 60, True).lower()
    if papel_novo not in PAPEIS:
        raise ValueError('perfil inválido')
    if len(senha or '') < 6:
        raise ValueError('a senha deve ter pelo menos 6 caracteres')
    sal = os.urandom(16).hex()
    uid = db.novo_id()
    with db.transacao(con):
        con.execute(
            'INSERT INTO usuarios (id, nome, login, senha_hash, sal, papel, criado_em) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (uid, nome, login_txt, _hash(senha, sal), sal, papel_novo, db.agora()),
        )
        auditar(con, 'usuario_criado', 'usuario', uid, f'{login_txt} ({papel_novo})')
    return uid


def autenticar(con, login: str, senha: str) -> dict | None:
    usuario_ok, _msg = tentar_login(con, login, senha)
    return usuario_ok


def _chave_login(login: str) -> str:
    return 'login:' + texto(login, 'login', 60).lower()


def tentar_login(con, login: str, senha: str) -> tuple[dict | None, str]:
    """Login com bloqueio temporário após erros repetidos."""
    login_txt = texto(login, 'login', 60)
    if not login_txt:
        return None, 'Informe o login.'
    chave = _chave_login(login_txt)
    agora = datetime.now()
    bloqueado_ate = db.config(con, f'bloqueio:{chave}')
    if bloqueado_ate:
        try:
            ate = datetime.fromisoformat(bloqueado_ate)
        except ValueError:
            ate = agora
        if ate > agora:
            restante = int((ate - agora).total_seconds() // 60) + 1
            return None, f'Muitas tentativas. Tente de novo em {restante} minuto(s).'
        db.definir_config(con, f'bloqueio:{chave}', '')
    row = con.execute(
        'SELECT * FROM usuarios WHERE login=? COLLATE NOCASE AND ativo=1', (login_txt,)
    ).fetchone()
    ok = False
    if row:
        esperado = _hash(senha or '', row['sal'])
        ok = hmac.compare_digest(esperado, row['senha_hash'])
    if not ok:
        try:
            falhas = int(db.config(con, f'falhas:{chave}', '0'))
        except ValueError:
            falhas = 0
        falhas += 1
        db.definir_config(con, f'falhas:{chave}', str(falhas))
        if falhas >= TENTATIVAS_MAX:
            ate = (agora + timedelta(minutes=BLOQUEIO_MINUTOS)).replace(microsecond=0)
            db.definir_config(con, f'bloqueio:{chave}', ate.isoformat(sep=' '))
            db.definir_config(con, f'falhas:{chave}', '0')
            with db.transacao(con):
                auditar(con, 'login_bloqueado', 'usuario', '', login_txt)
            return None, f'Muitas tentativas. Bloqueado por {BLOQUEIO_MINUTOS} minutos.'
        return None, f'Login ou senha incorretos. Tentativa {falhas} de {TENTATIVAS_MAX}.'
    db.definir_config(con, f'falhas:{chave}', '0')
    db.definir_config(con, f'bloqueio:{chave}', '')
    return {'id': row['id'], 'nome': row['nome'], 'papel': row['papel'],
            'login': row['login']}, ''


def existe_usuario(con) -> bool:
    row = con.execute('SELECT COUNT(*) AS n FROM usuarios WHERE ativo=1').fetchone()
    return bool(row['n'])


def trocar_senha(con, usuario_id: str, senha: str) -> None:
    if len(senha or '') < 6:
        raise ValueError('a senha deve ter pelo menos 6 caracteres')
    sal = os.urandom(16).hex()
    with db.transacao(con):
        con.execute(
            'UPDATE usuarios SET sal=?, senha_hash=? WHERE id=?',
            (sal, _hash(senha, sal), usuario_id),
        )
        auditar(con, 'senha_trocada', 'usuario', usuario_id, '')


# --------------------------------------------------------------------------
# Auditoria
# --------------------------------------------------------------------------

def auditar(con, acao: str, entidade: str = '', entidade_id: str = '', detalhe: str = '') -> None:
    con.execute(
        'INSERT INTO auditoria (id, quando, usuario, acao, entidade, entidade_id, detalhe) '
        'VALUES (?, ?, ?, ?, ?, ?, ?)',
        (db.novo_id(), db.agora(), nome_usuario(), acao, entidade, entidade_id, detalhe[:2000]),
    )


def listar_auditoria(con, limite: int = 200, busca: str = ''):
    sql = 'SELECT * FROM auditoria'
    args: list = []
    if busca:
        sql += ' WHERE acao LIKE ? OR detalhe LIKE ? OR usuario LIKE ?'
        termo = f'%{busca}%'
        args += [termo, termo, termo]
    sql += ' ORDER BY quando DESC LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()

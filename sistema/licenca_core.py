"""Formato, emissão e verificação das licenças do Torqa.

Uma licença é um token assinado com Ed25519:

    TRQ1.<payload_base64url>.<assinatura_base64url>

O aplicativo do cliente leva apenas a chave PÚBLICA (constante neste arquivo)
e por isso consegue verificar, mas nunca emitir uma licença. A chave privada
fica somente com quem vende o sistema, fora do executável (pasta `vendedor/`).

Base: mesmo desenho do Sistema do Mercadinho, com prefixo, produto e chave
próprios do Torqa. Não guarda nada em disco: recebe e devolve strings.
"""

from __future__ import annotations

import base64
import json
import re
from datetime import date, datetime, timedelta

PREFIXO = 'TRQ1'
PRODUTO = 'torqa'
VERSAO_FORMATO = 1

# Chave pública de verificação (par da chave privada guardada com o vendedor).
# Para trocar de chave: gere um par novo e substitua esta constante.
CHAVE_PUBLICA_PADRAO = (
    '-----BEGIN PUBLIC KEY-----\n'
    'MCowBQYDK2VwAyEAQBq71RFVDt6jFbKxPdSXMIyLVPeR7N/4urMZnPkUL6Q=\n'
    '-----END PUBLIC KEY-----\n'
)


class LicencaInvalida(Exception):
    """Token ilegível, adulterado, de outro produto ou de outra máquina."""

    def __init__(self, motivo: str, detalhe: str = ''):
        super().__init__(detalhe or motivo)
        self.motivo = motivo
        self.detalhe = detalhe or motivo


def _b64(texto: bytes) -> str:
    return base64.urlsafe_b64encode(texto).decode('ascii').rstrip('=')


def _de_b64(texto: str) -> bytes:
    sobra = len(texto) % 4
    if sobra:
        texto += '=' * (4 - sobra)
    return base64.urlsafe_b64decode(texto.encode('ascii'))


def json_canonico(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False).encode('utf-8')


def normalizar_maquina(valor: str) -> str:
    """Deixa o ID da máquina em maiúsculas, grupos de 4, sem lixo."""
    limpo = re.sub(r'[^A-Za-z0-9]', '', (valor or '')).upper()
    return '-'.join(limpo[i:i + 4] for i in range(0, len(limpo), 4))


def data_iso(valor) -> str:
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    return date.fromisoformat(str(valor)).isoformat()


def somar_dias(inicio: date, dias: int) -> date:
    return inicio + timedelta(days=int(dias))


# ---------------- chaves (lado do vendedor) ----------------

def gerar_chaves() -> tuple[str, str]:
    """Devolve (chave_privada_pem, chave_publica_pem). Roda só no vendedor."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    privada = Ed25519PrivateKey.generate()
    priv_pem = privada.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode('ascii')
    pub_pem = privada.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode('ascii')
    return priv_pem, pub_pem


def _carregar_privada(pem: str):
    from cryptography.hazmat.primitives.serialization import load_pem_private_key
    return load_pem_private_key(pem.encode('ascii'), password=None)


def _carregar_publica(pem: str):
    from cryptography.hazmat.primitives.serialization import load_pem_public_key
    try:
        return load_pem_public_key(pem.encode('ascii'))
    except ValueError as exc:
        raise LicencaInvalida('config', 'Chave pública inválida') from exc


# ---------------- emissão (vendedor) ----------------

def novo_payload(cliente: str, plano: str, preco: float, maquina: str,
                 dias: int, inicio: date | None = None, observacao: str = '',
                 licenca_id: str | None = None, tipo: str = 'licenca') -> dict:
    inicio = inicio or date.today()
    return {
        'v': VERSAO_FORMATO,
        'tipo': tipo,
        'produto': PRODUTO,
        'id': licenca_id or f'{datetime.now().strftime("%Y%m%d%H%M%S")}-{abs(hash(cliente)) % 10000:04d}',
        'cliente': cliente.strip(),
        'plano': plano,
        'preco': round(float(preco), 2),
        'maquina': normalizar_maquina(maquina),
        'emitida': data_iso(inicio),
        'vence': data_iso(somar_dias(inicio, dias)),
        'observacao': observacao.strip(),
    }


def assinar(payload: dict, chave_privada_pem: str) -> str:
    payload = dict(payload)
    payload.pop('assinatura', None)
    corpo = json_canonico(payload)
    assinatura = _carregar_privada(chave_privada_pem).sign(corpo)
    return f'{PREFIXO}.{_b64(corpo)}.{_b64(assinatura)}'


# ---------------- verificação (aplicativo) ----------------

def ler_token(token: str) -> tuple[dict, bytes]:
    token = (token or '').strip().replace('\r', '').replace('\n', '').replace(' ', '')
    partes = token.split('.')
    if len(partes) != 3 or partes[0] != PREFIXO:
        raise LicencaInvalida('formato', 'Este código não é uma licença do Torqa.')
    try:
        corpo = _de_b64(partes[1])
        assinatura = _de_b64(partes[2])
        payload = json.loads(corpo.decode('utf-8'))
    except Exception as exc:
        raise LicencaInvalida('formato', 'Código de licença corrompido ou incompleto.') from exc
    if not isinstance(payload, dict):
        raise LicencaInvalida('formato', 'Conteúdo da licença inválido.')
    return payload, assinatura


def verificar_token(token: str, chave_publica_pem: str | None = None) -> dict:
    """Valida assinatura, produto, tipo e campos. Não olha data nem máquina."""
    chave_publica_pem = chave_publica_pem or CHAVE_PUBLICA_PADRAO
    payload, assinatura = ler_token(token)
    try:
        _carregar_publica(chave_publica_pem).verify(assinatura, json_canonico(payload))
    except LicencaInvalida:
        raise
    except Exception as exc:
        raise LicencaInvalida('assinatura', 'Licença adulterada ou emitida por outra chave.') from exc
    if payload.get('produto') != PRODUTO:
        raise LicencaInvalida('produto', 'Esta licença é de outro produto.')
    if payload.get('tipo') != 'licenca':
        raise LicencaInvalida('tipo', 'Este código não é uma licença válida.')
    if int(payload.get('v', 0)) != VERSAO_FORMATO:
        raise LicencaInvalida('versao', 'Licença de uma versão mais nova. Atualize o sistema.')
    for campo in ('maquina', 'vence', 'cliente', 'plano'):
        if not payload.get(campo):
            raise LicencaInvalida('formato', f'Licença sem o campo {campo}.')
    return payload


def token_do_arquivo(texto: str) -> str:
    """Aceita token puro ou um arquivo .lic com texto em volta."""
    achado = re.search(r'TRQ1\.[A-Za-z0-9_\-=]+\.[A-Za-z0-9_\-=]+', texto or '')
    if not achado:
        raise LicencaInvalida('formato', 'Nenhuma licença válida encontrada no texto/arquivo.')
    return achado.group(0)


def vencimento(payload: dict) -> date:
    try:
        return date.fromisoformat(payload['vence'])
    except Exception as exc:
        raise LicencaInvalida('formato', 'Data de vencimento inválida.') from exc


def dias_restantes(payload: dict, hoje: date | None = None) -> int:
    return (vencimento(payload) - (hoje or date.today())).days

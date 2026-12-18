"""Chave do banco criptografado (SQLCipher).

O banco do cliente é ilegível sem a combinação **máquina + segredo do
fabricante**. Na prática:

* copiar o `oficina360.db` para outro computador não abre;
* abrir com DB Browser/SQLite não mostra nada;
* o suporte consegue abrir com `vendedor/abrir_banco.py`, informando o ID do
  computador do cliente (o mesmo que aparece em Configurações → Backup).

Não é criptografia inquebrável (o segredo viaja no executável), mas tira o
acesso casual e impede levar os dados para outro sistema sem a nossa ajuda.
"""

from __future__ import annotations

import hashlib
import os

# Trocar este valor invalida todos os bancos já criptografados. Só mude junto
# com uma migração planejada.
SEGREDO = b'FMG-oficina360-cofre-v1/2026'
SAL = b'FMG-oficina360-sal-v1'
ITERACOES = 200_000

_CACHE: dict[str, str] = {}


def _maquina_atual() -> str:
    try:
        import maquina
        return maquina.maquina_id()
    except Exception:
        return 'MAQUINA-DESCONHECIDA'


def chave_banco(maquina: str | None = None) -> str:
    """Devolve a chave (hex) para o ID de máquina informado."""
    maquina = (maquina or _maquina_atual()).strip()
    if maquina in _CACHE:
        return _CACHE[maquina]
    material = SEGREDO + b'|' + maquina.upper().encode('utf-8')
    chave = hashlib.pbkdf2_hmac('sha256', material, SAL, ITERACOES).hex()
    _CACHE[maquina] = chave
    return chave


def banco_criptografado(caminho: str) -> bool:
    """True se o arquivo existe e NÃO é um SQLite comum."""
    if not os.path.exists(caminho):
        return False
    try:
        with open(caminho, 'rb') as f:
            return f.read(16) != b'SQLite format 3\x00'
    except OSError:
        return False

"""Cofre de segredos no Windows (DPAPI).

A chave da IA nunca fica em texto no disco: é cifrada pela conta do Windows e
só pode ser lida na mesma máquina e pelo mesmo usuário.
"""

from __future__ import annotations

import base64
import ctypes
import os
from ctypes import wintypes


class DATA_BLOB(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]


def _blob(dados: bytes) -> DATA_BLOB:
    buf = ctypes.create_string_buffer(dados, len(dados))
    return DATA_BLOB(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _saida(blob: DATA_BLOB) -> bytes:
    tamanho = blob.cbData
    dados = ctypes.string_at(blob.pbData, tamanho)
    ctypes.windll.kernel32.LocalFree(blob.pbData)
    return dados


def cifrar(texto: str) -> str:
    if os.name != 'nt':
        # Fora do Windows (testes), base64 não é segurança; só evita texto puro.
        return 'b64:' + base64.b64encode(texto.encode('utf-8')).decode('ascii')
    entrada = _blob(texto.encode('utf-8'))
    saida = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(entrada), 'Oficina360', None, None, None, 0, ctypes.byref(saida)
    ):
        raise OSError('falha ao cifrar o segredo')
    return base64.b64encode(_saida(saida)).decode('ascii')


def decifrar(texto: str) -> str:
    if not texto:
        return ''
    if texto.startswith('b64:'):
        return base64.b64decode(texto[4:]).decode('utf-8')
    entrada = _blob(base64.b64decode(texto))
    saida = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(entrada), None, None, None, None, 0, ctypes.byref(saida)
    ):
        raise OSError('falha ao decifrar o segredo (outra máquina ou usuário)')
    return _saida(saida).decode('utf-8')

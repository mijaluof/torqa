"""Pastas do programa (dados, backups, documentos).

Importante (produto Torqa): a pasta de dados continua `%LOCALAPPDATA%\\Oficina360`, o
arquivo continua `oficina360.db` e a variável de ambiente continua `OFICINA360_DADOS`.
Esse é o legado do nome anterior e foi mantido de propósito: a chave do banco criptografado
depende do computador e o cliente não pode perder banco/backups numa troca de marca.
Não renomeie sem uma migração que copie, confira e mantenha o arquivo antigo.
"""

from __future__ import annotations

import os
import sys

APP = 'Oficina360'


def _base() -> str:
    if os.environ.get('OFICINA360_DADOS'):
        return os.environ['OFICINA360_DADOS']
    raiz = os.environ.get('LOCALAPPDATA') or os.path.join(os.path.expanduser('~'), 'AppData', 'Local')
    return os.path.join(raiz, APP)


def dados() -> str:
    p = _base()
    os.makedirs(p, exist_ok=True)
    return p


def banco() -> str:
    return os.path.join(dados(), 'oficina360.db')


def backups() -> str:
    p = os.path.join(dados(), 'backups')
    os.makedirs(p, exist_ok=True)
    return p


def documentos() -> str:
    p = os.path.join(dados(), 'documentos')
    os.makedirs(p, exist_ok=True)
    return p


def pasta_externa_salva() -> str:
    return os.path.join(dados(), 'backup_externo.txt')


def pasta_externa() -> str:
    try:
        with open(pasta_externa_salva(), 'r', encoding='utf-8') as f:
            caminho = f.read().strip()
        return caminho if caminho and os.path.isdir(caminho) else ''
    except OSError:
        return ''


def definir_pasta_externa(caminho: str) -> None:
    with open(pasta_externa_salva(), 'w', encoding='utf-8') as f:
        f.write(caminho.strip())

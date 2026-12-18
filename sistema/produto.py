"""Identidade do produto Torqa num só lugar.

Título da janela, instalador, executável, ícone e tela "Sobre" leem daqui.
A marca do cliente (nome da loja, logo, cores e rodapé) fica em `marca.py` e
nas Configurações; nada disso é fixo no código.
"""

from __future__ import annotations

import os
import sys

PRODUTO_NOME = 'Torqa'
PRODUTO_VERSAO = '2.0.1'
PRODUTO_SLOGAN = 'Gestão para oficinas e autopeças'
PRODUTO_DESCRICAO = 'Sistema local para oficina mecânica e autopeças: OS, balcão, estoque, financeiro e marketplace.'
# Nome de trabalho: conferir marca e domínio antes de vender.
PRODUTO_SITE = ''


def pasta_marca() -> str:
    base = getattr(sys, '_MEIPASS', '')
    if base:
        p = os.path.join(base, 'marca')
        if os.path.isdir(p):
            return p
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'instalador', 'marca')


def arquivo_marca(nome: str) -> str:
    return os.path.join(pasta_marca(), nome)


def caminho_icone() -> str:
    for nome in ('torqa.ico', 'torqa_icone_72.png'):
        p = arquivo_marca(nome)
        if os.path.exists(p):
            return p
    return ''

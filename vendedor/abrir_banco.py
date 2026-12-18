"""Ferramenta do SUPORTE para abrir o banco criptografado de um cliente.

O cliente não consegue abrir `oficina360.db` em nenhum programa comum. Para
atender um pedido de personalização, migração ou recuperação, use este script
com o **ID do computador** do cliente (Configurações → Backup → Copiar ID).

Exemplos (na pasta vendedor):

    py abrir_banco.py --info "C:\\Cliente\\oficina360.db"
    py abrir_banco.py --banco "C:\\Cliente\\oficina360.db" --maquina 1234-ABCD-... --saida "C:\\Temp\\cliente.db"
    py abrir_banco.py --listar "C:\\Temp\\cliente.db"

A saída é um SQLite comum, para DB Browser/Excel/Python. Guarde o ID de cada
cliente: sem ele o banco é irrecuperável, por desenho.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'sistema'))

import copia_banco  # noqa: E402
import seguranca_banco  # noqa: E402

try:
    from sqlcipher3 import dbapi2 as sqlcipher
except Exception as exc:  # pragma: no cover
    raise SystemExit('Instale a dependência do cofre: py -m pip install sqlcipher3-wheels\n'
                     + str(exc))


def info(caminho: str) -> None:
    if not os.path.exists(caminho):
        raise SystemExit(f'Arquivo não encontrado: {caminho}')
    cifrado = seguranca_banco.banco_criptografado(caminho)
    print(f'Arquivo: {caminho}')
    print(f'Tamanho: {os.path.getsize(caminho) / 1024:.0f} KB')
    print('Proteção:', 'criptografado (SQLCipher)' if cifrado else 'SQLite comum (sem cofre)')
    if cifrado:
        print('Para abrir, informe o ID do computador do cliente (--maquina).')


def abrir(banco: str, maquina: str, saida: str) -> None:
    if not os.path.exists(banco):
        raise SystemExit(f'Banco não encontrado: {banco}')
    if os.path.abspath(banco) == os.path.abspath(saida):
        raise SystemExit('A saída precisa ser um arquivo novo (não sobrescreva o original).')
    if os.path.exists(saida):
        os.remove(saida)

    chave = seguranca_banco.chave_banco(maquina)
    origem = sqlcipher.connect(banco)
    try:
        origem.execute(f"PRAGMA key = '{chave}'")
        try:
            origem.execute('SELECT count(*) FROM sqlite_master').fetchone()
        except Exception:
            raise SystemExit('Chave incorreta: o ID do computador não confere com este banco.')
        origem.row_factory = sqlcipher.Row
        alvo = sqlite3.connect(saida)
        try:
            copia_banco.exportar_plano(origem, alvo)
        finally:
            alvo.close()
    finally:
        origem.close()
    print(f'Aberto: {saida}')
    print('Guarde este arquivo com cuidado: ele NÃO tem a proteção do original.')


def listar(caminho: str) -> None:
    con = sqlite3.connect(caminho)
    try:
        for (nome,) in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                'ORDER BY name'):
            n = con.execute(f'SELECT COUNT(*) FROM "{nome}"').fetchone()[0]
            print(f'{nome}: {n} registro(s)')
    finally:
        con.close()


def principal() -> None:
    p = argparse.ArgumentParser(description='Abrir o banco protegido do Oficina 360')
    p.add_argument('--info', metavar='BANCO', help='mostra se o arquivo está criptografado')
    p.add_argument('--banco', metavar='BANCO', help='banco do cliente')
    p.add_argument('--maquina', metavar='ID', help='ID do computador do cliente')
    p.add_argument('--saida', metavar='ARQUIVO', help='SQLite comum de saída')
    p.add_argument('--listar', metavar='ARQUIVO', help='lista tabelas de um SQLite aberto')
    a = p.parse_args()
    if a.info:
        info(a.info)
    elif a.listar:
        listar(a.listar)
    elif a.banco:
        if not a.maquina or not a.saida:
            raise SystemExit('Informe --maquina e --saida junto com --banco.')
        abrir(a.banco, a.maquina, a.saida)
    else:
        p.print_help()


if __name__ == '__main__':
    principal()

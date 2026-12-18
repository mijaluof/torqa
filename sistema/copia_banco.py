"""Cópia de um banco SQLCipher para um SQLite comum (legível).

Usada pela ferramenta do suporte (`vendedor/abrir_banco.py`) para atender um
pedido de recuperação ou personalização.

O driver do SQLCipher não expõe `iterdump`, por isso a cópia é feita tabela a
tabela, criando primeiro as tabelas, depois os dados, e por fim índices, views
e triggers.
"""

from __future__ import annotations


def exportar_plano(origem, destino) -> None:
    """`origem` é uma conexão SQLCipher; `destino` é uma conexão sqlite3."""
    objetos = [(r[0], r[1], r[2]) for r in origem.execute(
        "SELECT type, name, sql FROM sqlite_master "
        "WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'")]

    for tipo, _nome, sql in objetos:
        if tipo == 'table':
            destino.execute(sql)

    for tipo, nome, _sql in objetos:
        if tipo != 'table':
            continue
        colunas = [r[1] for r in origem.execute(f'PRAGMA table_info("{nome}")')]
        if not colunas:
            continue
        marcadores = ','.join('?' * len(colunas))
        for linha in origem.execute(f'SELECT * FROM "{nome}"'):
            destino.execute(f'INSERT INTO "{nome}" VALUES ({marcadores})', tuple(linha))

    for tipo, _nome, sql in objetos:
        if tipo in ('index', 'view', 'trigger'):
            destino.execute(sql)

    destino.commit()

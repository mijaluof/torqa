"""Estoque como livro de movimentações.

Nunca se edita um saldo. Entrada, saída, ajuste e perda são linhas novas em
`movimentos`; o saldo é a soma. Correção de erro vira estorno (delta oposto),
preservando o histórico.
"""

from __future__ import annotations

import db
import nucleo


class EstoqueInsuficiente(Exception):
    pass


def _registrar(con, produto_id: str, delta: int, tipo: str, origem_tipo: str = '',
               origem_id: str = '', motivo: str = '', custo_unit: int = 0) -> str:
    if delta == 0:
        raise ValueError('movimentação sem quantidade')
    mid = db.novo_id()
    con.execute(
        'INSERT INTO movimentos (id, produto_id, delta, custo_unit_centavos, tipo, '
        'origem_tipo, origem_id, motivo, usuario, quando) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        (mid, produto_id, int(delta), int(custo_unit), tipo, origem_tipo, origem_id,
         motivo[:300], nucleo.nome_usuario(), db.agora()),
    )
    return mid


def reservar_para_venda(con, produto_id: str, qtd: int, venda_id: str, custo_unit: int = 0) -> None:
    """Chamado dentro da transação da venda. Recusa saldo negativo."""
    if qtd <= 0:
        raise ValueError('quantidade deve ser positiva')
    if db.saldo(con, produto_id) < qtd:
        p = con.execute('SELECT nome FROM produtos WHERE id=?', (produto_id,)).fetchone()
        nome = p['nome'] if p else produto_id
        raise EstoqueInsuficiente(f'Estoque insuficiente para "{nome}"')
    _registrar(con, produto_id, -qtd, 'venda', 'venda', venda_id, 'Venda no balcão', custo_unit)


def devolver_venda(con, produto_id: str, qtd: int, venda_id: str, custo_unit: int = 0) -> None:
    _registrar(con, produto_id, qtd, 'estorno_venda', 'venda', venda_id,
               'Cancelamento de venda', custo_unit)


def baixar_os(con, produto_id: str, qtd: int, os_id: str, custo_unit: int = 0) -> None:
    if db.saldo(con, produto_id) < qtd:
        p = con.execute('SELECT nome FROM produtos WHERE id=?', (produto_id,)).fetchone()
        raise EstoqueInsuficiente(f'Estoque insuficiente para "{p["nome"] if p else produto_id}"')
    _registrar(con, produto_id, -qtd, 'os_consumo', 'os', os_id, 'Peça aplicada na OS', custo_unit)


def devolver_os(con, produto_id: str, qtd: int, os_id: str, custo_unit: int = 0) -> None:
    _registrar(con, produto_id, qtd, 'estorno_os', 'os', os_id, 'Cancelamento de OS', custo_unit)


def entrada(con, produto_id: str, qtd: int, custo_unit: int = 0, motivo: str = 'Compra/entrada',
            origem_tipo: str = 'manual', origem_id: str = '') -> str:
    nucleo.exigir('estoque_mov')
    nucleo.inteiro(qtd, 'quantidade', 1, 1_000_000)
    with db.transacao(con):
        mid = _registrar(con, produto_id, qtd, 'entrada', origem_tipo, origem_id, motivo, custo_unit)
        nucleo.auditar(con, 'estoque_entrada', 'produto', produto_id, f'+{qtd} {motivo}')
    return mid


def saida_manual(con, produto_id: str, qtd: int, motivo: str) -> str:
    nucleo.exigir('estoque_mov')
    if not motivo.strip():
        raise ValueError('informe o motivo da baixa')
    with db.transacao(con):
        if db.saldo(con, produto_id) < qtd:
            raise EstoqueInsuficiente('Estoque insuficiente para esta baixa')
        mid = _registrar(con, produto_id, -qtd, 'saida', 'manual', '', motivo)
        nucleo.auditar(con, 'estoque_saida', 'produto', produto_id, f'-{qtd} {motivo}')
    return mid


def ajustar(con, produto_id: str, saldo_novo: int, motivo: str = 'Ajuste de inventário') -> str:
    nucleo.exigir('estoque_mov')
    if not motivo.strip():
        raise ValueError('informe o motivo do ajuste')
    with db.transacao(con):
        atual = db.saldo(con, produto_id)
        delta = int(saldo_novo) - atual
        if delta == 0:
            raise ValueError('o saldo informado é igual ao atual')
        mid = _registrar(con, produto_id, delta, 'ajuste', 'inventario', '', motivo)
        nucleo.auditar(con, 'estoque_ajuste', 'produto', produto_id, f'{atual} -> {saldo_novo}')
    return mid


def estornar(con, movimento_id: str, motivo: str) -> str:
    nucleo.exigir('estoque_mov')
    m = con.execute('SELECT * FROM movimentos WHERE id=?', (movimento_id,)).fetchone()
    if not m:
        raise ValueError('movimento não encontrado')
    with db.transacao(con):
        mid = _registrar(con, m['produto_id'], -int(m['delta']), 'estorno', 'estorno',
                         m['id'], motivo or 'Estorno de movimentação', m['custo_unit_centavos'])
        nucleo.auditar(con, 'estoque_estorno', 'movimento', movimento_id, motivo)
    return mid


def movimentos(con, produto_id: str | None = None, limite: int = 400):
    if produto_id:
        return con.execute(
            'SELECT m.*, p.nome AS produto_nome FROM movimentos m '
            'JOIN produtos p ON p.id=m.produto_id WHERE m.produto_id=? '
            'ORDER BY m.quando DESC LIMIT ?',
            (produto_id, limite),
        ).fetchall()
    return con.execute(
        'SELECT m.*, p.nome AS produto_nome FROM movimentos m '
        'JOIN produtos p ON p.id=m.produto_id ORDER BY m.quando DESC LIMIT ?',
        (limite,),
    ).fetchall()

"""Catálogo de serviços (mão de obra): CRUD com auditoria e exclusão segura."""

from __future__ import annotations

import db
import nucleo
from nucleo import LIMITES, texto


def _horas(valor) -> float:
    s = str(valor if valor is not None else '').strip().replace(',', '.')
    if not s:
        return 1.0
    try:
        h = float(s)
    except ValueError:
        raise ValueError('horas inválidas')
    if h < 0 or h > 1000:
        raise ValueError('horas devem ficar entre 0 e 1000')
    return round(h, 2)


def salvar_servico(con, dados: dict, servico_id: str | None = None) -> str:
    """Cria ou edita um serviço do catálogo (permissão de OS e auditoria)."""
    nucleo.exigir('os_criar')
    nome = texto(dados.get('nome'), 'nome', LIMITES['nome'], True)
    descricao = texto(dados.get('descricao'), 'descrição', 400)
    horas = _horas(dados.get('horas'))
    preco = nucleo.para_centavos(dados.get('preco') or 0)
    if preco < 0:
        raise ValueError('preço não pode ser negativo')
    with db.transacao(con):
        if servico_id:
            atual = con.execute('SELECT * FROM servicos WHERE id=?', (servico_id,)).fetchone()
            if not atual:
                raise ValueError('serviço inexistente')
            con.execute(
                'UPDATE servicos SET nome=?, descricao=?, horas=?, preco_centavos=? WHERE id=?',
                (nome, descricao, horas, preco, servico_id))
            nucleo.auditar(con, 'servico_editado', 'servico', servico_id, nome)
        else:
            servico_id = db.novo_id()
            con.execute(
                'INSERT INTO servicos (id, nome, descricao, horas, preco_centavos, ativo, criado_em) '
                'VALUES (?, ?, ?, ?, ?, 1, ?)',
                (servico_id, nome, descricao, horas, preco, db.agora()))
            nucleo.auditar(con, 'servico_criado', 'servico', servico_id, nome)
    return servico_id


def buscar_servicos(con, termo: str = '', limite: int = 300, incluir_inativos: bool = False):
    sql = 'SELECT * FROM servicos WHERE 1=1'
    args: list = []
    if not incluir_inativos:
        sql += ' AND ativo=1'
    if termo:
        sql += ' AND (nome LIKE ? OR descricao LIKE ?)'
        t = f'%{termo.strip()}%'
        args += [t, t]
    sql += ' ORDER BY nome LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def servico(con, servico_id: str):
    return con.execute('SELECT * FROM servicos WHERE id=?', (servico_id,)).fetchone()


def servico_tem_historico(con, servico_id: str) -> bool:
    """Considera histórico quando o nome do serviço já aparece em alguma OS."""
    s = servico(con, servico_id)
    if not s:
        return False
    return bool(con.execute(
        'SELECT 1 FROM os_servicos WHERE descricao=? COLLATE NOCASE LIMIT 1', (s['nome'],)).fetchone())


def excluir_servico(con, servico_id: str) -> dict:
    """Com uso em OS, desativa; sem uso, apaga o cadastro de verdade."""
    nucleo.exigir('os_criar')
    s = servico(con, servico_id)
    if not s:
        raise ValueError('serviço inexistente')
    histórico = servico_tem_historico(con, servico_id)
    with db.transacao(con):
        if histórico:
            con.execute('UPDATE servicos SET ativo=0 WHERE id=?', (servico_id,))
            nucleo.auditar(con, 'servico_desativado', 'servico', servico_id,
                           f'{s["nome"]} · usado em OS; histórico preservado')
            return {'acao': 'desativado', 'historico': True, 'nome': s['nome']}
        con.execute('DELETE FROM servicos WHERE id=?', (servico_id,))
        nucleo.auditar(con, 'servico_excluido', 'servico', servico_id,
                       f'{s["nome"]} · excluído definitivamente')
    return {'acao': 'excluido', 'historico': False, 'nome': s['nome']}

"""Ordens de serviço, orçamento com versões e aprovação.

Regras que o módulo garante (não só a tela):

* peça só baixa do estoque na execução, uma única vez (`baixada`);
* serviço adicional em OS já aprovada nasce pendente e não pode ser executado
  sem nova aprovação;
* cancelar a OS devolve as peças por movimento de estorno;
* orçamento guarda versões: cada alteração gera uma nova, com totais congelados.
"""

from __future__ import annotations

import db
import estoque
import nucleo

STATUS = {
    'aberta': 'Aberta',
    'em_diagnostico': 'Em diagnóstico',
    'aguardando_aprovacao': 'Aguardando aprovação',
    'aguardando_pecas': 'Aguardando peças',
    'aprovada': 'Aprovada',
    'em_execucao': 'Em execução',
    'inspecao': 'Inspeção final',
    'concluida': 'Concluída',
    'entregue': 'Entregue',
    'cancelada': 'Cancelada',
}

CHECKLIST_PADRAO = (
    'Carroceria', 'Pneus', 'Rodas', 'Vidros', 'Faróis', 'Interior',
    'Combustível', 'Acessórios/objetos',
)


class OSErrorNegocio(Exception):
    pass


def criar_os(con, cliente_id: str, veiculo_id: str, queixa: str = '', km=None,
             mecanico: str = '', responsavel: str = '', prazo: str = '',
             checklist: bool = True) -> str:
    nucleo.exigir('os_criar')
    v = con.execute('SELECT * FROM veiculos WHERE id=? AND ativo=1', (veiculo_id,)).fetchone()
    if not v:
        raise OSErrorNegocio('veículo não encontrado')
    if v['cliente_id'] != cliente_id:
        raise OSErrorNegocio('o veículo não pertence ao cliente selecionado')
    with db.transacao(con):
        oid = db.novo_id()
        numero = db.proximo_numero(con, 'ordens')
        con.execute(
            'INSERT INTO ordens (id, numero, cliente_id, veiculo_id, km_entrada, queixa, status, '
            'responsavel, mecanico, prazo, aberta_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (oid, numero, cliente_id, veiculo_id,
             nucleo.inteiro(km, 'km', 0, 5_000_000) if km not in (None, '') else (v['km'] or None),
             nucleo.texto(queixa, 'queixa', nucleo.LIMITES['observacao']),
             'aberta', responsavel, mecanico, prazo, db.agora()),
        )
        if checklist:
            for item in CHECKLIST_PADRAO:
                con.execute(
                    'INSERT INTO os_checklist (id, os_id, item) VALUES (?, ?, ?)',
                    (db.novo_id(), oid, item),
                )
        nucleo.auditar(con, 'os_criada', 'os', oid, f'OS #{numero}')
    return oid


def os(con, os_id: str):
    return con.execute(
        'SELECT o.*, c.nome AS cliente_nome, c.telefone AS cliente_telefone, '
        'v.placa, v.marca, v.modelo, v.ano_mod FROM ordens o '
        'JOIN clientes c ON c.id=o.cliente_id JOIN veiculos v ON v.id=o.veiculo_id '
        'WHERE o.id=?', (os_id,)
    ).fetchone()


def listar_os(con, termo: str = '', status: str = '', limite: int = 300):
    sql = (
        'SELECT o.*, c.nome AS cliente_nome, v.placa, v.marca, v.modelo FROM ordens o '
        'JOIN clientes c ON c.id=o.cliente_id JOIN veiculos v ON v.id=o.veiculo_id WHERE 1=1'
    )
    args: list = []
    if termo:
        sql += ' AND (CAST(o.numero AS TEXT) LIKE ? OR c.nome LIKE ? OR v.placa LIKE ?)'
        t = f'%{termo}%'
        args += [t, t, t]
    if status:
        sql += ' AND o.status=?'
        args.append(status)
    sql += ' ORDER BY o.aberta_em DESC LIMIT ?'
    args.append(int(limite))
    return con.execute(sql, args).fetchall()


def adicionar_servico(con, os_id: str, descricao: str, horas: float = 0,
                      valor_mao_obra=0, responsavel: str = '') -> str:
    nucleo.exigir('os_criar')
    o = os(con, os_id)
    if not o or o['status'] in ('entregue', 'cancelada'):
        raise OSErrorNegocio('OS não aceita novos serviços no estado atual')
    valor = nucleo.para_centavos(valor_mao_obra)
    if valor < 0:
        raise ValueError('valor de mão de obra inválido')
    with db.transacao(con):
        sid = db.novo_id()
        aprovado = 1 if o['status'] in ('aberta',) else 0
        con.execute(
            'INSERT INTO os_servicos (id, os_id, descricao, horas, valor_mao_obra_centavos, '
            'responsavel, status, aprovado) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (sid, os_id, nucleo.texto(descricao, 'descrição', 200, True), float(horas or 0),
             valor, responsavel, 'previsto', aprovado),
        )
        nucleo.auditar(con, 'os_servico_adicionado', 'os', os_id,
                       f'{descricao} — {nucleo.reais(valor)}')
    return sid


def adicionar_peca(con, os_id: str, produto_id: str, qtd: int, preco_unit=None) -> str:
    nucleo.exigir('os_criar')
    o = os(con, os_id)
    if not o or o['status'] in ('entregue', 'cancelada'):
        raise OSErrorNegocio('OS não aceita novas peças no estado atual')
    p = con.execute('SELECT * FROM produtos WHERE id=? AND ativo=1', (produto_id,)).fetchone()
    if not p:
        raise OSErrorNegocio('produto não encontrado')
    qtd = nucleo.inteiro(qtd, 'quantidade', 1, 1_000_000)
    preco = nucleo.para_centavos(preco_unit) if preco_unit not in (None, '') else int(p['preco_centavos'])
    if preco <= 0:
        raise OSErrorNegocio('produto sem preço de venda')
    with db.transacao(con):
        pid = db.novo_id()
        con.execute(
            'INSERT INTO os_pecas (id, os_id, produto_id, descricao, qtd, preco_unit_centavos, '
            'custo_unit_centavos, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (pid, os_id, produto_id, p['nome'], qtd, preco, int(p['custo_centavos']), 'prevista'),
        )
        nucleo.auditar(con, 'os_peca_adicionada', 'os', os_id, f'{qtd}x {p["nome"]}')
    return pid


def remover_item(con, os_id: str, item_id: str, tipo: str) -> None:
    nucleo.exigir('os_criar')
    tabela = 'os_servicos' if tipo == 'servico' else 'os_pecas'
    row = con.execute(f'SELECT * FROM {tabela} WHERE id=? AND os_id=?', (item_id, os_id)).fetchone()
    if not row:
        raise OSErrorNegocio('item não encontrado')
    if tipo == 'peca' and row['baixada']:
        raise OSErrorNegocio('peça já baixada; cancele a OS para estornar')
    with db.transacao(con):
        con.execute(f'DELETE FROM {tabela} WHERE id=?', (item_id,))
        nucleo.auditar(con, 'os_item_removido', 'os', os_id, f'{tipo}: {row["descricao"]}')


def totais(con, os_id: str) -> dict:
    pecas = con.execute(
        'SELECT COALESCE(SUM(qtd*preco_unit_centavos),0) AS v, COALESCE(SUM(qtd*custo_unit_centavos),0) AS c '
        'FROM os_pecas WHERE os_id=?', (os_id,)
    ).fetchone()
    mao = con.execute(
        'SELECT COALESCE(SUM(valor_mao_obra_centavos),0) AS v, COALESCE(SUM(horas),0) AS h '
        'FROM os_servicos WHERE os_id=?', (os_id,)
    ).fetchone()
    return {
        'pecas': int(pecas['v']), 'custo_pecas': int(pecas['c']),
        'mao_obra': int(mao['v']), 'horas': float(mao['h']),
        'total': int(pecas['v']) + int(mao['v']),
        'lucro': int(pecas['v']) + int(mao['v']) - int(pecas['c']),
    }


def gerar_orcamento(con, os_id: str, desconto=0) -> dict:
    nucleo.exigir('os_criar')
    o = os(con, os_id)
    if not o or o['status'] in ('entregue', 'cancelada'):
        raise OSErrorNegocio('OS não permite orçamento no estado atual')
    desc = nucleo.para_centavos(desconto)
    t = totais(con, os_id)
    total = t['total'] - desc
    if total < 0:
        raise OSErrorNegocio('desconto maior que o total')
    with db.transacao(con):
        versao = con.execute(
            'SELECT COALESCE(MAX(versao),0)+1 AS v FROM orcamentos WHERE os_id=?', (os_id,)
        ).fetchone()['v']
        oid = db.novo_id()
        con.execute(
            'INSERT INTO orcamentos (id, os_id, versao, total_pecas_centavos, total_mao_centavos, '
            'desconto_centavos, total_centavos, status, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (oid, os_id, int(versao), t['pecas'], t['mao_obra'], desc, total, 'aguardando', db.agora()),
        )
        con.execute(
            "UPDATE ordens SET status='aguardando_aprovacao' WHERE id=? AND status IN "
            "('aberta','em_diagnostico','aguardando_pecas')", (os_id,)
        )
        nucleo.auditar(con, 'orcamento_gerado', 'os', os_id,
                       f'versão {versao} — {nucleo.reais(total)}')
    return {'id': oid, 'versao': int(versao), 'total': total}


def orcamentos(con, os_id: str):
    return con.execute('SELECT * FROM orcamentos WHERE os_id=? ORDER BY versao DESC', (os_id,)).fetchall()


def aprovar_orcamento(con, orcamento_id: str, por: str = 'Cliente (presencial)') -> None:
    nucleo.exigir('os_aprovar')
    orc = con.execute('SELECT * FROM orcamentos WHERE id=?', (orcamento_id,)).fetchone()
    if not orc:
        raise OSErrorNegocio('orçamento não encontrado')
    if orc['status'] == 'aprovado':
        raise OSErrorNegocio('orçamento já aprovado')
    with db.transacao(con):
        con.execute(
            "UPDATE orcamentos SET status='aprovado', aprovado_em=?, aprovado_por=? WHERE id=?",
            (db.agora(), nucleo.texto(por, 'aprovado por', 120), orcamento_id),
        )
        con.execute('UPDATE os_servicos SET aprovado=1 WHERE os_id=?', (orc['os_id'],))
        con.execute("UPDATE os_pecas SET status='aprovada' WHERE os_id=?", (orc['os_id'],))
        con.execute("UPDATE ordens SET status='aprovada' WHERE id=?", (orc['os_id'],))
        nucleo.auditar(con, 'orcamento_aprovado', 'os', orc['os_id'],
                       f'versão {orc["versao"]} por {por}')


def recusar_orcamento(con, orcamento_id: str, motivo: str = '') -> None:
    nucleo.exigir('os_aprovar')
    orc = con.execute('SELECT * FROM orcamentos WHERE id=?', (orcamento_id,)).fetchone()
    if not orc:
        raise OSErrorNegocio('orçamento não encontrado')
    with db.transacao(con):
        con.execute("UPDATE orcamentos SET status='recusado' WHERE id=?", (orcamento_id,))
        nucleo.auditar(con, 'orcamento_recusado', 'os', orc['os_id'], motivo)


def iniciar_execucao(con, os_id: str) -> None:
    """Baixa do estoque as peças aprovadas — uma única vez por peça."""
    nucleo.exigir('os_executar')
    o = os(con, os_id)
    if not o:
        raise OSErrorNegocio('OS não encontrada')
    if o['status'] == 'cancelada':
        raise OSErrorNegocio('OS cancelada')
    pendentes = con.execute(
        'SELECT COUNT(*) AS n FROM os_servicos WHERE os_id=? AND aprovado=0', (os_id,)
    ).fetchone()['n']
    if pendentes:
        raise OSErrorNegocio('há serviço aguardando aprovação; não é possível executar')
    with db.transacao(con):
        pecas = con.execute(
            "SELECT * FROM os_pecas WHERE os_id=? AND baixada=0", (os_id,)
        ).fetchall()
        for p in pecas:
            estoque.baixar_os(con, p['produto_id'], int(p['qtd']), os_id,
                              int(p['custo_unit_centavos']))
            con.execute("UPDATE os_pecas SET baixada=1, status='aplicada' WHERE id=?", (p['id'],))
        con.execute("UPDATE ordens SET status='em_execucao' WHERE id=?", (os_id,))
        nucleo.auditar(con, 'os_execucao_iniciada', 'os', os_id, f'{len(pecas)} peça(s) baixada(s)')


def concluir_servico(con, servico_id: str) -> None:
    nucleo.exigir('os_executar')
    s = con.execute('SELECT * FROM os_servicos WHERE id=?', (servico_id,)).fetchone()
    if not s:
        raise OSErrorNegocio('serviço não encontrado')
    if not s['aprovado']:
        raise OSErrorNegocio('serviço não aprovado não pode ser marcado como executado')
    with db.transacao(con):
        con.execute(
            "UPDATE os_servicos SET status='executado', executado_em=? WHERE id=?",
            (db.agora(), servico_id),
        )
        nucleo.auditar(con, 'os_servico_executado', 'os', s['os_id'], s['descricao'])


def salvar_diagnostico(con, os_id: str, queixa: str, diagnostico: str = '') -> None:
    """Guarda o problema relatado e o diagnóstico enquanto a OS não foi encerrada."""
    nucleo.exigir('os_criar')
    o = os(con, os_id)
    if not o:
        raise OSErrorNegocio('OS não encontrada')
    if o['status'] in ('entregue', 'cancelada'):
        raise OSErrorNegocio('OS encerrada; não dá para editar o problema')
    limite = nucleo.LIMITES['observacao']
    q = nucleo.texto(queixa, 'queixa', limite)
    d = nucleo.texto(diagnostico, 'diagnóstico', limite)
    with db.transacao(con):
        con.execute('UPDATE ordens SET queixa=?, diagnostico=? WHERE id=?', (q, d, os_id))
        nucleo.auditar(con, 'os_diagnostico', 'os', os_id, 'queixa e diagnóstico atualizados')


def mudar_status(con, os_id: str, novo: str) -> None:
    nucleo.exigir('os_executar')
    if novo not in STATUS:
        raise OSErrorNegocio('status inválido')
    with db.transacao(con):
        con.execute('UPDATE ordens SET status=? WHERE id=?', (novo, os_id))
        if novo == 'concluida':
            con.execute('UPDATE ordens SET concluida_em=? WHERE id=?', (db.agora(), os_id))
        if novo == 'entregue':
            con.execute('UPDATE ordens SET entregue_em=? WHERE id=?', (db.agora(), os_id))
        nucleo.auditar(con, 'os_status', 'os', os_id, STATUS[novo])


def cancelar_os(con, os_id: str, motivo: str) -> None:
    nucleo.exigir('os_cancelar')
    motivo = nucleo.texto(motivo, 'motivo', 300, True)
    with db.transacao(con):
        o = os(con, os_id)
        if not o:
            raise OSErrorNegocio('OS não encontrada')
        if o['status'] == 'cancelada':
            raise OSErrorNegocio('OS já cancelada')
        pecas = con.execute(
            'SELECT * FROM os_pecas WHERE os_id=? AND baixada=1', (os_id,)
        ).fetchall()
        for p in pecas:
            estoque.devolver_os(con, p['produto_id'], int(p['qtd']), os_id,
                                int(p['custo_unit_centavos']))
            con.execute('UPDATE os_pecas SET baixada=0, status=? WHERE id=?', ('estornada', p['id']))
        con.execute(
            "UPDATE ordens SET status='cancelada', cancelada_em=?, motivo_cancelamento=? WHERE id=?",
            (db.agora(), motivo, os_id),
        )
        nucleo.auditar(con, 'os_cancelada', 'os', os_id, f'{motivo} — {len(pecas)} peça(s) estornada(s)')


def excluir_os(con, os_id: str) -> None:
    """Apaga uma OS já encerrada (concluída, entregue ou cancelada).

    Remove só a ficha da OS (serviços, peças, checklist e orçamentos). O estoque
    já baixado e os pagamentos já recebidos NÃO são desfeitos: o caixa e o livro
    de estoque continuam corretos. A exclusão fica registrada na auditoria.
    """
    nucleo.exigir('os_cancelar')
    with db.transacao(con):
        o = os(con, os_id)
        if not o:
            raise OSErrorNegocio('OS não encontrada')
        if o['status'] not in ('concluida', 'entregue', 'cancelada'):
            raise OSErrorNegocio('só é possível excluir OS concluída, entregue ou cancelada')
        total = totais(con, os_id)['total']
        for tabela in ('os_servicos', 'os_pecas', 'os_checklist', 'orcamentos'):
            con.execute(f'DELETE FROM {tabela} WHERE os_id=?', (os_id,))
        con.execute('UPDATE agenda SET os_id=NULL WHERE os_id=?', (os_id,))
        con.execute('DELETE FROM ordens WHERE id=?', (os_id,))
        nucleo.auditar(
            con, 'os_excluida', 'os', os_id,
            f'OS #{o["numero"]} · {o["cliente_nome"]} · {o["placa"]} · '
            f'{STATUS.get(o["status"], o["status"])} · total {total} centavos')


def servicos(con, os_id: str):
    return con.execute('SELECT * FROM os_servicos WHERE os_id=? ORDER BY rowid', (os_id,)).fetchall()


def pecas(con, os_id: str):
    return con.execute('SELECT * FROM os_pecas WHERE os_id=? ORDER BY rowid', (os_id,)).fetchall()


def checklist(con, os_id: str):
    return con.execute('SELECT * FROM os_checklist WHERE os_id=? ORDER BY rowid', (os_id,)).fetchall()


def marcar_checklist(con, item_id: str, estado: str, observacao: str = '') -> None:
    nucleo.exigir('os_criar')
    if estado not in ('ok', 'avaria', 'na'):
        raise ValueError('estado inválido')
    with db.transacao(con):
        con.execute(
            'UPDATE os_checklist SET estado=?, observacao=? WHERE id=?',
            (estado, nucleo.texto(observacao, 'observação', 300), item_id),
        )


def historico_veiculo(con, veiculo_id: str):
    return con.execute(
        'SELECT * FROM ordens WHERE veiculo_id=? ORDER BY aberta_em DESC', (veiculo_id,)
    ).fetchall()

# --------------------------------------------------------------------------
# Agenda
# --------------------------------------------------------------------------

def agendar(con, cliente_id: str, veiculo_id: str, inicio: str, fim: str,
            descricao: str = '') -> str:
    nucleo.exigir('agenda')
    if not inicio or not fim:
        raise ValueError('informe início e fim')
    if fim <= inicio:
        raise ValueError('o fim deve ser depois do início')
    conflito = con.execute(
        "SELECT COUNT(*) AS n FROM agenda WHERE status NOT IN ('cancelado','nao_compareceu') "
        "AND inicio < ? AND fim > ?", (fim, inicio)
    ).fetchone()['n']
    if conflito:
        raise OSErrorNegocio('já existe agendamento nesse horário')
    with db.transacao(con):
        aid = db.novo_id()
        con.execute(
            'INSERT INTO agenda (id, cliente_id, veiculo_id, inicio, fim, descricao, criado_em) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (aid, cliente_id or None, veiculo_id or None, inicio, fim,
             nucleo.texto(descricao, 'descrição', 300), db.agora()),
        )
        nucleo.auditar(con, 'agendamento_criado', 'agenda', aid, f'{inicio} — {descricao}')
    return aid


STATUS_AGENDA = ('solicitado', 'confirmado', 'em_execucao', 'concluido', 'cancelado', 'nao_compareceu')
AGENDA_ROTULOS = {
    'solicitado': 'Solicitado', 'confirmado': 'Confirmado', 'em_execucao': 'Em execução',
    'concluido': 'Concluído', 'cancelado': 'Cancelado', 'nao_compareceu': 'Não compareceu',
}


def agendamentos(con, dia: str = ''):
    sql = (
        'SELECT a.*, c.nome AS cliente_nome, v.placa FROM agenda a '
        'LEFT JOIN clientes c ON c.id=a.cliente_id LEFT JOIN veiculos v ON v.id=a.veiculo_id'
    )
    args: list = []
    if dia:
        sql += ' WHERE date(a.inicio)=date(?)'
        args.append(dia)
    sql += ' ORDER BY a.inicio'
    return con.execute(sql, args).fetchall()


def agendamento(con, aid: str):
    return con.execute(
        'SELECT a.*, c.nome AS cliente_nome, v.placa FROM agenda a '
        'LEFT JOIN clientes c ON c.id=a.cliente_id LEFT JOIN veiculos v ON v.id=a.veiculo_id '
        'WHERE a.id=?', (aid,)).fetchone()


def salvar_agendamento(con, dados: dict, aid: str | None = None) -> str:
    """Cria ou edita um agendamento, recusando conflito de horário com outro ativo."""
    nucleo.exigir('agenda')
    inicio = str(dados.get('inicio') or '').strip()
    fim = str(dados.get('fim') or '').strip()
    if not inicio or not fim:
        raise ValueError('informe início e fim')
    if fim <= inicio:
        raise ValueError('o fim deve ser depois do início')
    status = str(dados.get('status') or 'solicitado').strip()
    if status not in STATUS_AGENDA:
        raise ValueError('situação inválida')
    descricao = nucleo.texto(dados.get('descricao'), 'descrição', 300, True)
    cliente_id = dados.get('cliente_id') or None
    veiculo_id = dados.get('veiculo_id') or None
    if cliente_id and not con.execute('SELECT 1 FROM clientes WHERE id=?', (cliente_id,)).fetchone():
        raise ValueError('cliente inexistente')
    if veiculo_id and not con.execute('SELECT 1 FROM veiculos WHERE id=?', (veiculo_id,)).fetchone():
        raise ValueError('veículo inexistente')
    if status not in ('cancelado', 'nao_compareceu'):
        sql = ("SELECT COUNT(*) AS n FROM agenda WHERE status NOT IN ('cancelado','nao_compareceu') "
               'AND inicio < ? AND fim > ?')
        args = [fim, inicio]
        if aid:
            sql += ' AND id<>?'
            args.append(aid)
        if con.execute(sql, args).fetchone()['n']:
            raise OSErrorNegocio('já existe agendamento nesse horário')
    with db.transacao(con):
        if aid:
            if not con.execute('SELECT 1 FROM agenda WHERE id=?', (aid,)).fetchone():
                raise ValueError('agendamento inexistente')
            con.execute(
                'UPDATE agenda SET cliente_id=?, veiculo_id=?, inicio=?, fim=?, status=?, descricao=? '
                'WHERE id=?', (cliente_id, veiculo_id, inicio, fim, status, descricao, aid))
            nucleo.auditar(con, 'agendamento_editado', 'agenda', aid,
                           f'{inicio} · {status} — {descricao}')
        else:
            aid = db.novo_id()
            con.execute(
                'INSERT INTO agenda (id, cliente_id, veiculo_id, inicio, fim, status, descricao, criado_em) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (aid, cliente_id, veiculo_id, inicio, fim, status, descricao, db.agora()))
            nucleo.auditar(con, 'agendamento_criado', 'agenda', aid, f'{inicio} — {descricao}')
    return aid


def excluir_agendamento(con, aid: str) -> None:
    """Remove o agendamento da agenda (não há histórico financeiro/estoque ligado a ele)."""
    nucleo.exigir('agenda')
    a = con.execute('SELECT * FROM agenda WHERE id=?', (aid,)).fetchone()
    if not a:
        raise ValueError('agendamento inexistente')
    with db.transacao(con):
        con.execute('DELETE FROM agenda WHERE id=?', (aid,))
        nucleo.auditar(con, 'agendamento_excluido', 'agenda', aid,
                       f'{a["inicio"]} — {a["descricao"]}')

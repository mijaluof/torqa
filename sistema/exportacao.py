"""Exportação de cadastros e contas para CSV (; em UTF-8) ou XLSX, e modelos de planilha."""

from __future__ import annotations

import csv
import os
from datetime import datetime

import db
import nucleo


def _reais(centavos) -> str:
    return f'{int(centavos or 0) / 100:.2f}'.replace('.', ',')


def linhas_produtos(con):
    cabecalho = ['nome', 'marca', 'categoria', 'unidade', 'sku', 'ean', 'oem',
                 'codigo fabricante', 'ncm', 'custo', 'preço venda', 'estoque minimo',
                 'estoque maximo', 'quantidade', 'localizacao', 'fornecedor', 'data da compra']
    linhas = []
    for p in con.execute(
            "SELECT p.*, COALESCE((SELECT SUM(m.delta) FROM movimentos m WHERE m.produto_id=p.id),0) AS saldo "
            "FROM produtos p WHERE p.ativo=1 ORDER BY p.nome").fetchall():
        linhas.append([
            p['nome'], p['marca'], p['categoria'], p['unidade'], p['sku'], p['ean'], p['oem'],
            p['cod_fabricante'], (p['ncm'] if 'ncm' in p.keys() else ''), _reais(p['custo_centavos']),
            _reais(p['preco_centavos']), p['estoque_min'], p['estoque_max'], int(p['saldo']),
            p['localizacao'], p['fornecedor'], p['data_compra'] or '',
        ])
    return cabecalho, linhas


def linhas_clientes(con):
    cabecalho = ['nome', 'tipo', 'documento', 'telefone', 'whatsapp', 'email', 'endereco',
                 'observacoes', 'consentimento']
    linhas = []
    for c in con.execute('SELECT * FROM clientes WHERE ativo=1 ORDER BY nome').fetchall():
        linhas.append([
            c['nome'], c['tipo'], c['documento'], c['telefone'], c['whatsapp'], c['email'],
            c['endereco'], c['observacoes'], 'Sim' if c['consentimento'] else 'Não',
        ])
    return cabecalho, linhas


def linhas_veiculos(con):
    cabecalho = ['cliente', 'placa', 'marca', 'modelo', 'versao', 'ano_fab', 'ano_mod',
                 'motor', 'combustivel', 'cambio', 'km', 'chassi', 'cor', 'observacoes']
    linhas = []
    for v in con.execute(
            'SELECT v.*, c.nome AS cliente_nome FROM veiculos v '
            'LEFT JOIN clientes c ON c.id=v.cliente_id WHERE v.ativo=1 ORDER BY c.nome, v.placa').fetchall():
        linhas.append([
            v['cliente_nome'] or '', v['placa'], v['marca'], v['modelo'], v['versao'],
            v['ano_fab'] if v['ano_fab'] is not None else '',
            v['ano_mod'] if v['ano_mod'] is not None else '', v['motor'], v['combustivel'],
            v['cambio'], v['km'] if v['km'] is not None else '', v['chassi'], v['cor'],
            v['observacoes'],
        ])
    return cabecalho, linhas


def linhas_fornecedores(con):
    cabecalho = ['nome', 'cnpj', 'telefone', 'email', 'contato', 'prazo_dias', 'observacoes']
    linhas = []
    for f in con.execute('SELECT * FROM fornecedores WHERE ativo=1 ORDER BY nome').fetchall():
        linhas.append([f['nome'], f['cnpj'], f['telefone'], f['email'], f['contato'],
                       f['prazo_dias'], f['observacoes']])
    return cabecalho, linhas


def linhas_contas(con, tipo: str):
    cabecalho = ['tipo', 'descricao', 'parceiro', 'parcela', 'vencimento', 'valor',
                 'situacao', 'pago_em', 'valor_pago', 'forma', 'origem']
    linhas = []
    for p in con.execute(
            'SELECT p.*, c.tipo, c.descricao, c.parceiro, c.origem_tipo FROM conta_parcelas p '
            'JOIN contas c ON c.id=p.conta_id WHERE c.tipo=? AND c.ativo=1 '
            'ORDER BY p.vencimento, c.descricao, p.numero', (tipo,)).fetchall():
        if p['pago_em']:
            sit = 'Pago parcial' if int(p['valor_pago_centavos'] or 0) < int(p['valor_centavos'] or 0) else 'Pago'
        else:
            sit = 'Vencido' if str(p['vencimento'])[:10] < db.agora()[:10] else 'Em aberto'
        linhas.append([
            tipo, p['descricao'], p['parceiro'], p['numero'], p['vencimento'],
            _reais(p['valor_centavos']), sit, p['pago_em'] or '',
            _reais(p['valor_pago_centavos']) if p['pago_em'] else '', p['forma'], p['origem_tipo'],
        ])
    return cabecalho, linhas


EXPORTADORES = {
    'produtos': (linhas_produtos, 'produtos', 'Produtos'),
    'clientes': (linhas_clientes, 'clientes', 'Clientes'),
    'veiculos': (linhas_veiculos, 'veiculos', 'Veículos'),
    'fornecedores': (linhas_fornecedores, 'fornecedores', 'Fornecedores'),
    'contas_pagar': (lambda con: linhas_contas(con, 'pagar'), 'contas_a_pagar', 'Contas a pagar'),
    'contas_receber': (lambda con: linhas_contas(con, 'receber'), 'contas_a_receber', 'Contas a receber'),
}

MODELOS = {
    'produtos': ['nome', 'marca', 'categoria', 'unidade', 'sku', 'ean', 'oem', 'custo',
                 'preço venda', 'quantidade', 'fornecedor', 'data da compra'],
    'clientes': ['nome', 'tipo', 'documento', 'telefone', 'whatsapp', 'email', 'endereco',
                 'observacoes', 'consentimento'],
    'veiculos': ['cliente', 'placa', 'marca', 'modelo', 'versao', 'ano_fab', 'ano_mod',
                 'motor', 'combustivel', 'cambio', 'km', 'chassi', 'cor', 'observacoes'],
    'fornecedores': ['nome', 'cnpj', 'telefone', 'email', 'contato', 'prazo_dias', 'observacoes'],
}


def _gravar(conteudo_cabecalho: list, linhas: list[list], caminho: str) -> int:
    pasta = os.path.dirname(os.path.abspath(caminho))
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    if caminho.lower().endswith('.xlsx'):
        try:
            import openpyxl
        except ImportError:
            raise ValueError('para Excel, instale openpyxl ou salve como .csv')
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Planilha'
        ws.append(list(conteudo_cabecalho))
        for linha in linhas:
            ws.append([str(v) if v is not None else '' for v in linha])
        wb.save(caminho)
        return len(linhas)
    with open(caminho, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(list(conteudo_cabecalho))
        for linha in linhas:
            w.writerow(['' if v is None else v for v in linha])
    return len(linhas)


def exportar(con, entidade: str, caminho: str) -> dict:
    """Exporta um cadastro/lista para CSV ou XLSX (escolhido pela extensão)."""
    if entidade not in EXPORTADORES:
        raise ValueError('tipo de exportação desconhecido')
    funcao, _base, titulo = EXPORTADORES[entidade]
    cabecalho, linhas = funcao(con)
    n = _gravar(cabecalho, linhas, caminho)
    return {'entidade': entidade, 'titulo': titulo, 'caminho': caminho, 'linhas': n,
            'cabecalho': cabecalho}


def gerar_modelo(entidade: str, caminho: str | None = None) -> str:
    """Gera o modelo em branco (só o cabeçalho) para a entidade pedida."""
    if entidade not in MODELOS:
        raise ValueError('modelo desconhecido')
    cabecalho = MODELOS[entidade]
    if caminho is None:
        pasta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 'modelos')
        os.makedirs(pasta, exist_ok=True)
        caminho = os.path.join(pasta, f'modelo_{entidade}.csv')
    if caminho.lower().endswith('.xlsx'):
        _gravar(cabecalho, [], caminho)
    else:
        _gravar(cabecalho, [], caminho)
    return caminho


def nome_sugerido(entidade: str) -> str:
    base = EXPORTADORES.get(entidade, (None, entidade, 'planilha'))[1]
    return f'{base}_{datetime.now():%Y-%m-%d_%H-%M}.csv'

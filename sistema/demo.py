"""Dados de demonstração, claramente marcados e removíveis."""

from __future__ import annotations

from datetime import date, timedelta

import db
import nucleo

MARCA = '[demonstração]'


def _tabela_ids(con):
    con.execute('CREATE TABLE IF NOT EXISTS demo_ids (tabela TEXT, id TEXT)')


def carregar(con) -> None:
    _tabela_ids(con)
    ja = con.execute("SELECT COUNT(*) AS n FROM demo_ids").fetchone()['n']
    if ja:
        raise ValueError('os dados de demonstração já estão carregados')

    def marcar(tabela, i):
        con.execute('INSERT INTO demo_ids (tabela, id) VALUES (?, ?)', (tabela, i))
        return i

    with db.transacao(con):
        clientes = [
            ('João Pereira', '12345678909', '11987654321', 'joao@exemplo.com',
             'Rua das Flores, 120', 'Gol 2019, som com defeito intermitente'),
            ('Maria Souza', '98765432100', '11976543210', 'maria@exemplo.com',
             'Av. Central, 45', 'Onix 2021'),
            ('Transportes Alfa Ltda', '11222333000181', '1133334444', 'contato@alfa.com',
             'Rod. Anhanguera, km 12', 'Frota de 3 veículos'),
        ]
        cids = []
        for nome, doc, tel, email, end, obs in clientes:
            cid = marcar('clientes', db.novo_id())
            con.execute(
                'INSERT INTO clientes (id, nome, tipo, documento, telefone, email, endereco, '
                'observacoes, consentimento, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)',
                (cid, nome, 'PJ' if len(doc) == 14 else 'PF', doc, tel, email, end,
                 f'{MARCA} {obs}', db.agora()))
            cids.append(cid)

        veiculos = [
            (cids[0], 'ABC1D23', 'Volkswagen', 'Gol', 2018, 2019, '1.6', 'Flex', 'Manual', 85000, 'Branco'),
            (cids[1], 'DEF4G56', 'Chevrolet', 'Onix', 2020, 2021, '1.0', 'Flex', 'Manual', 42000, 'Prata'),
            (cids[2], 'JKL7M89', 'Fiat', 'Fiorino', 2017, 2018, '1.4', 'Flex', 'Manual', 160000, 'Branco'),
        ]
        vids = []
        for cid, placa, marca, modelo, af, am, motor, comb, cambio, km, cor in veiculos:
            vid = marcar('veiculos', db.novo_id())
            con.execute(
                'INSERT INTO veiculos (id, cliente_id, placa, marca, modelo, ano_fab, ano_mod, '
                'motor, combustivel, cambio, km, cor, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (vid, cid, placa, marca, modelo, af, am, motor, comb, cambio, km, cor, db.agora()))
            vids.append(vid)

        produtos = [
            ('DEMO-001', '7891234567890', 'Pastilha de freio dianteira', 'Bosch', 'Freios', 8500, 14900, 4),
            ('DEMO-002', '7891234567891', 'Filtro de óleo', 'Tecfil', 'Filtros', 2200, 3900, 6),
            ('DEMO-003', '7891234567892', 'Óleo 5W30 sintético 1L', 'Mobil', 'Lubrificantes', 3200, 5490, 12),
            ('DEMO-004', '7891234567893', 'Correia dentada', 'Gates', 'Motor', 7800, 12900, 3),
            ('DEMO-005', '7891234567894', 'Vela de ignição', 'NGK', 'Ignição', 1800, 3500, 10),
            ('DEMO-006', '7891234567895', 'Amortecedor dianteiro', 'Monroe', 'Suspensão', 21000, 32900, 2),
            ('DEMO-007', '7891234567896', 'Bateria 60Ah', 'Moura', 'Elétrica', 32000, 45900, 3),
            ('DEMO-008', '7891234567897', 'Lâmpada H4', 'Philips', 'Elétrica', 1500, 3900, 8),
        ]
        pids = []
        for sku, ean, nome, marca, cat, custo, preco, minimo in produtos:
            pid = marcar('produtos', db.novo_id())
            con.execute(
                'INSERT INTO produtos (id, sku, ean, nome, marca, categoria, unidade, '
                'custo_centavos, preco_centavos, estoque_min, localizacao, criado_em) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (pid, sku, ean, nome, marca, cat, 'UN', custo, preco, minimo, 'Prateleira A', db.agora()))
            con.execute(
                'INSERT INTO movimentos (id, produto_id, delta, custo_unit_centavos, tipo, motivo, quando) '
                'VALUES (?, ?, ?, ?, ?, ?, ?)',
                (marcar('movimentos', db.novo_id()), pid, 20, custo, 'entrada', 'Carga inicial de demonstração', db.agora()))
            pids.append(pid)

        compats = [
            (pids[0], 'Volkswagen', 'Gol', 2013, 2023, '1.0/1.6', 'Dianteira'),
            (pids[1], 'Volkswagen', 'Gol', 2013, 2023, '1.0/1.6', 'Motor'),
            (pids[2], 'Volkswagen', 'Gol', 2013, 2023, '1.0/1.6', 'Motor'),
            (pids[3], 'Chevrolet', 'Onix', 2012, 2019, '1.0/1.4', 'Motor'),
            (pids[4], 'Chevrolet', 'Onix', 2012, 2022, '1.0/1.4', 'Motor'),
            (pids[5], 'Fiat', 'Fiorino', 2013, 2021, '1.4', 'Dianteira'),
        ]
        for pid, marca, modelo, de, ate, mot, pos in compats:
            con.execute(
                'INSERT INTO produto_compat (id, produto_id, marca_veiculo, modelo, ano_de, '
                'ano_ate, motorizacao, posicao) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (marcar('produto_compat', db.novo_id()), pid, marca, modelo, de, ate, mot, pos))

        oid = marcar('ordens', db.novo_id())
        con.execute(
            'INSERT INTO ordens (id, numero, cliente_id, veiculo_id, km_entrada, queixa, status, '
            'mecanico, aberta_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (oid, 1, cids[0], vids[0], 85000,
             f'{MARCA} Ruído ao frear e luz de injeção acesa', 'aprovada', 'Carlos', db.agora()))
        con.execute(
            'INSERT INTO os_servicos (id, os_id, descricao, horas, valor_mao_obra_centavos, '
            'responsavel, status, aprovado) VALUES (?, ?, ?, ?, ?, ?, ?, 1)',
            (marcar('os_servicos', db.novo_id()), oid, 'Troca de pastilhas dianteiras', 1.5, 18000, 'Carlos', 'previsto'))
        con.execute(
            'INSERT INTO os_servicos (id, os_id, descricao, horas, valor_mao_obra_centavos, '
            'responsavel, status, aprovado) VALUES (?, ?, ?, ?, ?, ?, ?, 1)',
            (marcar('os_servicos', db.novo_id()), oid, 'Diagnóstico eletrônico', 1, 12000, 'Carlos', 'previsto'))
        con.execute(
            'INSERT INTO os_pecas (id, os_id, produto_id, descricao, qtd, preco_unit_centavos, '
            'custo_unit_centavos, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (marcar('os_pecas', db.novo_id()), oid, pids[0], 'Pastilha de freio dianteira', 1, 14900, 8500, 'aprovada'))
        for item in ('Carroceria', 'Pneus', 'Rodas', 'Vidros', 'Faróis', 'Interior',
                     'Combustível', 'Acessórios/objetos'):
            con.execute(
                'INSERT INTO os_checklist (id, os_id, item) VALUES (?, ?, ?)',
                (marcar('os_checklist', db.novo_id()), oid, item))
        con.execute(
            'INSERT INTO orcamentos (id, os_id, versao, total_pecas_centavos, total_mao_centavos, '
            'desconto_centavos, total_centavos, status, criado_em, aprovado_em, aprovado_por) '
            'VALUES (?, ?, 1, ?, ?, 0, ?, ?, ?, ?, ?)',
            (marcar('orcamentos', db.novo_id()), oid, 14900, 30000, 44900, 'aprovado',
             db.agora(), db.agora(), 'Cliente (presencial)'))

        # Fornecedor, compra recebida e conta a pagar de exemplo
        fid = marcar('fornecedores', db.novo_id())
        con.execute(
            'INSERT INTO fornecedores (id, nome, cnpj, telefone, contato, prazo_dias, '
            'observacoes, criado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (fid, 'Distribuidora Exemplo (demonstração)', '11222333000181',
             '1133334444', 'Vendas', 30, '[demonstração]', db.agora()))
        compid = marcar('compras', db.novo_id())
        con.execute(
            'INSERT INTO compras (id, numero, fornecedor_id, status, data_pedido, '
            'data_recebimento, total_centavos, observacoes, usuario) '
            'VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?)',
            (compid, fid, 'recebido', db.agora()[:10], db.agora(),
             85000, '[demonstração]', 'Miguel'))
        con.execute(
            'INSERT INTO compra_itens (id, compra_id, produto_id, descricao, qtd_pedida, '
            'qtd_recebida, custo_unit_centavos) VALUES (?, ?, ?, ?, 10, 10, 8500)',
            (marcar('compra_itens', db.novo_id()), compid, pids[0], 'Pastilha de freio dianteira'))
        conta_id = marcar('contas', db.novo_id())
        con.execute(
            'INSERT INTO contas (id, tipo, descricao, parceiro, origem_tipo, origem_id, criado_em) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (conta_id, 'pagar', 'Compra #1 — Distribuidora Exemplo',
             'Distribuidora Exemplo', 'compra', compid, db.agora()))
        con.execute(
            'INSERT INTO conta_parcelas (id, conta_id, numero, vencimento, valor_centavos) '
            'VALUES (?, ?, 1, ?, 85000)',
            (marcar('conta_parcelas', db.novo_id()), conta_id,
             (date.today() + timedelta(days=30)).isoformat()))

        db.definir_config(con, 'demo', '1')
        # Não mexe em nome, logo ou cores da loja: a marca do cliente é só dele.
        nucleo.auditar(con, 'demo_carregada', 'sistema', '', 'Dados de demonstração')


def remover(con) -> None:
    _tabela_ids(con)
    with db.transacao(con):
        # ordem inversa de dependência
        for tabela in ('conta_parcelas', 'contas', 'compra_itens', 'compras', 'fornecedores',
                       'despesas', 'pagamentos', 'venda_itens', 'vendas', 'os_checklist',
                       'os_pecas', 'os_servicos', 'orcamentos', 'ordens', 'agenda',
                       'produto_compat', 'movimentos', 'produtos', 'veiculos', 'clientes',
                       'caixa_movs'):
            ids = [r['id'] for r in con.execute(
                'SELECT id FROM demo_ids WHERE tabela=?', (tabela,)).fetchall()]
            for i in ids:
                con.execute(f'DELETE FROM {tabela} WHERE id=?', (i,))
        con.execute('DELETE FROM demo_ids')
        con.execute("DELETE FROM configuracoes WHERE chave='demo'")
        nucleo.auditar(con, 'demo_removida', 'sistema', '', 'Dados de demonstração removidos')

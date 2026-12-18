"""Telas de fornecedores e compras."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import cadastros
import compras
import db
import nucleo
import ui_planilhas
from ui_base import (COR, FONTE, Dialogo, Formulario, Tela, aviso, botao,
                     confirmar, data_br, menu_acoes, moeda, preencher, tabela, titulo_tela, fs)

STATUS_COMPRA = {'pedido': 'Pedido', 'parcial': 'Parcial', 'recebido': 'Recebido',
                 'cancelado': 'Cancelado'}


class ComprasTela(Tela):
    titulo = 'Compras'

    def construir(self):
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 10))
        esq = tk.Frame(topo, bg=COR['fundo'])
        esq.pack(side='left', fill='x', expand=True)
        tk.Label(esq, text='Compras e fornecedores', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(20), 'bold')).pack(anchor='w')
        tk.Label(esq, text='Cadastro de fornecedores e pedidos de compra; receber a compra dá entrada no estoque e gera a conta a pagar.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left').pack(anchor='w', pady=(1, 0))
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill='both', expand=True)
        self.aba_forn = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_ped = tk.Frame(self.abas, bg=COR['fundo'])
        self.abas.add(self.aba_forn, text='  Fornecedores  ')
        self.abas.add(self.aba_ped, text='  Pedidos de compra  ')
        self._montar_fornecedores()
        self._montar_pedidos()

    # ---------------- fornecedores ----------------
    def _montar_fornecedores(self):
        barra = tk.Frame(self.aba_forn, bg=COR['fundo'])
        barra.pack(fill='x', pady=(8, 6))
        botao(barra, '+ Novo fornecedor', self.novo_fornecedor, 'primaria').pack(side='left', padx=3)
        botao(barra, 'Editar', self.editar_fornecedor, 'neutro').pack(side='left', padx=3)
        botao(barra, 'Excluir', self.excluir_fornecedor, 'perigo').pack(side='left', padx=3)
        menu_acoes(barra, [
            ('Exportar planilha (CSV/XLSX)', lambda: ui_planilhas.exportar(self.app, 'fornecedores')),
            ('Baixar modelo de planilha', lambda: ui_planilhas.baixar_modelo('fornecedores')),
        ]).pack(side='left', padx=3)
        tk.Label(barra, text='Buscar fornecedor', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left', padx=(12, 6))
        self.busca_forn = tk.Entry(barra, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.busca_forn.pack(side='left', fill='x', expand=True, ipady=4)
        self.busca_forn.bind('<KeyRelease>', lambda e: self.carregar_fornecedores())
        self.tv_forn = tabela(self.aba_forn, [
            ('nome', 'Fornecedor', 260), ('cnpj', 'CNPJ', 150), ('tel', 'Telefone', 130),
            ('contato', 'Contato', 150), ('prazo', 'Prazo (dias)', 100),
        ], altura=14, vazio='Nenhum fornecedor cadastrado. Clique em "+ Novo fornecedor".')
        self.tv_forn.bind('<Double-1>', lambda e: self.editar_fornecedor())
        self.carregar_fornecedores()

    def carregar_fornecedores(self):
        preencher(self.tv_forn, [
            (r['id'], (r['nome'], r['cnpj'] or '—', r['telefone'] or '—',
                       r['contato'] or '—', r['prazo_dias']), ())
            for r in compras.buscar_fornecedores(self.con, self.busca_forn.get().strip())
        ])

    def novo_fornecedor(self):
        FornecedorDialogo(self.app, None, self.carregar_fornecedores)

    def editar_fornecedor(self):
        s = self.tv_forn.selection()
        if not s:
            aviso('Fornecedores', 'selecione um fornecedor', 'alerta')
            return
        FornecedorDialogo(self.app, s[0], self.carregar_fornecedores)

    def excluir_fornecedor(self):
        s = self.tv_forn.selection()
        if not s:
            aviso('Fornecedores', 'selecione um fornecedor', 'alerta')
            return
        f = compras.fornecedor(self.con, s[0])
        if not f:
            return
        tem_hist = compras.fornecedor_tem_historico(self.con, s[0])
        detalhe = ('Este fornecedor tem histórico (compras ou contas a pagar): será desativado e o histórico '
                   'continua guardado.' if tem_hist else
                   'Nenhum histórico: o cadastro será apagado de verdade. Esta ação não pode ser desfeita.')
        if not confirmar('Excluir fornecedor', f'Excluir "{f["nome"]}"?\n\n{detalhe}'):
            return
        try:
            r = compras.excluir_fornecedor(self.con, s[0])
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.carregar_fornecedores()
        aviso('Fornecedores', 'Fornecedor desativado; histórico preservado.' if r['historico']
              else 'Fornecedor excluído definitivamente.')

    # ---------------- pedidos ----------------
    def _montar_pedidos(self):
        barra = tk.Frame(self.aba_ped, bg=COR['fundo'])
        barra.pack(fill='x', pady=(8, 6))
        botao(barra, '+ Nova compra', self.nova_compra, 'primaria').pack(side='left', padx=3)
        botao(barra, 'Receber / conferir', self.receber, 'sucesso').pack(side='left', padx=3)
        botao(barra, 'Ver itens', self.ver_itens, 'neutro').pack(side='left', padx=3)
        tk.Label(barra, text='Buscar pedido', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left', padx=(12, 6))
        self.busca_ped = tk.Entry(barra, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.busca_ped.pack(side='left', fill='x', expand=True, ipady=4)
        self.busca_ped.bind('<KeyRelease>', lambda e: self.carregar_pedidos())
        self.tv_ped = tabela(self.aba_ped, [
            ('num', 'Compra', 70), ('forn', 'Fornecedor', 230), ('data', 'Pedido', 110),
            ('prev', 'Previsão', 110), ('total', 'Total', 110),
            ('status', 'Situação', 110), ('receb', 'Recebimento', 130),
        ], altura=14, vazio='Nenhum pedido de compra ainda. Clique em "+ Nova compra".')
        self.tv_ped.bind('<Double-1>', lambda e: self.ver_itens())
        self.carregar_pedidos()

    def carregar_pedidos(self):
        preencher(self.tv_ped, [
            (r['id'], (f'#{r["numero"]}', r['fornecedor_nome'], data_br(r['data_pedido']),
                       data_br(r['previsao']) or '—', moeda(int(r['total_centavos'])),
                       STATUS_COMPRA.get(r['status'], r['status']),
                       data_br(r['data_recebimento']) or '—'), ())
            for r in compras.listar_compras(self.con, self.busca_ped.get().strip())
        ])

    def nova_compra(self):
        if not compras.buscar_fornecedores(self.con, '', 1):
            aviso('Compras', 'cadastre um fornecedor primeiro', 'alerta')
            self.abas.select(self.aba_forn)
            return
        NovaCompraDialogo(self.app, self.carregar_pedidos)

    def _compra_sel(self):
        s = self.tv_ped.selection()
        return s[0] if s else None

    def receber(self):
        cid = self._compra_sel()
        if not cid:
            aviso('Compras', 'selecione a compra', 'alerta')
            return
        c = compras.compra(self.con, cid)
        if c['status'] == 'cancelado':
            aviso('Compras', 'compra cancelada', 'alerta')
            return
        ReceberCompraDialogo(self.app, cid, self.carregar_pedidos)

    def ver_itens(self):
        cid = self._compra_sel()
        if not cid:
            aviso('Compras', 'selecione a compra', 'alerta')
            return
        c = compras.compra(self.con, cid)
        d = Dialogo(self.app, f'Compra #{c["numero"]}', 760, 460)
        tk.Label(d.corpo, text=f'{c["fornecedor_nome"]} — {STATUS_COMPRA.get(c["status"])}',
                 bg=COR['fundo'], font=(FONTE, fs(12), 'bold')).pack(anchor='w', pady=(0, 8))
        tv = tabela(d.corpo, [
            ('prod', 'Produto', 300), ('ped', 'Pedida', 70), ('rec', 'Recebida', 80),
            ('custo', 'Custo', 100), ('sub', 'Subtotal', 110),
        ], altura=10)
        preencher(tv, [
            (it['id'], (it['descricao'], it['qtd_pedida'], it['qtd_recebida'],
                        moeda(int(it['custo_unit_centavos'])),
                        moeda(int(it['qtd_pedida']) * int(it['custo_unit_centavos']))), ())
            for it in compras.itens_compra(self.con, cid)
        ])


class FornecedorDialogo(Dialogo):
    def __init__(self, app, fid, ao_salvar):
        super().__init__(app, 'Fornecedor', 640, 480)
        self.fid = fid
        self.ao_salvar = ao_salvar
        r = compras.fornecedor(app.con, fid) if fid else None
        f = Formulario(self.corpo, 2)
        self.f = f
        f.adicionar('nome', 'Nome / razão social', r['nome'] if r else '')
        f.adicionar('cnpj', 'CNPJ', r['cnpj'] if r else '')
        f.adicionar('telefone', 'Telefone', r['telefone'] if r else '')
        f.adicionar('email', 'E-mail', r['email'] if r else '')
        f.adicionar('contato', 'Pessoa de contato', r['contato'] if r else '')
        f.adicionar('prazo_dias', 'Prazo de pagamento (dias)', r['prazo_dias'] if r else '30')
        f.adicionar('observacoes', 'Observações', r['observacoes'] if r else '')
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Salvar', self.salvar, 'primaria').pack(side='right', padx=4)

    def salvar(self):
        try:
            compras.salvar_fornecedor(self.app.con, self.f.valores(), self.fid)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.ao_salvar()
        self.fechar()


class NovaCompraDialogo(Dialogo):
    def __init__(self, app, ao_salvar):
        super().__init__(app, 'Nova compra', 900, 620)
        self.app = app
        self.ao_salvar = ao_salvar
        self.itens: list[dict] = []
        self.fornecedores = compras.buscar_fornecedores(app.con, '', 1000)

        linha = tk.Frame(self.corpo, bg=COR['fundo'])
        linha.pack(fill='x', pady=4)
        tk.Label(linha, text='Fornecedor', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.cbo = ttk.Combobox(linha, values=[f['nome'] for f in self.fornecedores],
                                font=(FONTE, fs(10)))
        self.cbo.pack(fill='x')
        if self.fornecedores:
            self.cbo.current(0)

        busca = tk.Frame(self.corpo, bg=COR['fundo'])
        busca.pack(fill='x', pady=4)
        self.busca = tk.Entry(busca, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.busca.pack(side='left', fill='x', expand=True, ipady=4)
        self.busca.bind('<KeyRelease>', lambda e: self.buscar())
        self.qtd = tk.Entry(busca, width=7, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.qtd.pack(side='left', padx=4, ipady=4)
        self.qtd.insert(0, '1')
        botao(busca, 'Adicionar', self.adicionar, 'neutro').pack(side='left')

        self.tv_prod = tabela(self.corpo, [
            ('nome', 'Produto', 420), ('marca', 'Marca', 120),
            ('saldo', 'Saldo', 70), ('custo', 'Custo', 100),
        ], altura=6)
        self.tv_prod.bind('<Double-1>', lambda e: self.adicionar())
        tk.Label(self.corpo, text='Itens do pedido', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w', pady=(8, 2))
        self.tv_itens = tabela(self.corpo, [
            ('nome', 'Produto', 400), ('qtd', 'Qtd', 70), ('custo', 'Custo', 100),
            ('sub', 'Subtotal', 110),
        ], altura=7)
        self.lbl_total = tk.Label(self.corpo, text='Total: R$ 0,00', bg=COR['fundo'],
                                  fg=COR['texto'], font=(FONTE, fs(15), 'bold'))
        self.lbl_total.pack(anchor='e', pady=6)
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Salvar pedido', self.salvar, 'primaria').pack(side='right', padx=4)
        botao(self.rodape, 'Remover item', self.remover, 'perigo').pack(side='left')
        self.buscar()

    def buscar(self):
        preencher(self.tv_prod, [
            (r['id'], (r['nome'], r['marca'], int(r['saldo']),
                       moeda(int(r['custo_centavos']))), ())
            for r in cadastros.buscar_produtos(self.con, self.busca.get().strip(), 200)
        ])

    def adicionar(self):
        s = self.tv_prod.selection()
        if not s:
            return
        p = cadastros.produto(self.con, s[0])
        try:
            q = int(self.qtd.get() or 1)
        except ValueError:
            aviso('Compra', 'quantidade inválida', 'alerta')
            return
        self.itens.append({'produto_id': p['id'], 'nome': p['nome'], 'qtd': q,
                           'custo': int(p['custo_centavos'])})
        self.render()
        self.busca.delete(0, 'end')
        self.buscar()

    def remover(self):
        s = self.tv_itens.selection()
        if s:
            self.itens.pop(int(s[0]))
            self.render()

    def render(self):
        preencher(self.tv_itens, [
            (str(i), (it['nome'], it['qtd'], moeda(it['custo']),
                      moeda(it['qtd'] * it['custo'])), ())
            for i, it in enumerate(self.itens)
        ])
        total = sum(i['qtd'] * i['custo'] for i in self.itens)
        self.lbl_total.configure(text=f'Total: {moeda(total)}')

    def salvar(self):
        nome = self.cbo.get()
        fid = next((f['id'] for f in self.fornecedores if f['nome'] == nome), None)
        try:
            compras.criar_compra(self.con, fid, self.itens)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.ao_salvar()
        self.fechar()


class ReceberCompraDialogo(Dialogo):
    def __init__(self, app, compra_id, ao_salvar):
        super().__init__(app, 'Receber compra', 780, 560)
        self.app = app
        self.compra_id = compra_id
        self.ao_salvar = ao_salvar
        c = compras.compra(app.con, compra_id)
        tk.Label(self.corpo, text=f'Compra #{c["numero"]} — {c["fornecedor_nome"]}',
                 bg=COR['fundo'], font=(FONTE, fs(12), 'bold')).pack(anchor='w')
        tk.Label(self.corpo, text='Informe o total conferido de cada item. '
                                  'Só o conferido entra no estoque.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w', pady=(0, 8))
        self.campos = {}
        grade = tk.Frame(self.corpo, bg=COR['fundo'])
        grade.pack(fill='both', expand=True)
        cab = tk.Frame(grade, bg=COR['fundo'])
        cab.pack(fill='x')
        for texto, largura in (('Produto', 36), ('Pedida', 8), ('Já recebida', 10),
                               ('Conferida', 10)):
            tk.Label(cab, text=texto, width=largura, anchor='w', bg=COR['fundo'],
                     fg=COR['fraco'], font=(FONTE, fs(8), 'bold')).pack(side='left')
        for it in compras.itens_compra(app.con, compra_id):
            linha = tk.Frame(grade, bg=COR['fundo'])
            linha.pack(fill='x', pady=2)
            tk.Label(linha, text=it['descricao'][:40], width=36, anchor='w',
                     bg=COR['fundo'], font=(FONTE, fs(9))).pack(side='left')
            tk.Label(linha, text=str(it['qtd_pedida']), width=8, anchor='w',
                     bg=COR['fundo'], font=(FONTE, fs(9))).pack(side='left')
            tk.Label(linha, text=str(it['qtd_recebida']), width=10, anchor='w',
                     bg=COR['fundo'], font=(FONTE, fs(9))).pack(side='left')
            e = tk.Entry(linha, width=10, font=(FONTE, fs(9)), relief='solid', bd=1)
            e.insert(0, str(it['qtd_pedida']))
            e.pack(side='left', ipady=3)
            self.campos[it['id']] = e
        f = Formulario(self.corpo, 1)
        f.adicionar('motivo', 'Motivo da divergência (se houver)', '')
        self.motivo = f.campos['motivo']
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Confirmar recebimento', self.confirmar, 'sucesso').pack(
            side='right', padx=4)

    def confirmar(self):
        conferencia = {}
        for iid, campo in self.campos.items():
            try:
                conferencia[iid] = int(campo.get() or 0)
            except ValueError:
                aviso('Recebimento', 'quantidade inválida', 'erro')
                return
        try:
            r = compras.receber_compra(self.con, self.compra_id, conferencia,
                                       self.motivo.get())
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.ao_salvar()
        self.fechar()
        texto = f'{r["estoque"]} unidade(s) entraram no estoque.'
        if r['divergencia']:
            texto += '\nDivergência registrada na auditoria.'
        aviso('Recebimento', texto)

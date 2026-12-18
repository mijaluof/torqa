"""Telas de oficina: ordens de serviço (com orçamento) e agenda."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import cadastros
import db
import impressao
import nucleo
import os_modulo
from ui_impressao import imprimir_os as abrir_impressao
from ui_base import (COR, FONTE, Dialogo, Formulario, Tela, aviso, botao, cartao,
                     confirmar, data_br, moeda, preencher, tabela, titulo_tela, fs)


class OrdensTela(Tela):
    titulo = 'Ordens de serviço'

    def construir(self):
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 8))
        tk.Label(topo, text='Ordens de serviço', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(18), 'bold')).pack(side='left')
        botao(topo, '+ Nova OS', self.nova, 'primaria').pack(side='right', padx=4)
        botao(topo, 'Abrir OS', self.abrir, 'neutro').pack(side='right', padx=4)
        if nucleo.pode('os_cancelar'):
            botao(topo, 'Excluir OS', self.excluir, 'perigo').pack(side='right', padx=4)

        filtros = tk.Frame(self, bg=COR['fundo'])
        filtros.pack(fill='x', pady=(0, 8))
        self.busca = tk.Entry(filtros, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.busca.pack(side='left', fill='x', expand=True, ipady=4)
        self.busca.bind('<KeyRelease>', lambda e: self.carregar())
        self.status = ttk.Combobox(filtros, font=(FONTE, fs(9)), state='readonly', width=24)
        self.status['values'] = ['(todos)'] + list(os_modulo.STATUS.values())
        self.status.set('(todos)')
        self.status.pack(side='right', padx=6)
        self.status.bind('<<ComboboxSelected>>', lambda e: self.carregar())

        self.tv = tabela(self, [
            ('num', 'OS', 60), ('cliente', 'Cliente', 180), ('placa', 'Placa', 90),
            ('veiculo', 'Veículo', 150), ('status', 'Status', 150),
            ('total', 'Total', 110), ('aberta', 'Abertura', 120),
        ], altura=18)
        self.tv.bind('<Double-1>', lambda e: self.abrir())
        self.carregar()

    def carregar(self):
        st = self.status.get()
        st = '' if st == '(todos)' else next(
            (k for k, v in os_modulo.STATUS.items() if v == st), '')
        linhas = []
        for o in os_modulo.listar_os(self.con, self.busca.get().strip(), st):
            t = os_modulo.totais(self.con, o['id'])
            linhas.append((o['id'], (
                f'#{o["numero"]}', o['cliente_nome'], o['placa'],
                f'{o["marca"]} {o["modelo"]}',
                os_modulo.STATUS.get(o['status'], o['status']),
                moeda(t['total']) if nucleo.pode('ver_financeiro') else '—',
                data_br(o['aberta_em']),
            ), ()))
        preencher(self.tv, linhas)

    def selecionada(self):
        s = self.tv.selection()
        return s[0] if s else None

    def nova(self):
        NovaOSDialogo(self.app, self.carregar)

    def excluir(self):
        oid = self.selecionada()
        if not oid:
            aviso('OS', 'selecione uma OS', 'alerta')
            return
        o = os_modulo.os(self.con, oid)
        if not o:
            return
        if o['status'] not in ('concluida', 'entregue', 'cancelada'):
            aviso('OS', 'Só dá para excluir OS concluída, entregue ou cancelada.', 'alerta')
            return
        if not confirmar('Excluir OS', f'Excluir a OS #{o["numero"]} de {o["cliente_nome"]}?\n\n'
                         'A ficha some do sistema. O estoque já baixado e o dinheiro '
                         'já recebido não são desfeitos. Isso não pode ser desfeito.'):
            return
        try:
            os_modulo.excluir_os(self.con, oid)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.carregar()

    def abrir(self):
        oid = self.selecionada()
        if not oid:
            aviso('OS', 'selecione uma OS', 'alerta')
            return
        DetalheOS(self.app, oid, self.carregar)


class NovaOSDialogo(Dialogo):
    def __init__(self, app, ao_salvar):
        super().__init__(app, 'Nova ordem de serviço', 620, 520)
        self.ao_salvar = ao_salvar
        self.clientes = cadastros.buscar_clientes(app.con, '', 1000)
        self.veiculos = []
        f = Formulario(self.corpo, 1)
        self.f = f
        caixa = tk.Frame(self.corpo, bg=COR['fundo'])
        caixa.pack(fill='x', pady=3)
        tk.Label(caixa, text='Cliente', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.cbo_cliente = ttk.Combobox(caixa, values=[c['nome'] for c in self.clientes],
                                        font=(FONTE, fs(10)))
        self.cbo_cliente.pack(fill='x')
        self.cbo_cliente.bind('<<ComboboxSelected>>', lambda e: self.carregar_veiculos())
        caixa2 = tk.Frame(self.corpo, bg=COR['fundo'])
        caixa2.pack(fill='x', pady=3)
        tk.Label(caixa2, text='Veículo', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.cbo_veiculo = ttk.Combobox(caixa2, font=(FONTE, fs(10)))
        self.cbo_veiculo.pack(fill='x')
        f.adicionar('queixa', 'Queixa do cliente', '')
        f.adicionar('km', 'KM de entrada', '')
        f.adicionar('mecanico', 'Mecânico responsável', '')
        f.adicionar('prazo', 'Prazo (AAAA-MM-DD)', '')
        f.adicionar('responsavel', 'Aberto por', nucleo.nome_usuario())
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Abrir OS', self.salvar, 'primaria').pack(side='right', padx=4)

    def carregar_veiculos(self):
        nome = self.cbo_cliente.get()
        cid = next((c['id'] for c in self.clientes if c['nome'] == nome), None)
        self.veiculos = cadastros.buscar_veiculos(self.app.con, '', cid) if cid else []
        self.cbo_veiculo['values'] = [
            f'{v["placa"]} — {v["marca"]} {v["modelo"]}' for v in self.veiculos]

    def salvar(self):
        nome = self.cbo_cliente.get()
        cid = next((c['id'] for c in self.clientes if c['nome'] == nome), None)
        if not cid:
            aviso('OS', 'selecione o cliente', 'alerta')
            return
        idx = self.cbo_veiculo.current()
        if idx < 0:
            aviso('OS', 'selecione o veículo', 'alerta')
            return
        vid = self.veiculos[idx]['id']
        v = self.f.valores()
        try:
            oid = os_modulo.criar_os(self.con, cid, vid, v['queixa'], v['km'],
                                     v['mecanico'], v['responsavel'], v['prazo'])
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.ao_salvar()
        self.fechar()
        DetalheOS(self.app, oid, self.ao_salvar)


PASSOS_OS = (
    ('cliente', '1', 'Cliente'),
    ('carro', '2', 'Carro'),
    ('problema', '3', 'Problema'),
    ('itens', '4', 'Peças e serviços'),
    ('valor', '5', 'Valor'),
    ('concluir', '6', 'Concluir'),
)


def _info_cartao(pai, linha, coluna, rotulo):
    """Bloco rótulo + valor dentro de um cartão branco. Devolve o label do valor."""
    cel = tk.Frame(pai, bg=COR['card'])
    cel.grid(row=linha, column=coluna, sticky='w', padx=16, pady=6)
    tk.Label(cel, text=rotulo, bg=COR['card'], fg=COR['fraco'],
             font=(FONTE, fs(8))).pack(anchor='w')
    valor = tk.Label(cel, text='—', bg=COR['card'], fg=COR['texto'], font=(FONTE, fs(11)))
    valor.pack(anchor='w')
    return valor


class DetalheOS(tk.Toplevel):
    """Ficha da OS em seis passos: cliente, carro, problema, itens, valor, concluir.

    A tela mostra um passo por vez, com no máximo duas ações principais no rodapé.
    Cancelar e excluir ficam em "Mais ações", sem poluir o fluxo normal.
    """

    def __init__(self, app, os_id, ao_mudar=None):
        super().__init__(app)
        self.app = app
        self.con = app.con
        self.os_id = os_id
        self.ao_mudar = ao_mudar
        self.passo = 0
        self.o = None
        self.foco_tabela = 'serv'
        self._ajustando_selecao = False
        self._tem_mais_acoes = False
        self.acao_atual = None
        self.title('Ordem de serviço')
        self.geometry('1040x760')
        self.minsize(900, 640)
        self.configure(bg=COR['fundo'])
        self.corpo = tk.Frame(self, bg=COR['fundo'])
        self.corpo.pack(fill='both', expand=True, padx=18, pady=12)
        self.montar()
        self.atualizar()

    # ---------------- estrutura ----------------
    def montar(self):
        cab = tk.Frame(self.corpo, bg=COR['fundo'])
        cab.pack(fill='x')
        self.lbl_titulo = tk.Label(cab, text='', bg=COR['fundo'], fg=COR['texto'],
                                   font=(FONTE, fs(17), 'bold'))
        self.lbl_titulo.pack(side='left', anchor='w')
        self.lbl_status = tk.Label(cab, text='', bg='#334155', fg='#FFFFFF',
                                   font=(FONTE, fs(9), 'bold'), padx=12, pady=4)
        self.lbl_status.pack(side='right')
        self.lbl_info = tk.Label(self.corpo, text='', bg=COR['fundo'], fg=COR['fraco'],
                                 font=(FONTE, fs(9)))
        self.lbl_info.pack(anchor='w', pady=(2, 10))

        barra = tk.Frame(self.corpo, bg=COR['card'], highlightbackground=COR['borda'],
                         highlightthickness=1)
        barra.pack(fill='x', pady=(0, 12))
        self.botoes_passo = []
        for i, (_chave, numero, rotulo) in enumerate(PASSOS_OS):
            b = tk.Button(barra, text=f'{numero}  {rotulo}',
                          command=lambda n=i: self.ir_para(n),
                          font=(FONTE, fs(9), 'bold'), relief='flat', bd=0, padx=8, pady=9,
                          cursor='hand2', highlightthickness=0)
            b.pack(side='left', fill='x', expand=True, padx=2, pady=3)
            self.botoes_passo.append(b)

        self.conteudo = tk.Frame(self.corpo, bg=COR['fundo'])
        self.conteudo.pack(fill='both', expand=True)
        self.paginas = {}
        for chave, _n, _r in PASSOS_OS:
            self.paginas[chave] = tk.Frame(self.conteudo, bg=COR['fundo'])
        self._montar_cliente()
        self._montar_carro()
        self._montar_problema()
        self._montar_itens()
        self._montar_valor()
        self._montar_concluir()

        self.rodape = tk.Frame(self.corpo, bg=COR['fundo'])
        self.rodape.pack(fill='x', pady=(10, 0))
        botao(self.rodape, 'Imprimir OS', lambda: self.imprimir_os(None), 'neutro').pack(side='left')
        botao(self.rodape, 'Fechar', self.destroy, 'fantasma').pack(side='left', padx=(6, 0))
        self.btn_mais = tk.Menubutton(self.rodape, text='Mais ações', font=(FONTE, fs(9), 'bold'),
                                      bg='#E7ECF3', fg=COR['texto'], activebackground='#D7DFEA',
                                      relief='flat', bd=0, padx=12, pady=6, cursor='hand2',
                                      highlightthickness=0)
        self.menu_mais = tk.Menu(self.btn_mais, tearoff=0, font=(FONTE, fs(9)))
        self.btn_mais.configure(menu=self.menu_mais)
        self.btn_acao = botao(self.rodape, 'Ação', self._executar_acao, 'sucesso')
        self.btn_avancar = botao(self.rodape, 'Avançar →', self.avancar, 'primaria')
        self.btn_voltar = botao(self.rodape, '← Voltar', lambda: self.ir_para(self.passo - 1), 'neutro')
        self._atualizar_rodape()

    def _titulo_pagina(self, pai, texto, dica=''):
        tk.Label(pai, text=texto, bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(13), 'bold')).pack(anchor='w')
        if dica:
            tk.Label(pai, text=dica, bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)),
                     wraplength=920, justify='left').pack(anchor='w', pady=(2, 8))
        else:
            tk.Frame(pai, height=8, bg=COR['fundo']).pack()

    # ---------------- passo 1: cliente ----------------
    def _montar_cliente(self):
        p = self.paginas['cliente']
        self._titulo_pagina(p, 'Cliente', 'Quem trouxe o carro e quem abriu a OS.')
        c = cartao(p)
        c.pack(fill='both', expand=True)
        grade = tk.Frame(c, bg=COR['card'])
        grade.pack(fill='x', pady=10)
        self.info_cli = {}
        for i, (chave, rotulo) in enumerate((
                ('nome', 'Cliente'), ('telefone', 'Telefone'), ('documento', 'CPF/CNPJ'),
                ('aberta', 'OS aberta em'), ('responsavel', 'Aberta por'),
                ('mecanico', 'Mecânico responsável'))):
            self.info_cli[chave] = _info_cartao(grade, i // 3, i % 3, rotulo)

    # ---------------- passo 2: carro ----------------
    def _montar_carro(self):
        p = self.paginas['carro']
        self._titulo_pagina(p, 'Carro', 'Veículo que está na oficina.')
        c = cartao(p)
        c.pack(fill='x')
        grade = tk.Frame(c, bg=COR['card'])
        grade.pack(fill='x', pady=10)
        self.info_carro = {}
        for i, (chave, rotulo) in enumerate((
                ('placa', 'Placa'), ('veiculo', 'Marca e modelo'), ('ano', 'Ano'),
                ('km', 'KM de entrada'))):
            self.info_carro[chave] = _info_cartao(grade, 0, i, rotulo)
        tk.Label(p, text='Histórico deste veículo', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(11), 'bold')).pack(anchor='w', pady=(14, 4))
        self.tv_hist = tabela(p, [
            ('num', 'OS', 70), ('data', 'Abertura', 130), ('status', 'Situação', 150),
            ('queixa', 'Problema relatado', 520),
        ], altura=8)

    # ---------------- passo 3: problema ----------------
    def _montar_problema(self):
        p = self.paginas['problema']
        self._titulo_pagina(
            p, 'Problema',
            'O que o cliente reclamou e o que o mecânico encontrou. Salva sozinho ao avançar.')
        tk.Label(p, text='O que o cliente relatou', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w')
        self.txt_queixa = tk.Text(p, height=6, font=(FONTE, fs(11)), bg=COR['card'], fg=COR['texto'],
                                  relief='solid', bd=1, wrap='word', padx=10, pady=8)
        self.txt_queixa.pack(fill='both', expand=True, pady=(2, 10))
        tk.Label(p, text='Diagnóstico: o que foi encontrado', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w')
        self.txt_diag = tk.Text(p, height=6, font=(FONTE, fs(11)), bg=COR['card'], fg=COR['texto'],
                                relief='solid', bd=1, wrap='word', padx=10, pady=8)
        self.txt_diag.pack(fill='both', expand=True, pady=(2, 4))
        self.lbl_problema = tk.Label(p, text='', bg=COR['fundo'], fg=COR['sucesso'],
                                     font=(FONTE, fs(9)))
        self.lbl_problema.pack(anchor='w')

    # ---------------- passo 4: peças e serviços ----------------
    def _montar_itens(self):
        p = self.paginas['itens']
        self._titulo_pagina(
            p, 'Peças e serviços',
            'Dica: dê dois cliques em um serviço para marcar como executado.')
        barra = tk.Frame(p, bg=COR['fundo'])
        barra.pack(fill='x', pady=(0, 4))
        self.btn_servico = botao(barra, '+ Serviço', self.novo_servico, 'primaria')
        self.btn_servico.pack(side='left')
        self.btn_peca = botao(barra, '+ Peça', self.nova_peca, 'primaria')
        self.btn_peca.pack(side='left', padx=6)
        self.btn_remover = botao(barra, 'Remover selecionado', self.remover_selecionado, 'perigo')
        self.btn_remover.pack(side='right')
        self.lbl_itens = tk.Label(barra, text='', bg=COR['fundo'], fg=COR['texto'],
                                  font=(FONTE, fs(9), 'bold'))
        self.lbl_itens.pack(side='right', padx=10)
        tk.Label(p, text='Serviços (mão de obra)', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w')
        self.tv_serv = tabela(p, [
            ('desc', 'Serviço', 360), ('horas', 'Horas', 70), ('valor', 'Mão de obra', 110),
            ('resp', 'Responsável', 130), ('status', 'Situação', 150),
        ], altura=5)
        tk.Label(p, text='Peças', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w', pady=(10, 0))
        self.tv_pecas = tabela(p, [
            ('desc', 'Peça', 360), ('qtd', 'Qtd', 70), ('unit', 'Unitário', 110),
            ('sub', 'Subtotal', 110), ('status', 'Situação', 150),
        ], altura=5)
        self.tv_serv.bind('<<TreeviewSelect>>', lambda e: self._focar('serv'))
        self.tv_pecas.bind('<<TreeviewSelect>>', lambda e: self._focar('peca'))
        self.tv_serv.bind('<Double-1>', lambda e: self.executar_servico())

    def _focar(self, qual):
        if self._ajustando_selecao:
            return
        self.foco_tabela = qual
        self._ajustando_selecao = True
        try:
            if qual == 'serv' and self.tv_pecas.selection():
                self.tv_pecas.selection_remove(*self.tv_pecas.selection())
            if qual == 'peca' and self.tv_serv.selection():
                self.tv_serv.selection_remove(*self.tv_serv.selection())
        finally:
            self._ajustando_selecao = False

    # ---------------- passo 5: valor ----------------
    def _montar_valor(self):
        p = self.paginas['valor']
        self._titulo_pagina(
            p, 'Valor',
            'Confira os totais. Gere o orçamento, aprove com o cliente e imprima se precisar.')
        cards = tk.Frame(p, bg=COR['fundo'])
        cards.pack(fill='x', pady=(0, 10))
        self.lbl_val = {}
        for i, (chave, rotulo) in enumerate((('pecas', 'Peças'), ('mao', 'Mão de obra'),
                                             ('total', 'Total'))):
            c = tk.Frame(cards, bg=COR['card'], highlightbackground=COR['borda'],
                         highlightthickness=1)
            c.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 8, 0))
            cards.columnconfigure(i, weight=1)
            tk.Label(c, text=rotulo, bg=COR['card'], fg=COR['fraco'],
                     font=(FONTE, fs(9))).pack(anchor='w', padx=14, pady=(10, 0))
            v = tk.Label(c, text='—', bg=COR['card'], fg=COR['texto'],
                         font=(FONTE, fs(19), 'bold'))
            v.pack(anchor='w', padx=14, pady=(0, 10))
            self.lbl_val[chave] = v
        self.lbl_val['total'].configure(fg=COR['primaria'])

        barra = tk.Frame(p, bg=COR['fundo'])
        barra.pack(fill='x', pady=(0, 6))
        tk.Label(barra, text='Desconto (R$)', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left', padx=(0, 4))
        self.ent_desconto = tk.Entry(barra, font=(FONTE, fs(10)), width=12, relief='solid', bd=1)
        self.ent_desconto.insert(0, '0,00')
        self.ent_desconto.pack(side='left', ipady=4, padx=(0, 8))
        if nucleo.pode('os_aprovar'):
            botao(barra, 'Aprovar selecionada', self.aprovar_orcamento, 'sucesso').pack(side='right')
            botao(barra, 'Recusar', self.recusar_orcamento, 'neutro').pack(side='right', padx=6)
        if nucleo.pode('os_criar'):
            botao(barra, 'Gerar orçamento', self.gerar_orcamento, 'primaria').pack(side='left')

        tk.Label(p, text='Orçamentos gerados', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w', pady=(8, 4))
        self.tv_orc = tabela(p, [
            ('versao', 'Versão', 70), ('criado', 'Criado em', 130), ('pecas', 'Peças', 100),
            ('mao', 'Mão de obra', 100), ('desc', 'Desconto', 90), ('total', 'Total', 100),
            ('status', 'Situação', 110), ('por', 'Aprovado por', 150),
        ], altura=6)
        self.tv_orc.bind('<Double-1>', lambda e: self.imprimir_versao())
        self.lbl_msg_valor = tk.Label(p, text='', bg=COR['fundo'], fg=COR['sucesso'],
                                      font=(FONTE, fs(9)))
        self.lbl_msg_valor.pack(anchor='w', pady=(6, 0))

    # ---------------- passo 6: concluir ----------------
    def _montar_concluir(self):
        p = self.paginas['concluir']
        self._titulo_pagina(p, 'Concluir', 'Confira o checklist e siga a etapa indicada abaixo.')
        c = tk.Frame(p, bg=COR['card'], highlightbackground=COR['borda'], highlightthickness=1)
        c.pack(fill='x', pady=(0, 10))
        self.lbl_proximo = tk.Label(c, text='', bg=COR['card'], fg=COR['texto'],
                                    font=(FONTE, fs(11), 'bold'), anchor='w', justify='left',
                                    wraplength=900)
        self.lbl_proximo.pack(fill='x', padx=14, pady=12)
        tk.Label(p, text='Checklist de entrada', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w')
        self.tv_check = tabela(p, [
            ('item', 'Item', 240), ('estado', 'Estado', 100), ('obs', 'Observação', 540),
        ], altura=8)
        barra = tk.Frame(p, bg=COR['fundo'])
        barra.pack(fill='x', pady=6)
        tk.Label(barra, text='Observação:', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left', padx=(0, 4))
        self.ent_obs_check = tk.Entry(barra, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.ent_obs_check.pack(side='left', fill='x', expand=True, ipady=4, padx=(0, 8))
        botao(barra, 'OK', lambda: self.marcar_check('ok'), 'sucesso').pack(side='left', padx=2)
        botao(barra, 'Avaria', lambda: self.marcar_check('avaria'), 'perigo').pack(side='left', padx=2)
        botao(barra, 'N/A', lambda: self.marcar_check('na'), 'neutro').pack(side='left', padx=2)

    # ---------------- atualização ----------------
    def atualizar(self):
        o = os_modulo.os(self.con, self.os_id)
        if not o:
            self.destroy()
            return
        self.o = o
        self.title(f'OS #{o["numero"]} — {o["cliente_nome"]}')
        self.lbl_titulo.configure(text=f'OS #{o["numero"]} · {o["cliente_nome"]}')
        self.lbl_info.configure(
            text=f'{o["placa"]} · {o["marca"]} {o["modelo"]} {o["ano_mod"] or ""} · '
                 f'Aberta em {data_br(o["aberta_em"])}')
        cores = {'entregue': COR['sucesso'], 'concluida': COR['sucesso'], 'cancelada': COR['erro']}
        self.lbl_status.configure(text=os_modulo.STATUS.get(o['status'], o['status']),
                                  bg=cores.get(o['status'], '#334155'))
        self._preencher_cliente(o)
        self._preencher_carro(o)
        self._preencher_problema(o)
        self._preencher_itens(o)
        self._preencher_valor(o)
        self._preencher_concluir(o)
        self._atualizar_botao_mais(o)
        self._atualizar_passo()
        self._atualizar_rodape()

    def _preencher_cliente(self, o):
        c = cadastros.cliente(self.con, o['cliente_id'])
        self.info_cli['nome'].configure(text=o['cliente_nome'], font=(FONTE, fs(12), 'bold'))
        self.info_cli['telefone'].configure(text=o['cliente_telefone'] or '—')
        self.info_cli['documento'].configure(text=(c['documento'] if c and c['documento'] else '—'))
        self.info_cli['aberta'].configure(text=data_br(o['aberta_em']))
        self.info_cli['responsavel'].configure(text=o['responsavel'] or '—')
        self.info_cli['mecanico'].configure(text=o['mecanico'] or '—')

    def _preencher_carro(self, o):
        self.info_carro['placa'].configure(text=o['placa'], font=(FONTE, fs(12), 'bold'))
        self.info_carro['veiculo'].configure(text=f'{o["marca"]} {o["modelo"]}'.strip() or '—')
        self.info_carro['ano'].configure(text=str(o['ano_mod'] or '—'))
        self.info_carro['km'].configure(
            text=f'{o["km_entrada"]:,}'.replace(',', '.') if o['km_entrada'] else '—')
        linhas = []
        for x in os_modulo.historico_veiculo(self.con, o['veiculo_id']):
            linhas.append((x['id'], (
                f'#{x["numero"]}', data_br(x['aberta_em']),
                os_modulo.STATUS.get(x['status'], x['status']), x['queixa'] or '—',
            ), ()))
        preencher(self.tv_hist, linhas)

    def _preencher_problema(self, o):
        encerrada = o['status'] in ('entregue', 'cancelada')
        estado = 'disabled' if encerrada else 'normal'
        for txt, valor in ((self.txt_queixa, o['queixa']), (self.txt_diag, o['diagnostico'])):
            txt.configure(state='normal')
            txt.delete('1.0', 'end')
            txt.insert('1.0', valor or '')
            txt.configure(state=estado, bg=('#F1F5F9' if encerrada else COR['card']))

    def _preencher_itens(self, o):
        ver = nucleo.pode('ver_financeiro')
        linhas = []
        for s in os_modulo.servicos(self.con, self.os_id):
            sit = {'previsto': 'Aprovado' if s['aprovado'] else 'Aguardando aprovação',
                   'executado': 'Executado'}.get(s['status'], s['status'])
            linhas.append((s['id'], (
                s['descricao'], f'{s["horas"]:.1f}'.rstrip('0').rstrip('.'),
                moeda(int(s['valor_mao_obra_centavos'])) if ver else '—',
                s['responsavel'] or '—', sit,
            ), ()))
        preencher(self.tv_serv, linhas)
        linhas = []
        sit_peca = {'prevista': 'Prevista', 'aprovada': 'Aprovada', 'estornada': 'Estornada',
                    'aplicada': 'Aplicada'}
        for p in os_modulo.pecas(self.con, self.os_id):
            linhas.append((p['id'], (
                p['descricao'], p['qtd'],
                moeda(int(p['preco_unit_centavos'])) if ver else '—',
                moeda(int(p['qtd']) * int(p['preco_unit_centavos'])) if ver else '—',
                'Baixada do estoque' if p['baixada'] else sit_peca.get(p['status'], p['status']),
            ), ()))
        preencher(self.tv_pecas, linhas)
        t = os_modulo.totais(self.con, self.os_id)
        self.lbl_itens.configure(
            text=(f'Peças {moeda(t["pecas"])} + mão de obra {moeda(t["mao_obra"])} = '
                  f'{moeda(t["total"])}') if ver else '')
        encerrada = o['status'] in ('entregue', 'cancelada')
        estado = 'disabled' if encerrada else 'normal'
        for b in (self.btn_servico, self.btn_peca, self.btn_remover):
            b.configure(state=estado)

    def _preencher_valor(self, o):
        t = os_modulo.totais(self.con, self.os_id)
        ver = nucleo.pode('ver_financeiro')
        self.lbl_val['pecas'].configure(text=moeda(t['pecas']) if ver else '•••')
        self.lbl_val['mao'].configure(text=moeda(t['mao_obra']) if ver else '•••')
        self.lbl_val['total'].configure(text=moeda(t['total']) if ver else '•••')
        sit = {'aguardando': 'Aguardando', 'aprovado': 'Aprovado', 'recusado': 'Recusado',
               'rascunho': 'Rascunho'}
        linhas = []
        for x in os_modulo.orcamentos(self.con, self.os_id):
            linhas.append((x['id'], (
                f'v{x["versao"]}', data_br(x['criado_em']),
                moeda(int(x['total_pecas_centavos'])), moeda(int(x['total_mao_centavos'])),
                moeda(int(x['desconto_centavos'])), moeda(int(x['total_centavos'])),
                sit.get(x['status'], x['status']), x['aprovado_por'] or '—',
            ), ()))
        preencher(self.tv_orc, linhas)
        if linhas and not self.tv_orc.selection():
            self.tv_orc.selection_set(linhas[0][0])

    def _proxima_acao(self, o):
        """Devolve (texto de orientação, (rótulo do botão, função) ou None)."""
        status = o['status']
        if status == 'entregue':
            return ('OS entregue ao cliente. Tudo encerrado; use "Mais ações" se precisar '
                    'excluir a ficha.', None)
        if status == 'cancelada':
            return ('OS cancelada. As peças já baixadas foram estornadas; use "Mais ações" '
                    'para excluir a ficha se quiser.', None)
        if status == 'concluida':
            return ('Serviço concluído. Agora entregue o veículo ao cliente.',
                    ('Entregar veículo', lambda: self.mudar_status('entregue')))
        if status in ('em_execucao', 'inspecao'):
            return ('Serviço em andamento. Quando terminar tudo, conclua a OS.',
                    ('Concluir OS', lambda: self.mudar_status('concluida')))
        servs = os_modulo.servicos(self.con, self.os_id)
        pecas = os_modulo.pecas(self.con, self.os_id)
        orcs = os_modulo.orcamentos(self.con, self.os_id)
        if not nucleo.pode('os_executar'):
            return ('Aguardando o mecânico executar o serviço.', None)
        if not servs and not pecas:
            return ('Ainda não há peças nem serviços. Volte ao passo "Peças e serviços" '
                    'para adicionar.', None)
        if any(not s['aprovado'] for s in servs):
            return ('Há serviço adicionado depois do orçamento. Gere um novo orçamento e '
                    'aprove no passo "Valor".', None)
        if any(x['status'] == 'aguardando' for x in orcs):
            return ('Orçamento aguardando aprovação do cliente. Aprove no passo "Valor".', None)
        if any(x['status'] == 'aprovado' for x in orcs):
            return ('Peças e serviços aprovados. Pode iniciar a execução: as peças saem do '
                    'estoque uma única vez.', ('Iniciar execução', self.iniciar_execucao))
        return ('Gere o orçamento e aprove no passo "Valor" antes de iniciar a execução.', None)

    def _preencher_concluir(self, o):
        est = {'ok': 'OK', 'avaria': 'Avaria', 'na': 'N/A'}
        preencher(self.tv_check, [
            (c['id'], (c['item'], est.get(c['estado'], c['estado']), c['observacao'] or '—'), ())
            for c in os_modulo.checklist(self.con, self.os_id)
        ])
        texto, acao = self._proxima_acao(o)
        self.lbl_proximo.configure(text=texto)
        self.acao_atual = acao
        if acao:
            self.btn_acao.configure(text=acao[0])

    def _atualizar_botao_mais(self, o):
        self.menu_mais.delete(0, 'end')
        itens = 0
        if nucleo.pode('os_cancelar'):
            if o['status'] not in ('cancelada', 'entregue'):
                self.menu_mais.add_command(label='Cancelar OS', command=self.cancelar)
                itens += 1
            if o['status'] in ('concluida', 'entregue', 'cancelada'):
                self.menu_mais.add_command(label='Excluir OS', command=self.excluir)
                itens += 1
        self._tem_mais_acoes = itens > 0

    def _atualizar_passo(self):
        for i, b in enumerate(self.botoes_passo):
            if i == self.passo:
                b.configure(bg=COR['primaria'], fg='#FFFFFF', activebackground=COR['primaria'],
                            activeforeground='#FFFFFF')
            elif i < self.passo:
                b.configure(bg='#FDECD9', fg=COR['primaria'], activebackground='#FBD9BB',
                            activeforeground=COR['primaria'])
            else:
                b.configure(bg=COR['card'], fg=COR['fraco'], activebackground='#EEF2F7',
                            activeforeground=COR['texto'])
        for pagina in self.paginas.values():
            pagina.pack_forget()
        self.paginas[PASSOS_OS[self.passo][0]].pack(fill='both', expand=True)

    def _atualizar_rodape(self):
        for w in (self.btn_mais, self.btn_voltar, self.btn_avancar, self.btn_acao):
            w.pack_forget()
        if self.passo < 5:
            # canto direito: [Mais ações] [Voltar] [Avançar]
            self.btn_avancar.pack(side='right', padx=(6, 0))
            if self.passo > 0:
                self.btn_voltar.pack(side='right', padx=(6, 0))
                if self._tem_mais_acoes:
                    self.btn_mais.pack(side='right', padx=(6, 0))
            return
        if self.acao_atual:
            self.btn_acao.configure(text=self.acao_atual[0])
            self.btn_acao.pack(side='right', padx=(6, 0))
        self.btn_voltar.pack(side='right', padx=(6, 0))
        if self._tem_mais_acoes:
            self.btn_mais.pack(side='right', padx=(6, 0))

    def _executar_acao(self):
        if callable(self.acao_atual):
            self.acao_atual()

    def _notificar(self):
        if self.ao_mudar:
            try:
                self.ao_mudar()
            except Exception:
                pass

    # ---------------- navegação ----------------
    def ir_para(self, indice):
        if isinstance(indice, str):
            indice = next(i for i, (chave, *_r) in enumerate(PASSOS_OS) if chave == indice)
        indice = max(0, min(len(PASSOS_OS) - 1, int(indice)))
        if indice == self.passo:
            return
        if self.passo == 2 and not self.salvar_problema():
            return
        self.passo = indice
        self.atualizar()

    def avancar(self):
        if self.passo >= 5:
            return
        if self.passo == 2 and not self.salvar_problema():
            return
        self.passo += 1
        self.atualizar()

    def salvar_problema(self) -> bool:
        o = self.o
        if not o:
            return False
        if o['status'] in ('entregue', 'cancelada'):
            return True
        queixa = self.txt_queixa.get('1.0', 'end').strip()
        diagnostico = self.txt_diag.get('1.0', 'end').strip()
        if queixa == (o['queixa'] or '') and diagnostico == (o['diagnostico'] or ''):
            return True
        try:
            os_modulo.salvar_diagnostico(self.con, self.os_id, queixa, diagnostico)
        except Exception as e:
            aviso('Problema', str(e), 'alerta')
            return False
        self.o = os_modulo.os(self.con, self.os_id)
        self.lbl_problema.configure(text='Problema e diagnóstico salvos.')
        self._notificar()
        return True

    # ---------------- itens ----------------
    def _sel(self, tv):
        s = tv.selection()
        return s[0] if s else None

    def imprimir_os(self, orcamento_id=None):
        abrir_impressao(self.app, self.con, self.os_id, orcamento_id)

    def novo_servico(self):
        d = Dialogo(self.app, 'Novo serviço', 480, 360)
        f = Formulario(d.corpo, 1)
        f.adicionar('descricao', 'Descrição *', '')
        f.adicionar('horas', 'Horas estimadas', '')
        f.adicionar('valor', 'Mão de obra (R$)', '')
        f.adicionar('responsavel', 'Responsável', '')

        def ok():
            v = f.valores()
            try:
                os_modulo.adicionar_servico(self.con, self.os_id, v['descricao'],
                                            float(v['horas'].replace(',', '.') or 0),
                                            v['valor'], v['responsavel'])
            except Exception as e:
                aviso('Erro', str(e), 'erro')
                return
            d.fechar()
            self.atualizar()
            self._notificar()

        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Adicionar', ok, 'primaria').pack(side='right')

    def executar_servico(self):
        sid = self._sel(self.tv_serv)
        if not sid:
            aviso('OS', 'selecione um serviço na tabela de serviços', 'alerta')
            return
        if self.o and self.o['status'] in ('concluida', 'entregue', 'cancelada'):
            aviso('Serviço', 'OS encerrada: não dá para marcar serviço como executado.', 'alerta')
            return
        try:
            os_modulo.concluir_servico(self.con, sid)
        except Exception as e:
            aviso('Serviço não executado', str(e), 'alerta')
            return
        self.atualizar()

    def remover_selecionado(self):
        if self.foco_tabela == 'peca':
            pid = self._sel(self.tv_pecas)
            if not pid:
                aviso('Peças', 'selecione uma peça na tabela de peças', 'alerta')
                return
            if not confirmar('Remover peça', 'Remover esta peça da OS?'):
                return
            tipo = 'peca'
        else:
            sid = self._sel(self.tv_serv)
            if not sid:
                aviso('Serviços', 'selecione um serviço na tabela de serviços', 'alerta')
                return
            if not confirmar('Remover serviço', 'Remover este serviço da OS?'):
                return
            tipo = 'servico'
        try:
            os_modulo.remover_item(self.con, self.os_id, pid if tipo == 'peca' else sid, tipo)
        except Exception as e:
            aviso('Item não removido', str(e), 'alerta')
        self.atualizar()

    def nova_peca(self):
        d = Dialogo(self.app, 'Adicionar peça', 700, 480)
        busca = tk.Entry(d.corpo, font=(FONTE, fs(10)), relief='solid', bd=1)
        busca.pack(fill='x', ipady=4, pady=(0, 6))
        tv = tabela(d.corpo, [
            ('nome', 'Produto', 300), ('marca', 'Marca', 100),
            ('saldo', 'Saldo', 60), ('preco', 'Preço', 100),
        ], altura=10)
        f = Formulario(d.corpo, 1)
        f.adicionar('qtd', 'Quantidade', '1')

        def buscar():
            preencher(tv, [
                (r['id'], (r['nome'], r['marca'], int(r['saldo']),
                           moeda(int(r['preco_centavos']))), ())
                for r in cadastros.buscar_produtos(self.con, busca.get().strip(), 200)
            ])
            filhos = tv.get_children()
            if filhos:
                tv.selection_set(filhos[0])

        busca.bind('<KeyRelease>', lambda e: buscar())
        buscar()

        def ok():
            s = tv.selection()
            if not s:
                aviso('Peça', 'selecione um produto', 'alerta')
                return
            try:
                os_modulo.adicionar_peca(self.con, self.os_id, s[0],
                                         int(f.valores()['qtd'] or 1))
            except Exception as e:
                aviso('Erro', str(e), 'erro')
                return
            d.fechar()
            self.atualizar()
            self._notificar()

        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Adicionar', ok, 'primaria').pack(side='right')

    # ---------------- valor / orçamento ----------------
    def gerar_orcamento(self):
        try:
            r = os_modulo.gerar_orcamento(
                self.con, self.os_id, self.ent_desconto.get().strip() or '0')
        except Exception as e:
            aviso('Orçamento', str(e), 'alerta')
            return
        if hasattr(self, 'lbl_msg_valor'):
            self.lbl_msg_valor.configure(
                text=f'Versão {r["versao"]} gerada: {moeda(r["total"])}. '
                     'Selecione e aprove com o cliente.', fg=COR['primaria'])
        self.atualizar()
        self._notificar()

    def _orc_selecionado(self):
        s = self.tv_orc.selection()
        if s:
            return s[0]
        filhos = self.tv_orc.get_children()
        return filhos[0] if filhos else None

    def aprovar_orcamento(self):
        oid = self._orc_selecionado()
        if not oid:
            aviso('Orçamento', 'gere um orçamento primeiro', 'alerta')
            return
        try:
            os_modulo.aprovar_orcamento(self.con, oid, 'Cliente (presencial)')
        except Exception as e:
            aviso('Orçamento', str(e), 'alerta')
            return
        self.lbl_msg_valor.configure(
            text='Orçamento aprovado. Vá ao passo "Concluir" para iniciar a execução.',
            fg=COR['sucesso'])
        self.atualizar()
        self._notificar()

    def recusar_orcamento(self):
        oid = self._orc_selecionado()
        if not oid:
            aviso('Orçamento', 'gere um orçamento primeiro', 'alerta')
            return
        try:
            os_modulo.recusar_orcamento(self.con, oid, 'Recusado pelo cliente')
        except Exception as e:
            aviso('Orçamento', str(e), 'alerta')
            return
        self.lbl_msg_valor.configure(text='Orçamento recusado.', fg=COR['alerta'])
        self.atualizar()
        self._notificar()

    def imprimir_versao(self):
        s = self.tv_orc.selection()
        versoes = os_modulo.orcamentos(self.con, self.os_id)
        oid = s[0] if s else (versoes[0]['id'] if versoes else None)
        self.imprimir_os(oid)

    # ---------------- concluir / encerrar ----------------
    def marcar_check(self, estado):
        iid = self._sel(self.tv_check)
        if not iid:
            aviso('Checklist', 'selecione um item da lista', 'alerta')
            return
        obs = self.ent_obs_check.get().strip()
        try:
            os_modulo.marcar_checklist(self.con, iid, estado, obs)
        except Exception as e:
            aviso('Checklist', str(e), 'erro')
            return
        self.ent_obs_check.delete(0, 'end')
        self.atualizar()

    def iniciar_execucao(self):
        try:
            os_modulo.iniciar_execucao(self.con, self.os_id)
        except Exception as e:
            aviso('Execução', str(e), 'alerta')
            self.atualizar()
            return
        self.atualizar()
        self._notificar()

    # nomes antigos mantidos para quem já chamava a ficha
    def executar(self):
        self.iniciar_execucao()

    def status(self, novo):
        self.mudar_status(novo)

    def mudar_status(self, novo):
        try:
            os_modulo.mudar_status(self.con, self.os_id, novo)
        except Exception as e:
            aviso('OS', str(e), 'erro')
            return
        self.atualizar()
        self._notificar()

    def excluir(self):
        o = os_modulo.os(self.con, self.os_id)
        if not o:
            return
        if o['status'] not in ('concluida', 'entregue', 'cancelada'):
            aviso('OS', 'Só dá para excluir OS concluída, entregue ou cancelada.', 'alerta')
            return
        if not confirmar('Excluir OS', f'Excluir a OS #{o["numero"]}? O estoque já baixado e o '
                         'dinheiro já recebido não são desfeitos. Não dá para desfazer.'):
            return
        try:
            os_modulo.excluir_os(self.con, self.os_id)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self._notificar()
        self.destroy()

    def cancelar(self):
        d = Dialogo(self.app, 'Cancelar OS', 460, 240)
        f = Formulario(d.corpo, 1)
        f.adicionar('motivo', 'Motivo *', '')

        def ok():
            try:
                os_modulo.cancelar_os(self.con, self.os_id, f.valores()['motivo'])
            except Exception as e:
                aviso('Cancelar OS', str(e), 'alerta')
                return
            d.fechar()
            self.atualizar()
            self._notificar()

        botao(d.rodape, 'Voltar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Cancelar OS', ok, 'perigo').pack(side='right')



class AgendaTela(Tela):
    titulo = 'Agenda'

    def construir(self):
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 10))
        esq = tk.Frame(topo, bg=COR['fundo'])
        esq.pack(side='left', fill='x', expand=True)
        tk.Label(esq, text='Agenda', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(20), 'bold')).pack(anchor='w')
        tk.Label(esq, text='Agendamentos da oficina: criar, editar ou excluir com confirmação. '
                           'O sistema recusa dois agendamentos no mesmo horário.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left').pack(anchor='w', pady=(1, 0))
        self.tv = tabela(self, [
            ('inicio', 'Início', 140), ('fim', 'Fim', 80), ('cliente', 'Cliente', 200),
            ('placa', 'Placa', 100), ('desc', 'Serviço', 300), ('status', 'Situação', 130),
        ], altura=18, vazio='Nenhum agendamento para este dia. Escolha outra data ou clique em "+ Novo agendamento".')
        self.tv.bind('<Double-1>', lambda e: self.editar())

        barra = tk.Frame(self, bg=COR['fundo'])
        barra.pack(fill='x', pady=(0, 8))
        botao(barra, '+ Novo agendamento', self.novo, 'primaria').pack(side='left', padx=3)
        botao(barra, 'Editar', self.editar, 'neutro').pack(side='left', padx=3)
        botao(barra, 'Excluir', self.excluir, 'perigo').pack(side='left', padx=3)
        botao(barra, 'Ver dia', self.carregar, 'neutro').pack(side='right', padx=(6, 0))
        tk.Label(barra, text='Mostrar o dia (AAAA-MM-DD)', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='right', padx=6)
        self.dia = tk.Entry(barra, font=(FONTE, fs(10)), width=14, relief='solid', bd=1)
        self.dia.pack(side='right', ipady=4)
        self.dia.insert(0, db.agora()[:10])
        self.dia.bind('<Return>', lambda e: self.carregar())
        self.carregar()

    def carregar(self):
        dia = self.dia.get().strip()
        linhas = []
        for a in os_modulo.agendamentos(self.con, dia):
            linhas.append((a['id'], (
                data_br(a['inicio']), data_br(a['fim'])[11:] or '',
                a['cliente_nome'] or '—', a['placa'] or '—', a['descricao'],
                os_modulo.AGENDA_ROTULOS.get(a['status'], a['status']),
            ), ()))
        preencher(self.tv, linhas,
                  vazio='Nenhum agendamento para este dia. Escolha outra data ou clique em "+ Novo agendamento".')

    def _sel(self):
        s = self.tv.selection()
        return s[0] if s else None

    def novo(self):
        AgendamentoDialogo(self.app, None, self.carregar, self.dia.get().strip())

    def editar(self):
        aid = self._sel()
        if not aid:
            aviso('Agenda', 'selecione um agendamento', 'alerta')
            return
        AgendamentoDialogo(self.app, aid, self.carregar)

    def excluir(self):
        aid = self._sel()
        if not aid:
            aviso('Agenda', 'selecione um agendamento', 'alerta')
            return
        a = os_modulo.agendamento(self.con, aid)
        if not a:
            return
        if not confirmar('Excluir agendamento',
                         f'Excluir o agendamento de {a["cliente_nome"] or "cliente"} em '
                         f'{data_br(a["inicio"])} — {a["descricao"]}?\n\n'
                         'Ele sai da agenda; a ação fica registrada na auditoria.'):
            return
        try:
            os_modulo.excluir_agendamento(self.con, aid)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.carregar()
        aviso('Agenda', 'Agendamento excluído.')


class AgendamentoDialogo(Dialogo):
    def __init__(self, app, aid, ao_salvar, dia_padrao=None):
        super().__init__(app, 'Editar agendamento' if aid else 'Novo agendamento', 660, 560)
        self.app = app
        self.aid = aid
        self.ao_salvar = ao_salvar
        r = os_modulo.agendamento(app.con, aid) if aid else None
        self.clientes = cadastros.buscar_clientes(app.con, '', 1000)
        self.mapa_cli = {c['nome']: c['id'] for c in self.clientes}
        self.veiculos = []
        base = (dia_padrao or db.agora()[:10])
        caixa = tk.Frame(self.corpo, bg=COR['fundo'])
        caixa.pack(fill='x', pady=3)
        tk.Label(caixa, text='Cliente *', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.cbo = ttk.Combobox(caixa, values=list(self.mapa_cli), font=(FONTE, fs(10)))
        self.cbo.pack(fill='x')
        caixa2 = tk.Frame(self.corpo, bg=COR['fundo'])
        caixa2.pack(fill='x', pady=3)
        tk.Label(caixa2, text='Veículo (opcional)', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.cbo_v = ttk.Combobox(caixa2, font=(FONTE, fs(10)), state='readonly')
        self.cbo_v.pack(fill='x')
        self.cbo.bind('<<ComboboxSelected>>', lambda e: self._trocar_cliente())

        f = Formulario(self.corpo, 2)
        self.f = f
        f.adicionar('inicio', 'Início (AAAA-MM-DD HH:MM) *',
                    str(r['inicio'])[:16] if r else f'{base} 08:00')
        f.adicionar('fim', 'Fim (AAAA-MM-DD HH:MM) *', str(r['fim'])[:16] if r else f'{base} 09:00')
        f.adicionar('descricao', 'Serviço *', r['descricao'] if r else '')
        self.cbo_status = ttk.Combobox(self.corpo, values=[os_modulo.AGENDA_ROTULOS[s] for s in os_modulo.STATUS_AGENDA],
                                       state='readonly', font=(FONTE, fs(10)))
        self.cbo_status.set(os_modulo.AGENDA_ROTULOS.get(r['status'], 'Solicitado') if r else 'Solicitado')
        self.cbo_status.pack(anchor='w', pady=(8, 0))
        tk.Label(self.corpo, text='Situação do agendamento', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w', before=self.cbo_status)
        self.lbl_erro = tk.Label(self.corpo, text='', bg=COR['fundo'], fg=COR['erro'], font=(FONTE, fs(9)))
        self.lbl_erro.pack(anchor='w', pady=(6, 0))

        if r:
            self.cbo.set(r['cliente_nome'] or '')
            self._trocar_cliente()
            if r.get('veiculo_id'):
                for i, v in enumerate(self.veiculos):
                    if v['id'] == r['veiculo_id']:
                        self.cbo_v.current(i)
                        break
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Salvar', self.salvar, 'primaria').pack(side='right', padx=4)

    def _trocar_cliente(self):
        cid = self.mapa_cli.get(self.cbo.get())
        self.veiculos = cadastros.buscar_veiculos(self.con, '', cid) if cid else []
        self.cbo_v['values'] = [f'{v["placa"]} — {v["marca"]} {v["modelo"]}' for v in self.veiculos]
        self.cbo_v.set('')

    def salvar(self):
        from datetime import datetime
        self.lbl_erro.configure(text='')
        cid = self.mapa_cli.get(self.cbo.get())
        if not cid:
            self.lbl_erro.configure(text='Selecione o cliente do agendamento.')
            return
        v = self.f.valores()
        try:
            inicio = datetime.strptime(v['inicio'].strip(), '%Y-%m-%d %H:%M').strftime('%Y-%m-%d %H:%M:%S')
            fim = datetime.strptime(v['fim'].strip(), '%Y-%m-%d %H:%M').strftime('%Y-%m-%d %H:%M:%S')
        except ValueError:
            self.lbl_erro.configure(text='Datas inválidas. Use o formato AAAA-MM-DD HH:MM (ex.: 2026-12-18 08:00).')
            return
        vid = self.veiculos[self.cbo_v.current()]['id'] if self.cbo_v.current() >= 0 and self.veiculos else None
        status = next((k for k, rot in os_modulo.AGENDA_ROTULOS.items() if rot == self.cbo_status.get()), 'solicitado')
        try:
            os_modulo.salvar_agendamento(
                self.con, {'cliente_id': cid, 'veiculo_id': vid, 'inicio': inicio, 'fim': fim,
                           'descricao': v['descricao'], 'status': status}, self.aid)
        except Exception as e:
            self.lbl_erro.configure(text=str(e))
            return
        self.ao_salvar()
        self.fechar()

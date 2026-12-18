"""Telas de cadastro: clientes, veículos, produtos, serviços e estoque.

Todas com CRUD completo (Novo, Editar, Excluir). Excluir com histórico apenas desativa
(e anonimiza dados pessoais quando é cliente); sem histórico, apaga de verdade. Sempre
com confirmação e auditoria.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import cadastros
import db
import estoque
import exportacao
import importacao
import nucleo
import servicos
import ui_planilhas
from ui_impressao import imprimir_etiquetas
from ui_base import (COR, FONTE, Dialogo, Formulario, Tela, aviso, botao, cartao,
                     confirmar, data_br, menu_acoes, moeda, preencher, tabela, titulo_tela, fs)


def _cabecalho_tela(pai, titulo, subtitulo):
    """Título grande, uma linha de explicação e espaço para as ações à direita."""
    topo = tk.Frame(pai, bg=COR['fundo'])
    topo.pack(fill='x', pady=(0, 10))
    esq = tk.Frame(topo, bg=COR['fundo'])
    esq.pack(side='left', fill='x', expand=True)
    tk.Label(esq, text=titulo, bg=COR['fundo'], fg=COR['texto'],
             font=(FONTE, fs(20), 'bold')).pack(anchor='w')
    if subtitulo:
        tk.Label(esq, text=subtitulo, bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9)), justify='left', anchor='w').pack(anchor='w', pady=(1, 0))
    acoes = tk.Frame(topo, bg=COR['fundo'])
    acoes.pack(side='right', anchor='ne')
    return topo, acoes


def _barra_busca(pai, rotulo, ao_digitar, dica=None):
    caixa = tk.Frame(pai, bg=COR['fundo'])
    caixa.pack(fill='x', pady=(0, 8))
    tk.Label(caixa, text=rotulo, bg=COR['fundo'], fg=COR['fraco'],
             font=(FONTE, fs(8))).pack(side='left', padx=(0, 8))
    entrada = tk.Entry(caixa, font=(FONTE, fs(10)), relief='solid', bd=1,
                       bg=COR['card'], fg=COR['texto'])
    entrada.pack(side='left', fill='x', expand=True, ipady=5)
    entrada.bind('<KeyRelease>', lambda e: ao_digitar())
    return caixa, entrada


class ClientesTela(Tela):
    titulo = 'Clientes'

    def construir(self):
        _, acoes = _cabecalho_tela(
            self, 'Clientes',
            'Novo, editar e excluir com segurança. Quem tem histórico é desativado e anonimizado; '
            'o histórico de OS, vendas e financeiro fica guardado.')
        botao(acoes, '+ Novo cliente', self.novo, 'primaria').pack(side='left', padx=3)
        botao(acoes, 'Editar', self.editar, 'neutro').pack(side='left', padx=3)
        botao(acoes, 'Excluir', self.excluir, 'perigo').pack(side='left', padx=3)
        menu_acoes(acoes, [
            ('Veículos do cliente', self.ver_veiculos), None,
            ('Exportar planilha (CSV/XLSX)', lambda: ui_planilhas.exportar(self.app, 'clientes')),
            ('Importar planilha (CSV/XLSX)', self.importar),
            ('Baixar modelo de planilha', lambda: ui_planilhas.baixar_modelo('clientes')),
        ]).pack(side='left', padx=3)

        busca, self.entrada = _barra_busca(self, 'Buscar cliente', self.carregar)
        tk.Label(busca, text='Nome, CPF/CNPJ ou telefone', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left', padx=8)

        self.tv = tabela(self, [
            ('nome', 'Nome', 230), ('doc', 'CPF/CNPJ', 130), ('tel', 'Telefone', 120),
            ('email', 'E-mail', 180), ('veic', 'Veículos', 70), ('receber', 'A receber', 95),
            ('consent', 'Autoriza contato', 100),
        ], altura=18, vazio='Nenhum cliente encontrado. Clique em "+ Novo cliente" para começar.')
        self.tv.bind('<Double-1>', lambda e: self.editar())
        self.tv.tag_configure('inativo', foreground=COR['fraco'])
        self.carregar()

    def carregar(self):
        termo = self.entrada.get().strip()
        linhas = []
        for r in cadastros.buscar_clientes(self.con, termo):
            n = self.con.execute(
                'SELECT COUNT(*) AS n FROM veiculos WHERE cliente_id=? AND ativo=1',
                (r['id'],)).fetchone()['n']
            aberto = self.con.execute(
                "SELECT COALESCE(SUM(p.valor_centavos),0) AS v FROM conta_parcelas p "
                "JOIN contas c ON c.id=p.conta_id WHERE c.tipo='receber' AND c.ativo=1 "
                "AND p.pago_em IS NULL AND c.parceiro=? COLLATE NOCASE", (r['nome'],)).fetchone()['v']
            linhas.append((r['id'], (
                r['nome'], r['documento'] or '—', r['telefone'] or '—', r['email'] or '—', n,
                moeda(int(aberto)) if int(aberto or 0) > 0 else '—',
                'Sim' if r['consentimento'] else 'Não',
            ), ()))
        preencher(self.tv, linhas, vazio='Nenhum cliente encontrado. Clique em "+ Novo cliente" para começar.')

    def selecionado(self):
        sel = self.tv.selection()
        return sel[0] if sel else None

    def novo(self):
        ClienteDialogo(self.app, None, self.carregar)

    def editar(self):
        cid = self.selecionado()
        if not cid:
            aviso('Clientes', 'selecione um cliente', 'alerta')
            return
        ClienteDialogo(self.app, cid, self.carregar)

    def excluir(self):
        cid = self.selecionado()
        if not cid:
            aviso('Clientes', 'selecione um cliente', 'alerta')
            return
        c = cadastros.cliente(self.con, cid)
        if not c:
            return
        tem_hist = cadastros.cliente_tem_historico(self.con, cid)
        detalhe = ('Este cliente tem histórico (OS, venda ou financeiro): o cadastro será desativado '
                   'e os dados pessoais anonimizados. O histórico continua guardado.' if tem_hist else
                   'Nenhum histórico encontrado: o cliente e os veículos dele serão apagados de verdade. '
                   'Esta ação não pode ser desfeita.')
        if not confirmar('Excluir cliente', f'Excluir "{c["nome"]}"?\n\n{detalhe}'):
            return
        try:
            r = cadastros.excluir_cliente(self.con, cid)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.carregar()
        aviso('Clientes', 'Cliente desativado e anonimizado; histórico preservado.' if r['historico']
              else 'Cliente excluído definitivamente.')

    def importar(self):
        ui_planilhas.abrir_importacao(self.app, 'clientes', self.carregar)

    def ver_veiculos(self):
        cid = self.selecionado()
        if not cid:
            aviso('Clientes', 'selecione um cliente', 'alerta')
            return
        self.app.navegar('veiculos', cliente_id=cid)


class ClienteDialogo(Dialogo):
    def __init__(self, app, cliente_id, ao_salvar):
        super().__init__(app, 'Cliente', 640, 570)
        self.cliente_id = cliente_id
        self.ao_salvar = ao_salvar
        r = cadastros.cliente(app.con, cliente_id) if cliente_id else None
        f = Formulario(self.corpo, 2)
        self.f = f
        f.adicionar('nome', 'Nome / razão social *', r['nome'] if r else '')
        f.adicionar('tipo', 'Tipo (PF/PJ)', r['tipo'] if r else 'PF')
        f.adicionar('documento', 'CPF / CNPJ', r['documento'] if r else '')
        f.adicionar('telefone', 'Telefone', r['telefone'] if r else '')
        f.adicionar('whatsapp', 'WhatsApp', r['whatsapp'] if r else '')
        f.adicionar('email', 'E-mail', r['email'] if r else '')
        f.adicionar('endereco', 'Endereço', r['endereco'] if r else '')
        f.adicionar('observacoes', 'Observações', r['observacoes'] if r else '')
        self.consent = tk.IntVar(value=int(r['consentimento']) if r else 0)
        tk.Checkbutton(self.corpo, text='Autoriza contato por WhatsApp/e-mail (LGPD)',
                       variable=self.consent, bg=COR['fundo'], fg=COR['texto'],
                       activebackground=COR['fundo'], font=(FONTE, fs(9)), cursor='hand2').pack(
                           anchor='w', pady=6)
        if r:
            aberto = app.con.execute(
                "SELECT COALESCE(SUM(p.valor_centavos),0) AS v, COUNT(*) AS n FROM conta_parcelas p "
                "JOIN contas c ON c.id=p.conta_id WHERE c.tipo='receber' AND c.ativo=1 "
                "AND p.pago_em IS NULL AND c.parceiro=? COLLATE NOCASE", (r['nome'],)).fetchone()
            total = int(aberto['v'] or 0)
            texto = (f'Contas a receber em aberto: {moeda(total)} ({int(aberto["n"] or 0)} parcela(s)).'
                     if total > 0 else 'Contas a receber em aberto: nenhuma.')
            tk.Label(self.corpo, text=texto, bg=COR['fundo'],
                     fg=COR['alerta'] if total > 0 else COR['fraco'], font=(FONTE, fs(9)),
                     justify='left', anchor='w').pack(anchor='w', pady=(2, 0))
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Salvar', self.salvar, 'primaria').pack(side='right', padx=4)

    def salvar(self):
        d = self.f.valores()
        d['consentimento'] = self.consent.get()
        try:
            cadastros.salvar_cliente(self.app.con, d, self.cliente_id)
        except Exception as e:
            msg = str(e)
            campo = ('documento' if 'documento' in msg or 'CPF' in msg or 'CNPJ' in msg else
                     'email' if 'mail' in msg else
                     'telefone' if 'telefone' in msg else
                     'observacoes' if 'observa' in msg else 'nome')
            self.f.erro(campo, msg)
            return
        self.ao_salvar()
        self.fechar()


class VeiculosTela(Tela):
    titulo = 'Veículos'

    def __init__(self, app, pai, cliente_id=None):
        self.cliente_filtro = cliente_id
        super().__init__(app, pai)

    def construir(self):
        _, acoes = _cabecalho_tela(
            self, 'Veículos',
            'Novo, editar e excluir. Veículo com histórico de OS é desativado; sem histórico, é apagado de verdade.')
        botao(acoes, '+ Novo veículo', self.novo, 'primaria').pack(side='left', padx=3)
        botao(acoes, 'Editar', self.editar, 'neutro').pack(side='left', padx=3)
        botao(acoes, 'Excluir', self.excluir, 'perigo').pack(side='left', padx=3)
        menu_acoes(acoes, [
            ('Histórico de OS', self.historico), None,
            ('Exportar planilha (CSV/XLSX)', lambda: ui_planilhas.exportar(self.app, 'veiculos')),
            ('Importar planilha (CSV/XLSX)', self.importar),
            ('Baixar modelo de planilha', lambda: ui_planilhas.baixar_modelo('veiculos')),
        ]).pack(side='left', padx=3)
        if self.cliente_filtro:
            nome = (cadastros.cliente(self.con, self.cliente_filtro) or {'nome': ''})['nome']
            tk.Label(self, text=f'Mostrando só os veículos de: {nome}', bg=COR['fundo'], fg=COR['fraco'],
                     font=(FONTE, fs(9), 'bold')).pack(anchor='w', pady=(0, 6))

        busca, self.entrada = _barra_busca(self, 'Buscar veículo', self.carregar)
        tk.Label(busca, text='Placa, modelo, marca ou cliente', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left', padx=8)

        self.tv = tabela(self, [
            ('placa', 'Placa', 90), ('cliente', 'Cliente', 200), ('marca', 'Marca', 110),
            ('modelo', 'Modelo', 160), ('ano', 'Ano', 70), ('motor', 'Motor', 90),
            ('km', 'KM', 90),
        ], altura=18, vazio='Nenhum veículo encontrado. Clique em "+ Novo veículo" para cadastrar.')
        self.tv.bind('<Double-1>', lambda e: self.editar())
        self.carregar()

    def carregar(self):
        linhas = []
        for r in cadastros.buscar_veiculos(self.con, self.entrada.get().strip(), self.cliente_filtro):
            linhas.append((r['id'], (
                r['placa'], r['cliente_nome'], r['marca'], r['modelo'],
                f'{r["ano_fab"] or ""}/{r["ano_mod"] or ""}', r['motor'],
                f'{r["km"]:,}'.replace(',', '.') if r['km'] else '—',
            ), ()))
        preencher(self.tv, linhas, vazio='Nenhum veículo encontrado. Clique em "+ Novo veículo" para cadastrar.')

    def selecionado(self):
        s = self.tv.selection()
        return s[0] if s else None

    def novo(self):
        VeiculoDialogo(self.app, None, self.carregar, self.cliente_filtro)

    def editar(self):
        vid = self.selecionado()
        if not vid:
            aviso('Veículos', 'selecione um veículo', 'alerta')
            return
        VeiculoDialogo(self.app, vid, self.carregar)

    def excluir(self):
        vid = self.selecionado()
        if not vid:
            aviso('Veículos', 'selecione um veículo', 'alerta')
            return
        v = cadastros.veiculo(self.con, vid)
        if not v:
            return
        tem_hist = cadastros.veiculo_tem_historico(self.con, vid)
        detalhe = ('Este veículo tem histórico de OS: será apenas desativado e o histórico continua guardado.'
                   if tem_hist else 'Nenhuma OS no histórico: o veículo será apagado de verdade. '
                                    'Esta ação não pode ser desfeita.')
        if not confirmar('Excluir veículo', f'Excluir "{v["placa"]}" — {v["marca"]} {v["modelo"]}?\n\n{detalhe}'):
            return
        try:
            r = cadastros.excluir_veiculo(self.con, vid)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.carregar()
        aviso('Veículos', 'Veículo desativado; histórico de OS preservado.' if r['historico']
              else 'Veículo excluído definitivamente.')

    def importar(self):
        ui_planilhas.abrir_importacao(self.app, 'veiculos', self.carregar)

    def historico(self):
        vid = self.selecionado()
        if not vid:
            aviso('Veículos', 'selecione um veículo', 'alerta')
            return
        janela = Dialogo(self.app, 'Histórico do veículo', 760, 480)
        v = cadastros.veiculo(self.con, vid)
        tk.Label(janela.corpo, text=f'{v["placa"]} — {v["marca"]} {v["modelo"]}',
                 bg=COR['fundo'], font=(FONTE, fs(12), 'bold')).pack(anchor='w', pady=(0, 8))
        tv = tabela(janela.corpo, [
            ('num', 'OS', 60), ('data', 'Abertura', 120), ('status', 'Status', 150),
            ('queixa', 'Queixa', 320),
        ], altura=14)
        import os_modulo
        linhas = []
        for o in os_modulo.historico_veiculo(self.con, vid):
            linhas.append((o['id'], (
                f'#{o["numero"]}', data_br(o['aberta_em']),
                os_modulo.STATUS.get(o['status'], o['status']), o['queixa'][:60],
            ), ()))
        preencher(tv, linhas)


class VeiculoDialogo(Dialogo):
    def __init__(self, app, veiculo_id, ao_salvar, cliente_id=None):
        super().__init__(app, 'Veículo', 640, 560)
        self.veiculo_id = veiculo_id
        self.ao_salvar = ao_salvar
        r = cadastros.veiculo(app.con, veiculo_id) if veiculo_id else None
        clientes = cadastros.buscar_clientes(app.con, '', 1000)
        self.mapa = {c['nome']: c['id'] for c in clientes}
        f = Formulario(self.corpo, 2)
        self.f = f
        caixa = tk.Frame(self.corpo, bg=COR['fundo'])
        caixa.pack(fill='x', pady=3)
        tk.Label(caixa, text='Cliente', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.cliente = ttk.Combobox(caixa, values=list(self.mapa), font=(FONTE, fs(10)))
        self.cliente.pack(fill='x')
        if r:
            self.cliente.set(r['cliente_nome'])
        elif cliente_id:
            c = cadastros.cliente(app.con, cliente_id)
            if c:
                self.cliente.set(c['nome'])
        f.adicionar('placa', 'Placa *', r['placa'] if r else '')
        f.adicionar('marca', 'Marca', r['marca'] if r else '')
        f.adicionar('modelo', 'Modelo', r['modelo'] if r else '')
        f.adicionar('versao', 'Versão', r['versao'] if r else '')
        f.adicionar('ano_fab', 'Ano fabricação', r['ano_fab'] if r else '')
        f.adicionar('ano_mod', 'Ano modelo', r['ano_mod'] if r else '')
        f.adicionar('motor', 'Motor', r['motor'] if r else '')
        f.adicionar('combustivel', 'Combustível', r['combustivel'] if r else '')
        f.adicionar('cambio', 'Câmbio', r['cambio'] if r else '')
        f.adicionar('km', 'Quilometragem', r['km'] if r else '')
        f.adicionar('chassi', 'Chassi', r['chassi'] if r else '')
        f.adicionar('cor', 'Cor', r['cor'] if r else '')
        f.adicionar('observacoes', 'Observações', r['observacoes'] if r else '')
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Salvar', self.salvar, 'primaria').pack(side='right', padx=4)

    def salvar(self):
        d = self.f.valores()
        d['cliente_id'] = self.mapa.get(self.cliente.get(), '')
        try:
            cadastros.salvar_veiculo(self.app.con, d, self.veiculo_id)
        except Exception as e:
            msg = str(e)
            campo = ('placa' if 'placa' in msg.lower() else
                     'cliente' if 'cliente' in msg else
                     'ano_fab' if 'ano' in msg else 'observacoes' if 'observa' in msg else 'modelo')
            if campo in self.f.campos:
                self.f.erro(campo, msg)
            else:
                aviso('Veículo', msg, 'alerta')
            return
        self.ao_salvar()
        self.fechar()


class ProdutosTela(Tela):
    titulo = 'Produtos e peças'

    def construir(self):
        _, acoes = _cabecalho_tela(
            self, 'Produtos e peças',
            'Novo, editar e excluir. Produto com histórico (estoque, vendas, OS ou compras) é desativado e pode ser reativado; sem histórico, é apagado de verdade.')
        botao(acoes, '+ Novo produto', self.novo, 'primaria').pack(side='left', padx=3)
        botao(acoes, 'Editar', self.editar, 'neutro').pack(side='left', padx=3)
        if nucleo.pode('produto_editar'):
            self.btn_excluir = botao(acoes, 'Excluir produto', self.excluir_ou_reativar, 'perigo')
            self.btn_excluir.pack(side='left', padx=3)
        menu_acoes(acoes, [
            ('Compatibilidade com veículos', self.compat),
            ('Etiquetas', self.etiquetas), None,
            ('Exportar planilha (CSV/XLSX)', lambda: ui_planilhas.exportar(self.app, 'produtos')),
            ('Importar planilha (CSV/XLSX)', self.importar),
            ('Baixar modelo de planilha', lambda: ui_planilhas.baixar_modelo('produtos')),
        ]).pack(side='left', padx=3)

        busca = tk.Frame(self, bg=COR['fundo'])
        busca.pack(fill='x', pady=(0, 4))
        tk.Label(busca, text='Buscar produto', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left', padx=(0, 8))
        self.entrada = tk.Entry(busca, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.entrada.pack(side='left', fill='x', expand=True, ipady=5)
        self.entrada.bind('<KeyRelease>', lambda e: self.carregar())
        self.entrada.bind('<Return>', lambda e: self.carregar())
        self.var_inativos = tk.IntVar(value=0)
        tk.Checkbutton(busca, text='Mostrar desativados', variable=self.var_inativos,
                       command=self.carregar, bg=COR['fundo'], fg=COR['texto'],
                       activebackground=COR['fundo'], font=(FONTE, fs(9)),
                       cursor='hand2').pack(side='left', padx=(10, 0))
        self.lbl_resumo = tk.Label(self, text='', bg=COR['fundo'], fg=COR['fraco'],
                                   font=(FONTE, fs(9)))
        self.lbl_resumo.pack(anchor='w', pady=(0, 6))

        colunas = [
            ('nome', 'Produto', 230), ('marca', 'Marca', 85), ('sku', 'SKU', 75),
            ('fornecedor', 'Fornecedor', 120), ('compra', 'Compra', 85),
            ('saldo', 'Saldo', 55), ('min', 'Mín.', 50),
        ]
        if nucleo.pode('ver_custo'):
            colunas += [('custo', 'Custo', 80), ('margem', 'Margem', 70)]
        colunas += [('preco', 'Venda', 85), ('situacao', 'Situação', 88)]
        self.tv = tabela(self, colunas, altura=18,
                         vazio='Nenhum produto encontrado. Clique em "+ Novo produto" ou importe uma planilha.')
        self.tv.bind('<Double-1>', lambda e: self.editar())
        self.tv.bind('<<TreeviewSelect>>', lambda e: self._atualizar_botao())
        self.tv.tag_configure('baixo', foreground=COR['erro'])
        self.tv.tag_configure('inativo', foreground=COR['fraco'])
        self.carregar()

    def carregar(self):
        linhas = []
        unidades = 0
        abaixo = 0
        todos = cadastros.buscar_produtos(
            self.con, self.entrada.get().strip(), 400,
            incluir_inativos=bool(self.var_inativos.get()))
        ativos = [r for r in todos if r['ativo']]
        for r in todos:
            ativo = bool(r['ativo'])
            saldo = int(r['saldo'])
            if ativo:
                unidades += max(saldo, 0)
                if r['estoque_min'] and saldo <= r['estoque_min']:
                    abaixo += 1
            vals = [r['nome'], r['marca'], r['sku'], r['fornecedor'] or '—',
                    data_br(r['data_compra']) if r['data_compra'] else '—',
                    saldo, r['estoque_min']]
            if nucleo.pode('ver_custo'):
                vals += [moeda(int(r['custo_centavos'])),
                         f'{nucleo.margem(int(r["custo_centavos"]), int(r["preco_centavos"])):.1f}%']
            vals += [moeda(int(r['preco_centavos'])), 'Ativo' if ativo else 'Desativado']
            tags = ()
            if not ativo:
                tags = ('inativo',)
            elif r['estoque_min'] and saldo <= r['estoque_min']:
                tags = ('baixo',)
            linhas.append((r['id'], vals, tags))
        preencher(self.tv, linhas, vazio='Nenhum produto encontrado. Clique em "+ Novo produto" ou importe uma planilha.')
        texto = (f'{len(ativos)} produto(s) ativo(s) · {unidades} unidade(s) em estoque · '
                 f'{abaixo} no mínimo ou abaixo')
        if len(todos) > len(ativos):
            texto += f' · {len(todos) - len(ativos)} desativado(s)'
        self.lbl_resumo.configure(text=texto)
        self._atualizar_botao()

    def _atualizar_botao(self):
        if not hasattr(self, 'btn_excluir'):
            return
        pid = self.selecionado()
        p = cadastros.produto(self.con, pid) if pid else None
        if p is not None and not p['ativo']:
            self.btn_excluir.configure(text='Reativar produto', bg=COR['sucesso'],
                                       activebackground='#166534')
        else:
            self.btn_excluir.configure(text='Excluir produto', bg=COR['erro'],
                                       activebackground='#991B1B')

    def selecionado(self):
        s = self.tv.selection()
        return s[0] if s else None

    def novo(self):
        ProdutoDialogo(self.app, None, self.carregar)

    def editar(self):
        pid = self.selecionado()
        if not pid:
            aviso('Produtos', 'selecione um produto', 'alerta')
            return
        ProdutoDialogo(self.app, pid, self.carregar)

    def excluir_ou_reativar(self):
        pid = self.selecionado()
        if not pid:
            aviso('Produtos', 'selecione um produto', 'alerta')
            return
        p = cadastros.produto(self.con, pid)
        if not p:
            return
        if p['ativo']:
            tem_hist = cadastros.produto_tem_historico(self.con, pid)
            saldo = db.saldo(self.con, pid)
            if tem_hist:
                detalhe = ('Ele tem histórico (estoque, vendas, OS ou compras): será apenas desativado. '
                           'O cadastro e todo o histórico continuam guardados e dá para reativar depois '
                           f'em "Mostrar desativados" (saldo atual: {saldo} unidade(s)).')
            else:
                detalhe = ('Nenhum histórico encontrado: o cadastro será apagado de verdade. '
                           'Esta ação não pode ser desfeita.')
            if not confirmar('Excluir produto', f'Excluir "{p["nome"]}" do catálogo?\n\n{detalhe}'):
                return
            try:
                r = cadastros.excluir_produto(self.con, pid)
            except Exception as e:
                aviso('Erro', str(e), 'erro')
                return
            self.carregar()
            aviso('Produtos', 'Produto desativado; histórico preservado e pode ser reativado.' if r['historico']
                  else 'Produto excluído definitivamente.')
            return
        try:
            cadastros.reativar_produto(self.con, pid)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.carregar()

    def compat(self):
        pid = self.selecionado()
        if not pid:
            aviso('Produtos', 'selecione um produto', 'alerta')
            return
        CompatDialogo(self.app, pid, self.carregar)

    def etiquetas(self):
        sel = [i for i in self.tv.selection() if i]
        if not sel:
            sel = [r['id'] for r in cadastros.buscar_produtos(
                self.con, self.entrada.get().strip(), 24)]
        if not sel:
            aviso('Etiquetas', 'nenhum produto para imprimir', 'alerta')
            return
        produtos = []
        for pid in sel:
            row = self.con.execute('SELECT * FROM produtos WHERE id=?', (pid,)).fetchone()
            if row:
                produtos.append(row)
        try:
            imprimir_etiquetas(self.app, self.con, produtos)
        except Exception as e:
            aviso('Etiquetas', str(e), 'erro')

    def importar(self):
        ui_planilhas.abrir_importacao(self.app, 'produtos', self.carregar)


class ProdutoDialogo(Dialogo):
    def __init__(self, app, produto_id, ao_salvar):
        super().__init__(app, 'Produto', 740, 680)
        self.produto_id = produto_id
        self.ao_salvar = ao_salvar
        r = cadastros.produto(app.con, produto_id) if produto_id else None
        f = Formulario(self.corpo, 2)
        self.f = f
        f.adicionar('nome', 'Nome *', r['nome'] if r else '')
        f.adicionar('marca', 'Marca', r['marca'] if r else '')
        f.adicionar('custo', 'Valor de compra (R$)', (int(r['custo_centavos']) / 100).__format__('.2f') if r else '0,00')
        f.adicionar('preco', 'Valor de venda (R$)', (int(r['preco_centavos']) / 100).__format__('.2f') if r else '0,00')
        f.adicionar('data_compra', 'Data da compra (DD/MM/AAAA)',
                    data_br(r['data_compra']) if r and r['data_compra'] else '')
        f.adicionar('fornecedor', 'Fornecedor', r['fornecedor'] if r else '')
        f.adicionar('sku', 'SKU', r['sku'] if r else '')
        f.adicionar('ean', 'EAN / código de barras', r['ean'] if r else '')
        f.adicionar('cod_fabricante', 'Código do fabricante', r['cod_fabricante'] if r else '')
        f.adicionar('oem', 'Código OEM', r['oem'] if r else '')
        f.adicionar('ncm', 'NCM (opcional)', (r['ncm'] if r and 'ncm' in r.keys() else '') if r else '')
        f.adicionar('categoria', 'Categoria', r['categoria'] if r else '')
        f.adicionar('unidade', 'Unidade', r['unidade'] if r else 'UN')
        f.adicionar('estoque_min', 'Estoque mínimo', r['estoque_min'] if r else '0')
        f.adicionar('estoque_max', 'Estoque máximo', r['estoque_max'] if r else '0')
        f.adicionar('localizacao', 'Localização', r['localizacao'] if r else '')
        if not nucleo.pode('ver_custo'):
            self.f.campos['custo'].configure(state='disabled')
        atual = db.saldo(app.con, produto_id) if produto_id else 0
        rodape_info = (f'Estoque atual: {atual} unidade(s). '
                       'Entradas e ajustes ficam na tela Estoque.')
        if r and not r['ativo']:
            rodape_info += '\nProduto desativado: reative na lista para voltar a vender.'
        tk.Label(self.corpo, text=rodape_info,
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)),
                 justify='left').pack(anchor='w', pady=6)
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Salvar', self.salvar, 'primaria').pack(side='right', padx=4)

    def salvar(self):
        try:
            cadastros.salvar_produto(self.app.con, self.f.valores(), self.produto_id)
        except Exception as e:
            msg = str(e)
            baixo = msg.lower()
            campo = ('data_compra' if 'data' in baixo else
                     'custo' if 'custo' in baixo else
                     'preco' if 'preço' in baixo else
                     'sku' if 'sku' in baixo else
                     'ean' if 'ean' in baixo else
                     'fornecedor' if 'fornecedor' in baixo else
                     'estoque_min' if 'mínimo' in baixo else
                     'estoque_max' if 'máximo' in baixo else
                     'localizacao' if 'localiza' in baixo else 'nome')
            self.f.erro(campo, msg)
            return
        self.ao_salvar()
        self.fechar()


class CompatDialogo(Dialogo):
    def __init__(self, app, produto_id, ao_salvar):
        super().__init__(app, 'Compatibilidade', 720, 520)
        self.produto_id = produto_id
        p = cadastros.produto(app.con, produto_id)
        tk.Label(self.corpo, text=p['nome'], bg=COR['fundo'], font=(FONTE, fs(12), 'bold')).pack(anchor='w')
        tk.Label(self.corpo, text='Compatibilidade incompleta aparece como não confirmada.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w', pady=(0, 8))
        self.tv = tabela(self.corpo, [
            ('marca', 'Marca', 110), ('modelo', 'Modelo', 180), ('anos', 'Anos', 110),
            ('motor', 'Motorização', 120), ('pos', 'Posição', 120),
        ], altura=9)
        f = Formulario(self.corpo, 5)
        self.f = f
        f.adicionar('marca_veiculo', 'Marca', '')
        f.adicionar('modelo', 'Modelo', '')
        f.adicionar('ano_de', 'Ano de', '')
        f.adicionar('ano_ate', 'Ano até', '')
        f.adicionar('motorizacao', 'Motorização', '')
        botao(self.rodape, 'Fechar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Adicionar', self.adicionar, 'primaria').pack(side='right', padx=4)
        self.carregar()

    def carregar(self):
        linhas = []
        for c in cadastros.compatibilidades(self.con, self.produto_id):
            anos = f'{c["ano_de"] or ""}–{c["ano_ate"] or ""}'
            linhas.append((c['id'], (c['marca_veiculo'], c['modelo'], anos,
                                     c['motorizacao'], c['posicao']), ()))
        preencher(self.tv, linhas)

    def adicionar(self):
        try:
            cadastros.salvar_compatibilidade(self.con, self.produto_id, self.f.valores())
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.carregar()


class ServicosTela(Tela):
    titulo = 'Serviços'

    def construir(self):
        _, acoes = _cabecalho_tela(
            self, 'Serviços',
            'Catálogo de mão de obra (troca de óleo, revisão, alinhamento…). Novo, editar e excluir; '
            'serviço já usado em OS é desativado e o histórico fica guardado.')
        botao(acoes, '+ Novo serviço', self.novo, 'primaria').pack(side='left', padx=3)
        botao(acoes, 'Editar', self.editar, 'neutro').pack(side='left', padx=3)
        botao(acoes, 'Excluir', self.excluir, 'perigo').pack(side='left', padx=3)
        busca, self.entrada = _barra_busca(self, 'Buscar serviço', self.carregar)
        tk.Label(busca, text='Nome ou descrição', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left', padx=8)
        self.tv = tabela(self, [
            ('nome', 'Serviço', 260), ('desc', 'Descrição', 360), ('horas', 'Horas', 80),
            ('preco', 'Valor', 110), ('sit', 'Situação', 100),
        ], altura=18, vazio='Nenhum serviço cadastrado. Clique em "+ Novo serviço" para começar.')
        self.tv.bind('<Double-1>', lambda e: self.editar())
        self.tv.tag_configure('inativo', foreground=COR['fraco'])
        self.carregar()

    def carregar(self):
        linhas = []
        for s in servicos.buscar_servicos(self.con, self.entrada.get().strip(), 400, incluir_inativos=True):
            linhas.append((s['id'], (s['nome'], s['descricao'], f'{float(s["horas"]):g}',
                                     moeda(int(s['preco_centavos'])),
                                     'Ativo' if s['ativo'] else 'Desativado'),
                           () if s['ativo'] else ('inativo',)))
        preencher(self.tv, linhas, vazio='Nenhum serviço cadastrado. Clique em "+ Novo serviço" para começar.')

    def _sel(self):
        s = self.tv.selection()
        return s[0] if s else None

    def novo(self):
        ServicoDialogo(self.app, None, self.carregar)

    def editar(self):
        sid = self._sel()
        if not sid:
            aviso('Serviços', 'selecione um serviço', 'alerta')
            return
        ServicoDialogo(self.app, sid, self.carregar)

    def excluir(self):
        sid = self._sel()
        if not sid:
            aviso('Serviços', 'selecione um serviço', 'alerta')
            return
        s = servicos.servico(self.con, sid)
        if not s:
            return
        tem_hist = servicos.servico_tem_historico(self.con, sid)
        detalhe = ('Este serviço já foi usado em OS: será apenas desativado e sairá do catálogo de novos '
                   'orçamentos, mantendo o histórico.' if tem_hist else
                   'Nenhuma OS usa este serviço: o cadastro será apagado de verdade.')
        if not confirmar('Excluir serviço', f'Excluir "{s["nome"]}"?\n\n{detalhe}'):
            return
        try:
            r = servicos.excluir_servico(self.con, sid)
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.carregar()
        aviso('Serviços', 'Serviço desativado; histórico preservado.' if r['historico']
              else 'Serviço excluído definitivamente.')


class ServicoDialogo(Dialogo):
    def __init__(self, app, servico_id, ao_salvar):
        super().__init__(app, 'Serviço', 560, 440)
        self.servico_id = servico_id
        self.ao_salvar = ao_salvar
        r = servicos.servico(app.con, servico_id) if servico_id else None
        f = Formulario(self.corpo, 2)
        self.f = f
        f.adicionar('nome', 'Nome do serviço *', r['nome'] if r else '')
        f.adicionar('horas', 'Horas estimadas', f'{float(r["horas"]):g}' if r else '1')
        f.adicionar('preco', 'Valor da mão de obra (R$)',
                    f'{int(r["preco_centavos"]) / 100:.2f}'.replace('.', ',') if r else '0,00')
        f.adicionar('descricao', 'Descrição (opcional)', r['descricao'] if r else '')
        tk.Label(self.corpo, text='Este serviço aparece no catálogo para agilizar o orçamento da OS.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w', pady=(8, 0))
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Salvar', self.salvar, 'primaria').pack(side='right', padx=4)

    def salvar(self):
        try:
            servicos.salvar_servico(self.app.con, self.f.valores(), self.servico_id)
        except Exception as e:
            msg = str(e)
            baixo = msg.lower()
            campo = ('nome' if 'nome' in baixo else 'preco' if 'preço' in baixo else
                     'horas' if 'hora' in baixo else 'descricao')
            self.f.erro(campo, msg)
            return
        self.ao_salvar()
        self.fechar()


class ImportacaoDialogo:
    """Compatibilidade: quem ainda chamar daqui cai no diálogo novo de planilhas."""

    def __new__(cls, app, previa, ao_importar):
        from ui_planilhas import ImportacaoDialogo as Novo
        return Novo(app, previa.get('entidade', 'produtos'), previa.get('caminho', ''), ao_importar)


class EstoqueTela(Tela):
    titulo = 'Estoque'

    def construir(self):
        _, acoes = _cabecalho_tela(
            self, 'Estoque',
            'O saldo é um livro de movimentações: toda entrada, baixa ou ajuste fica registrado com data, motivo e usuário.')
        botao(acoes, '+ Entrada', self.entrada, 'sucesso').pack(side='left', padx=3)
        botao(acoes, 'Baixa', self.baixa, 'neutro').pack(side='left', padx=3)
        botao(acoes, 'Ajuste de inventário', self.ajuste, 'neutro').pack(side='left', padx=3)

        busca, self.busca_prod = _barra_busca(self, 'Buscar produto', self.carregar_produtos)
        tk.Label(busca, text='Selecione um produto para ver o histórico de movimentações',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(side='left', padx=8)

        corpo = tk.Frame(self, bg=COR['fundo'])
        corpo.pack(fill='both', expand=True)
        esq = tk.Frame(corpo, bg=COR['fundo'])
        esq.pack(side='left', fill='both', expand=True, padx=(0, 8))
        dirr = tk.Frame(corpo, bg=COR['fundo'])
        dirr.pack(side='left', fill='both', expand=True, padx=(8, 0))
        tk.Label(esq, text='Produtos', bg=COR['fundo'], fg=COR['texto_suave'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(0, 4))
        self.tv_prod = tabela(esq, [
            ('nome', 'Produto', 240), ('saldo', 'Saldo', 70), ('min', 'Mín.', 60),
            ('local', 'Local', 90),
        ], altura=14, vazio='Nenhum produto cadastrado.')
        self.tv_prod.bind('<<TreeviewSelect>>', lambda e: self.carregar_movimentos())
        tk.Label(dirr, text='Movimentações do produto selecionado', bg=COR['fundo'], fg=COR['texto_suave'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(0, 4))
        self.tv_mov = tabela(dirr, [
            ('quando', 'Quando', 120), ('tipo', 'Tipo', 100), ('delta', 'Qtd', 60),
            ('motivo', 'Motivo', 220),
        ], altura=14, vazio='Escolha um produto na lista ao lado para ver as movimentações.')
        self.carregar_produtos()

    def carregar_produtos(self):
        linhas = []
        for r in cadastros.buscar_produtos(self.con, self.busca_prod.get().strip(), 400):
            linhas.append((r['id'], (r['nome'], int(r['saldo']), r['estoque_min'],
                                     r['localizacao']), ()))
        preencher(self.tv_prod, linhas, vazio='Nenhum produto cadastrado.')

    def produto_id(self):
        s = self.tv_prod.selection()
        return s[0] if s else None

    def carregar_movimentos(self):
        pid = self.produto_id()
        if not pid:
            return
        linhas = []
        for m in estoque.movimentos(self.con, pid, 200):
            linhas.append((m['id'], (data_br(m['quando']), m['tipo'],
                                     f'{m["delta"]:+d}', m['motivo']), ()))
        preencher(self.tv_mov, linhas, vazio='Nenhuma movimentação ainda para este produto.')

    def _dialogo_mov(self, titulo, acao):
        pid = self.produto_id()
        if not pid:
            aviso('Estoque', 'selecione um produto', 'alerta')
            return
        p = cadastros.produto(self.con, pid)
        d = Dialogo(self.app, titulo, 460, 320)
        tk.Label(d.corpo, text=p['nome'], bg=COR['fundo'], font=(FONTE, fs(12), 'bold')).pack(anchor='w')
        tk.Label(d.corpo, text=f'Saldo atual: {db.saldo(self.con, pid)}',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w', pady=(0, 8))
        f = Formulario(d.corpo, 1)
        f.adicionar('qtd', 'Quantidade', '')
        f.adicionar('motivo', 'Motivo', '')
        if acao == 'entrada':
            f.adicionar('custo', 'Custo unitário (R$)', f'{int(p["custo_centavos"])/100:.2f}')

        def executar():
            v = f.valores()
            try:
                if acao == 'entrada':
                    estoque.entrada(self.con, pid, int(v['qtd']), nucleo.para_centavos(v['custo']),
                                    v['motivo'] or 'Entrada manual')
                elif acao == 'baixa':
                    estoque.saida_manual(self.con, pid, int(v['qtd']), v['motivo'])
                else:
                    estoque.ajustar(self.con, pid, int(v['qtd']), v['motivo'])
            except Exception as e:
                aviso('Erro', str(e), 'erro')
                return
            d.fechar()
            self.carregar_produtos()
            self.carregar_movimentos()
        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Confirmar', executar, 'primaria').pack(side='right', padx=4)

    def entrada(self):
        self._dialogo_mov('Entrada de estoque', 'entrada')

    def baixa(self):
        self._dialogo_mov('Baixa de estoque', 'baixa')

    def ajuste(self):
        pid = self.produto_id()
        if not pid:
            aviso('Estoque', 'selecione um produto', 'alerta')
            return
        d = Dialogo(self.app, 'Ajuste de inventário', 460, 280)
        f = Formulario(d.corpo, 1)
        f.adicionar('qtd', 'Saldo contado (novo saldo)', db.saldo(self.con, pid))
        f.adicionar('motivo', 'Motivo', 'Inventário')

        def executar():
            v = f.valores()
            try:
                estoque.ajustar(self.con, pid, int(v['qtd']), v['motivo'])
            except Exception as e:
                aviso('Erro', str(e), 'erro')
                return
            d.fechar()
            self.carregar_produtos()
            self.carregar_movimentos()
        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Ajustar', executar, 'primaria').pack(side='right', padx=4)

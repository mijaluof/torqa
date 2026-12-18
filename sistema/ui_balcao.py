"""Balcão: venda rápida, leitor de código de barras, troco grande, caixa e histórico."""

from __future__ import annotations

import os
import tempfile
import tkinter as tk
import uuid
from tkinter import ttk

import cadastros
import db
import marca
import nucleo
import vendas
from ui_base import (COR, FONTE, Dialogo, Formulario, Tela, aviso, botao, confirmar,
                     data_br, moeda, preencher, tabela, fs)


class BalcaoTela(Tela):
    titulo = 'Balcão'

    def construir(self):
        self.itens: list[dict] = []
        self.ultima_chave = ''
        self.ultima_venda = None

        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 8))
        tk.Label(topo, text='Balcão', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(18), 'bold')).pack(side='left')
        self.lbl_caixa = tk.Label(topo, text='', bg=COR['fundo'], fg=COR['fraco'],
                                  font=(FONTE, fs(9), 'bold'))
        self.lbl_caixa.pack(side='left', padx=14)
        botao(topo, 'Fechar caixa', self.fechar_caixa, 'neutro').pack(side='right', padx=3)
        botao(topo, 'Sangria', self.sangria, 'neutro').pack(side='right', padx=3)
        botao(topo, 'Suprimento', self.suprimento, 'neutro').pack(side='right', padx=3)
        botao(topo, 'Abrir caixa', self.abrir_caixa, 'sucesso').pack(side='right', padx=3)

        self.abas = ttk.Notebook(self)
        self.abas.pack(fill='both', expand=True)
        self.aba_pdv = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_hist = tk.Frame(self.abas, bg=COR['fundo'])
        self.abas.add(self.aba_pdv, text='  Venda rápida  ')
        self.abas.add(self.aba_hist, text='  Histórico de vendas  ')
        self._montar_pdv()
        self._montar_historico()
        self.atualizar_caixa()

    # ---------------- PDV ----------------
    def focar_busca(self):
        try:
            self.abas.select(self.aba_pdv)
            self.busca.focus_set()
            self.busca.selection_range(0, 'end')
        except tk.TclError:
            pass

    def _montar_pdv(self):
        corpo = tk.Frame(self.aba_pdv, bg=COR['fundo'])
        corpo.pack(fill='both', expand=True, pady=(8, 4))
        esq = tk.Frame(corpo, bg=COR['fundo'])
        esq.pack(side='left', fill='both', expand=True, padx=(0, 10))
        dirr = tk.Frame(corpo, bg=COR['fundo'], width=440)
        dirr.pack(side='right', fill='y')
        dirr.pack_propagate(False)

        tk.Label(esq, text='LEITOR DE CÓDIGO DE BARRAS / BUSCA', bg=COR['fundo'], fg=COR['texto_suave'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w')
        caixa_busca = tk.Frame(esq, bg=COR['card'], highlightbackground=COR['laranja'],
                               highlightthickness=2)
        caixa_busca.pack(fill='x', pady=(2, 2))
        tk.Label(caixa_busca, text='CÓDIGO / BUSCA', bg=COR['laranja'], fg='#FFFFFF',
                 font=(FONTE, fs(8), 'bold'), padx=10, pady=4).pack(side='left', padx=(6, 0))
        self.busca = tk.Entry(caixa_busca, font=(FONTE, fs(15)), relief='flat', bd=0,
                              bg=COR['card'], fg=COR['texto'], insertbackground=COR['texto'])
        self.busca.pack(side='left', fill='x', expand=True, ipady=8, padx=(10, 10))
        self.busca.bind('<Return>', self.adicionar_primeiro)
        self.busca.bind('<KeyRelease>', lambda e: self.buscar())
        tk.Label(esq, text='Leia o código de barras ou digite nome, SKU, EAN ou OEM. '
                           'Enter adiciona o primeiro produto da lista.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w', pady=(0, 8))
        self.tv_prod = tabela(esq, [
            ('nome', 'Produto', 290), ('marca', 'Marca', 100),
            ('saldo', 'Saldo', 60), ('preco', 'Preço', 100),
        ], altura=17, vazio='Nenhum produto encontrado. Confira o nome ou cadastre em Produtos e peças.')
        self.tv_prod.bind('<Double-1>', lambda e: self.adicionar_selecionado())
        self.tv_prod.tag_configure('sem_saldo', foreground=COR['erro'])

        cartao = tk.Frame(dirr, bg=COR['card'], highlightbackground=COR['borda'], highlightthickness=1)
        cartao.pack(fill='both', expand=True)
        cab = tk.Frame(cartao, bg=COR['card'])
        cab.pack(fill='x', padx=12, pady=(10, 4))
        tk.Label(cab, text='Carrinho', bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(13), 'bold')).pack(side='left')
        self.lbl_itens = tk.Label(cab, text='0 item(ns)', bg=COR['card'], fg=COR['fraco'],
                                  font=(FONTE, fs(9)))
        self.lbl_itens.pack(side='right')

        area_cart = tk.Frame(cartao, bg=COR['card'])
        area_cart.pack(fill='both', expand=True, padx=12)
        self.tv_cart = tabela(area_cart, [
            ('item', 'Item', 185), ('qtd', 'Qtd', 42), ('unit', 'Unit.', 78),
            ('sub', 'Subtotal', 84),
        ], altura=9, vazio='Carrinho vazio. Leia o código de barras ou dê dois cliques em um produto.')

        acoes = tk.Frame(cartao, bg=COR['card'])
        acoes.pack(fill='x', padx=12, pady=(6, 2))
        botao(acoes, '+', lambda: self.mudar_qtd(1), 'neutro').pack(side='left')
        botao(acoes, '−', lambda: self.mudar_qtd(-1), 'neutro').pack(side='left', padx=4)
        botao(acoes, 'Remover', self.remover, 'perigo').pack(side='left', padx=4)
        botao(acoes, 'Limpar', self.limpar, 'fantasma').pack(side='right')

        rodape = tk.Frame(cartao, bg=COR['card'])
        rodape.pack(fill='x', padx=12, pady=(2, 12))
        linhas_val = tk.Frame(rodape, bg=COR['card'])
        linhas_val.pack(fill='x', pady=(4, 0))
        self.lbl_sub = tk.Label(linhas_val, text='Subtotal: R$ 0,00', bg=COR['card'],
                                fg=COR['fraco'], font=(FONTE, fs(10)))
        self.lbl_sub.pack(side='left')
        self.lbl_desc = tk.Label(linhas_val, text='Desconto: R$ 0,00', bg=COR['card'],
                                 fg=COR['fraco'], font=(FONTE, fs(10)))
        self.lbl_desc.pack(side='right')
        self.lbl_total = tk.Label(rodape, text='R$ 0,00', bg=COR['card'], fg=COR['primaria'],
                                  font=(FONTE, fs(27), 'bold'))
        self.lbl_total.pack(anchor='e', pady=(0, 2))
        self.cliente = ttk.Combobox(rodape, font=(FONTE, fs(9)), state='readonly')
        self.cliente.pack(fill='x', pady=(2, 8))
        self._clientes = cadastros.buscar_clientes(self.con, '', 1000)
        self.cliente['values'] = ['(sem cliente)'] + [c['nome'] for c in self._clientes]
        self.cliente.set('(sem cliente)')
        self.btn_finalizar = botao(rodape, 'Finalizar venda  ·  Ctrl+B / F4', self.finalizar, 'sucesso')
        self.btn_finalizar.pack(fill='x', ipady=7)
        self.busca.focus_set()
        self.buscar()
        self.render()

    def _cliente_id(self):
        nome = self.cliente.get()
        for c in self._clientes:
            if c['nome'] == nome:
                return c['id']
        return None

    def buscar(self):
        linhas = []
        for r in cadastros.buscar_produtos(self.con, self.busca.get().strip(), 300):
            baixo = int(r['saldo']) <= 0
            linhas.append((r['id'], (r['nome'], r['marca'], int(r['saldo']),
                                     moeda(int(r['preco_centavos']))), ('sem_saldo',) if baixo else ()))
        preencher(self.tv_prod, linhas,
                  vazio='Nenhum produto encontrado. Confira o nome ou cadastre em Produtos e peças.')

    def adicionar_primeiro(self, evento=None):
        filhos = self.tv_prod.get_children()
        if filhos:
            self.tv_prod.selection_set(filhos[0])
            self.adicionar_selecionado()
        return 'break'

    def adicionar_selecionado(self):
        sel = self.tv_prod.selection()
        if not sel:
            return
        pid = sel[0]
        p = cadastros.produto(self.con, pid)
        saldo = db.saldo(self.con, pid)
        for it in self.itens:
            if it['produto_id'] == pid:
                if it['qtd'] + 1 > saldo:
                    aviso('Estoque', f'Saldo insuficiente: {saldo}', 'alerta')
                    return
                it['qtd'] += 1
                self.busca.delete(0, 'end')
                self.buscar()
                self.render()
                self.busca.focus_set()
                return
        if saldo <= 0:
            aviso('Estoque', f'"{p["nome"]}" está sem saldo', 'alerta')
            return
        if int(p['preco_centavos']) <= 0:
            aviso('Produto', f'"{p["nome"]}" está sem preço de venda', 'alerta')
            return
        self.itens.append({
            'produto_id': pid, 'nome': p['nome'], 'preco': int(p['preco_centavos']),
            'qtd': 1,
        })
        self.busca.delete(0, 'end')
        self.buscar()
        self.render()
        self.busca.focus_set()

    def _item_sel(self):
        s = self.tv_cart.selection()
        if not s:
            return None
        it = next((i for i in self.itens if i['produto_id'] == s[0]), None)
        return self.itens.index(it) if it is not None else None

    def mudar_qtd(self, delta):
        i = self._item_sel()
        if i is None:
            aviso('Carrinho', 'selecione um item no carrinho', 'alerta')
            return
        it = self.itens[i]
        if delta > 0:
            saldo = db.saldo(self.con, it['produto_id'])
            if it['qtd'] + delta > saldo:
                aviso('Estoque', f'Saldo insuficiente: {saldo}', 'alerta')
                return
        it['qtd'] += delta
        if it['qtd'] <= 0:
            self.itens.pop(i)
        self.render()

    def remover(self):
        i = self._item_sel()
        if i is not None:
            self.itens.pop(i)
            self.render()

    def limpar(self):
        self.itens.clear()
        self.render()

    def render(self):
        linhas = []
        subtotal = 0
        unidades = 0
        for it in self.itens:
            sub = it['qtd'] * it['preco']
            subtotal += sub
            unidades += it['qtd']
            linhas.append((it['produto_id'], (it['nome'], it['qtd'],
                                              moeda(it['preco']), moeda(sub)), ()))
        preencher(self.tv_cart, linhas,
                  vazio='Carrinho vazio. Leia o código de barras ou dê dois cliques em um produto.')
        self.lbl_sub.configure(text=f'Subtotal: {moeda(subtotal)}')
        self.lbl_desc.configure(text='Desconto: R$ 0,00')
        self.lbl_total.configure(text=moeda(subtotal))
        self.lbl_itens.configure(text=f'{len(self.itens)} item(ns) · {unidades} unidade(s)')

    def finalizar(self):
        if self.itens:
            total = sum(i['qtd'] * i['preco'] for i in self.itens)
            d = Dialogo(self.app, 'Pagamento', 560, 570)
            tk.Label(d.corpo, text='Total a pagar', bg=COR['fundo'], fg=COR['fraco'],
                     font=(FONTE, fs(10), 'bold')).pack(anchor='w')
            tk.Label(d.corpo, text=moeda(total), bg=COR['fundo'], fg=COR['primaria'],
                     font=(FONTE, fs(26), 'bold')).pack(anchor='w', pady=(0, 8))
            f = Formulario(d.corpo, 2)
            self._f_pag = f
            f.adicionar('forma1', 'Forma de pagamento 1', 'dinheiro', dica='dinheiro, pix, debito, credito, outros')
            f.adicionar('valor1', 'Valor recebido (R$)', f'{total / 100:.2f}'.replace('.', ','))
            f.adicionar('forma2', 'Forma de pagamento 2 (opcional)', '')
            f.adicionar('valor2', 'Valor recebido 2 (R$)', '')
            f.adicionar('desconto', 'Desconto (R$)', '0,00')
            tk.Label(d.corpo,
                     text='Pagamento parcial: se o cliente pagar menos que o total, selecione o cliente '
                          'no carrinho. O saldo que faltar entra automaticamente em Contas a receber.',
                     bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8)), justify='left',
                     wraplength=500).pack(anchor='w', pady=(8, 0))

            def pagar():
                v = f.valores()
                try:
                    pags = []
                    if v['forma1'].strip() and v['valor1'].strip():
                        pags.append({'forma': v['forma1'], 'valor': v['valor1']})
                    if v['forma2'].strip() and v['valor2'].strip():
                        pags.append({'forma': v['forma2'], 'valor': v['valor2']})
                    self.ultima_chave = uuid.uuid4().hex
                    res = vendas.finalizar_venda(
                        self.con, self.itens, pags, self._cliente_id(),
                        desconto=v['desconto'], chave_idempotencia=self.ultima_chave,
                    )
                except Exception as e:
                    f.erro('valor1', str(e))
                    return
                d.fechar()
                self.ultima_venda = res
                self.itens = []
                self.render()
                self.buscar()
                self.carregar_historico()
                self.atualizar_caixa()
                CupomDialogo(self.app, res)

            botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
            botao(d.rodape, 'Confirmar pagamento', pagar, 'sucesso').pack(side='right', padx=4)
            return
        aviso('Venda', 'o carrinho está vazio. Leia o código de barras ou dê dois cliques em um produto.',
              'alerta')

    # ---------------- Caixa ----------------
    def atualizar_caixa(self):
        c = vendas.caixa_aberto(self.con)
        if c:
            r = vendas.resumo_caixa(self.con, c['id'])
            self.lbl_caixa.configure(
                text=f'● Caixa aberto · esperado {moeda(r["esperado"])}',
                fg=COR['sucesso'], bg=COR['fundo'])
        else:
            self.lbl_caixa.configure(text='● Caixa fechado', fg=COR['alerta'], bg=COR['fundo'])

    def abrir_caixa(self):
        if vendas.caixa_aberto(self.con):
            aviso('Caixa', 'já existe um caixa aberto', 'alerta')
            return
        d = Dialogo(self.app, 'Abrir caixa', 440, 260)
        f = Formulario(d.corpo, 1)
        f.adicionar('valor', 'Valor de abertura (R$)', '0,00')
        f.adicionar('obs', 'Observações', '')

        def ok():
            try:
                vendas.abrir_caixa(self.con, f.valores()['valor'], f.valores()['obs'])
            except Exception as e:
                f.erro('valor', str(e))
                return
            d.fechar()
            self.atualizar_caixa()
        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Abrir', ok, 'sucesso').pack(side='right')

    def fechar_caixa(self):
        c = vendas.caixa_aberto(self.con)
        if not c:
            aviso('Caixa', 'não há caixa aberto', 'alerta')
            return
        r = vendas.resumo_caixa(self.con, c['id'])
        d = Dialogo(self.app, 'Fechar caixa', 480, 400)
        tk.Label(d.corpo, text='Esperado em dinheiro', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w')
        tk.Label(d.corpo, text=moeda(r['esperado']), bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(22), 'bold')).pack(anchor='w')
        tk.Label(d.corpo, text=f'Vendas: {r["vendas_qtd"]} · total {moeda(r["vendas_total"])}',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w', pady=(0, 8))
        f = Formulario(d.corpo, 1)
        f.adicionar('valor', 'Dinheiro contado (R$)', f'{r["esperado"] / 100:.2f}'.replace('.', ','))
        f.adicionar('obs', 'Observações', '')

        def ok():
            try:
                res = vendas.fechar_caixa(self.con, f.valores()['valor'], f.valores()['obs'])
            except Exception as e:
                f.erro('valor', str(e))
                return
            d.fechar()
            self.atualizar_caixa()
            aviso('Caixa fechado',
                  f'Diferença: {moeda(res["diferenca"])}\n'
                  + ('Caixa batendo.' if res['diferenca'] == 0 else 'Confira a diferença.'))
        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Fechar caixa', ok, 'primaria').pack(side='right')

    def _mov_caixa(self, tipo):
        c = vendas.caixa_aberto(self.con)
        if not c:
            aviso('Caixa', 'abra o caixa primeiro', 'alerta')
            return
        d = Dialogo(self.app, tipo.capitalize(), 440, 260)
        f = Formulario(d.corpo, 1)
        f.adicionar('valor', 'Valor (R$)', '')
        f.adicionar('motivo', 'Motivo', '')

        def ok():
            v = f.valores()
            try:
                if tipo == 'sangria':
                    vendas.sangria(self.con, v['valor'], v['motivo'])
                else:
                    vendas.suprimento(self.con, v['valor'], v['motivo'])
            except Exception as e:
                f.erro('valor', str(e))
                return
            d.fechar()
            self.atualizar_caixa()
        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Confirmar', ok, 'primaria').pack(side='right')

    def sangria(self):
        self._mov_caixa('sangria')

    def suprimento(self):
        self._mov_caixa('suprimento')

    # ---------------- Histórico ----------------
    def _montar_historico(self):
        topo = tk.Frame(self.aba_hist, bg=COR['fundo'])
        topo.pack(fill='x', pady=8)
        self.busca_venda = tk.Entry(topo, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.busca_venda.pack(side='left', fill='x', expand=True, ipady=5)
        self.busca_venda.insert(0, 'Buscar por número, cliente ou operador')
        self.busca_venda.bind('<FocusIn>', lambda e: self._limpar_busca_venda())
        self.busca_venda.bind('<KeyRelease>', lambda e: self.carregar_historico())
        botao(topo, 'Ver cupom', self.ver_cupom, 'neutro').pack(side='left', padx=4)
        botao(topo, 'Cancelar venda', self.cancelar_venda, 'perigo').pack(side='left')
        self.tv_hist = tabela(self.aba_hist, [
            ('num', 'Venda', 70), ('data', 'Data', 130), ('cliente', 'Cliente', 200),
            ('itens', 'Itens', 60), ('total', 'Total', 110), ('status', 'Status', 110),
            ('operador', 'Operador', 120),
        ], altura=17, vazio='Nenhuma venda registrada ainda. As vendas do balcão aparecem aqui.')
        self.tv_hist.tag_configure('cancelada', foreground=COR['erro'])
        self.tv_hist.bind('<Double-1>', lambda e: self.ver_cupom())
        self.carregar_historico()

    def _limpar_busca_venda(self):
        if self.busca_venda.get().startswith('Buscar por'):
            self.busca_venda.delete(0, 'end')

    def carregar_historico(self):
        termo = self.busca_venda.get().strip()
        if termo.startswith('Buscar por'):
            termo = ''
        linhas = []
        for v in vendas.listar_vendas(self.con, termo, 300):
            n = self.con.execute('SELECT COALESCE(SUM(qtd),0) AS n FROM venda_itens WHERE venda_id=?',
                                 (v['id'],)).fetchone()['n']
            linhas.append((v['id'], (
                f'#{v["numero"]}', data_br(v['criada_em']), v['cliente_nome'] or '—',
                n, moeda(int(v['total_centavos'])),
                'Cancelada' if v['status'] == 'cancelada' else 'Fechada',
                v['operador'],
            ), ('cancelada',) if v['status'] == 'cancelada' else ()))
        preencher(self.tv_hist, linhas,
                  vazio='Nenhuma venda registrada ainda. As vendas do balcão aparecem aqui.')

    def _venda_sel(self):
        s = self.tv_hist.selection()
        return s[0] if s else None

    def ver_cupom(self):
        vid = self._venda_sel()
        if not vid:
            return
        v = con_venda(self.con, vid)
        res = vendas._resultado(self.con, v, 0, True)
        CupomDialogo(self.app, res)

    def cancelar_venda(self):
        vid = self._venda_sel()
        if not vid:
            aviso('Vendas', 'selecione uma venda', 'alerta')
            return
        v = con_venda(self.con, vid)
        if v['status'] == 'cancelada':
            aviso('Vendas', 'essa venda já está cancelada', 'alerta')
            return
        d = Dialogo(self.app, 'Cancelar venda', 480, 280)
        tk.Label(d.corpo, text=f'Venda #{v["numero"]} — {moeda(int(v["total_centavos"]))}',
                 bg=COR['fundo'], font=(FONTE, fs(12), 'bold')).pack(anchor='w')
        tk.Label(d.corpo, text='O estoque volta e o histórico é preservado.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w', pady=(0, 8))
        f = Formulario(d.corpo, 1)
        f.adicionar('motivo', 'Motivo do cancelamento *', '')

        def ok():
            try:
                vendas.cancelar_venda(self.con, vid, f.valores()['motivo'])
            except Exception as e:
                f.erro('motivo', str(e))
                return
            d.fechar()
            self.carregar_historico()
            self.buscar()
            self.atualizar_caixa()
        botao(d.rodape, 'Voltar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Cancelar venda', ok, 'perigo').pack(side='right')


def con_venda(con, venda_id):
    return con.execute('SELECT * FROM vendas WHERE id=?', (venda_id,)).fetchone()


def montar_texto_cupom(resultado, e: dict) -> str:
    """Monta o texto do cupom (o mesmo exibido na tela e enviado para a impressão/PDF)."""
    v = resultado['venda']
    largura = 40
    linhas = [
        (e.get('nome') or 'Sua loja').upper().center(largura),
    ]
    if e.get('cnpj'):
        linhas.append(('CNPJ ' + e['cnpj']).center(largura))
    if e.get('endereco'):
        linhas.append(e['endereco'][:largura].center(largura))
    if e.get('telefone'):
        linhas.append(('Tel. ' + e['telefone']).center(largura))
    linhas.append('=' * largura)
    linhas.append(f'Venda #{v["numero"]} — {data_br(v["criada_em"])}'.center(largura))
    linhas.append('-' * largura)
    for it in resultado['itens']:
        linhas.append(f'{it["qtd"]}x {it["nome"][:30]}')
        linhas.append(f'    {moeda(int(it["preco_unit_centavos"]))}  = '
                      f'{moeda(int(it["qtd"]) * int(it["preco_unit_centavos"]))}')
    linhas.append('-' * largura)
    linhas.append(f'Subtotal: {moeda(int(v["subtotal_centavos"]))}')
    if int(v['desconto_centavos']):
        linhas.append(f'Desconto: -{moeda(int(v["desconto_centavos"]))}')
    linhas.append(f'TOTAL: {moeda(int(v["total_centavos"]))}')
    for p in resultado['pagamentos']:
        linhas.append(f'{p["forma"].upper()}: {moeda(int(p["valor_centavos"]))}')
    saldo_aberto = int(resultado.get('saldo_aberto') or 0)
    if saldo_aberto > 0:
        linhas.append(f'FALTA PAGAR: {moeda(saldo_aberto)}')
        linhas.append('Saldo em Contas a receber do cliente (vence em 30 dias).')
    linhas.append('')
    linhas.append('Obrigado pela preferência!'.center(largura))
    if e.get('rodape'):
        linhas.append(e['rodape'][:largura].center(largura))
    return '\n'.join(linhas)


class CupomDialogo(Dialogo):
    def __init__(self, app, resultado):
        super().__init__(app, 'Cupom da venda', 540, 640)
        self.resultado = resultado
        v = resultado['venda']
        e = marca.empresa(app.con)
        self.texto = montar_texto_cupom(resultado, e)
        saldo_aberto = int(resultado.get('saldo_aberto') or 0)

        self.empresa = e
        troco = int(resultado.get('troco') or 0)
        if saldo_aberto > 0:
            caixa_saldo = tk.Frame(self.corpo, bg=COR['alerta_suave'], highlightbackground=COR['alerta'],
                                   highlightthickness=1)
            caixa_saldo.pack(fill='x', pady=(0, 8))
            tk.Label(caixa_saldo, text='FALTA PAGAR — lançado em Contas a receber do cliente',
                     bg=COR['alerta_suave'], fg=COR['alerta'], font=(FONTE, fs(9), 'bold'),
                     justify='left', anchor='w').pack(fill='x', padx=14, pady=(8, 0))
            tk.Label(caixa_saldo, text=moeda(saldo_aberto), bg=COR['alerta_suave'], fg=COR['alerta'],
                     font=(FONTE, fs(24), 'bold')).pack(anchor='w', padx=14, pady=(0, 6))
        if troco > 0:
            caixa_troco = tk.Frame(self.corpo, bg=COR['sucesso_suave'], highlightbackground=COR['sucesso'],
                                   highlightthickness=1)
            caixa_troco.pack(fill='x', pady=(0, 8))
            tk.Label(caixa_troco, text='TROCO', bg=COR['sucesso_suave'], fg=COR['sucesso'],
                     font=(FONTE, fs(11), 'bold')).pack(anchor='w', padx=14, pady=(8, 0))
            tk.Label(caixa_troco, text=moeda(troco), bg=COR['sucesso_suave'], fg=COR['sucesso'],
                     font=(FONTE, fs(30), 'bold')).pack(anchor='w', padx=14, pady=(0, 6))
            tk.Label(caixa_troco, text=f'Total {moeda(int(v["total_centavos"]))} · '
                                       f'Recebido {moeda(int(v["total_centavos"]) + troco)}',
                     bg=COR['sucesso_suave'], fg=COR['texto'], font=(FONTE, fs(9))).pack(anchor='w', padx=14, pady=(0, 8))
        txt = tk.Text(self.corpo, font=('Consolas', fs(10)), bg=COR['card'], fg=COR['texto'],
                      relief='solid', bd=1, padx=10, pady=8)
        txt.pack(fill='both', expand=True)
        txt.insert('1.0', self.texto)
        txt.configure(state='disabled')
        botao(self.rodape, 'Fechar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Imprimir / salvar', self.imprimir, 'primaria').pack(side='right', padx=4)

    def imprimir(self):
        from ui_impressao import abrir_impressao_texto
        v = self.resultado['venda'] if getattr(self, 'resultado', None) else None
        numero = v['numero'] if v else ''
        resumo = f'Venda #{numero} · {moeda(int(v["total_centavos"]))}' if v else 'Cupom'
        abrir_impressao_texto(
            self.app, f'Cupom da venda #{numero}', self.texto.splitlines(), self.empresa,
            resumo=resumo, nome_base=f'cupom_venda_{numero}',
            fonte='Consolas', pt=9.2, centralizar_bloco=True)

"""Tela do Painel financeiro: indicadores, gráfico, tops e exportação CSV."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, ttk

import caminhos
import painel
from ui_base import (COR, FONTE, Tela, aviso, botao, cartao, data_br, moeda,
                     preencher, tabela, titulo_tela, fs)

FORMAS = {'dinheiro': 'Dinheiro', 'pix': 'Pix', 'debito': 'Débito',
          'credito': 'Crédito', 'outros': 'Outros'}
CARTÕES = [
    ('receita', 'Receita bruta', 'Vendas de peças no período'),
    ('cmv', 'CMV', 'Custo das peças vendidas'),
    ('lucro', 'Lucro bruto', 'Receita menos CMV'),
    ('margem', 'Margem bruta', 'Lucro ÷ receita'),
    ('vendas', 'Nº de vendas', 'Balcão + Mercado Livre'),
    ('ticket', 'Ticket médio', 'Receita ÷ vendas'),
    ('pecas', 'Peças vendidas', 'Unidades nos itens'),
    ('oficina', 'OS no período', 'Serviços e peças de OS'),
]


class PainelTela(Tela):
    titulo = 'Painel'

    def construir(self):
        self._periodo = '30'
        self._dados = None
        self._botoes: dict[str, tk.Button] = {}

        titulo_tela(
            self, 'Painel financeiro',
            'Quanto a oficina girou no período. Todos os números vêm do banco local; '
            'serviços de OS aparecem separados para não misturar com a margem de peças.',
        )

        barra = tk.Frame(self, bg=COR['fundo'])
        barra.pack(fill='x', pady=(0, 4))
        tk.Label(barra, text='Período:', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9))).pack(side='left', padx=(0, 6))
        for chave, rotulo in painel.PERIODOS.items():
            b = tk.Button(
                barra, text=rotulo, command=lambda c=chave: self._selecionar(c),
                font=(FONTE, fs(9), 'bold'), relief='flat', bd=0, cursor='hand2',
                padx=12, pady=5,
            )
            b.pack(side='left', padx=2)
            self._botoes[chave] = b
        botao(barra, 'Exportar CSV', self.exportar, 'neutro').pack(side='right')

        self.frame_cards = tk.Frame(self, bg=COR['fundo'])
        self.frame_cards.pack(fill='x')
        for i, (chave, rotulo, dica) in enumerate(CARTÕES):
            self._cartao(chave, rotulo, dica, i // 4, i % 4)
        for col in range(4):
            self.frame_cards.grid_columnconfigure(col, weight=1, uniform='cards')

        self.abas = ttk.Notebook(self)
        self.abas.pack(fill='both', expand=True, pady=(6, 0))

        self.aba_resumo = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_top = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_estoque = tk.Frame(self.abas, bg=COR['fundo'])
        self.abas.add(self.aba_resumo, text='Receita e formas')
        self.abas.add(self.aba_top, text='Top peças')
        self.abas.add(self.aba_estoque, text='Estoque, contas e caixa')

        self._montar_resumo()
        self._montar_top()
        self._montar_estoque()

        self._estilo_periodo()
        self.carregar()

    # ---------------- cartões ----------------
    def _cartao(self, chave, rotulo, dica, linha, coluna):
        caixa = tk.Frame(self.frame_cards, bg=COR['card'],
                         highlightbackground=COR['borda'], highlightthickness=1)
        caixa.grid(row=linha, column=coluna, sticky='nsew', padx=4, pady=4)
        tk.Label(caixa, text=rotulo, bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8), 'bold')).pack(anchor='w', padx=10, pady=(8, 0))
        valor = tk.Label(caixa, text='—', bg=COR['card'], fg=COR['texto'],
                         font=(FONTE, fs(14), 'bold'))
        valor.pack(anchor='w', padx=10)
        detalhe = tk.Label(caixa, text=dica, bg=COR['card'], fg=COR['fraco'],
                           font=(FONTE, fs(7)), anchor='w', justify='left')
        detalhe.pack(anchor='w', padx=10, pady=(0, 8))
        self.cards = getattr(self, 'cards', {})
        self.cards[chave] = (valor, detalhe)

    # ---------------- aba resumo ----------------
    def _montar_resumo(self):
        self.aba_resumo.grid_columnconfigure(0, weight=3, uniform='resumo')
        self.aba_resumo.grid_columnconfigure(1, weight=2, uniform='resumo')
        self.aba_resumo.grid_rowconfigure(0, weight=1)

        quadro = cartao(self.aba_resumo, 'Receita de vendas — últimos 30 dias')
        quadro.grid(row=0, column=0, sticky='nsew', padx=(0, 4))
        self.canvas = tk.Canvas(quadro, bg=COR['card'], highlightthickness=0)
        self.canvas.pack(fill='both', expand=True, padx=10, pady=(0, 8))
        self.canvas.bind('<Configure>', lambda e: self._desenhar())

        lado = tk.Frame(self.aba_resumo, bg=COR['fundo'])
        lado.grid(row=0, column=1, sticky='nsew', padx=(4, 0))
        self.abas_lado = ttk.Notebook(lado)
        self.abas_lado.pack(fill='both', expand=True)
        aba_canal = tk.Frame(self.abas_lado, bg=COR['fundo'])
        aba_forma = tk.Frame(self.abas_lado, bg=COR['fundo'])
        self.abas_lado.add(aba_canal, text='Canais')
        self.abas_lado.add(aba_forma, text='Formas')
        self.tv_canais = tabela(aba_canal, [
            ('canal', 'Canal', 110), ('vendas', 'Vendas', 60),
            ('receita', 'Receita', 100), ('lucro', 'Lucro', 100),
        ], altura=4)
        self.tv_formas = tabela(aba_forma, [
            ('forma', 'Forma', 110), ('vendas', 'Vendas', 60),
            ('valor', 'Recebido', 110),
        ], altura=4)

    # ---------------- aba top ----------------
    def _montar_top(self):
        self.aba_top.grid_columnconfigure(0, weight=1)
        self.aba_top.grid_columnconfigure(1, weight=1)
        self.aba_top.grid_rowconfigure(0, weight=1)

        esq = tk.Frame(self.aba_top, bg=COR['fundo'])
        esq.grid(row=0, column=0, sticky='nsew', padx=(0, 4))
        tk.Label(esq, text='Top 10 por receita', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(4, 2))
        self.tv_receita = tabela(esq, [
            ('produto', 'Produto', 180), ('qtd', 'Qtd', 40),
            ('receita', 'Receita', 85), ('lucro', 'Lucro', 85),
        ], altura=10)

        dir_ = tk.Frame(self.aba_top, bg=COR['fundo'])
        dir_.grid(row=0, column=1, sticky='nsew', padx=(4, 0))
        tk.Label(dir_, text='Top 10 por quantidade', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(4, 2))
        self.tv_qtd = tabela(dir_, [
            ('produto', 'Produto', 180), ('qtd', 'Qtd', 40),
            ('receita', 'Receita', 85), ('lucro', 'Lucro', 85),
        ], altura=10)

    # ---------------- aba estoque ----------------
    def _montar_estoque(self):
        for col in range(3):
            self.aba_estoque.grid_columnconfigure(col, weight=1, uniform='estoque')
        self.aba_estoque.grid_rowconfigure(0, weight=1)

        c1 = cartao(self.aba_estoque, 'Estoque hoje')
        c1.grid(row=0, column=0, sticky='nsew', padx=(0, 4), pady=4)
        self.lbl_estoque = tk.Label(c1, bg=COR['card'], fg=COR['texto'], justify='left',
                                    anchor='nw', font=(FONTE, fs(10)), wraplength=300)
        self.lbl_estoque.pack(fill='both', expand=True, padx=16, pady=6)

        c2 = cartao(self.aba_estoque, 'Giro no período')
        c2.grid(row=0, column=1, sticky='nsew', padx=4, pady=4)
        self.lbl_giro = tk.Label(c2, bg=COR['card'], fg=COR['texto'], justify='left',
                                 anchor='nw', font=(FONTE, fs(10)), wraplength=300)
        self.lbl_giro.pack(fill='both', expand=True, padx=16, pady=6)

        c3 = cartao(self.aba_estoque, 'Contas e caixa')
        c3.grid(row=0, column=2, sticky='nsew', padx=(4, 0), pady=4)
        self.lbl_contas = tk.Label(c3, bg=COR['card'], fg=COR['texto'], justify='left',
                                   anchor='nw', font=(FONTE, fs(10)), wraplength=300)
        self.lbl_contas.pack(fill='both', expand=True, padx=16, pady=6)

    # ---------------- filtro e carga ----------------
    def _estilo_periodo(self):
        for chave, b in self._botoes.items():
            ativo = chave == self._periodo
            b.configure(
                bg=COR['primaria'] if ativo else '#E7ECF3',
                fg=COR['branco'] if ativo else COR['texto'],
                activebackground=COR['primaria_escura'] if ativo else '#D7DFEA',
                activeforeground=COR['branco'] if ativo else COR['texto'],
            )

    def _selecionar(self, chave):
        if chave == self._periodo:
            return
        self._periodo = chave
        self._estilo_periodo()
        self.carregar()

    def carregar(self):
        try:
            d = painel.dados(self.con, self._periodo)
        except Exception as erro:
            aviso('Painel', f'Não foi possível calcular o painel.\n\n{erro}', 'erro')
            return
        self._dados = d
        self._preencher(d)

    def _preencher(self, d):
        v = d['vendas']
        o = d['oficina']
        valores = {
            'receita': (moeda(v['receita']), f"Vendas de peças · {v['vendas']} vendas"),
            'cmv': (moeda(v['cmv']), 'Custo congelado no item vendido'),
            'lucro': (moeda(v['lucro']), 'Receita menos CMV'),
            'margem': ('—' if v['margem'] is None else
                       f"{v['margem']:.1f}%".replace('.', ','), 'Lucro ÷ receita'),
            'vendas': (str(v['vendas']), 'Balcão + Mercado Livre'),
            'ticket': (moeda(v['ticket']), 'Receita ÷ vendas'),
            'pecas': (str(v['pecas']), 'Unidades nos itens'),
            'oficina': (moeda(o['total']),
                        f"{o['qtd']} OS · peças {moeda(o['pecas'])} · "
                        f"mão de obra {moeda(o['mao_obra'])}"),
        }
        for chave, (valor, detalhe) in valores.items():
            self.cards[chave][0].configure(text=valor)
            self.cards[chave][1].configure(text=detalhe)

        canais = [(c['canal'], (c['nome'], c['vendas'], moeda(c['receita']),
                                moeda(c['lucro'])), ()) for c in d['canais']]
        preencher(self.tv_canais, canais)
        formas = [(x['forma'], (FORMAS.get(x['forma'], x['forma'].capitalize()),
                                x['vendas'], moeda(x['valor'])), ())
                  for x in d['formas']]
        preencher(self.tv_formas, formas)

        preencher(self.tv_receita, self._linhas_top(d['top_receita']))
        preencher(self.tv_qtd, self._linhas_top(d['top_qtd']))

        e = d['estoque']
        nomes = '\n'.join(f'• {i["nome"]} (saldo {i["saldo"]}, mínimo {i["minimo"]})'
                          for i in e['abaixo_min_itens']) or 'Nenhum item abaixo do mínimo.'
        self.lbl_estoque.configure(text=(
            f'Valor a custo:  {moeda(e["custo"])}\n'
            f'Valor a venda:  {moeda(e["venda"])}\n'
            f'Unidades:  {e["unidades"]}\n'
            f'Abaixo do mínimo:  {e["abaixo_min"]} itens\n\n{nomes}'
        ))

        plural = '' if e['abaixo_min'] == 1 else 's'
        giro_txt = '—' if e['giro'] is None else f"{e['giro']:.2f}".replace('.', ',') + 'x'
        self.lbl_giro.configure(text=(
            f'CMV no período:  {moeda(v["cmv"])}\n'
            f'Estoque médio a custo:  {moeda(e["medio"])}\n'
            f'Giro:  {giro_txt}\n\n'
            f'O estoque médio usa o valor no início e no fim do período, '
            f'com o último custo de entrada de cada peça. '
            f'{e["abaixo_min"]} item{plural} abaixo do mínimo.'
        ))

        c = d['contas']
        cx = d['caixa']
        caixa_txt = (
            f'Caixa aberto desde {data_br(cx["aberto_em"])}\n'
            f'Saldo esperado:  {moeda(cx["esperado"])}\n'
            f'Dinheiro recebido hoje:  {moeda(cx["dinheiro_hoje"])}'
            if cx['aberto'] else
            'Nenhum caixa aberto agora.\n'
            f'Dinheiro recebido hoje:  {moeda(cx["dinheiro_hoje"])}'
        )
        self.lbl_contas.configure(text=(
            f'A pagar vencido:  {moeda(c["pagar_vencido"])} '
            f'({c["pagar_vencido_qtd"]} parcela(s))\n'
            f'A receber vencido:  {moeda(c["receber_vencido"])} '
            f'({c["receber_vencido_qtd"]} parcela(s))\n\n{caixa_txt}'
        ))

        self._desenhar()

    def _linhas_top(self, itens):
        return [(x['produto_id'], (x['descricao'], x['qtd'], moeda(x['receita']),
                                   moeda(x['lucro'])), ()) for x in itens]

    # ---------------- gráfico ----------------
    def _desenhar(self):
        if not hasattr(self, 'canvas') or self._dados is None:
            return
        cv = self.canvas
        try:
            cv.delete('all')
            largura = cv.winfo_width()
            altura = cv.winfo_height()
        except tk.TclError:
            return
        if largura < 60 or altura < 60:
            return
        serie = self._dados['serie']
        maximo = max((s['valor'] for s in serie), default=0)
        esq, topo, base = 10, 18, altura - 24
        passos = max(len(serie), 1)
        passo = (largura - esq - 8) / passos
        if maximo <= 0:
            cv.create_text(largura / 2, altura / 2, text='Sem vendas nos últimos 30 dias',
                           fill=COR['fraco'], font=(FONTE, fs(9)))
            return
        for i, s in enumerate(serie):
            x0 = esq + i * passo + 1
            x1 = x0 + max(passo - 2, 1)
            h = (base - topo) * s['valor'] / maximo
            cv.create_rectangle(x0, base - h, x1, base,
                                fill=COR['primaria'] if s['valor'] else '#E7ECF3',
                                outline='')
            if i % 5 == 0:
                cv.create_text(x0, base + 10, text=s['br'], anchor='w',
                               fill=COR['fraco'], font=(FONTE, fs(7)))
        cv.create_line(esq, base, largura - 8, base, fill=COR['borda'])
        cv.create_text(largura - 8, 8, text=f'Máximo por dia: {moeda(maximo)}',
                       anchor='ne', fill=COR['fraco'], font=(FONTE, fs(8)))

    # ---------------- CSV ----------------
    def exportar(self):
        if not self._dados:
            aviso('Painel', 'Nada para exportar ainda.', 'alerta')
            return
        p = self._dados['periodo']
        nome = f"painel_{p['inicio']}_a_{p['fim']}.csv"
        try:
            caminho = filedialog.asksaveasfilename(
                parent=self, title='Exportar painel', defaultextension='.csv',
                initialdir=caminhos.documentos(), initialfile=nome,
                filetypes=[('Planilha CSV', '*.csv'), ('Todos os arquivos', '*.*')],
            )
        except tk.TclError:
            return
        if not caminho:
            return
        try:
            painel.exportar_csv(self._dados, caminho)
        except Exception as erro:
            aviso('Painel', f'Não foi possível gravar o CSV.\n\n{erro}', 'erro')
            return
        aviso('Painel', f'CSV gravado em:\n{caminho}')

"""Visão geral, financeiro, relatórios, auditoria e configurações."""

from __future__ import annotations

import os
import tkinter as tk
from datetime import date
from tkinter import filedialog, ttk

import atualizacao
import backup
import cadastros
import caminhos
import compras
import db
import demo
import diagnostico
import licenciamento
import marca
import nucleo
import os_modulo
import painel
import produto
import relatorios
import ui_base
from ui_base import (COR, FONTE, Dialogo, Formulario, Tela, aviso, botao, cartao,
                     confirmar, data_br, imagem_limitada, moeda, preencher, tabela,
                     titulo_tela, fs)


class VisaoGeralTela(Tela):
    titulo = 'Visão geral'
    DIAS = ('segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira',
            'sábado', 'domingo')

    def construir(self):
        from datetime import datetime
        self.cards = {}
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 2))
        esq = tk.Frame(topo, bg=COR['fundo'])
        esq.pack(side='left', fill='x', expand=True)
        agora = datetime.now()
        saud = 'Bom dia' if agora.hour < 12 else ('Boa tarde' if agora.hour < 18 else 'Boa noite')
        u = nucleo.usuario()
        primeiro = (u['nome'].split()[0] if u and u.get('nome') else 'seja bem-vindo')
        tk.Label(esq, text=f'{saud}, {primeiro}!', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(20), 'bold')).pack(anchor='w')
        hoje = date.today()
        tk.Label(esq, text=f'Resumo de hoje, {hoje.strftime("%d/%m/%Y")} · {self.DIAS[hoje.weekday()]}',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(10))).pack(anchor='w')

        dirr = tk.Frame(topo, bg=COR['fundo'])
        dirr.pack(side='right', anchor='ne')
        loja = marca.nome_loja(self.con)
        self._logo_loja = None
        logo_p = marca.logo_path(self.con)
        img = imagem_limitada(self, logo_p, 150, 46) if logo_p else None
        if img is not None:
            self._logo_loja = img
            tk.Label(dirr, image=img, bg=COR['fundo']).pack(side='right')
        else:
            tk.Label(dirr, text=(loja or 'Configure o nome e o logotipo da sua loja'),
                     bg=COR['fundo'], fg=COR['texto'], font=(FONTE, fs(10), 'bold')).pack(side='right')
        self.lbl_backup = tk.Label(self, text='', bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)))
        self.lbl_backup.pack(anchor='w', pady=(2, 10))

        grade = tk.Frame(self, bg=COR['fundo'])
        grade.pack(fill='x')
        defs = (
            ('os', 'OS em andamento', 'os'),
            ('contas', 'Contas vencidas', 'financeiro'),
            ('caixa', 'Caixa de hoje', 'vendas'),
            ('estoque', 'Estoque baixo', 'estoque'),
        )
        for i, (chave, rotulo, alvo) in enumerate(defs):
            if alvo == 'vendas' and not marca.rota_visivel(self.app.tipo_negocio, 'vendas'):
                alvo = 'financeiro'
            if alvo == 'os' and not marca.rota_visivel(self.app.tipo_negocio, 'os'):
                alvo = 'produtos'
            r, c = divmod(i, 2)
            cartao_ = tk.Frame(grade, bg=COR['card'], highlightbackground=COR['borda'],
                               highlightthickness=1, cursor='hand2')
            cartao_.grid(row=r, column=c, sticky='nsew', padx=(0 if c == 0 else 10, 0),
                         pady=(0 if r == 0 else 10, 0))
            grade.columnconfigure(c, weight=1, uniform='cards')
            faixa = tk.Frame(cartao_, bg=COR['laranja'], width=6)
            faixa.pack(side='left', fill='y')
            inner = tk.Frame(cartao_, bg=COR['card'])
            inner.pack(side='left', fill='both', expand=True, padx=16, pady=12)
            linha = tk.Frame(inner, bg=COR['card'])
            linha.pack(fill='x')
            lbl_rot = tk.Label(linha, text=rotulo.upper(), bg=COR['card'], fg=COR['fraco'],
                               font=(FONTE, fs(9), 'bold'))
            lbl_rot.pack(side='left')
            lbl_seta = tk.Label(linha, text='Abrir →', bg=COR['card'], fg=COR['laranja'],
                                font=(FONTE, fs(9), 'bold'))
            lbl_seta.pack(side='right')
            v = tk.Label(inner, text='—', bg=COR['card'], fg=COR['texto'],
                         font=(FONTE, fs(25), 'bold'))
            v.pack(anchor='w', pady=(2, 0))
            sub = tk.Label(inner, text='', bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(9)),
                           justify='left', wraplength=470, anchor='w')
            sub.pack(anchor='w', fill='x')
            self.cards[chave] = v
            self.cards[chave + '_sub'] = sub
            for w in (cartao_, faixa, inner, linha, lbl_rot, lbl_seta, v, sub):
                w.bind('<Button-1>', lambda e, a=alvo: self.app.navegar(a))

        acoes = tk.Frame(self, bg=COR['fundo'])
        acoes.pack(fill='x', pady=(12, 2))
        for rotulo, cmd, permissao, rota, tipo in (
                ('+ Nova OS', self.app.nova_os, 'os_criar', 'os', 'primaria'),
                ('+ Nova venda', self.app.nova_venda, 'vender', 'vendas', 'neutro'),
                ('+ Novo produto', self.app.novo_produto, 'produto_editar', 'produtos', 'neutro'),
                ('+ Novo cliente', self.app.novo_cliente, 'cliente_editar', 'clientes', 'neutro')):
            if nucleo.pode(permissao) and marca.rota_visivel(self.app.tipo_negocio, rota):
                botao(acoes, rotulo, cmd, tipo).pack(side='left', padx=(0, 8))
        if nucleo.pode('config'):
            botao(acoes, 'Personalizar loja', lambda: self.app.navegar('config'), 'fantasma').pack(side='right')

        # Quatro quadros compactos em 2x2: OS e estoque (de cima) e, embaixo, o que
        # está acontecendo hoje (vendas) e o que vence nos próximos 7 dias. Assim a
        # área da Visão geral mostra informação útil em vez de um quadro quase vazio.
        corpo = tk.Frame(self, bg=COR['fundo'])
        corpo.pack(fill='both', expand=True, pady=(12, 0))
        corpo.columnconfigure(0, weight=3, uniform='corpo')
        corpo.columnconfigure(1, weight=2, uniform='corpo')
        corpo.rowconfigure(0, weight=3)
        corpo.rowconfigure(1, weight=2)
        esq2 = tk.Frame(corpo, bg=COR['fundo'])
        esq2.grid(row=0, column=0, sticky='nsew', padx=(0, 8), pady=(0, 8))
        dirr2 = tk.Frame(corpo, bg=COR['fundo'])
        dirr2.grid(row=0, column=1, sticky='nsew', pady=(0, 8))
        esq3 = tk.Frame(corpo, bg=COR['fundo'])
        esq3.grid(row=1, column=0, sticky='nsew', padx=(0, 8))
        dirr3 = tk.Frame(corpo, bg=COR['fundo'])
        dirr3.grid(row=1, column=1, sticky='nsew')

        tk.Label(esq2, text='OS em andamento', bg=COR['fundo'], fg=COR['texto_suave'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(0, 4))
        self.tv_os = tabela(esq2, [
            ('num', 'OS', 55), ('cliente', 'Cliente', 170), ('placa', 'Placa', 85),
            ('status', 'Situação', 140), ('total', 'Total', 95),
        ], altura=4, vazio='Nenhuma OS em andamento. Clique em "+ Nova OS" para abrir a primeira.')
        self.tv_os.bind('<Double-1>', lambda e: self._abrir_os())

        tk.Label(dirr2, text='Estoque no mínimo', bg=COR['fundo'], fg=COR['texto_suave'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(0, 4))
        self.tv_est = tabela(dirr2, [
            ('prod', 'Produto', 210), ('saldo', 'Saldo', 55), ('min', 'Mínimo', 60),
        ], altura=4, vazio='Nenhum produto abaixo do mínimo. Estoque em dia.')
        self.tv_est.bind('<Double-1>', lambda e: self.app.navegar('estoque'))

        tk.Label(esq3, text='Últimas vendas de hoje', bg=COR['fundo'], fg=COR['texto_suave'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(0, 4))
        self.tv_vendas = tabela(esq3, [
            ('hora', 'Hora', 52), ('cliente', 'Cliente', 190), ('forma', 'Pagamento', 110),
            ('total', 'Total', 95),
        ], altura=4, vazio='Nenhuma venda fechada hoje.')
        self.tv_vendas.bind('<Double-1>', lambda e: self.app.navegar(
            'vendas' if marca.rota_visivel(self.app.tipo_negocio, 'vendas') else 'financeiro'))

        tk.Label(dirr3, text='Contas a vencer (próximos 7 dias)', bg=COR['fundo'], fg=COR['texto_suave'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(0, 4))
        self.tv_contas = tabela(dirr3, [
            ('venc', 'Vence', 62), ('desc', 'Descrição', 160), ('tipo', 'Tipo', 60),
            ('valor', 'Valor', 86),
        ], altura=4, vazio='Nenhuma conta a vencer em 7 dias.')
        self.tv_contas.bind('<Double-1>', lambda e: self.app.navegar('financeiro'))
        self.carregar()

    def _abrir_os(self):
        s = self.tv_os.selection()
        if not s or not s[0]:
            return
        from ui_os import DetalheOS
        DetalheOS(self.app, s[0], self.carregar)

    def carregar(self):
        r = relatorios.resumo(self.con)
        ver_fin = nucleo.pode('ver_financeiro')
        self.cards['os'].configure(text=str(r['os_abertas']))
        self.cards['os_sub'].configure(
            text=f'{r["aguardando_aprovacao"]} aguardando aprovação · {r["os_hoje"]} aberta(s) hoje')

        contas = compras.resumo_contas(self.con)
        venc_p = int(contas['pagar']['vencido'])
        venc_r = int(contas['receber']['vencido'])
        if ver_fin:
            self.cards['contas'].configure(text=moeda(venc_p + venc_r),
                                           fg=COR['erro'] if (venc_p + venc_r) > 0 else COR['sucesso'])
            self.cards['contas_sub'].configure(
                text=f'A pagar vencido: {moeda(venc_p)} ({contas["pagar"]["vencido_qtd"]}) · '
                     f'A receber vencido: {moeda(venc_r)} ({contas["receber"]["vencido_qtd"]})')
        else:
            self.cards['contas'].configure(text='•••', fg=COR['fraco'])
            self.cards['contas_sub'].configure(text='Valores visíveis para o financeiro')

        try:
            cx = painel._caixa(self.con)
        except Exception:
            cx = {'aberto': False, 'esperado': 0}
        if ver_fin:
            if cx.get('aberto'):
                self.cards['caixa'].configure(text=moeda(int(cx['esperado'])), fg=COR['texto'])
                self.cards['caixa_sub'].configure(
                    text=f'Caixa aberto · {r["vendas_hoje"]} venda(s) hoje · '
                         f'{moeda(r["faturamento_hoje"])} faturados hoje')
            else:
                self.cards['caixa'].configure(text='Fechado', fg=COR['fraco'])
                self.cards['caixa_sub'].configure(
                    text=f'{moeda(r["faturamento_hoje"])} em {r["vendas_hoje"]} venda(s) hoje · '
                         'abra o caixa no Balcão')
        else:
            self.cards['caixa'].configure(text='•••', fg=COR['fraco'])
            self.cards['caixa_sub'].configure(text='Valores visíveis para o financeiro')

        baixos = cadastros.produtos_abaixo_minimo(self.con)
        self.cards['estoque'].configure(text=str(len(baixos)),
                                        fg=COR['erro'] if baixos else COR['sucesso'])
        self.cards['estoque_sub'].configure(
            text=f'{r["unidades_estoque"]} unidade(s) em estoque · {r["produtos_ativos"]} produto(s) ativo(s)')

        dias = backup.idade_dias(self.con)
        if dias is None:
            self.lbl_backup.configure(text='Backup: nunca feito · faça em Configurações → Backup', fg=COR['erro'])
        elif dias == 0:
            self.lbl_backup.configure(text='Backup: em dia (hoje)', fg=COR['sucesso'])
        elif dias >= 3:
            self.lbl_backup.configure(text=f'Backup: {dias} dias atrás · convém fazer um novo', fg=COR['erro'])
        else:
            self.lbl_backup.configure(text=f'Backup: {dias} dia(s) atrás', fg=COR['alerta'])

        linhas = []
        for o in os_modulo.listar_os(self.con, '', '', 60):
            if o['status'] in ('entregue', 'cancelada'):
                continue
            t = os_modulo.totais(self.con, o['id'])
            linhas.append((o['id'], (
                f'#{o["numero"]}', o['cliente_nome'], o['placa'],
                os_modulo.STATUS.get(o['status'], o['status']),
                moeda(t['total']) if ver_fin else '—'), ()))
        preencher(self.tv_os, linhas[:20],
                  vazio='Nenhuma OS em andamento. Clique em "+ Nova OS" para abrir a primeira.')
        preencher(self.tv_est, [(p['id'], (p['nome'], int(p['saldo']), p['estoque_min']), ())
                                for p in baixos[:20]],
                  vazio='Nenhum produto abaixo do mínimo. Estoque em dia.')

        if ver_fin:
            vendas_hoje = relatorios.vendas_do_dia(self.con, limite=20)
            linhas_v = []
            for v in vendas_hoje:
                formas = ', '.join(
                    relatorios.FORMAS_PAGAMENTO.get(f.strip(), f.strip().capitalize())
                    for f in str(v.get('formas') or '').split(',') if f.strip()) or '—'
                linhas_v.append((v['id'], (
                    str(v.get('criada_em') or '')[11:16],
                    v.get('cliente') or 'Cliente avulso',
                    formas, moeda(int(v['total_centavos']))), ()))
            preencher(self.tv_vendas, linhas_v, vazio='Nenhuma venda fechada hoje.')

            vencendo = relatorios.contas_a_vencer(self.con, dias=7, limite=20)
            linhas_c = []
            for p in vencendo:
                tipo = 'Pagar' if p['tipo'] == 'pagar' else 'Receber'
                desc = p['descricao'] + (f' · {p["parceiro"]}' if p.get('parceiro') else '')
                linhas_c.append((p['id'], (
                    data_br(str(p['vencimento'])[:10])[:5], desc, tipo,
                    moeda(int(p['valor_centavos']))), ()))
            preencher(self.tv_contas, linhas_c, vazio='Nenhuma conta a vencer em 7 dias.')
        else:
            preencher(self.tv_vendas, [], vazio='Valores visíveis para o financeiro.')
            preencher(self.tv_contas, [], vazio='Valores visíveis para o financeiro.')


class FinanceiroTela(Tela):
    titulo = 'Financeiro'

    def construir(self):
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 10))
        esq = tk.Frame(topo, bg=COR['fundo'])
        esq.pack(side='left', fill='x', expand=True)
        tk.Label(esq, text='Financeiro', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(20), 'bold')).pack(anchor='w')
        tk.Label(esq, text='Visão do período, contas a pagar e a receber. Dá para receber ou pagar uma parcela inteira '
                           'ou só uma parte, e imprimir os relatórios com a marca da loja.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left').pack(anchor='w', pady=(1, 0))
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill='both', expand=True)
        self.aba_resumo = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_pagar = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_receber = tk.Frame(self.abas, bg=COR['fundo'])
        self.abas.add(self.aba_resumo, text='  Resumo e DRE  ')
        self.abas.add(self.aba_pagar, text='  Contas a pagar  ')
        self.abas.add(self.aba_receber, text='  Contas a receber  ')
        self._montar_resumo()
        self._montar_contas(self.aba_pagar, 'pagar')
        self._montar_contas(self.aba_receber, 'receber')

    def _montar_resumo(self):
        barra = tk.Frame(self.aba_resumo, bg=COR['fundo'])
        barra.pack(fill='x', pady=6)
        self.fim = tk.Entry(barra, width=12, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.fim.pack(side='right', ipady=4, padx=2)
        self.ini = tk.Entry(barra, width=12, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.ini.pack(side='right', ipady=4, padx=2)
        botao(barra, 'Calcular', self.calcular, 'primaria').pack(side='right', padx=6)
        tk.Label(barra, text='Período', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='right', padx=4)
        self.ini.insert(0, db.agora()[:8] + '01')
        self.fim.insert(0, db.agora()[:10])
        botao(barra, 'Imprimir relatório', self.imprimir_relatorio, 'primaria').pack(side='left', padx=4)
        self.txt = tk.Text(self.aba_resumo, font=('Consolas', 11), bg=COR['card'],
                           relief='solid', bd=1, padx=16, pady=14)
        self.txt.pack(fill='both', expand=True)
        self.txt.configure(state='disabled')
        self.calcular()

    def _montar_contas(self, aba, tipo):
        barra = tk.Frame(aba, bg=COR['fundo'])
        barra.pack(fill='x', pady=6)
        botao(barra, '+ Lançar conta', lambda: LancarContaDialogo(self.app, tipo, self.atualizar),
              'primaria').pack(side='left')
        rotulo_acao = 'Marcar como recebido' if tipo == 'receber' else 'Marcar como pago'
        botao(barra, rotulo_acao, lambda: self.liquidar(tipo), 'sucesso').pack(
            side='left', padx=4)
        botao(barra, 'Imprimir', lambda: self.imprimir_contas(tipo), 'neutro').pack(side='left', padx=4)
        self.resumos = getattr(self, 'resumos', {})
        lbl = tk.Label(barra, text='', bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)))
        lbl.pack(side='right')
        self.resumos[tipo] = lbl
        tv = tabela(aba, [
            ('venc', 'Vencimento', 110), ('desc', 'Descrição', 280),
            ('parceiro', 'Fornecedor/Cliente', 180), ('parc', 'Parcela', 70),
            ('valor', 'Valor', 110), ('sit', 'Situação', 100),
            ('pago', 'Pago em', 120),
        ], altura=14)
        tv.tag_configure('vencido', foreground=COR['erro'])
        tv.tag_configure('pago', foreground=COR['sucesso'])
        tv.bind('<Double-1>', lambda e, t=tipo: self.liquidar(t))
        setattr(self, f'tv_{tipo}', tv)
        self.carregar_contas(tipo)

    def carregar_contas(self, tipo=''):
        tipos = [tipo] if tipo else ['pagar', 'receber']
        for t in tipos:
            tv = getattr(self, f'tv_{t}', None)
            if tv is None:
                continue
            linhas = []
            for p in compras.listar_parcelas(self.con, t, '', 400):
                sit = compras.situacao_parcela(p)
                tag = {'pago': 'pago', 'pago_parcial': 'pago', 'vencido': 'vencido'}.get(sit, '')
                rotulo_sit = {'pago': 'Pago', 'pago_parcial': 'Pago parcial', 'vencido': 'Vencido',
                              'aberto': 'Em aberto'}[sit]
                if sit == 'pago_parcial':
                    rotulo_sit += f' ({moeda(int(p["valor_pago_centavos"] or 0))})'
                linhas.append((p['id'], (
                    data_br(p['vencimento']), p['descricao'], p['parceiro'] or '—',
                    p['numero'], moeda(int(p['valor_centavos'])),
                    rotulo_sit, data_br(p['pago_em']) or '—',
                ), (tag,) if tag else ()))
            preencher(tv, linhas)
        r = compras.resumo_contas(self.con)
        for t, lbl in self.resumos.items():
            d = r[t]
            texto = (f'Em aberto {moeda(d["aberto"])} ({d["aberto_qtd"]}) · '
                     f'vencido {moeda(d["vencido"])}')
            lbl.configure(text=texto, fg=COR['erro'] if d['vencido'] else COR['fraco'])
        self.atualizar_resumo_contas()

    def atualizar_resumo_contas(self):
        if hasattr(self, 'txt'):
            self.calcular()

    def liquidar(self, tipo):
        tv = getattr(self, f'tv_{tipo}')
        s = tv.selection()
        if not s:
            aviso('Contas', 'selecione a parcela na lista', 'alerta')
            return
        p = self.con.execute('SELECT * FROM conta_parcelas WHERE id=?', (s[0],)).fetchone()
        if p['pago_em']:
            aviso('Contas', 'essa parcela já está paga', 'alerta')
            return
        receber = tipo == 'receber'
        d = Dialogo(self.app, 'Marcar como recebido' if receber else 'Marcar como pago', 460, 340)
        tk.Label(d.corpo, text=f'{moeda(int(p["valor_centavos"]))} — vence '
                               f'{data_br(p["vencimento"])}',
                 bg=COR['fundo'], font=(FONTE, fs(11), 'bold')).pack(anchor='w', pady=(0, 4))
        tk.Label(d.corpo, text='Pode receber/pagar só uma parte: o saldo continua em aberto automaticamente.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8)), wraplength=410,
                 justify='left').pack(anchor='w', pady=(0, 8))
        f = Formulario(d.corpo, 1)
        f.adicionar('valor', 'Valor recebido (R$)' if receber else 'Valor pago (R$)',
                    f'{int(p["valor_centavos"])/100:.2f}')
        f.adicionar('forma', 'Forma', 'dinheiro')

        def ok():
            try:
                res = compras.liquidar_parcela(self.con, s[0], f.valores()['valor'],
                                               f.valores()['forma'])
            except Exception as e:
                aviso('Erro', str(e), 'erro')
                return
            d.fechar()
            self.carregar_contas(tipo)
            if res.get('restante'):
                aviso('Parcial', f'Registrado {moeda(res["valor"])}. '
                                 f'O saldo de {moeda(res["restante"])} continua em aberto.')
        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Confirmar', ok, 'sucesso').pack(side='right')

    def atualizar(self):
        self.carregar_contas()
        self.calcular()

    def _linhas_relatorio(self):
        f = relatorios.faturamento(self.con, self.ini.get().strip(), self.fim.get().strip())
        d = relatorios.dre(self.con, self.ini.get().strip(), self.fim.get().strip())
        contas = compras.resumo_contas(self.con)
        linhas = [
            'RELATÓRIO DO PERÍODO',
            '=' * 58,
            f'Período: {self.ini.get()} a {self.fim.get()}',
            '',
            f'Vendas de balcão ........ {moeda(f["vendas"])}  ({f["vendas_qtd"]} vendas)',
            f'OS — peças .............. {moeda(f["os_pecas"])}  ({f["os_qtd"]} OS)',
            f'OS — mão de obra ........ {moeda(f["os_mao_obra"])}',
            '-' * 58,
            f'Faturamento total ....... {moeda(f["total"])}',
            '',
            'CONTAS EM ABERTO',
            '-' * 58,
            f'A pagar ................. {moeda(contas["pagar"]["aberto"])} '
            f'({contas["pagar"]["vencido_qtd"]} vencida(s))',
            f'A receber ............... {moeda(contas["receber"]["aberto"])} '
            f'({contas["receber"]["vencido_qtd"]} vencida(s))',
            '',
            'DRE GERENCIAL',
            '-' * 58,
            f'Receita de peças ........ {moeda(d["receita_pecas"])}',
            f'Receita de mão de obra .. {moeda(d["receita_mao_obra"])}',
            f'Custo das peças ......... {moeda(d["custo_pecas"])}',
            f'Resultado estimado ...... {moeda(d["resultado"])}',
            '',
            d['aviso'],
        ]
        return linhas

    def calcular(self):
        try:
            linhas = self._linhas_relatorio()
        except Exception as e:
            aviso('Financeiro', str(e), 'erro')
            return
        self.txt.configure(state='normal')
        self.txt.delete('1.0', 'end')
        self.txt.insert('1.0', '\n'.join(linhas))
        self.txt.configure(state='disabled')

    def _empresa_impressao(self):
        e = dict(marca.empresa(self.con))
        e['logo_path'] = marca.logo_path(self.con)
        return e

    def imprimir_relatorio(self):
        try:
            linhas = self._linhas_relatorio()
        except Exception as e:
            aviso('Financeiro', str(e), 'erro')
            return
        from ui_impressao import abrir_impressao_texto
        abrir_impressao_texto(
            self.app, 'Relatório do período', linhas, self._empresa_impressao(),
            resumo=f'Período de {self.ini.get()} a {self.fim.get()}', nome_base='relatorio_periodo',
            subtitulo=f'Período: {self.ini.get()} a {self.fim.get()}', fonte='Consolas', pt=9.2)

    def _linhas_contas(self, tipo):
        titulo = 'CONTAS A RECEBER' if tipo == 'receber' else 'CONTAS A PAGAR'
        r = compras.resumo_contas(self.con)[tipo]
        linhas = [
            titulo,
            f'Em aberto: {moeda(r["aberto"])} ({r["aberto_qtd"]} parcela(s)) · '
            f'Vencido: {moeda(r["vencido"])} ({r["vencido_qtd"]})',
            '',
        ]
        for p in compras.listar_parcelas(self.con, tipo, '', 1000):
            sit = compras.situacao_parcela(p)
            rotulo = {'pago': 'Pago', 'pago_parcial': 'Pago parcial', 'vencido': 'Vencido',
                      'aberto': 'Em aberto'}[sit]
            desc = (p['descricao'] or '').strip()
            parceiro = (p['parceiro'] or '').strip()
            cabeca = f'Vence {data_br(p["vencimento"])} · Parcela {p["numero"]} · {rotulo}'
            linhas.append(f'# {desc}')
            linhas.append(cabeca)
            linhas.append(f'  Valor: {moeda(int(p["valor_centavos"]))}'
                          + (f'  ·  {parceiro}' if parceiro else ''))
            if p['pago_em']:
                linhas.append(f'  Pago em {data_br(p["pago_em"])} · '
                              f'valor pago {moeda(int(p["valor_pago_centavos"] or 0))}')
            linhas.append('')
        if len(linhas) == 3:
            linhas.append('Nenhuma parcela cadastrada.')
        return linhas

    def imprimir_contas(self, tipo):
        from ui_impressao import abrir_impressao_texto
        linhas = self._linhas_contas(tipo)
        nome = 'Contas a receber' if tipo == 'receber' else 'Contas a pagar'
        r = compras.resumo_contas(self.con)[tipo]
        abrir_impressao_texto(
            self.app, nome, linhas, self._empresa_impressao(),
            resumo=f'{r["aberto_qtd"]} parcela(s) em aberto · total {moeda(r["aberto"])}',
            nome_base='contas_' + tipo, subtitulo='Lista completa de parcelas', fonte='Consolas', pt=8.6)


class LancarContaDialogo(Dialogo):
    def __init__(self, app, tipo, ao_salvar):
        super().__init__(app, 'Lançar conta', 520, 470)
        self.app = app
        self.tipo = tipo
        self.ao_salvar = ao_salvar
        tk.Label(self.corpo, text='Conta a pagar' if tipo == 'pagar' else 'Conta a receber',
                 bg=COR['fundo'], font=(FONTE, fs(13), 'bold')).pack(anchor='w', pady=(0, 8))
        f = Formulario(self.corpo, 2)
        self.f = f
        f.adicionar('descricao', 'Descrição', '')
        f.adicionar('parceiro', 'Fornecedor / cliente', '')
        f.adicionar('valor', 'Valor total (R$)', '')
        f.adicionar('parcelas', 'Nº de parcelas', '1')
        f.adicionar('primeiro', 'Primeiro vencimento (AAAA-MM-DD)', db.agora()[:10])
        f.adicionar('dias', 'Intervalo entre parcelas (dias)', '30')
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Lançar', self.salvar, 'primaria').pack(side='right', padx=4)

    def salvar(self):
        from datetime import date, timedelta
        v = self.f.valores()
        try:
            n = int(v['parcelas'] or 1)
            dias = int(v['dias'] or 30)
            if n < 1 or n > 60:
                raise ValueError('use de 1 a 60 parcelas')
            base = date.fromisoformat(v['primeiro'].strip())
            vencimentos = [(base + timedelta(days=dias * i)).isoformat() for i in range(n)]
            compras.lancar_conta(self.con, self.tipo, v['descricao'], v['valor'],
                                 vencimentos, v['parceiro'])
        except Exception as e:
            aviso('Erro', str(e), 'erro')
            return
        self.ao_salvar()
        self.fechar()


class RelatoriosTela(Tela):
    titulo = 'Relatórios'

    def construir(self):
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 10))
        esq = tk.Frame(topo, bg=COR['fundo'])
        esq.pack(side='left', fill='x', expand=True)
        tk.Label(esq, text='Relatórios', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(20), 'bold')).pack(anchor='w')
        tk.Label(esq, text='Ranking de peças, situação das ordens de serviço e clientes que não voltam há um tempo. '
                           'Tudo calculado na hora, direto do banco.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left').pack(anchor='w', pady=(1, 0))

        barra = tk.Frame(self, bg=COR['fundo'])
        barra.pack(fill='x', pady=(0, 8))
        botao(barra, 'Atualizar', self.carregar, 'primaria').pack(side='left')
        botao(barra, 'Ir para a lista de clientes', lambda: self.app.navegar('clientes'), 'neutro').pack(
            side='left', padx=6)
        tk.Label(barra, text='Clientes sem retorno há mais de', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9))).pack(side='right', padx=6)
        self.dias = tk.Entry(barra, font=(FONTE, fs(10)), width=6, relief='solid', bd=1)
        self.dias.insert(0, '180')
        self.dias.pack(side='right', ipady=4)
        tk.Label(barra, text='dias', bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(
            side='right', padx=(4, 6))

        self.abas = ttk.Notebook(self)
        self.abas.pack(fill='both', expand=True)
        a1 = tk.Frame(self.abas, bg=COR['fundo'])
        a2 = tk.Frame(self.abas, bg=COR['fundo'])
        a3 = tk.Frame(self.abas, bg=COR['fundo'])
        self.abas.add(a1, text='  Produtos mais vendidos  ')
        self.abas.add(a2, text='  OS por etapa  ')
        self.abas.add(a3, text='  Clientes sem retorno  ')
        self.tv_vend = tabela(a1, [
            ('prod', 'Produto', 460), ('qtd', 'Quantidade vendida', 160), ('valor', 'Valor vendido', 160),
        ], altura=14, vazio='Nenhuma venda de peças registrada ainda.')
        self.tv_os = tabela(a2, [
            ('status', 'Etapa', 360), ('n', 'Quantidade de OS', 160),
        ], altura=14, vazio='Nenhuma ordem de serviço registrada ainda.')
        self.tv_cli = tabela(a3, [
            ('nome', 'Cliente', 340), ('tel', 'Telefone', 170), ('ultima', 'Última OS', 170),
            ('situacao', 'Situação', 200),
        ], altura=14, vazio='Nenhum cliente sem retorno nesse período.')
        self.carregar()

    def _dias_filtro(self) -> int:
        try:
            return max(1, min(3650, int(str(self.dias.get()).strip() or '180')))
        except (ValueError, tk.TclError):
            return 180

    def carregar(self):
        preencher(self.tv_vend, [
            (str(i), (r['descricao'], int(r['qtd']), moeda(int(r['valor']))), ())
            for i, r in enumerate(relatorios.produtos_mais_vendidos(self.con, 50))
        ], vazio='Nenhuma venda de peças registrada ainda.')
        preencher(self.tv_os, [
            (r['status'], (os_modulo.STATUS.get(r['status'], r['status']), int(r['n'])), ())
            for r in relatorios.os_por_status(self.con)
        ], vazio='Nenhuma ordem de serviço registrada ainda.')
        dias = self._dias_filtro()
        linhas = []
        for r in relatorios.clientes_sem_retorno(self.con, dias):
            if r['ultima']:
                situacao = f'Sem voltar há mais de {dias} dias'
            else:
                situacao = 'Nunca abriu OS'
            linhas.append((r['id'], (r['nome'], r['telefone'] or '—', data_br(r['ultima']) or 'Nunca', situacao), ()))
        preencher(self.tv_cli, linhas, vazio='Nenhum cliente sem retorno nesse período.')


class AuditoriaTela(Tela):
    titulo = 'Auditoria'

    def construir(self):
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 8))
        tk.Label(topo, text='Auditoria', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(18), 'bold')).pack(side='left')
        self.busca = tk.Entry(topo, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.busca.pack(side='right', fill='x', expand=True, padx=(20, 0), ipady=4)
        self.busca.bind('<KeyRelease>', lambda e: self.carregar())
        self.tv = tabela(self, [
            ('quando', 'Quando', 140), ('usuario', 'Usuário', 130),
            ('acao', 'Ação', 200), ('entidade', 'Entidade', 100),
            ('detalhe', 'Detalhe', 380),
        ], altura=20)
        self.carregar()

    def carregar(self):
        preencher(self.tv, [
            (r['id'], (data_br(r['quando']), r['usuario'] or '—', r['acao'],
                       r['entidade'], r['detalhe']), ())
            for r in nucleo.listar_auditoria(self.con, 400, self.busca.get().strip())
        ])


class ConfiguracoesTela(Tela):
    titulo = 'Configurações'

    def construir(self):
        topo = tk.Frame(self, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 8))
        tk.Label(topo, text='Configurações', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(18), 'bold')).pack(side='left')
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill='both', expand=True)
        self.aba_empresa = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_aparencia = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_usuarios = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_backup = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_licenca = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_atualizacao = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_suporte = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_ml = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_demo = tk.Frame(self.abas, bg=COR['fundo'])
        self.abas.add(self.aba_empresa, text='  Empresa e marca  ')
        self.abas.add(self.aba_aparencia, text='  Aparência  ')
        self.abas.add(self.aba_usuarios, text='  Usuários  ')
        self.abas.add(self.aba_backup, text='  Backup  ')
        self.abas.add(self.aba_licenca, text='  Licença  ')
        self.abas.add(self.aba_atualizacao, text='  Atualização  ')
        self.abas.add(self.aba_suporte, text='  Suporte  ')
        self.abas.add(self.aba_ml, text='  Marketplace  ')
        self.abas.add(self.aba_demo, text='  Demonstração  ')
        self._montar_empresa()
        self._montar_aparencia()
        self._montar_usuarios()
        self._montar_backup()
        self._montar_licenca()
        self._montar_atualizacao()
        self._montar_suporte()
        self._montar_ml_config()
        self._montar_demo()
        pendente = getattr(self.app, '_config_aba_pendente', '')
        if pendente:
            self.app._config_aba_pendente = ''
            try:
                self.abas.select({'aparencia': self.aba_aparencia,
                                  'marketplace': self.aba_ml}.get(pendente, self.aba_empresa))
            except tk.TclError:
                pass

    def _montar_aparencia(self):
        tk.Label(self.aba_aparencia, text='Aparência', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(14), 'bold')).pack(anchor='w', pady=(10, 2))
        tk.Label(self.aba_aparencia, text='Tamanho das letras e modo de exibição da janela. '
                                          'O botão A−/A+ saiu da barra do topo e mora aqui.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w', pady=(0, 12))

        caixa = cartao(self.aba_aparencia, None)
        caixa.pack(fill='x', pady=(0, 12))
        tk.Label(caixa, text='Tamanho das letras', bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(11), 'bold')).pack(anchor='w', padx=16, pady=(14, 0))
        self.lbl_escala = tk.Label(caixa, text=self._texto_escala(), bg=COR['card'],
                                   fg=COR['primaria'], font=(FONTE, fs(12), 'bold'))
        self.lbl_escala.pack(anchor='w', padx=16, pady=(2, 8))
        linha = tk.Frame(caixa, bg=COR['card'])
        linha.pack(anchor='w', padx=16, pady=(0, 6))
        botao(linha, 'A−  Diminuir letras', lambda: self._ajustar_letras(-1), 'neutro').pack(side='left')
        botao(linha, 'A+  Aumentar letras', lambda: self._ajustar_letras(1), 'primaria').pack(side='left', padx=8)
        tk.Label(caixa, text='Vale para todas as telas do sistema, de 85% a 150%.',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w', padx=16, pady=(0, 14))

        caixa2 = cartao(self.aba_aparencia, None)
        caixa2.pack(fill='x')
        tk.Label(caixa2, text='Janela', bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(11), 'bold')).pack(anchor='w', padx=16, pady=(14, 2))
        self.var_tela_cheia = tk.IntVar(value=self._esta_em_tela_cheia())
        tk.Checkbutton(caixa2, text='Tela cheia (F11 liga e desliga em qualquer tela)',
                       variable=self.var_tela_cheia, command=self._alternar_tela_cheia,
                       bg=COR['card'], fg=COR['texto'], activebackground=COR['card'],
                       font=(FONTE, fs(10)), cursor='hand2').pack(anchor='w', padx=14, pady=(4, 4))
        tk.Label(caixa2, text='Sem tela cheia, a janela abre maximizada e pode ser redimensionada normalmente.',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w', padx=16, pady=(0, 14))

    def _texto_escala(self) -> str:
        return f'{int(round(ui_base.ESCALA_FONTE * 100))}%'

    def _ajustar_letras(self, passo: int):
        self.app._config_aba_pendente = 'aparencia'
        self.app.ajustar_fonte(passo)

    def _esta_em_tela_cheia(self) -> int:
        try:
            return 1 if bool(int(self.app.attributes('-fullscreen'))) else 0
        except (tk.TclError, ValueError):
            return 0

    def _alternar_tela_cheia(self):
        self.app.alternar_tela_cheia()
        try:
            self.var_tela_cheia.set(self._esta_em_tela_cheia())
        except tk.TclError:
            pass

    def _montar_ml_config(self):
        tk.Label(self.aba_ml, text='Pedidos do Mercado Livre', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(14), 'bold')).pack(anchor='w', pady=(10, 2))
        tk.Label(self.aba_ml, text='O sistema procura pedidos novos a cada 2 minutos enquanto estiver aberto. '
                                   'Sem um endereço público (webhook), esse é o jeito de avisar na hora.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left',
                 wraplength=900).pack(anchor='w', pady=(0, 12))
        caixa = cartao(self.aba_ml, None)
        caixa.pack(fill='x')
        self.var_ml_imprimir = tk.IntVar(value=1 if db.config(self.con, 'ml_imprimir_pedido') == '1' else 0)
        tk.Checkbutton(caixa, text='Imprimir automaticamente um comprovante quando entrar pedido novo do Mercado Livre',
                       variable=self.var_ml_imprimir, command=self._salvar_ml_config,
                       bg=COR['card'], fg=COR['texto'], activebackground=COR['card'],
                       font=(FONTE, fs(10)), cursor='hand2').pack(anchor='w', padx=14, pady=(14, 4))
        tk.Label(caixa, text='Usa a impressora preferida (ou a padrão do Windows). Se ela for de PDF, o comprovante '
                             'vira um arquivo em Documentos. O aviso na tela e o som acontecem sempre.',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)), justify='left',
                 wraplength=860).pack(anchor='w', padx=16, pady=(0, 4))
        self.lbl_ml_config = tk.Label(caixa, text='', bg=COR['card'], fg=COR['sucesso'], font=(FONTE, fs(9)))
        self.lbl_ml_config.pack(anchor='w', padx=16, pady=(0, 14))
        if self.var_ml_imprimir.get():
            self.lbl_ml_config.configure(text='Impressão automática ligada.')

    def _salvar_ml_config(self):
        valor = '1' if self.var_ml_imprimir.get() else '0'
        try:
            db.definir_config(self.con, 'ml_imprimir_pedido', valor)
            self.lbl_ml_config.configure(
                text='Impressão automática ligada.' if valor == '1' else 'Impressão automática desligada.',
                fg=COR['sucesso'] if valor == '1' else COR['fraco'])
        except Exception as e:
            self.lbl_ml_config.configure(text=f'Erro: {e}', fg=COR['erro'])

    def _montar_demo(self):
        tk.Label(self.aba_demo, text='Dados de demonstração', bg=COR['fundo'],
                 fg=COR['texto'], font=(FONTE, fs(12), 'bold')).pack(anchor='w', pady=(8, 2))
        tk.Label(self.aba_demo, text='Clientes, veículos, peças e uma OS de exemplo. '
                                     'Tudo fica marcado e pode ser removido de uma vez.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w', pady=(0, 10))
        self.lbl_demo = tk.Label(self.aba_demo, text='', bg=COR['fundo'], fg=COR['fraco'],
                                 font=(FONTE, fs(9)))
        self.lbl_demo.pack(anchor='w', pady=4)
        b = tk.Frame(self.aba_demo, bg=COR['fundo'])
        b.pack(anchor='w')
        botao(b, 'Carregar demonstração', self.carregar_demo, 'primaria').pack(side='left')
        botao(b, 'Remover demonstração', self.remover_demo, 'perigo').pack(side='left', padx=6)
        self.atualizar_demo()

    def atualizar_demo(self):
        qtd = self.con.execute('SELECT COUNT(*) AS n FROM demo_ids').fetchone()['n']
        self.lbl_demo.configure(
            text=f'{qtd} registro(s) de demonstração no banco.' if qtd
            else 'Nenhum dado de demonstração carregado.')

    def carregar_demo(self):
        try:
            nucleo.exigir('config')
            demo.carregar(self.con)
        except Exception as e:
            aviso('Demonstração', str(e), 'erro')
            return
        self.atualizar_demo()

    def remover_demo(self):
        if not confirmar('Demonstração', 'Remover todos os dados de demonstração?'):
            return
        try:
            nucleo.exigir('config')
            demo.remover(self.con)
        except Exception as e:
            aviso('Demonstração', str(e), 'erro')
            return
        self.atualizar_demo()

    def _montar_empresa(self):
        e = marca.empresa(self.con)
        topo = tk.Frame(self.aba_empresa, bg=COR['fundo'])
        topo.pack(fill='x', padx=6, pady=(8, 2))
        txt = tk.Frame(topo, bg=COR['fundo'])
        txt.pack(side='left', fill='x', expand=True)
        tk.Label(txt, text='Identidade da sua loja', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(13), 'bold')).pack(anchor='w')
        tk.Label(txt, text='Nome, logotipo, cor de destaque e rodapé aparecem na entrada, no menu '
                           'lateral, no título da janela e nos impressos. O logotipo Torqa é do produto.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), wraplength=640,
                 justify='left').pack(anchor='w', pady=(2, 0))
        caixa_logo = tk.Frame(topo, bg=COR['card'], highlightbackground=COR['borda'],
                              highlightthickness=1)
        caixa_logo.pack(side='right', padx=(12, 0))
        self.lbl_logo = tk.Label(caixa_logo, text='', bg=COR['card'], fg=COR['fraco'],
                                 font=(FONTE, fs(8)), width=24, height=4,
                                 wraplength=170, justify='center')
        self.lbl_logo.pack(padx=8, pady=4)

        f = Formulario(self.aba_empresa, 2)
        self.f_empresa = f
        f.adicionar('nome', 'Nome da loja', e['nome'])
        cel = tk.Frame(f.grade, bg=COR['fundo'])
        cel.grid(row=f.linha, column=f.coluna, sticky='new', padx=4, pady=2)
        lbl_tipo = tk.Label(cel, text='Tipo de negócio (define os menus)', bg=COR['fundo'],
                            fg=COR['fraco'], font=(FONTE, fs(8)))
        lbl_tipo.pack(anchor='w')
        f.registrar_rotulo(lbl_tipo)
        self.cbo_tipo_neg = ttk.Combobox(cel, values=list(marca.TIPOS_NEGOCIO.values()),
                                         state='readonly', font=(FONTE, fs(10)), width=30)
        self.cbo_tipo_neg.set(marca.TIPOS_NEGOCIO[marca.tipo_negocio(self.con)])
        self.cbo_tipo_neg.pack(fill='x', pady=(2, 0), ipady=3)
        f.coluna += 1
        if f.coluna >= f.colunas:
            f.coluna = 0
            f.linha += 1
        f.adicionar('cnpj', 'CNPJ', e['cnpj'])
        f.adicionar('telefone', 'Telefone', e['telefone'])
        f.adicionar('whatsapp', 'WhatsApp', e['whatsapp'])
        f.adicionar('email', 'E-mail', e['email'])
        f.adicionar('horario', 'Horário de funcionamento', e['horario'])
        f.adicionar('endereco', 'Endereço', e['endereco'])
        f.adicionar('rodape', 'Rodapé dos impressos (ex.: "Obrigado pela preferência · (11) 99999-0000")',
                    e['rodape'])
        f.adicionar('cor_secundaria', 'Cor de destaque (ex.: #FF6A00)', e['cor_secundaria'])

        acoes = tk.Frame(self.aba_empresa, bg=COR['fundo'])
        acoes.pack(fill='x', padx=6, pady=(10, 2))
        botao(acoes, 'Salvar dados da loja', self.salvar_empresa, 'primaria').pack(side='left')
        botao(acoes, 'Trocar logotipo (PNG)...', self.escolher_logo, 'neutro').pack(side='left', padx=6)
        botao(acoes, 'Remover logotipo', self.remover_logo, 'neutro').pack(side='left', padx=(0, 6))
        botao(acoes, 'Cor padrão (#FF6A00)', self.cor_padrao, 'neutro').pack(side='left')
        self.lbl_empresa_msg = tk.Label(self.aba_empresa, text='', bg=COR['fundo'], fg=COR['sucesso'],
                                        font=(FONTE, fs(9)))
        self.lbl_empresa_msg.pack(anchor='w', padx=6, pady=(4, 0))
        self._mostrar_logo()

    def _mostrar_logo(self):
        caminho = marca.logo_path(self.con)
        self._logo_ref = None
        if caminho:
            img = imagem_limitada(self, caminho, 170, 64)
            if img is not None:
                self._logo_ref = img
                self.lbl_logo.configure(image=img, text='')
                return
        self.lbl_logo.configure(image='', text='Sem logotipo próprio\n(use uma PNG pequena)')

    def escolher_logo(self):
        caminho = filedialog.askopenfilename(
            title='Escolher logotipo da loja (PNG)',
            filetypes=[('Imagem PNG', '*.png'), ('Todos', '*.*')])
        if not caminho:
            return
        try:
            marca.salvar_logo(self.con, caminho)
        except Exception as ex:
            self.lbl_empresa_msg.configure(text=str(ex), fg=COR['erro'])
            return
        self._mostrar_logo()
        self.lbl_empresa_msg.configure(
            text='Logotipo salvo. Ele aparece ao salvar os dados ou ao trocar de tela.', fg=COR['sucesso'])

    def remover_logo(self):
        try:
            marca.remover_logo(self.con)
        except Exception as ex:
            self.lbl_empresa_msg.configure(text=str(ex), fg=COR['erro'])
            return
        self._mostrar_logo()
        self.lbl_empresa_msg.configure(text='Logotipo removido.', fg=COR['sucesso'])

    def cor_padrao(self):
        self.f_empresa.campos['cor_secundaria'].delete(0, 'end')
        self.f_empresa.campos['cor_secundaria'].insert(0, marca.COR_DESTAQUE_PADRAO)
        self.lbl_empresa_msg.configure(text='Cor padrão preenchida. Clique em "Salvar dados da loja" para aplicar.',
                                       fg=COR['fraco'])

    def salvar_empresa(self):
        v = self.f_empresa.valores()
        v['tipo_negocio'] = next(
            (k for k, nome in marca.TIPOS_NEGOCIO.items() if nome == self.cbo_tipo_neg.get()), 'ambos')
        try:
            marca.salvar_empresa(self.con, v)
        except Exception as ex:
            self.lbl_empresa_msg.configure(text=str(ex), fg=COR['erro'])
            return
        # Reaplica a marca no título, menu, cores e tela atual (a tela é reconstruída).
        self.app.aplicar_marca_ao_vivo()

    # ---------------- licença ----------------
    def _montar_licenca(self):
        pai = self.aba_licenca
        caixa = tk.Frame(pai, bg=COR['fundo'])
        caixa.pack(fill='both', expand=True, padx=10, pady=10)
        tk.Label(caixa, text='Licença do ' + produto.PRODUTO_NOME, bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(14), 'bold')).pack(anchor='w')
        tk.Label(caixa, text='A licença é um código assinado, preso a este computador. '
                             'Funciona sem internet. A renovação é manual: o revendedor emite um código novo.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), wraplength=860,
                 justify='left').pack(anchor='w', pady=(2, 12))
        self.lbl_lic_det = tk.Label(caixa, text='', bg=COR['card'], fg=COR['texto'],
                                    font=(FONTE, fs(11), 'bold'), anchor='w', justify='left',
                                    wraplength=840, padx=16, pady=14,
                                    highlightbackground=COR['borda'], highlightthickness=1)
        self.lbl_lic_det.pack(fill='x')
        self.lbl_lic_maq = tk.Label(caixa, text='', bg=COR['fundo'], fg=COR['texto'],
                                    font=('Consolas', fs(11), 'bold'))
        self.lbl_lic_maq.pack(anchor='w', pady=(12, 2))
        tk.Label(caixa, text='Informe este ID ao revendedor para receber a licença. '
                             'Ele também aparece em Configurações → Backup.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9))).pack(anchor='w')
        linha = tk.Frame(caixa, bg=COR['fundo'])
        linha.pack(fill='x', pady=(14, 4))
        botao(linha, 'Ativar / renovar licença...', self.abrir_tela_licenca, 'primaria').pack(side='left')
        botao(linha, 'Copiar ID do computador', self._copiar_id_lic, 'neutro').pack(side='left', padx=6)
        botao(linha, 'Planos e condições', self._planos, 'neutro').pack(side='left')
        self.lbl_lic_msg = tk.Label(caixa, text='', bg=COR['fundo'], fg=COR['sucesso'],
                                    font=(FONTE, fs(9)), wraplength=840, justify='left')
        self.lbl_lic_msg.pack(anchor='w', pady=(8, 0))
        tk.Label(caixa,
                 text=f'Regras: teste gratuito de {licenciamento.TRIAL_DIAS} dias contados da primeira instalação; '
                      f'aviso a partir de {licenciamento.AVISO_DIAS} dias do vencimento; '
                      'depois do prazo ou do teste o sistema pede a ativação antes de abrir. '
                      'Voltar o relógio do computador bloqueia com aviso. '
                      f'Carência offline de {licenciamento.CARENCIA_OFFLINE_DIAS} dias está reservada para quando existir servidor.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8)), wraplength=860,
                 justify='left').pack(anchor='w', pady=(14, 0))
        self.atualizar_licenca()

    def atualizar_licenca(self):
        info = licenciamento.status()
        sit = info.get('situacao')
        rotulos = {'licenca': 'Licença ativa', 'aviso_renovacao': 'Licença perto de vencer',
                   'teste': 'Teste gratuito em andamento', 'aviso_teste': 'Teste gratuito perto do fim',
                   'teste_encerrado': 'Teste gratuito encerrado', 'vencida': 'Licença vencida',
                   'relogio': 'Relógio do computador voltou', 'invalida': 'Licença inválida',
                   'outra_maquina': 'Licença de outro computador'}
        texto = rotulos.get(sit, 'Licença') + '\n' + licenciamento.texto_situacao(info)
        if info.get('cliente'):
            texto += f'\nCliente: {info["cliente"]} · Plano: {info.get("plano") or "—"}'
        if info.get('vence') and sit in ('licenca', 'aviso_renovacao'):
            texto += f'\nVálida até {date.fromisoformat(info["vence"]).strftime("%d/%m/%Y")}'
        elif info.get('trial') and info.get('dias_restantes') is not None:
            texto += f'\nRestam {info["dias_restantes"]} dia(s) de teste (até {date.fromisoformat(info["vence"]).strftime("%d/%m/%Y")})'
        self.lbl_lic_det.configure(text=texto, fg=COR['erro'] if licenciamento.bloqueado(info) else COR['texto'])
        self.lbl_lic_maq.configure(text=f'ID deste computador: {info.get("maquina", "")}')

    def abrir_tela_licenca(self):
        from tela_licenca import TelaLicenca
        d = TelaLicenca(self.app, bloqueado=False, ao_ativar=self.app.atualizar_licenca_na_tela,
                        info=licenciamento.status())
        self.wait_window(d)

    def _copiar_id_lic(self):
        info = licenciamento.status()
        try:
            self.clipboard_clear()
            self.clipboard_append(info.get('maquina', ''))
            self.lbl_lic_msg.configure(text='ID copiado: ' + info.get('maquina', ''), fg=COR['sucesso'])
        except tk.TclError:
            pass

    def _planos(self):
        aviso('Planos e condições',
              'Os planos, valores e condições comerciais são definidos pelo revendedor na proposta '
              'de venda. Este programa não faz cobrança automática, não pede cartão e não se conecta '
              'a servidor de pagamento.\n\n'
              f'Teste gratuito: {licenciamento.TRIAL_DIAS} dias.\n'
              'Depois do prazo, a licença é emitida por computador e renovada com um código novo.')

    # ---------------- atualização ----------------
    def _montar_atualizacao(self):
        pai = self.aba_atualizacao
        caixa = tk.Frame(pai, bg=COR['fundo'])
        caixa.pack(fill='both', expand=True, padx=10, pady=10)
        tk.Label(caixa, text='Atualização segura', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(14), 'bold')).pack(anchor='w')
        est = atualizacao.estado(self.con)
        tk.Label(caixa,
                 text=f'Versão instalada: {est["versao_produto"]}   ·   '
                      f'Banco de dados: estrutura v{est["versao_banco"]} (versão atual pede v{est["versao_esperada_banco"]})',
                 bg=COR['fundo'], fg=COR['texto'], font=(FONTE, fs(10), 'bold')).pack(anchor='w', pady=(4, 8))
        tk.Label(caixa,
                 text='O Torqa não se atualiza sozinho e não baixa programas. Para atualizar, execute o '
                      'instalador novo por cima desta instalação: antes de mudar a estrutura do banco, '
                      'o sistema guarda uma cópia de segurança ao lado do arquivo original.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), wraplength=860,
                 justify='left').pack(anchor='w', pady=(0, 10))
        tk.Label(caixa, text='Endereço de verificação de versão (opcional; um arquivo JSON com {"versao": "x.y.z"})',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w')
        self.ent_att_url = tk.Entry(caixa, font=(FONTE, fs(10)), relief='solid', bd=1, width=90,
                                    highlightthickness=1, highlightbackground=COR['borda'],
                                    highlightcolor=COR['laranja'])
        self.ent_att_url.insert(0, db.config(self.con, 'atualizacao_url'))
        self.ent_att_url.pack(anchor='w', ipady=4, pady=(2, 8))
        linha = tk.Frame(caixa, bg=COR['fundo'])
        linha.pack(fill='x')
        botao(linha, 'Verificar atualização', self.verificar_atualizacao, 'primaria').pack(side='left')
        botao(linha, 'Salvar endereço', self.salvar_url_atualizacao, 'neutro').pack(side='left', padx=6)
        self.lbl_att_msg = tk.Label(caixa, text='Nenhuma verificação feita ainda.', bg=COR['fundo'],
                                    fg=COR['fraco'], font=(FONTE, fs(9)), wraplength=860,
                                    justify='left')
        self.lbl_att_msg.pack(anchor='w', pady=(8, 12))
        tk.Label(caixa, text='Cópias guardadas antes de migrar o banco (para voltar atrás)',
                 bg=COR['fundo'], fg=COR['texto'], font=(FONTE, fs(10), 'bold')).pack(anchor='w')
        self.tv_att = tabela(caixa, [
            ('nome', 'Arquivo', 470), ('quando', 'Data', 150), ('tam', 'Tamanho', 100),
        ], altura=4, vazio='Nenhuma cópia anterior à migração existe nesta instalação.')
        self.carregar_copias_att()
        botao(caixa, 'Restaurar cópia anterior à migração...', self.restaurar_copia_anterior,
              'neutro').pack(anchor='w', pady=(8, 0))
        tk.Label(caixa, text='Como voltar atrás: feche o Torqa, guarde uma cópia do banco atual, selecione '
                             'a cópia anterior e confirme. Depois abra com o executável da versão anterior '
                             '(o suporte guarda o instalador antigo com o sufixo _anterior).',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8)), wraplength=860,
                 justify='left').pack(anchor='w', pady=(6, 0))

    def carregar_copias_att(self):
        preencher(self.tv_att, [
            (i['nome'], (i['nome'], i['quando'].strftime('%d/%m/%Y %H:%M'), f'{i["tamanho"] / 1024:.0f} KB'), ())
            for i in atualizacao.backups_pre_migracao()
        ], vazio='Nenhuma cópia anterior à migração existe nesta instalação.')

    def salvar_url_atualizacao(self):
        url = self.ent_att_url.get().strip()
        if url and not url.lower().startswith(('https://', 'http://')):
            self.lbl_att_msg.configure(text='O endereço deve começar com https:// (ou http:// na rede local).',
                                       fg=COR['erro'])
            return None
        db.definir_config(self.con, 'atualizacao_url', url)
        self.lbl_att_msg.configure(text='Endereço salvo.' if url else 'Endereço apagado (modo offline).',
                                   fg=COR['sucesso'])
        return url

    def verificar_atualizacao(self):
        url = self.salvar_url_atualizacao()
        if url is None:
            return
        self.lbl_att_msg.configure(text='Verificando...', fg=COR['fraco'])
        self.update_idletasks()
        r = atualizacao.verificar_nova_versao(url)
        if r.get('ok'):
            cor = COR['alerta'] if r.get('nova') else COR['sucesso']
            texto = r['mensagem']
            if r.get('notas'):
                texto += '\nNovidades: ' + r['notas']
            self.lbl_att_msg.configure(text=texto, fg=cor)
        else:
            self.lbl_att_msg.configure(text=r.get('mensagem', 'Não foi possível verificar.'), fg=COR['alerta'])

    def restaurar_copia_anterior(self):
        s = self.tv_att.selection()
        if not s:
            self.lbl_att_msg.configure(text='Selecione uma cópia na lista.', fg=COR['alerta'])
            return
        itens = {i['nome']: i for i in atualizacao.backups_pre_migracao()}
        item = itens.get(s[0])
        if not item:
            return
        if not confirmar(
                'Voltar o banco',
                f'Restaurar {item["nome"]}?\n\nO banco atual será substituído por esta cópia feita antes '
                f'da migração (estrutura v{item["de"]} → v{item["para"]}). O estado atual desde então será perdido. '
                'Depois feche o Torqa e abra com o executável da versão anterior.'):
            return
        try:
            atualizacao.restaurar_pre_migracao(self.con, item['caminho'])
        except Exception as ex:
            self.lbl_att_msg.configure(text=f'Não foi possível restaurar: {ex}', fg=COR['erro'])
            return
        self.lbl_att_msg.configure(text='Cópia restaurada. Feche o Torqa e abra com o executável da versão anterior.',
                                   fg=COR['sucesso'])
        aviso('Atualização', 'Cópia anterior restaurada.\n\nFeche o Torqa e abra com o executável da versão '
                             'anterior (guardado pelo suporte como _anterior).')

    # ---------------- suporte ----------------
    def _montar_suporte(self):
        pai = self.aba_suporte
        caixa = tk.Frame(pai, bg=COR['fundo'])
        caixa.pack(fill='both', expand=True, padx=10, pady=10)
        tk.Label(caixa, text='Suporte: enviar diagnóstico', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(14), 'bold')).pack(anchor='w')
        tk.Label(caixa,
                 text='O diagnóstico tem só versões, ambiente do Windows e CONTAGENS (quantos clientes, '
                      'produtos, vendas...). Não inclui nome de cliente, CPF/CNPJ, telefone, endereço, '
                      'nome de produto, preço, nome da loja nem nada digitado por você. Nada é enviado '
                      'automaticamente: salve o arquivo e envie pelo canal que preferir.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), wraplength=860,
                 justify='left').pack(anchor='w', pady=(2, 10))
        linha = tk.Frame(caixa, bg=COR['fundo'])
        linha.pack(fill='x')
        botao(linha, 'Gerar e salvar diagnóstico...', self.salvar_diagnostico, 'primaria').pack(side='left')
        botao(linha, 'Copiar diagnóstico', self.copiar_diagnostico, 'neutro').pack(side='left', padx=6)
        botao(linha, 'Atualizar', self.atualizar_diagnostico, 'neutro').pack(side='left', padx=(0, 6))
        botao(linha, 'Abrir ajuda (F1)', self.app.abrir_ajuda, 'neutro').pack(side='left')
        self.lbl_sup_msg = tk.Label(caixa, text='', bg=COR['fundo'], fg=COR['sucesso'],
                                    font=(FONTE, fs(9)), wraplength=860, justify='left')
        self.lbl_sup_msg.pack(anchor='w', pady=(6, 6))
        self.txt_diag = tk.Text(caixa, font=('Consolas', fs(9)), bg=COR['card'], fg=COR['texto'],
                                relief='solid', bd=1, height=14, padx=12, pady=10, wrap='none',
                                highlightbackground=COR['borda'], highlightthickness=1)
        self.txt_diag.pack(fill='both', expand=True)
        tk.Label(caixa,
                 text='Base de ajuda: docs/AJUDA.md · Acesso remoto: docs/ACESSO-REMOTO.md (o suporte só '
                      'acessa com a sua autorização, pelo programa de acesso remoto que você escolher).',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8)), wraplength=860,
                 justify='left').pack(anchor='w', pady=(8, 0))
        self.atualizar_diagnostico()

    def atualizar_diagnostico(self):
        texto = diagnostico.texto_relatorio(diagnostico.gerar(self.con))
        self.txt_diag.configure(state='normal')
        self.txt_diag.delete('1.0', 'end')
        self.txt_diag.insert('1.0', texto)
        self.txt_diag.configure(state='disabled')
        return texto

    def salvar_diagnostico(self):
        caminho = filedialog.asksaveasfilename(
            title='Salvar diagnóstico', defaultextension='.json',
            initialfile=f'diagnostico_{produto.PRODUTO_NOME.lower()}_{date.today().isoformat()}.json',
            filetypes=[('Diagnóstico Torqa', '*.json'), ('Todos', '*.*')])
        if not caminho:
            return
        try:
            diagnostico.salvar(self.con, caminho)
        except Exception as ex:
            self.lbl_sup_msg.configure(text=f'Não foi possível salvar: {ex}', fg=COR['erro'])
            return
        self.atualizar_diagnostico()
        self.lbl_sup_msg.configure(text=f'Diagnóstico salvo em {caminho} (sem nomes nem dados de clientes).',
                                   fg=COR['sucesso'])
        aviso('Diagnóstico', f'Arquivo salvo em:\n{caminho}\n\nEle não contém nomes, documentos, '
                             'telefones nem valores de clientes.')

    def copiar_diagnostico(self):
        texto = self.atualizar_diagnostico()
        try:
            self.clipboard_clear()
            self.clipboard_append(texto)
            self.lbl_sup_msg.configure(text='Diagnóstico copiado. Cole na mensagem para o suporte.', fg=COR['sucesso'])
        except tk.TclError:
            pass

    def _montar_usuarios(self):
        barra = tk.Frame(self.aba_usuarios, bg=COR['fundo'])
        barra.pack(fill='x', pady=6)
        botao(barra, '+ Novo usuário', self.novo_usuario, 'primaria').pack(side='left')
        botao(barra, 'Redefinir senha', self.redefinir_senha, 'neutro').pack(side='left', padx=4)
        self.tv_usuarios = tabela(self.aba_usuarios, [
            ('nome', 'Nome', 220), ('login', 'Login', 150), ('papel', 'Perfil', 150),
            ('ativo', 'Ativo', 70),
        ], altura=12)
        self.carregar_usuarios()

    def carregar_usuarios(self):
        preencher(self.tv_usuarios, [
            (r['id'], (r['nome'], r['login'], nucleo.PAPEIS.get(r['papel'], r['papel']),
                       'Sim' if r['ativo'] else 'Não'), ())
            for r in self.con.execute('SELECT * FROM usuarios ORDER BY nome')
        ])

    def novo_usuario(self):
        d = Dialogo(self.app, 'Novo usuário', 480, 420)
        f = Formulario(d.corpo, 1)
        f.adicionar('nome', 'Nome', '')
        f.adicionar('login', 'Login', '')
        f.adicionar('senha', 'Senha (mín. 6)', '', mostrar='•')
        caixa = tk.Frame(d.corpo, bg=COR['fundo'])
        caixa.pack(fill='x', pady=3)
        tk.Label(caixa, text='Perfil', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        cbo = ttk.Combobox(caixa, values=[v for v in nucleo.PAPEIS.values()],
                           state='readonly', font=(FONTE, fs(10)))
        cbo.pack(fill='x')
        cbo.set('Atendente')

        def ok():
            v = f.valores()
            papel = next((k for k, n in nucleo.PAPEIS.items() if n == cbo.get()), 'atendente')
            try:
                nucleo.criar_usuario(self.con, v['nome'], v['login'], v['senha'], papel)
            except Exception as ex:
                aviso('Erro', str(ex), 'erro')
                return
            d.fechar()
            self.carregar_usuarios()
        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Criar', ok, 'primaria').pack(side='right')

    def redefinir_senha(self):
        s = self.tv_usuarios.selection()
        if not s:
            aviso('Usuários', 'selecione o usuário', 'alerta')
            return
        d = Dialogo(self.app, 'Nova senha', 420, 220)
        f = Formulario(d.corpo, 1)
        f.adicionar('senha', 'Nova senha', '', mostrar='•')

        def ok():
            try:
                nucleo.exigir('usuarios')
                nucleo.trocar_senha(self.con, s[0], f.valores()['senha'])
            except Exception as ex:
                aviso('Erro', str(ex), 'erro')
                return
            d.fechar()
            aviso('Usuários', 'senha alterada')
        botao(d.rodape, 'Cancelar', d.fechar, 'neutro').pack(side='right', padx=4)
        botao(d.rodape, 'Salvar', ok, 'primaria').pack(side='right')

    def _montar_backup(self):
        self.lbl_bkp = tk.Label(self.aba_backup, text='', bg=COR['fundo'], fg=COR['texto'],
                                font=(FONTE, fs(10)))
        self.lbl_bkp.pack(anchor='w', pady=6)
        self.lbl_protecao = tk.Label(self.aba_backup, text='', bg=COR['fundo'], fg=COR['fraco'],
                                     font=(FONTE, fs(9)), justify='left', wraplength=820)
        self.lbl_protecao.pack(anchor='w', pady=(0, 4))
        b = tk.Frame(self.aba_backup, bg=COR['fundo'])
        b.pack(fill='x')
        botao(b, 'Fazer backup agora', self.fazer_backup, 'primaria').pack(side='left')
        botao(b, 'Escolher pasta externa', self.escolher_externa, 'neutro').pack(side='left', padx=4)
        botao(b, 'Restaurar backup', self.restaurar_backup, 'perigo').pack(side='left')
        botao(b, 'Copiar ID do computador', self.copiar_id, 'neutro').pack(side='left', padx=4)
        self.tv_bkp = tabela(self.aba_backup, [
            ('nome', 'Arquivo', 380), ('quando', 'Data', 150), ('tam', 'Tamanho', 110),
        ], altura=12)
        self.carregar_backup()

    def copiar_id(self):
        st = db.status_banco(caminhos.banco())
        self.clipboard_clear()
        self.clipboard_append(st['maquina'])
        aviso('Proteção do banco',
              f'ID desta máquina copiado: {st["maquina"]}\n\n'
              'Guarde este código. É ele que o suporte usa para abrir o banco '
              'do cliente em um pedido de recuperação.')

    def carregar_backup(self):
        dias = backup.idade_dias(self.con)
        ext = caminhos.pasta_externa()
        self.lbl_bkp.configure(
            text=f'Último backup: {db.config(self.con, "ultimo_backup") or "nunca"}'
                 f'{" · pasta externa: " + ext if ext else " · sem pasta externa"}')
        st = db.status_banco(caminhos.banco())
        if st['criptografado']:
            self.lbl_protecao.configure(
                text=f'Proteção: banco criptografado · ID desta máquina: {st["maquina"]}\n'
                     'Sem esse código e sem este computador, o arquivo não abre em '
                     'nenhum programa. Backups saem com a mesma proteção.',
                fg=COR['sucesso'])
        elif st['cofre']:
            self.lbl_protecao.configure(
                text=f'Proteção: ainda em SQLite comum · ID desta máquina: {st["maquina"]}',
                fg=COR['alerta'])
        else:
            self.lbl_protecao.configure(
                text='Proteção: indisponível nesta instalação (falta o componente '
                     'SQLCipher). O banco fica em SQLite comum.',
                fg=COR['erro'])
        preencher(self.tv_bkp, [
            (b['nome'], (b['nome'], b['quando'].strftime('%d/%m/%Y %H:%M'),
                         f'{b["tamanho"]/1024:.0f} KB'), ())
            for b in backup.listar()
        ])

    def fazer_backup(self):
        try:
            nucleo.exigir('backup')
            caminho = backup.criar(self.con)
            aviso('Backup', f'criado e verificado:\n{caminho}')
        except Exception as e:
            aviso('Erro', str(e), 'erro')
        self.carregar_backup()

    def escolher_externa(self):
        p = filedialog.askdirectory(title='Pasta externa de backup')
        if p:
            caminhos.definir_pasta_externa(p)
            self.carregar_backup()

    def restaurar_backup(self):
        s = self.tv_bkp.selection()
        if not s:
            aviso('Backup', 'selecione um backup', 'alerta')
            return
        if not confirmar('Restaurar', 'Restaurar este backup? O estado atual será substituído.\n'
                                      'O programa deve ser fechado e aberto de novo.'):
            return
        caminho = os.path.join(caminhos.backups(), s[0])
        try:
            nucleo.exigir('backup')
            backup.restaurar(self.con, caminho)
            aviso('Backup', 'restaurado. Feche e abra o programa.')
        except Exception as e:
            aviso('Erro', str(e), 'erro')

    # A Oficina AI foi removida do produto a pedido do dono (versão 2.0.1).
    # As tabelas e a auditoria antigas continuam intactas no banco.

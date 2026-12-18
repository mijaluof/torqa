"""Aba Marketplace: conexão OAuth, vínculo dos anúncios e sincronização."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk

import db
import mercado_livre
from ui_base import (COR, FONTE, Tela, aviso, botao, cartao, confirmar, data_br,
                     preencher, tabela, titulo_tela, fs)


class MarketplaceTela(Tela):
    titulo = 'Marketplace'

    def construir(self):
        self._ocupado = False
        self._fila: queue.Queue = queue.Queue()
        titulo_tela(
            self, 'Marketplace',
            'Venda online com o mesmo estoque do balcão. O sistema só altera anúncios '
            'que você já publicou; nunca cria anúncio novo.',
        )

        barra = tk.Frame(self, bg=COR['fundo'])
        barra.pack(fill='x', pady=(0, 6))
        self.lbl_status = tk.Label(barra, text='', bg=COR['fundo'], fg=COR['fraco'],
                                   font=(FONTE, fs(9)))
        self.lbl_status.pack(side='left')
        self.btn_sync = botao(barra, 'Sincronizar agora', self.sincronizar, 'primaria')
        self.btn_sync.pack(side='right')
        botao(barra, 'Ajuda', self.abrir_ajuda, 'neutro').pack(side='right', padx=6)

        self.abas = ttk.Notebook(self)
        self.abas.pack(fill='both', expand=True)
        self.aba_conexao = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_produtos = tk.Frame(self.abas, bg=COR['fundo'])
        self.aba_pedidos = tk.Frame(self.abas, bg=COR['fundo'])
        self.abas.add(self.aba_conexao, text='Conexão')
        self.abas.add(self.aba_produtos, text='Produtos e anúncios')
        self.abas.add(self.aba_pedidos, text='Pedidos')
        self.abas.bind('<<NotebookTabChanged>>', lambda e: self.carregar())

        self._montar_conexao()
        self._montar_produtos()
        self._montar_pedidos()

        self.log = tk.Text(self, height=5, font=(FONTE, fs(9)), bg=COR['card'],
                           relief='solid', bd=1, wrap='word', padx=8, pady=6,
                           state='disabled')
        self.log.pack(fill='x', pady=(6, 0))
        self.carregar()
        self.after(200, self._processar_fila)

    # ---------------- conexão ----------------
    def _montar_conexao(self):
        caixa = cartao(self.aba_conexao, 'Aplicativo do Mercado Livre')
        caixa.pack(fill='x', padx=12, pady=12)
        grade = tk.Frame(caixa, bg=COR['card'])
        grade.pack(fill='x', padx=16, pady=(0, 12))
        self.e_client = self._campo(grade, 'App ID (client_id)', 0, 0)
        self.e_secret = self._campo(grade, 'Secret Key (fica cifrado no cofre)', 0, 1,
                                    mostrar='•')
        self.e_redirect = self._campo(grade, 'Redirect URI cadastrada no aplicativo', 1, 0)
        botao(grade, 'Salvar aplicativo', self.salvar_app, 'neutro').grid(
            row=1, column=1, sticky='e', pady=8, padx=6)
        tk.Label(
            caixa, bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)), justify='left',
            text='O Secret nunca é exibido de volta. Para trocar, informe outro.',
        ).pack(anchor='w', padx=16, pady=(0, 10))

        caixa2 = cartao(self.aba_conexao, 'Autorizar a conta (uma vez)')
        caixa2.pack(fill='x', padx=12)
        tk.Label(caixa2, text='Gere a URL, autorize no navegador e cole o código de retorno. '
                               'Passo a passo no botão Ajuda.',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left',
                 wraplength=900).pack(anchor='w', padx=16, pady=(0, 6))
        linha = tk.Frame(caixa2, bg=COR['card'])
        linha.pack(fill='x', padx=16)
        self.e_url = tk.Entry(linha, font=(FONTE, fs(9)), relief='solid', bd=1)
        self.e_url.pack(side='left', fill='x', expand=True, ipady=5)
        botao(linha, 'Gerar URL', self.gerar_url, 'neutro').pack(side='left', padx=4)
        botao(linha, 'Copiar', self.copiar_url, 'neutro').pack(side='left')
        linha2 = tk.Frame(caixa2, bg=COR['card'])
        linha2.pack(fill='x', padx=16, pady=10)
        tk.Label(linha2, text='Código ou endereço de retorno', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left')
        self.e_code = tk.Entry(linha2, font=(FONTE, fs(10)), relief='solid', bd=1)
        self.e_code.pack(side='left', fill='x', expand=True, ipady=4, padx=8)
        botao(linha2, 'Conectar', self.conectar, 'primaria').pack(side='left')

        self.lbl_detalhe = tk.Label(self.aba_conexao, bg=COR['fundo'], fg=COR['fraco'],
                                    font=(FONTE, fs(9)), justify='left', wraplength=900)
        self.lbl_detalhe.pack(anchor='w', padx=16, pady=12)

    def abrir_ajuda(self):
        """As instruções longas de autorização ficam aqui, fora da tela principal."""
        d = tk.Toplevel(self.winfo_toplevel())
        d.title('Ajuda · Mercado Livre')
        d.configure(bg=COR['card'])
        d.geometry('760x560')
        d.transient(self.winfo_toplevel())
        d.grab_set()
        texto = (
            'COMO CONECTAR A SUA CONTA DO MERCADO LIVRE\n\n'
            '1) No Mercado Livre DevCenter, crie um aplicativo e copie o App ID (client_id), '
            'o Secret Key e a Redirect URI cadastrada. Cole nos campos da aba Conexão e clique '
            'em “Salvar aplicativo”. O Secret fica guardado cifrado no cofre do Windows e nunca '
            'é mostrado de volta; para trocar, informe outro.\n\n'
            '2) Clique em “Gerar URL” e abra o endereço gerado no navegador logado como '
            'administrador da conta. Autorize o aplicativo.\n\n'
            '3) Na página de retorno, copie a barra de endereços inteira (ela contém '
            '“code=TG-...”) ou só o valor depois de code= e cole no campo “Código ou endereço '
            'de retorno”. Clique em “Conectar”.\n\n'
            '4) Gere a URL e conecte sem fechar o aplicativo: cada URL vale para uma tentativa.\n\n'
            'O QUE O SISTEMA FAZ SOZINHO\n'
            '• A cada 2 minutos ele procura pedidos pagos novos e avisa na tela com som.\n'
            '• Pedido novo baixa o estoque uma única vez e entra como venda do canal Mercado Livre.\n'
            '• Altera somente anúncios que você já publicou e vinculou; nunca cria anúncio novo.\n'
            '• Se o estoque zerar, o anúncio é pausado; quando o estoque volta, é reativado.\n\n'
            'Sem um endereço público (webhook), a checagem a cada 2 minutos é o aviso mais '
            'rápido possível. Nenhuma cobrança é feita por aqui.'
        )
        tk.Label(d, text='Ajuda do Marketplace', bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(16), 'bold')).pack(anchor='w', padx=22, pady=(18, 8))
        txt = tk.Text(d, font=(FONTE, fs(10)), bg=COR['fundo'], fg=COR['texto'], relief='flat',
                      wrap='word', padx=12, pady=10, height=18)
        txt.pack(fill='both', expand=True, padx=22, pady=(0, 10))
        txt.insert('1.0', texto)
        txt.configure(state='disabled')
        botao(d, 'Fechar', d.destroy, 'primaria').pack(anchor='e', padx=22, pady=(0, 16))
        d.bind('<Escape>', lambda e: d.destroy())

    def _campo(self, pai, rotulo, linha, coluna, mostrar=None):
        cel = tk.Frame(pai, bg=COR['card'])
        cel.grid(row=linha, column=coluna, sticky='ew', padx=6, pady=4)
        pai.grid_columnconfigure(coluna, weight=1)
        tk.Label(cel, text=rotulo, bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        e = tk.Entry(cel, font=(FONTE, fs(10)), relief='solid', bd=1)
        if mostrar:
            e.configure(show=mostrar)
        e.pack(fill='x', ipady=4)
        return e

    def salvar_app(self):
        try:
            mercado_livre.salvar_app(
                self.con, self.e_client.get().strip(), self.e_secret.get().strip(),
                self.e_redirect.get().strip(),
            )
        except Exception as erro:
            aviso('Marketplace', str(erro), 'erro')
            return
        self.e_secret.delete(0, 'end')
        self.registrar('Aplicativo salvo. O Secret ficou cifrado no cofre.')
        self.carregar()

    def gerar_url(self):
        try:
            url = mercado_livre.auth_url(self.con)
        except Exception as erro:
            aviso('Marketplace', str(erro), 'erro')
            return
        self.e_url.delete(0, 'end')
        self.e_url.insert(0, url)
        self.registrar('URL gerada. Abra no navegador logado como administrador e conecte '
                       'sem fechar o aplicativo.')

    def copiar_url(self):
        url = self.e_url.get().strip()
        if not url:
            aviso('Marketplace', 'Gere a URL primeiro.', 'alerta')
            return
        self.clipboard_clear()
        self.clipboard_append(url)
        self.registrar('URL copiada.')

    def conectar(self):
        codigo = self.e_code.get().strip()
        if not codigo:
            aviso('Marketplace', 'Cole o código que apareceu depois de "code=" ou a barra '
                                 'de endereços inteira da página de retorno.', 'alerta')
            return
        try:
            dados = mercado_livre.exchange_code(self.con, codigo)
        except Exception as erro:
            aviso('Marketplace', f'Não foi possível conectar.\n\n{erro}', 'erro')
            return
        self.e_code.delete(0, 'end')
        self.registrar(f'Conta conectada (vendedor {dados.get("user_id", "")}).')
        self.carregar()

    # ---------------- produtos ----------------
    def _montar_produtos(self):
        barra = tk.Frame(self.aba_produtos, bg=COR['fundo'])
        barra.pack(fill='x', pady=8)
        tk.Label(barra, text='Anúncio (MLB)', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left')
        self.e_mlb = tk.Entry(barra, font=(FONTE, fs(10)), relief='solid', bd=1, width=18)
        self.e_mlb.pack(side='left', ipady=4, padx=6)
        tk.Label(barra, text='Variação (opcional)', bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(side='left')
        self.e_var = tk.Entry(barra, font=(FONTE, fs(10)), relief='solid', bd=1, width=16)
        self.e_var.pack(side='left', ipady=4, padx=6)
        botao(barra, 'Vincular', self.vincular, 'primaria').pack(side='left', padx=4)
        botao(barra, 'Desvincular', self.desvincular, 'neutro').pack(side='left')
        botao(barra, 'Enviar estoque agora', self.enviar_estoque, 'neutro').pack(
            side='right')
        self.lbl_prod = tk.Label(self.aba_produtos, bg=COR['fundo'], fg=COR['fraco'],
                                 font=(FONTE, fs(8)), anchor='w')
        self.lbl_prod.pack(fill='x', pady=(0, 4))
        self.tv_prod = tabela(self.aba_produtos, [
            ('nome', 'Produto', 300), ('sku', 'SKU', 110), ('saldo', 'Saldo', 70),
            ('mlb', 'Anúncio', 140), ('status', 'Status no ML', 120),
        ], altura=12)
        self.tv_prod.bind('<<TreeviewSelect>>', self._selecionar_produto)

    def _produto_selecionado(self):
        selecao = self.tv_prod.selection()
        if not selecao:
            aviso('Marketplace', 'Selecione um produto na lista.', 'alerta')
            return None
        return selecao[0]

    def _selecionar_produto(self, _=None):
        selecao = self.tv_prod.selection()
        if not selecao:
            return
        linha = self.con.execute(
            'SELECT nome, ml_item_id, ml_variation_id FROM produtos WHERE id=?',
            (selecao[0],),
        ).fetchone()
        if not linha:
            return
        self.e_mlb.delete(0, 'end')
        self.e_mlb.insert(0, linha['ml_item_id'] or '')
        self.e_var.delete(0, 'end')
        self.e_var.insert(0, linha['ml_variation_id'] or '')
        self.lbl_prod.configure(text=f'Selecionado: {linha["nome"]}')

    def vincular(self):
        pid = self._produto_selecionado()
        if not pid:
            return
        try:
            mercado_livre.vincular_produto(self.con, pid, self.e_mlb.get().strip(),
                                           self.e_var.get().strip())
        except Exception as erro:
            aviso('Marketplace', str(erro), 'erro')
            return
        self.registrar('Anúncio vinculado ao produto.')
        self.carregar()

    def desvincular(self):
        pid = self._produto_selecionado()
        if not pid:
            return
        if not confirmar('Marketplace', 'Desvincular este produto do anúncio?\n'
                                        'O anúncio no Mercado Livre não é alterado.'):
            return
        try:
            mercado_livre.desvincular_produto(self.con, pid)
        except Exception as erro:
            aviso('Marketplace', str(erro), 'erro')
            return
        self.registrar('Produto desvinculado.')
        self.carregar()

    def enviar_estoque(self):
        pid = self._produto_selecionado()
        if not pid:
            return

        def tarefa():
            return mercado_livre.push_stock(self.con, pid)

        self._em_thread(tarefa, 'Enviando estoque do produto...')

    # ---------------- pedidos ----------------
    def _montar_pedidos(self):
        botao(self.aba_pedidos, 'Atualizar lista', self.carregar, 'neutro').pack(
            anchor='e', pady=8)
        self.tv_ped = tabela(self.aba_pedidos, [
            ('pedido', 'Pedido ML', 160), ('status', 'Situação', 140),
            ('importado', 'Importado em', 160), ('erro', 'Observação', 380),
        ], altura=12)

    # ---------------- sincronização ----------------
    def sincronizar(self):
        self._em_thread(mercado_livre.sincronizar_em_segundo_plano, 'Sincronizando...')

    def _em_thread(self, funcao, rotulo):
        if self._ocupado:
            aviso('Marketplace', 'Já existe uma sincronização em andamento.', 'alerta')
            return
        self._ocupado = True
        self.btn_sync.configure(state='disabled')
        self.registrar(rotulo)

        def trabalhar():
            self._ultimo_resultado = None
            try:
                resultado = funcao()
                if isinstance(resultado, dict):
                    self._ultimo_resultado = resultado
                    texto = (
                        f"Pedidos: {resultado.get('pedidos', 0)} "
                        f"(importados {resultado.get('importados', 0)}, "
                        f"sem estoque {resultado.get('sem_estoque', 0)}); "
                        f"anúncios atualizados: {resultado.get('estoque', 0)}."
                    )
                    erros = resultado.get('erros') or []
                    if erros:
                        texto += ' Erros: ' + '; '.join(erros)[:400]
                else:
                    texto = 'Conta não conectada.'
            except Exception as erro:
                texto = f'Falha: {erro}'
            self._fila.put(texto)

        threading.Thread(target=trabalhar, daemon=True).start()

    def _processar_fila(self):
        """Entrega na thread da interface o resultado das tarefas de rede."""
        try:
            if not self.winfo_exists():
                return
            while True:
                self._fim(self._fila.get_nowait())
        except queue.Empty:
            pass
        except tk.TclError:
            return
        try:
            self.after(200, self._processar_fila)
        except tk.TclError:
            pass

    def _fim(self, texto):
        self._ocupado = False
        self.btn_sync.configure(state='normal')
        self.registrar(texto)
        self.carregar()
        resultado = getattr(self, '_ultimo_resultado', None)
        self._ultimo_resultado = None
        if resultado and resultado.get('novos_pedidos'):
            try:
                self.app._tratar_resultado_ml(resultado)
            except Exception:
                pass

    # ---------------- utilidades ----------------
    def registrar(self, texto):
        self.log.configure(state='normal')
        self.log.insert('end', f'{data_br(db.agora())}  {texto}\n')
        self.log.see('end')
        self.log.configure(state='disabled')

    def carregar(self):
        s = mercado_livre.status(self.con)
        if s['conectado']:
            estado = f'Conectado (vendedor {s["user_id"] or "?"})'
            cor = COR['sucesso']
        elif s['configurado']:
            estado = 'Aplicativo salvo, conta ainda não autorizada'
            cor = COR['alerta']
        else:
            estado = 'Aplicativo não configurado'
            cor = COR['erro']
        self.lbl_status.configure(text=estado, fg=cor)

        base = (f"Anúncios vinculados: {s['vinculados']} · pausados sem estoque: "
                f"{s['pausados']} · pedidos pendentes: {s['pendentes']}")
        if s['ultima_sync']:
            base += f" · última sincronização: {data_br(s['ultima_sync'])}"
        if s['ultimo_erro']:
            base += f"\nÚltimo erro: {s['ultimo_erro']}"
        self.lbl_detalhe.configure(text=base)

        if not self.e_client.get():
            self.e_client.insert(0, s['client_id'])
        if not self.e_redirect.get():
            self.e_redirect.insert(0, s['redirect_uri'])

        linhas = []
        for p in mercado_livre.produtos_para_mapear(self.con):
            if p['ml_item_id']:
                status = p['ml_status'] or 'não enviado'
            else:
                status = 'sem vínculo'
            linhas.append((p['id'], (p['nome'], p['sku'] or '—', str(p['saldo']),
                                     p['ml_item_id'] or '—', status), ()))
        preencher(self.tv_prod, linhas)

        pedidos = []
        for r in mercado_livre.pedidos_recentes(self.con):
            pedidos.append((r['order_id'], (
                r['order_id'], r['status'],
                data_br(r['importado_em']) if r['importado_em'] else '—',
                r['ultimo_erro'] or '',
            ), ()))
        preencher(self.tv_ped, pedidos)

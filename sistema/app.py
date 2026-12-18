"""Torqa — programa principal.

Execução:
    py app.py            (interface)
    py app.py --demo     (abre com dados de demonstração na primeira execução)
"""

from __future__ import annotations

import os
import queue
import socket
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import backup
import caminhos
import db
import demo
import licenciamento
import marca
import mercado_livre
import notificacoes
import nucleo
import produto
import ui_base
from ui_base import (COR, FONTE, Dialogo, aviso, botao, carregar_imagem, confirmar, fs,
                     imagem_limitada, moeda, preencher, tabela)
from ui_admin import (AuditoriaTela, ConfiguracoesTela, FinanceiroTela,
                      RelatoriosTela, VisaoGeralTela)
from ui_balcao import BalcaoTela
from ui_cadastros import (ClientesTela, EstoqueTela, ProdutosTela, ServicosTela,
                          VeiculosTela)
from ui_compras import ComprasTela
from ui_marketplace import MarketplaceTela
from ui_os import AgendaTela, OrdensTela
from ui_painel import PainelTela
from ui_sobre import AjudaDialogo, SobreDialogo

PRODUTO = produto.PRODUTO_NOME
VERSAO = produto.PRODUTO_VERSAO

# (rota, rótulo, ícone, permissão). O tipo de negócio do cliente esconde itens em marca.MENUS_TIPO.
# Os ícones são da mesma família (Segoe MDL2 Assets, nativa do Windows 10/11), com o
# mesmo tamanho e traço; se ela não existir, entram os sinais de reserva abaixo.
FONTE_ICONES = 'Segoe MDL2 Assets'
ICONES_RESERVA = {
    'visao': '●', 'painel': '▤', 'agenda': '▦', 'os': '▣', 'vendas': '▥',
    'clientes': '◉', 'veiculos': '◫', 'produtos': '▧', 'servicos': '⚒', 'estoque': '▨',
    'compras': '▩', 'financeiro': 'R$', 'relatorios': '◔', 'marketplace': '⇄',
    'auditoria': '✓', 'config': '⚙',
}
MENU = [
    ('OPERAÇÃO', [
        ('visao', 'Visão geral', '\ue80f', None),          # casa
        ('painel', 'Painel', '\ue904', 'ver_financeiro'),  # gráfico de barras
        ('agenda', 'Agenda', '\ue787', 'agenda'),          # calendário
        ('os', 'Ordens de serviço', '\ue9d5', 'os_criar'),  # lista com marcadores
        ('vendas', 'Balcão', '\ue7bf', 'vender'),          # carrinho
    ]),
    ('CADASTROS', [
        ('clientes', 'Clientes', '\ue716', 'cliente_editar'),   # pessoas
        ('veiculos', 'Veículos', '\ue804', 'cliente_editar'),   # carro
        ('produtos', 'Produtos e peças', '\ue7b8', None),       # caixa
        ('servicos', 'Serviços', '\ue90f', 'os_criar'),         # chave de oficina
        ('estoque', 'Estoque', '\ue81e', None),                 # camadas
    ]),
    ('GESTÃO', [
        ('compras', 'Compras', '\ue719', 'compras'),            # sacola
        ('financeiro', 'Financeiro', '\ue825', 'ver_financeiro'),  # banco
        ('relatorios', 'Relatórios', '\ue9f9', 'ver_financeiro'),  # relatório
        ('marketplace', 'Marketplace', '\ue774', 'marketplace'),   # globo
    ]),
    ('SISTEMA', [
        ('auditoria', 'Auditoria', '\ue83d', 'auditoria'),      # escudo
        ('config', 'Configurações', '\ue713', 'config'),        # engrenagem
    ]),
]

TELAS = {
    'visao': VisaoGeralTela, 'painel': PainelTela, 'agenda': AgendaTela, 'os': OrdensTela,
    'vendas': BalcaoTela, 'clientes': ClientesTela, 'veiculos': VeiculosTela,
    'produtos': ProdutosTela, 'servicos': ServicosTela, 'estoque': EstoqueTela,
    'compras': ComprasTela,
    'financeiro': FinanceiroTela, 'relatorios': RelatoriosTela,
    'marketplace': MarketplaceTela, 'auditoria': AuditoriaTela,
    'config': ConfiguracoesTela,
}

DICAS = ('F2 Buscar   ·   Ctrl+N Nova OS   ·   Ctrl+B Nova venda   ·   Ctrl+P Novo produto   ·   '
         'F11 Tela cheia   ·   Alt+← Voltar   ·   F1 Ajuda   ·   Enter confirma / Esc fecha')


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        try:
            self.con = db.abrir(caminhos.banco())
        except Exception as erro:
            messagebox.showerror(
                f'{PRODUTO} — banco protegido',
                f'Não foi possível abrir o banco de dados.\n\n{erro}')
            self.destroy()
            raise SystemExit(1)
        try:
            db.migrar_backups(caminhos.backups())
        except Exception:
            pass
        ui_base.aplicar_marca(self.con)
        self._ler_marca()
        self._configurar_estilo()
        self._licenca = licenciamento.status()
        if licenciamento.bloqueado(self._licenca):
            self._mostrar_bloqueio()
            return
        self._iniciar_apos_licenca()

    # ---------------- marca e licença ----------------
    def _ler_marca(self):
        self.nome_loja = marca.nome_loja(self.con)
        self.tipo_negocio = marca.tipo_negocio(self.con)
        self.logo_cliente = marca.logo_path(self.con)

    def _titulo_janela(self) -> str:
        if self.nome_loja:
            return f'{PRODUTO} · {self.nome_loja}'
        return f'{PRODUTO} — {produto.PRODUTO_SLOGAN}'

    def _mostrar_bloqueio(self):
        from tela_licenca import TelaLicenca
        d = TelaLicenca(self, bloqueado=True, ao_ativar=self._licenca_liberada, info=self._licenca)
        self.wait_window(d)
        if not self.winfo_exists():
            return
        if licenciamento.bloqueado(licenciamento.status()):
            self.destroy()

    def _licenca_liberada(self):
        if not self.winfo_exists():
            return
        if licenciamento.bloqueado(licenciamento.status()):
            self.destroy()
            return
        self._iniciar_apos_licenca()

    def _iniciar_apos_licenca(self):
        if getattr(self, '_ja_iniciou', False):
            return
        self._ja_iniciou = True
        self._licenca = licenciamento.status()
        self._montado = False
        self.title(self._titulo_janela())
        self.configure(bg=COR['fundo'])
        self.tela_atual = None
        self.rota_atual = None
        self.botoes_menu = {}
        self.historico: list[str] = []
        self._grupos_recolhidos: set[str] = set()
        self._autenticar()
        if not self.winfo_exists():
            return
        if nucleo.existe_usuario(self.con) and not nucleo.usuario():
            self.destroy()
            return
        # Recarrega a marca: o assistente de primeiro uso pode ter mudado nome, tipo e cor.
        ui_base.aplicar_marca(self.con)
        self._ler_marca()
        self._configurar_estilo()
        self.title(self._titulo_janela())
        self._montar()
        self._backup_do_dia()
        self._ml_parar = threading.Event()
        self._iniciar_sync_ml()
        self.deiconify()
        self._aplicar_janela()
        self.navegar('visao', registrar=False)
        self._atalhos()
        self.after(700, self._talvez_demo)

    def _aplicar_janela(self):
        """Abre maximizada em telas normais e ocupa o espaço todo em telas pequenas."""
        try:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            self.minsize(min(1000, max(800, sw - 20)), min(620, max(560, sh - 70)))
            if sw >= 1200 and sh >= 700:
                self.state('zoomed')
            else:
                self.geometry(f'{sw - 10}x{sh - 40}+0+0')
        except tk.TclError:
            pass

    # ---------------- estilo ----------------
    def _configurar_estilo(self):
        st = ttk.Style(self)
        try:
            st.theme_use('clam')
        except tk.TclError:
            pass
        altura_linha = max(30, int(round(32 * ui_base.ESCALA_FONTE)))
        st.configure('Treeview', background=COR['card'], fieldbackground=COR['card'],
                     foreground=COR['texto'], rowheight=altura_linha, font=(FONTE, fs(10)),
                     borderwidth=0)
        st.configure('Treeview.Heading', background='#F3F4F6', foreground=COR['texto_suave'],
                     font=(FONTE, fs(9), 'bold'), relief='flat', padding=(8, 8))
        st.map('Treeview', background=[('selected', COR['selecao'])],
               foreground=[('selected', COR['texto'])])
        st.configure('TNotebook', background=COR['fundo'], borderwidth=0, tabmargins=(0, 0, 0, 0))
        st.configure('TNotebook.Tab', font=(FONTE, fs(10), 'bold'), padding=(16, 8),
                     background='#E5E7EB', foreground=COR['texto_suave'], borderwidth=0)
        st.map('TNotebook.Tab', background=[('selected', COR['card'])],
               foreground=[('selected', COR['texto'])], expand=[('selected', (0, 0, 0, 0))])
        st.configure('TCombobox', padding=5)
        st.configure('TCheckbutton', background=COR['fundo'], foreground=COR['texto'])

    # ---------------- login ----------------
    def _autenticar(self):
        if nucleo.existe_usuario(self.con):
            d = LoginDialog(self, self.con)
            self.wait_window(d)
        elif db.config(self.con, 'primeiro_uso_concluido') == '1':
            nucleo.entrar(None)
        else:
            from assistente import AssistentePrimeiroUso
            d = AssistentePrimeiroUso(self, self.con)
            self.wait_window(d)
            if getattr(d, 'parou', False):
                return

    # ---------------- layout ----------------
    def _montar(self):
        for w in list(self.winfo_children()):
            try:
                w.destroy()
            except tk.TclError:
                pass
        self.botoes_menu = {}
        self._grupos_widgets = []
        self._icones_fonte = self._descobrir_fonte_icones()
        self._montar_lateral()
        self.direita = tk.Frame(self, bg=COR['fundo'])
        self.direita.pack(side='left', fill='both', expand=True)
        self._montar_barra()
        self._montar_statusbar()
        self.area = tk.Frame(self.direita, bg=COR['fundo'])
        self.area.pack(fill='both', expand=True, padx=20, pady=(12, 8))
        self.tela_atual = None
        self._montado = True

    def _descobrir_fonte_icones(self) -> str:
        """A família de ícones do Windows deixa todos os ícones do menu com o mesmo traço."""
        try:
            from tkinter import font as tkfont
            if FONTE_ICONES in set(tkfont.families(self)):
                return FONTE_ICONES
        except Exception:
            pass
        return ''

    def _montar_lateral(self):
        self.lateral = tk.Frame(self, bg=COR['lateral'], width=236)
        self.lateral.pack(side='left', fill='y')
        self.lateral.pack_propagate(False)
        marca_box = tk.Frame(self.lateral, bg=COR['lateral'])
        marca_box.pack(fill='x', padx=16, pady=(12, 4))
        # Logo limpo (fundo preto puro, sem a caixa branca) gerado por scripts/gerar_logo_limpo.py.
        logo = carregar_imagem(self, produto.arquivo_marca('torqa_menu.png'))
        if logo is not None:
            lbl = tk.Label(marca_box, image=logo, bg='#000000', bd=0)
            lbl.image = logo
            lbl.pack(anchor='w')
        else:
            tk.Label(marca_box, text=PRODUTO.upper(), bg=COR['lateral'], fg='#FFFFFF',
                     font=(FONTE, fs(20), 'bold')).pack(anchor='w')
        tk.Label(marca_box, text=(self.nome_loja or 'Sua loja aqui')[:30], bg=COR['lateral'],
                 fg='#9CA3AF', font=(FONTE, fs(9), 'bold'), anchor='w').pack(fill='x', pady=(2, 0))

        # O rodapé é reservado primeiro (side=bottom) para nunca ficar cortado
        # quando a janela é maximizada numa tela com área útil menor.
        rodape = tk.Frame(self.lateral, bg=COR['lateral'])
        rodape.pack(side='bottom', fill='x', padx=14, pady=(2, 8))
        u = nucleo.usuario()
        tk.Label(rodape, text=(u['nome'] if u else 'Acesso local'), bg=COR['lateral'],
                 fg='#FFFFFF', font=(FONTE, fs(9), 'bold')).pack(anchor='w')
        tk.Label(rodape, text=nucleo.PAPEIS.get(nucleo.papel(), 'acesso local') if u else '',
                 bg=COR['lateral'], fg='#9CA3AF', font=(FONTE, fs(8))).pack(anchor='w')
        linha = tk.Frame(rodape, bg=COR['lateral'])
        linha.pack(fill='x', pady=(3, 0))
        for texto, cmd in (('Sobre', self.abrir_sobre), ('Ajuda', self.abrir_ajuda),
                           ('Sair', self.sair)):
            tk.Button(linha, text=texto, command=cmd, bg=COR['lateral'], fg='#C7D2E1',
                      activebackground=COR['lateral_hover'], activeforeground='#FFFFFF',
                      relief='flat', font=(FONTE, fs(8)), cursor='hand2', bd=0,
                      padx=4, pady=2, highlightthickness=0).pack(side='left', padx=(0, 6))

        self.menu_area = tk.Frame(self.lateral, bg=COR['lateral'])
        self.menu_area.pack(fill='both', expand=True, padx=8, pady=(0, 0))
        for grupo, itens in MENU:
            visiveis = [it for it in itens
                        if (not it[3] or nucleo.pode(it[3])) and marca.rota_visivel(self.tipo_negocio, it[0])]
            if not visiveis:
                continue
            recolhido = grupo in self._grupos_recolhidos
            cab = tk.Frame(self.menu_area, bg=COR['lateral'], cursor='hand2')
            cab.pack(fill='x', pady=(7, 1))
            if self._icones_fonte:
                lbl_seta = tk.Label(cab, text=('\ue76c' if recolhido else '\ue70d'), bg=COR['lateral'],
                                    fg='#8A94A6', font=(self._icones_fonte, fs(7)), width=2, anchor='center')
                lbl_seta.pack(side='left', padx=(10, 2))
            else:
                lbl_seta = tk.Label(cab, text=('▸' if recolhido else '▾'), bg=COR['lateral'],
                                    fg='#8A94A6', font=(FONTE, fs(8)), width=2, anchor='center')
                lbl_seta.pack(side='left', padx=(10, 2))
            lbl_g = tk.Label(cab, text=grupo, bg=COR['lateral'], fg='#8A94A6',
                             font=(FONTE, fs(7), 'bold'), anchor='w')
            lbl_g.pack(side='left', fill='x', expand=True)
            for w in (cab, lbl_seta, lbl_g):
                w.bind('<Button-1>', lambda e, g=grupo: self._alternar_grupo(g))
            if recolhido:
                continue
            for rota, rotulo, icone, _acao in visiveis:
                self._item_menu(rota, rotulo, icone)

    def _alternar_grupo(self, grupo: str):
        if grupo in self._grupos_recolhidos:
            self._grupos_recolhidos.discard(grupo)
        else:
            self._grupos_recolhidos.add(grupo)
        rota = self.rota_atual
        self._montar()
        if rota:
            self.navegar(rota, registrar=False)

    def _item_menu(self, rota, rotulo, icone):
        linha = tk.Frame(self.menu_area, bg=COR['lateral'], cursor='hand2')
        linha.pack(fill='x', pady=0)
        barra = tk.Frame(linha, bg=COR['lateral'], width=3)
        barra.pack(side='left', fill='y')
        # Mesmo tamanho e mesma família para todos; cinza claro nos demais, laranja no ativo.
        if self._icones_fonte:
            lbl_ic = tk.Label(linha, text=icone, bg=COR['lateral'], fg='#C7D2E1', width=3,
                              font=(self._icones_fonte, fs(13)), anchor='center')
        else:
            lbl_ic = tk.Label(linha, text=ICONES_RESERVA.get(rota, icone), bg=COR['lateral'], fg='#C7D2E1',
                              width=3, font=(FONTE, fs(10)), anchor='center')
        lbl_ic.pack(side='left', pady=4)
        lbl = tk.Label(linha, text=rotulo, bg=COR['lateral'], fg='#D1D5DB',
                       font=(FONTE, fs(10)), anchor='w')
        lbl.pack(side='left', fill='x', expand=True, pady=5, padx=(0, 6))

        def entrar(_=None):
            if self.rota_atual != rota:
                for w in (linha, lbl, lbl_ic):
                    w.configure(bg=COR['lateral_hover'])

        def sair(_=None):
            if self.rota_atual != rota:
                for w in (linha, lbl, lbl_ic):
                    w.configure(bg=COR['lateral'])

        for w in (linha, lbl, lbl_ic):
            w.bind('<Button-1>', lambda e: self.navegar(rota))
            w.bind('<Enter>', entrar)
            w.bind('<Leave>', sair)
        self.botoes_menu[rota] = (linha, barra, lbl_ic, lbl)

    def _marcar_menu(self, rota):
        for r, (linha, barra, lbl_ic, lbl) in self.botoes_menu.items():
            ativo = r == rota
            cor = COR['lateral_hover'] if ativo else COR['lateral']
            for w in (linha, lbl, lbl_ic):
                w.configure(bg=cor)
            lbl.configure(fg='#FFFFFF' if ativo else '#D1D5DB',
                          font=(FONTE, fs(10), 'bold' if ativo else 'normal'))
            lbl_ic.configure(fg=COR['lateral_ativo'] if ativo else '#C7D2E1')
            barra.configure(bg=COR['lateral_ativo'] if ativo else cor)

    def _montar_barra(self):
        barra = tk.Frame(self.direita, bg=COR['card'], height=60,
                         highlightbackground=COR['borda'], highlightthickness=1)
        barra.pack(fill='x')
        barra.pack_propagate(False)
        self.lbl_rota = tk.Label(barra, text='Visão geral', bg=COR['card'], fg=COR['texto'],
                                 font=(FONTE, fs(12), 'bold'))
        self.lbl_rota.pack(side='left', padx=(18, 8))

        busca = tk.Frame(barra, bg=COR['zebra'], highlightbackground=COR['borda'],
                         highlightthickness=1)
        busca.pack(side='left', padx=(10, 0))
        tk.Label(busca, text='⌕', bg=COR['zebra'], fg=COR['fraco'],
                 font=(FONTE, fs(12))).pack(side='left', padx=(8, 0))
        self.entrada_global = tk.Entry(busca, font=(FONTE, fs(10)), relief='flat', width=32,
                                       bg=COR['zebra'], fg=COR['fraco'],
                                       insertbackground=COR['texto'])
        self.entrada_global.pack(side='left', ipady=5, padx=(4, 8))
        self.entrada_global.insert(0, 'Buscar cliente, placa, peça ou OS (F2)')
        self.entrada_global.bind('<FocusIn>', self._limpar_placeholder)
        self.entrada_global.bind('<FocusOut>', self._restaurar_placeholder)
        self.entrada_global.bind('<Return>', lambda e: self.busca_global())

        # lado direito (pack empilha da direita para a esquerda)
        on = self._online()
        self.lbl_online = tk.Label(barra, text=f'● {"Online" if on else "Local"}', bg=COR['card'],
                                   fg=COR['sucesso'] if on else COR['alerta'], font=(FONTE, fs(8)))
        self.lbl_online.pack(side='right', padx=(4, 12))

        sit = self._licenca
        texto_lic = licenciamento.texto_situacao(sit)
        if sit.get('aviso'):
            texto_lic = f'⚠ {sit["aviso"]}  Ativar'
        elif sit.get('situacao') in ('licenca', 'aviso_renovacao'):
            texto_lic = f'Licença ativa · vence {sit.get("vence", "")[8:10]}/{sit.get("vence", "")[5:7]}/{sit.get("vence", "")[:4]}'
        self.lbl_licenca = tk.Label(barra, text=texto_lic, bg=COR['card'],
                                    fg=COR['alerta'] if sit.get('aviso') else COR['fraco'],
                                    font=(FONTE, fs(8)), cursor='hand2')
        self.lbl_licenca.pack(side='right', padx=6)
        self.lbl_licenca.bind('<Button-1>', lambda e: self.abrir_licenca())

        self.btn_novo = tk.Menubutton(barra, text='+ Novo ▾', font=(FONTE, fs(9), 'bold'),
                                      bg=COR['primaria'], fg='#FFFFFF', activebackground=COR['primaria_escura'],
                                      activeforeground='#FFFFFF', relief='flat', bd=0, padx=12,
                                      pady=6, cursor='hand2', highlightthickness=0)
        self.menu_novo = tk.Menu(self.btn_novo, tearoff=0, font=(FONTE, fs(10)))
        self._preencher_menu_novo()
        self.btn_novo.configure(menu=self.menu_novo)
        self.btn_novo.pack(side='right', padx=8)

    def alternar_tela_cheia(self, evento=None):
        """Alterna entre janela maximizada e tela cheia (F11 e Configurações → Aparência)."""
        try:
            cheia = not bool(int(self.attributes('-fullscreen')))
            self.attributes('-fullscreen', cheia)
            try:
                var = getattr(getattr(self, 'tela_atual', None), 'var_tela_cheia', None)
                if var is not None:
                    var.set(1 if cheia else 0)
            except tk.TclError:
                pass
        except tk.TclError:
            pass
        return 'break'

    def _preencher_menu_novo(self):
        self.menu_novo.delete(0, 'end')
        if nucleo.pode('os_criar') and marca.rota_visivel(self.tipo_negocio, 'os'):
            self.menu_novo.add_command(label='Nova OS   (Ctrl+N)', command=self.nova_os)
        if nucleo.pode('vender') and marca.rota_visivel(self.tipo_negocio, 'vendas'):
            self.menu_novo.add_command(label='Nova venda no balcão   (Ctrl+B)', command=self.nova_venda)
        if nucleo.pode('produto_editar'):
            self.menu_novo.add_command(label='Novo produto   (Ctrl+P)', command=self.novo_produto)
        if nucleo.pode('cliente_editar'):
            self.menu_novo.add_command(label='Novo cliente', command=self.novo_cliente)

    def _montar_statusbar(self):
        barra = tk.Frame(self.direita, bg=COR['card'], highlightbackground=COR['borda'],
                         highlightthickness=1)
        barra.pack(fill='x', side='bottom')
        tk.Label(barra, text=DICAS, bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)),
                 anchor='w').pack(side='left', padx=14, pady=5)
        tk.Label(barra, text=f'{PRODUTO} {VERSAO}', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8), 'bold')).pack(side='right', padx=14)

    # ---------------- navegação ----------------
    def navegar(self, rota, registrar=True, **kw):
        if rota not in TELAS:
            return
        if not marca.rota_visivel(self.tipo_negocio, rota):
            rota = 'visao'
        if registrar and self.rota_atual and self.rota_atual != rota:
            self.historico.append(self.rota_atual)
            self.historico = self.historico[-25:]
        if self.tela_atual is not None:
            try:
                self.tela_atual.destroy()
            except tk.TclError:
                pass
        self.rota_atual = rota
        if self.botoes_menu:
            self._marcar_menu(rota)
        titulos = {r: t for grupo, itens in MENU for r, t, _i, _a in itens}
        try:
            self.lbl_rota.configure(text=titulos.get(rota, ''))
        except tk.TclError:
            pass
        try:
            cls = TELAS[rota]
            if rota == 'veiculos' and kw:
                self.tela_atual = cls(self, self.area, **kw)
            else:
                self.tela_atual = cls(self, self.area)
            self.tela_atual.pack(fill='both', expand=True)
        except Exception as e:
            self.tela_atual = tk.Frame(self.area, bg=COR['fundo'])
            self.tela_atual.pack(fill='both', expand=True)
            tk.Label(self.tela_atual, text='Não foi possível abrir esta tela', bg=COR['fundo'],
                     fg=COR['erro'], font=(FONTE, fs(14), 'bold')).pack(pady=20)
            tk.Label(self.tela_atual, text=str(e), bg=COR['fundo'], fg=COR['fraco'],
                     font=(FONTE, fs(9)), wraplength=700).pack()

    def voltar(self):
        if not self.historico:
            return
        rota = self.historico.pop()
        self.navegar(rota, registrar=False)

    def ajustar_fonte(self, passo: int):
        ui_base.ajustar_fonte(passo)
        rota = self.rota_atual or 'visao'
        self._configurar_estilo()
        self._montar()
        self.navegar(rota, registrar=False)

    def atualizar_licenca_na_tela(self):
        self._licenca = licenciamento.status()
        rota = self.rota_atual or 'visao'
        self._montar()
        self.navegar(rota, registrar=False)

    def aplicar_marca_ao_vivo(self):
        """Chamado pelas Configurações depois de salvar empresa, cores, logo ou tipo."""
        ui_base.aplicar_marca(self.con)
        self._ler_marca()
        self._configurar_estilo()
        self.title(self._titulo_janela())
        rota = self.rota_atual or 'visao'
        self.historico = [r for r in self.historico if r in TELAS]
        self._montar()
        self.navegar(rota, registrar=False)

    # ---------------- caminhos curtos ----------------
    def nova_os(self):
        if not (nucleo.pode('os_criar') and marca.rota_visivel(self.tipo_negocio, 'os')):
            return
        self.navegar('os')
        try:
            self.tela_atual.nova()
        except Exception as e:
            aviso(PRODUTO, str(e), 'erro')

    def nova_venda(self):
        if not (nucleo.pode('vender') and marca.rota_visivel(self.tipo_negocio, 'vendas')):
            return
        self.navegar('vendas')
        try:
            if hasattr(self.tela_atual, 'focar_busca'):
                self.tela_atual.focar_busca()
        except Exception:
            pass

    def novo_produto(self):
        if not nucleo.pode('produto_editar'):
            return
        self.navegar('produtos')
        try:
            self.tela_atual.novo()
        except Exception as e:
            aviso(PRODUTO, str(e), 'erro')

    def novo_cliente(self):
        if not nucleo.pode('cliente_editar'):
            return
        self.navegar('clientes')
        try:
            self.tela_atual.novo()
        except Exception as e:
            aviso(PRODUTO, str(e), 'erro')

    def abrir_sobre(self):
        SobreDialogo(self)

    def abrir_ajuda(self):
        AjudaDialogo(self)

    def abrir_licenca(self):
        from tela_licenca import TelaLicenca
        d = TelaLicenca(self, bloqueado=False, ao_ativar=self.atualizar_licenca_na_tela,
                        info=licenciamento.status())
        self.wait_window(d)

    # ---------------- utilidades ----------------
    def _online(self) -> bool:
        try:
            s = socket.create_connection(('8.8.8.8', 53), timeout=0.6)
            s.close()
            return True
        except OSError:
            return False

    def _limpar_placeholder(self, _=None):
        if self.entrada_global.get().startswith('Buscar cliente'):
            self.entrada_global.delete(0, 'end')
            self.entrada_global.configure(fg=COR['texto'])

    def _restaurar_placeholder(self, _=None):
        try:
            if not self.entrada_global.get().strip():
                self.entrada_global.delete(0, 'end')
                self.entrada_global.insert(0, 'Buscar cliente, placa, peça ou OS (F2)')
                self.entrada_global.configure(fg=COR['fraco'])
        except tk.TclError:
            pass

    def busca_global(self):
        termo = self.entrada_global.get().strip()
        if not termo or termo.startswith('Buscar cliente'):
            return
        BuscaGlobal(self, termo)

    def _backup_do_dia(self):
        try:
            if not backup.backup_do_dia_feito(self.con):
                backup.criar(self.con)
        except Exception:
            pass

    def _talvez_demo(self):
        if nucleo.usuario() is None and nucleo.existe_usuario(self.con):
            return
        if db.config(self.con, 'nao_sugerir_demo') == '1':
            return
        try:
            n = self.con.execute('SELECT COUNT(*) AS n FROM produtos').fetchone()['n']
        except Exception:
            return
        if n == 0 and (nucleo.usuario() is not None or not nucleo.existe_usuario(self.con)):
            from ui_base import confirmar as _confirmar, aviso as _aviso
            if _confirmar('Bem-vindo',
                          'O cadastro está vazio. Carregar dados de demonstração?\n'
                          'Eles ficam marcados e podem ser removidos depois em Configurações.'):
                try:
                    demo.carregar(self.con)
                    self.navegar(self.rota_atual or 'visao', registrar=False)
                except Exception as e:
                    _aviso('Demonstração', str(e), 'erro')

    def _atalhos(self):
        self.bind_all('<F1>', lambda e: self.abrir_ajuda())
        self.bind_all('<F2>', lambda e: (self._limpar_placeholder(), self.entrada_global.focus_set()))
        self.bind_all('<F4>', lambda e: self.navegar('vendas'))
        self.bind_all('<F6>', lambda e: self.navegar('os'))
        self.bind_all('<F11>', self.alternar_tela_cheia)
        self.bind_all('<F5>', lambda e: self.navegar(self.rota_atual or 'visao', registrar=False))
        self.bind_all('<Control-n>', lambda e: self.nova_os())
        self.bind_all('<Control-b>', lambda e: self.nova_venda())
        self.bind_all('<Control-p>', lambda e: self.novo_produto())
        self.bind_all('<Alt-Left>', lambda e: self.voltar())
        self.bind_all('<Alt-Key-Left>', lambda e: self.voltar())

    def _iniciar_sync_ml(self):
        """Sincronização do marketplace a cada 2 minutos, em segundo plano."""
        self._fechando = False
        self._ml_after_id = None
        self._ml_eventos = queue.Queue()
        self._verificar_eventos_ml()
        if not nucleo.pode('marketplace'):
            return
        threading.Thread(target=self._laco_sync_ml, daemon=True).start()

    def _laco_sync_ml(self):
        while not self._ml_parar.wait(mercado_livre.INTERVALO_SYNC):
            try:
                resultado = mercado_livre.sincronizar_em_segundo_plano()
                if resultado:
                    self._ml_eventos.put(resultado)
            except Exception:
                pass

    def _verificar_eventos_ml(self):
        if getattr(self, '_fechando', False):
            return
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            while True:
                self._tratar_resultado_ml(self._ml_eventos.get_nowait())
        except queue.Empty:
            pass
        except Exception:
            pass
        try:
            self._ml_after_id = self.after(1500, self._verificar_eventos_ml)
        except tk.TclError:
            pass

    def _tratar_resultado_ml(self, resultado, mostrar=True):
        """Pedido novo do Mercado Livre: avisa na hora e, se ligado, imprime o comprovante."""
        novos = list((resultado or {}).get('novos_pedidos') or [])
        if not novos:
            return
        if db.config(self.con, 'ml_imprimir_pedido') == '1':
            try:
                notificacoes.imprimir_comprovantes_ml(self.con, novos)
            except Exception:
                pass
        if mostrar:
            try:
                if self.winfo_exists():
                    self._aviso_ml = notificacoes.AvisoNovosPedidos(
                        self, novos, ao_abrir=lambda: self.navegar('marketplace'))
            except tk.TclError:
                pass

    def sair(self):
        self._fechando = True
        try:
            self._ml_parar.set()
            if getattr(self, '_ml_after_id', None):
                self.after_cancel(self._ml_after_id)
        except Exception:
            pass
        nucleo.entrar(None)
        self.destroy()


# --------------------------------------------------------------------------
# Diálogos de acesso
# --------------------------------------------------------------------------

def _painel_marca(pai, largura=290, logo_arquivo='torqa_marca_220.png'):
    """Coluna preta com o logotipo Torqa (limpo, sem caixa branca) para login e licença."""
    esq = tk.Frame(pai, bg='#000000', width=largura)
    esq.pack(side='left', fill='y')
    esq.pack_propagate(False)
    logo = carregar_imagem(pai, produto.arquivo_marca(logo_arquivo))
    if logo is not None:
        lbl = tk.Label(esq, image=logo, bg='#000000', bd=0)
        lbl.image = logo
        lbl.pack(anchor='w', padx=20, pady=(32, 10))
    else:
        tk.Label(esq, text=PRODUTO, bg='#000000', fg='#FF6A00',
                 font=(FONTE, fs(26), 'bold')).pack(anchor='w', padx=18, pady=(32, 10))
    tk.Label(esq, text=produto.PRODUTO_SLOGAN, bg='#000000', fg='#D1D5DB',
             font=(FONTE, fs(10))).pack(anchor='w', padx=18)
    tk.Label(esq, text=f'Versão {produto.PRODUTO_VERSAO}', bg='#000000', fg='#6B7280',
             font=(FONTE, fs(8))).pack(side='bottom', anchor='w', padx=18, pady=16)
    return esq


class LoginDialog(tk.Toplevel):
    """Tela de entrada com a marca Torqa e o nome/logo da loja do cliente."""

    def __init__(self, app, con):
        super().__init__(app)
        self.app = app
        self.con = con
        self.title(f'Entrar · {PRODUTO}')
        self.configure(bg=COR['card'])
        self.resizable(False, False)
        self.protocol('WM_DELETE_WINDOW', app.destroy)
        largura, altura = 880, 540
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f'{largura}x{altura}+{max(0, (sw - largura) // 2)}+{max(0, (sh - altura) // 2 - 20)}')
        _painel_marca(self, 300)
        dirr = tk.Frame(self, bg=COR['card'])
        dirr.pack(side='left', fill='both', expand=True, padx=34, pady=26)
        loja = marca.nome_loja(con)
        logo_loja = marca.logo_path(con)
        if logo_loja:
            img = imagem_limitada(self, logo_loja, 200, 70)
            if img is not None:
                lb = tk.Label(dirr, image=img, bg=COR['card'], bd=0)
                lb.image = img
                lb.pack(anchor='w', pady=(0, 6))
        tk.Label(dirr, text=(loja or 'Sua oficina ou autopeças'), bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(17), 'bold'), wraplength=480, justify='left').pack(anchor='w')
        tk.Label(dirr, text='Bem-vindo de volta! Entre com o seu usuário.', bg=COR['card'],
                 fg=COR['fraco'], font=(FONTE, fs(10))).pack(anchor='w', pady=(2, 18))
        tk.Label(dirr, text='Usuário', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.e_login = tk.Entry(dirr, font=(FONTE, fs(11)), relief='solid', bd=1, bg=COR['zebra'],
                                fg=COR['texto'], highlightthickness=1, highlightbackground=COR['borda'],
                                highlightcolor=COR['laranja'])
        self.e_login.pack(fill='x', ipady=6, pady=(2, 10))
        tk.Label(dirr, text='Senha', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.e_senha = tk.Entry(dirr, font=(FONTE, fs(11)), show='•', relief='solid', bd=1,
                                bg=COR['zebra'], fg=COR['texto'], highlightthickness=1,
                                highlightbackground=COR['borda'], highlightcolor=COR['laranja'])
        self.e_senha.pack(fill='x', ipady=6, pady=(2, 4))
        self.e_senha.bind('<Return>', lambda e: self.entrar())
        self.e_login.bind('<Return>', lambda e: self.e_senha.focus_set())
        self.msg = tk.Label(dirr, text='', bg=COR['card'], fg=COR['erro'], font=(FONTE, fs(9)),
                            wraplength=460, justify='left')
        self.msg.pack(anchor='w', pady=(4, 8))
        botao(dirr, 'Entrar', self.entrar, 'primaria').pack(fill='x', ipady=3)
        botao(dirr, 'Sair do programa', app.destroy, 'fantasma').pack(anchor='w', pady=(8, 0))
        tk.Label(dirr, text='Esqueceu a senha? Peça ao dono para redefinir em Configurações → Usuários.',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(side='bottom', anchor='w')
        self.grab_set()
        self.deiconify()
        self.lift()
        self.attributes('-topmost', True)
        self.after(350, lambda: self.attributes('-topmost', False))
        self.after(100, self.e_login.focus_set)
        try:
            self.update_idletasks()
        except tk.TclError:
            pass
        self.focus_force()

    def entrar(self):
        u, msg = nucleo.tentar_login(self.con, self.e_login.get(), self.e_senha.get())
        if not u:
            self.msg.configure(text=msg or 'Login ou senha incorretos.')
            self.e_senha.delete(0, 'end')
            self.e_senha.focus_set()
            return
        nucleo.entrar(u)
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


class BuscaGlobal(Dialogo):
    """Busca única (F2): cliente, placa, peça e OS, com resultado clicável."""

    def __init__(self, app, termo):
        super().__init__(app, f'Busca: {termo}', 860, 600)
        self.termo_busca = termo
        topo = tk.Frame(self.corpo, bg=COR['fundo'])
        topo.pack(fill='x', pady=(0, 8))
        self.busca = tk.Entry(topo, font=(FONTE, fs(12)), relief='solid', bd=1, bg=COR['card'],
                              fg=COR['texto'], highlightthickness=1, highlightbackground=COR['borda'],
                              highlightcolor=COR['laranja'])
        self.busca.insert(0, termo)
        self.busca.pack(side='left', fill='x', expand=True, ipady=6)
        self.busca.bind('<Return>', lambda e: self.pesquisar())
        self.busca.bind('<KeyRelease>', lambda e: self._tecla(e))
        botao(topo, 'Buscar', self.pesquisar, 'primaria').pack(side='left', padx=(8, 0))
        self.tv = tabela(self.corpo, [
            ('tipo', 'Tipo', 110), ('nome', 'Resultado', 480), ('extra', 'Detalhe', 190),
        ], altura=15, vazio='Digite e pressione Enter para buscar.')
        self.tv.bind('<Double-1>', lambda e: self.abrir())
        self.tv.bind('<Return>', lambda e: self.abrir())
        tk.Label(self.corpo, text='Dica: clique em uma linha e pressione Enter ou dê dois cliques para abrir.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w', pady=(6, 0))
        botao(self.rodape, 'Abrir selecionado', self.abrir, 'primaria').pack(side='right', padx=4)
        botao(self.rodape, 'Fechar', self.fechar, 'neutro').pack(side='right')
        self.pesquisar()
        self.after(150, lambda: (self.busca.focus_set(), self.busca.selection_range(0, 'end')))

    def _tecla(self, evento):
        if evento.keysym in ('Up', 'Down', 'Escape', 'Return'):
            return
        self.after(180, self.pesquisar)

    def pesquisar(self):
        termo = self.busca.get().strip()
        self.title(f'Busca: {termo}' if termo else 'Busca')
        linhas = []
        if not termo:
            preencher(self.tv, [], vazio='Digite nome, placa, código ou número da OS.')
            return
        import cadastros
        for c in cadastros.buscar_clientes(self.app.con, termo, 20):
            linhas.append((f'cliente:{c["id"]}', ('Cliente', c['nome'], c['telefone'] or c['documento'] or '—'), ()))
        for v in cadastros.buscar_veiculos(self.app.con, termo, None, 20):
            linhas.append((f'veiculo:{v["id"]}', ('Veículo', f'{v["placa"]} — {v["marca"]} {v["modelo"]}', v['cliente_nome']), ()))
        for p in cadastros.buscar_produtos(self.app.con, termo, 20):
            linhas.append((f'produto:{p["id"]}', ('Peça', f'{p["nome"]} {p["marca"]}'.strip(),
                                                   moeda(int(p['preco_centavos']))), ()))
        try:
            ordens = self.app.con.execute(
                'SELECT o.*, c.nome AS cliente_nome, v.placa FROM ordens o '
                'JOIN clientes c ON c.id=o.cliente_id JOIN veiculos v ON v.id=o.veiculo_id '
                'WHERE CAST(o.numero AS TEXT) LIKE ? OR v.placa LIKE ? OR c.nome LIKE ? '
                'OR o.queixa LIKE ? ORDER BY o.numero DESC LIMIT 20',
                (f'%{termo}%', f'%{termo}%', f'%{termo}%', f'%{termo}%')).fetchall()
        except Exception:
            ordens = []
        import os_modulo
        for o in ordens:
            linhas.append((f'os:{o["id"]}', (f'OS #{o["numero"]}', o['cliente_nome'],
                                              f'{o["placa"]} · {os_modulo.STATUS.get(o["status"], o["status"])}'), ()))
        preencher(self.tv, linhas, vazio=f'Nada encontrado para "{termo}". Tente outro nome, placa ou código.')
        if linhas:
            self.tv.selection_set(linhas[0][0])
            self.tv.focus(linhas[0][0])

    def abrir(self):
        s = self.tv.selection()
        if not s:
            return
        tipo, ident = s[0].split(':', 1)
        self.fechar()
        if tipo == 'cliente':
            self.app.navegar('clientes')
        elif tipo == 'veiculo':
            self.app.navegar('veiculos')
        elif tipo == 'produto':
            self.app.navegar('produtos')
        elif tipo == 'os':
            from ui_os import DetalheOS
            DetalheOS(self.app, ident)


def _dpi_consciente():
    """Evita a janela esticada com área preta em telas com escala de 125%/150%."""
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def main():
    _dpi_consciente()
    app = App()
    app.mainloop()


if __name__ == '__main__':
    main()

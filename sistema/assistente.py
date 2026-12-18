"""Assistente de primeiro uso do Torqa: 5 telas para deixar a loja pronta.

1. Empresa (nome da loja, tipo de negócio, contato, cor de destaque)
2. Usuário dono (ou seguir sem login para avaliar)
3. Importar produtos (CSV/Excel, opcional) e dados de demonstração removíveis
4. Impressora (lista as instaladas no Windows; opcional)
5. Backup (pasta externa opcional e primeiro backup verificado)

Nada é gravado antes de "Concluir". Tudo pode ser mudado depois nas Configurações.
"""

from __future__ import annotations

import json
import os
import tkinter as tk
from tkinter import filedialog, ttk

import backup
import caminhos
import db
import demo
import importacao
import marca
import nucleo
import produto
from ui_base import (COR, FONTE, aviso, botao, carregar_imagem, fs, rotulos_em_grade)


class AssistentePrimeiroUso(tk.Toplevel):
    PASSOS = ('Empresa', 'Acesso do dono', 'Produtos', 'Impressora', 'Backup')

    def __init__(self, app, con):
        super().__init__(app)
        self.app = app
        self.con = con
        self.passo = 0
        self.parou = False
        self.previa = None
        self.arq_produtos = ''
        self.sem_dono = False
        self.dados = {
            'nome': '', 'tipo_negocio': 'ambos', 'telefone': '', 'cor_secundaria': '#FF6A00',
            'dono_nome': '', 'dono_login': '', 'dono_senha': '', 'dono_senha2': '',
            'demo': 0, 'impressora': '', 'pasta_externa': '', 'fazer_backup': 1,
            'ja_tem_produtos': self._conta('produtos'),
        }
        self.title(f'Bem-vindo ao {produto.PRODUTO_NOME}')
        self.configure(bg=COR['card'])
        self._centralizar()
        self.protocol('WM_DELETE_WINDOW', self._sair)
        self._montar_visual()
        self._mostrar()
        self.grab_set()
        self.lift()
        self.attributes('-topmost', True)
        self.after(400, lambda: self.attributes('-topmost', False))
        self.after(120, lambda: self.focus_force())

    def _centralizar(self):
        """Abre o assistente num tamanho confortável, centralizado na tela e já pensado para DPI alto."""
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        try:
            escala = max(1.0, min(1.5, self.winfo_fpixels('1i') / 96.0))
        except Exception:
            escala = 1.0
        largura = int(min(1040 * escala, max(860, sw - 48)))
        altura = int(min(690 * escala, max(600, sh - 150)))
        x = max(0, (sw - largura) // 2)
        y = max(0, (sh - altura) // 2 - 12)
        self.geometry(f'{largura}x{altura}+{x}+{y}')
        self.minsize(min(900, largura), min(600, altura))

    def _conta(self, tabela: str) -> int:
        try:
            return int(self.con.execute(f'SELECT COUNT(*) AS n FROM {tabela}').fetchone()['n'])
        except Exception:
            return 0

    # ---------------- estrutura ----------------
    def _montar_visual(self):
        esq = tk.Frame(self, bg='#000000', width=290)
        esq.pack(side='left', fill='y')
        esq.pack_propagate(False)
        logo = carregar_imagem(self, produto.arquivo_marca('torqa_marca_220.png'))
        if logo is not None:
            lbl = tk.Label(esq, image=logo, bg='#000000', bd=0)
            lbl.image = logo
            lbl.pack(anchor='w', padx=20, pady=(30, 12))
        tk.Label(esq, text='Vamos deixar sua loja\npronta em 5 passos.', bg='#000000',
                 fg='#FFFFFF', font=(FONTE, fs(14), 'bold'), justify='left').pack(anchor='w', padx=22)
        tk.Label(esq, text='Você pode mudar tudo depois\nnas Configurações.', bg='#000000',
                 fg='#9CA3AF', font=(FONTE, fs(9)), justify='left').pack(anchor='w', padx=22, pady=(8, 22))
        self.lbl_passos = []
        for i, nome in enumerate(self.PASSOS):
            linha = tk.Frame(esq, bg='#000000')
            linha.pack(fill='x', padx=16, pady=4)
            num = tk.Label(linha, text=str(i + 1), bg='#262626', fg='#FFFFFF', width=2,
                           font=(FONTE, fs(9), 'bold'))
            num.pack(side='left', ipady=2)
            txt = tk.Label(linha, text=nome, bg='#000000', fg='#9CA3AF', font=(FONTE, fs(10)))
            txt.pack(side='left', padx=10)
            self.lbl_passos.append((num, txt))
        tk.Label(esq, text=f'{produto.PRODUTO_NOME} {produto.PRODUTO_VERSAO}', bg='#000000',
                 fg='#6B7280', font=(FONTE, fs(8))).pack(side='bottom', anchor='w', padx=20, pady=16)

        self.dirr = tk.Frame(self, bg=COR['card'])
        self.dirr.pack(side='left', fill='both', expand=True)
        self._lbls_wrap = []
        cab = tk.Frame(self.dirr, bg=COR['card'])
        cab.pack(fill='x', padx=34, pady=(26, 4))
        self.lbl_titulo = tk.Label(cab, text='', bg=COR['card'], fg=COR['texto'],
                                   font=(FONTE, fs(19), 'bold'))
        self.lbl_titulo.pack(anchor='w')
        self.lbl_dica = tk.Label(cab, text='', bg=COR['card'], fg=COR['fraco'],
                                 font=(FONTE, fs(9)), justify='left', anchor='w')
        self.lbl_dica.pack(anchor='w', fill='x', pady=(4, 0))
        self._registrar_wrap(self.lbl_dica)
        self.corpo = tk.Frame(self.dirr, bg=COR['card'])
        self.corpo.pack(fill='both', expand=True, padx=34, pady=10)
        self.lbl_erro = tk.Label(self.dirr, text='', bg=COR['card'], fg=COR['erro'],
                                 font=(FONTE, fs(9)), justify='left', anchor='w')
        self.lbl_erro.pack(anchor='w', fill='x', padx=34)
        self._registrar_wrap(self.lbl_erro)
        rod = tk.Frame(self.dirr, bg=COR['card'])
        rod.pack(fill='x', padx=34, pady=(8, 22))
        self.lbl_conta = tk.Label(rod, text='', bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)))
        self.lbl_conta.pack(side='left')
        self.btn_avancar = botao(rod, 'Avançar →', self.avancar, 'primaria')
        self.btn_avancar.pack(side='right')
        self.btn_voltar = botao(rod, '← Voltar', self.voltar, 'neutro')
        self.btn_voltar.pack(side='right', padx=6)
        self.dirr.bind('<Configure>', self._ajustar_wraps, add='+')
        self.after_idle(lambda: self._ajustar_wraps_width(self.dirr.winfo_width()))

    def _registrar_wrap(self, lbl):
        """Mantém o rótulo dentro da largura disponível, mesmo com letra maior (A−/A+)."""
        if lbl not in self._lbls_wrap:
            self._lbls_wrap.append(lbl)
        self._ajustar_wraps_width(self.dirr.winfo_width())
        return lbl

    def _ajustar_wraps_width(self, largura):
        try:
            largura = int(largura)
        except (TypeError, ValueError):
            largura = 0
        limite = max(240, (largura - 68) if largura > 1 else 640)
        vivos = []
        for lbl in self._lbls_wrap:
            try:
                lbl.configure(wraplength=limite)
                vivos.append(lbl)
            except tk.TclError:
                pass
        self._lbls_wrap = vivos

    def _ajustar_wraps(self, evento):
        self._ajustar_wraps_width(evento.width)

    def _limpar(self):
        for w in self.corpo.winfo_children():
            w.destroy()
        self.lbl_erro.configure(text='')
        self._lbls_wrap = [self.lbl_dica, self.lbl_erro]
        self._rotulos_grade = []

    def _campo(self, pai, rotulo, chave, valor='', mostrar=None, linha=0, coluna=0, largura=24):
        cel = tk.Frame(pai, bg=COR['card'])
        cel.grid(row=linha, column=coluna, sticky='ew', padx=(0, 12), pady=6)
        lbl = tk.Label(cel, text=rotulo, bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)),
                       justify='left', anchor='w')
        lbl.pack(anchor='w', fill='x')
        self._rotulos_grade.append(lbl)
        e = tk.Entry(cel, font=(FONTE, fs(11)), width=largura, relief='solid', bd=1,
                     bg=COR['card'], fg=COR['texto'], highlightthickness=1,
                     highlightbackground=COR['borda'], highlightcolor=COR['laranja'])
        if mostrar:
            e.configure(show=mostrar)
        e.insert(0, str(self.dados.get(chave, valor)))
        e.pack(fill='x', ipady=5, pady=(2, 0))
        setattr(self, 'e_' + chave, e)
        return e

    def _mostrar(self):
        self._limpar()
        i = self.passo
        for n, (num, txt) in enumerate(self.lbl_passos):
            ativo = n == i
            feito = n < i
            num.configure(bg=(COR['laranja'] if ativo else ('#FFFFFF' if feito else '#262626')),
                          fg=('#111827' if ativo else ('#111827' if feito else '#9CA3AF')))
            txt.configure(fg=('#FFFFFF' if ativo else ('#D1D5DB' if feito else '#6B7280')),
                          font=(FONTE, fs(10), 'bold' if ativo else 'normal'))
        self.lbl_conta.configure(text=f'Passo {i + 1} de {len(self.PASSOS)}')
        self.btn_voltar.configure(state='normal' if i > 0 else 'disabled')
        self.btn_avancar.configure(text='Concluir e começar' if i == len(self.PASSOS) - 1 else 'Avançar →')
        self.lbl_titulo.configure(text=('Bem-vindo! ' if i == 0 else '') + self.PASSOS[i])
        getattr(self, f'_tela_{i + 1}')()
        self.btn_avancar.focus_set()

    # ---------------- tela 1: empresa ----------------
    def _tela_1(self):
        self.lbl_dica.configure(text='Estes dados aparecem no cabeçalho e nos impressos. '
                                      'O logotipo e as cores podem ser trocados depois.')
        grade = tk.Frame(self.corpo, bg=COR['card'])
        grade.pack(fill='x')
        grade.columnconfigure(0, weight=1, uniform='campos')
        grade.columnconfigure(1, weight=1, uniform='campos')
        self._campo(grade, 'Nome da loja', 'nome', '', linha=0, coluna=0)
        caixa = tk.Frame(grade, bg=COR['card'])
        caixa.grid(row=0, column=1, sticky='ew', padx=(0, 12), pady=6)
        lbl_tipo = tk.Label(caixa, text='Tipo de negócio', bg=COR['card'], fg=COR['fraco'],
                            font=(FONTE, fs(8)), justify='left', anchor='w')
        lbl_tipo.pack(anchor='w', fill='x')
        self._rotulos_grade.append(lbl_tipo)
        self.cbo_tipo = ttk.Combobox(caixa, values=list(marca.TIPOS_NEGOCIO.values()), state='readonly',
                                     font=(FONTE, fs(10)))
        self.cbo_tipo.set(marca.TIPOS_NEGOCIO[self.dados['tipo_negocio']])
        self.cbo_tipo.pack(fill='x', pady=(2, 0), ipady=3)
        self._campo(grade, 'Telefone / WhatsApp (opcional)', 'telefone', '', linha=1, coluna=0)
        self._campo(grade, 'Cor de destaque (ex.: #FF6A00)', 'cor_secundaria', '#FF6A00', linha=1, coluna=1)
        rotulos_em_grade(grade, 2, self._rotulos_grade)
        dica = tk.Label(self.corpo, text='Dica: escolha "Autopeças e balcão" se a loja só vende peças; '
                                          'os menus de oficina ficam escondidos. Dá para mudar depois.',
                        bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left', anchor='w')
        dica.pack(anchor='w', fill='x', pady=(16, 0))
        self._registrar_wrap(dica)

    # ---------------- tela 2: dono ----------------
    def _tela_2(self):
        self.lbl_dica.configure(text='O usuário do dono tem acesso total. Cada pessoa deve ter o próprio login.')
        self._txt_sem_dono = tk.Label(self.corpo, text='', bg=COR['card'], fg=COR['sucesso'],
                                      font=(FONTE, fs(9)), justify='left', anchor='w')
        self._registrar_wrap(self._txt_sem_dono)
        if self.sem_dono:
            self._txt_sem_dono.configure(text='Você escolheu seguir sem login por enquanto. '
                                               'Crie o usuário do dono depois em Configurações → Usuários.')
            self._txt_sem_dono.pack(anchor='w', fill='x', pady=(0, 8))
        grade = tk.Frame(self.corpo, bg=COR['card'])
        grade.pack(fill='x')
        grade.columnconfigure(0, weight=1, uniform='campos')
        grade.columnconfigure(1, weight=1, uniform='campos')
        self._campo(grade, 'Seu nome *', 'dono_nome', '', linha=0, coluna=0)
        self._campo(grade, 'Login *', 'dono_login', '', linha=0, coluna=1)
        self._campo(grade, 'Senha (mínimo 6 caracteres) *', 'dono_senha', '', mostrar='•', linha=1, coluna=0)
        self._campo(grade, 'Repita a senha *', 'dono_senha2', '', mostrar='•', linha=1, coluna=1)
        rotulos_em_grade(grade, 2, self._rotulos_grade)
        botao(self.corpo, 'Prefiro usar sem login por enquanto', self._alternar_sem_dono, 'fantasma').pack(
            anchor='w', pady=(16, 0))
        aviso_login = tk.Label(self.corpo, text='Sem login, qualquer pessoa que abrir o computador usa o sistema '
                                                 'como dono. Recomendado apenas para avaliar.',
                               bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)), justify='left', anchor='w')
        aviso_login.pack(anchor='w', fill='x', pady=(4, 0))
        self._registrar_wrap(aviso_login)

    def _alternar_sem_dono(self):
        self.sem_dono = not self.sem_dono
        self.dados['dono_nome'] = self.e_dono_nome.get()
        self.dados['dono_login'] = self.e_dono_login.get()
        self._mostrar()

    # ---------------- tela 3: produtos ----------------
    def _tela_3(self):
        self.lbl_dica.configure(text='Traga sua planilha de produtos (CSV ou Excel) ou pule e cadastre depois.')
        if self.dados['ja_tem_produtos']:
            tk.Label(self.corpo, text=f'Esta loja já tem {self.dados["ja_tem_produtos"]} produto(s) cadastrado(s). '
                                      'Importar é opcional.', bg=COR['card'], fg=COR['sucesso'],
                     font=(FONTE, fs(10))).pack(anchor='w', pady=(0, 8))
        linha = tk.Frame(self.corpo, bg=COR['card'])
        linha.pack(fill='x', pady=(2, 6))
        botao(linha, 'Escolher planilha (CSV ou Excel)...', self._escolher_planilha, 'neutro').pack(side='left')
        self.lbl_planilha = tk.Label(self.corpo, text='', bg=COR['card'], fg=COR['texto'],
                                     font=(FONTE, fs(9)), justify='left', anchor='w')
        self.lbl_planilha.pack(anchor='w', fill='x', pady=(2, 8))
        self._registrar_wrap(self.lbl_planilha)
        self._atualizar_previa_label()
        dica_imp = tk.Label(self.corpo, text='A importação mostra uma prévia: só as linhas novas entram, duplicadas '
                                              'e inválidas ficam de fora. O modelo de planilha está em docs/IMPORTACAO.md.',
                            bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)), justify='left', anchor='w')
        dica_imp.pack(anchor='w', fill='x', pady=(0, 14))
        self._registrar_wrap(dica_imp)
        caixa = tk.Frame(self.corpo, bg=COR['primaria_suave'], highlightbackground=COR['borda'], highlightthickness=1)
        caixa.pack(fill='x')
        tk.Label(caixa, text='Dados de demonstração (opcional)', bg=COR['primaria_suave'], fg=COR['texto'],
                 font=(FONTE, fs(10), 'bold')).pack(anchor='w', padx=14, pady=(12, 0))
        desc_demo = tk.Label(caixa, text='Carrega 3 clientes, 8 peças e uma OS de exemplo para conhecer o sistema. '
                                          'Tudo fica marcado e pode ser removido depois em Configurações → Demonstração.',
                             bg=COR['primaria_suave'], fg=COR['texto_suave'], font=(FONTE, fs(9)),
                             justify='left', anchor='w')
        desc_demo.pack(anchor='w', fill='x', padx=14, pady=(2, 6))
        caixa.bind('<Configure>', lambda e, l=desc_demo: self._wrap_caixa(l, e.width - 32), add='+')
        self.var_demo = tk.IntVar(value=int(self.dados.get('demo', 0)))
        tk.Checkbutton(caixa, text='Carregar dados de demonstração', variable=self.var_demo,
                       bg=COR['primaria_suave'], fg=COR['texto'], activebackground=COR['primaria_suave'],
                       font=(FONTE, fs(9)), cursor='hand2').pack(anchor='w', padx=12, pady=(0, 12))

    @staticmethod
    def _wrap_caixa(lbl, largura):
        try:
            if int(largura) >= 60:
                lbl.configure(wraplength=int(largura))
        except (tk.TclError, TypeError, ValueError):
            pass

    def _atualizar_previa_label(self):
        if self.previa is None:
            self.lbl_planilha.configure(
                text=('Nenhuma planilha escolhida: você pode importar depois em Produtos e peças → Importar planilha.'
                      if not self.arq_produtos else self.arq_produtos))
            return
        p = self.previa
        self.lbl_planilha.configure(
            text=f'{os.path.basename(self.arq_produtos)}: {p["novos"]} novo(s), {p["duplicados"]} duplicado(s), '
                 f'{p["invalidos"]} inválido(s). Só os novos entram.')

    def _escolher_planilha(self):
        caminho = filedialog.askopenfilename(
            title='Importar produtos', filetypes=[('Planilhas', '*.csv *.xlsx *.xlsm'), ('Todos', '*.*')])
        if not caminho:
            return
        try:
            self.previa = importacao.prever(self.con, caminho)
            self.arq_produtos = caminho
            self.lbl_erro.configure(text='')
        except Exception as e:
            self.previa = None
            self.arq_produtos = ''
            self.lbl_erro.configure(text=f'Não consegui ler a planilha: {e}')
        self._atualizar_previa_label()

    # ---------------- tela 4: impressora ----------------
    def _tela_4(self):
        self.lbl_dica.configure(text='Escolha a impressora padrão para imprimir OS, orçamentos e etiquetas em A4. '
                                      'Se não houver impressora, o sistema oferece salvar PDF.')
        impressoras = []
        try:
            import impressao_nativa
            impressoras = list(impressao_nativa.impressoras())
        except Exception:
            impressoras = []
        self._impressoras = impressoras
        tk.Label(self.corpo, text='Impressora padrão', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        self.cbo_impressora = ttk.Combobox(self.corpo, values=['(decidir na hora de imprimir)'] + impressoras,
                                           state='readonly', font=(FONTE, fs(10)), width=52)
        self.cbo_impressora.set(self.dados.get('impressora') or '(decidir na hora de imprimir)')
        self.cbo_impressora.pack(anchor='w', pady=(2, 10), ipady=3)
        if impressoras:
            tk.Label(self.corpo, text=f'{len(impressoras)} impressora(s) encontrada(s) neste computador.',
                     bg=COR['card'], fg=COR['sucesso'], font=(FONTE, fs(9))).pack(anchor='w')
        else:
            sem_imp = tk.Label(self.corpo, text='Nenhuma impressora instalada foi encontrada. Você pode pular esta '
                                                 'etapa e imprimir em PDF (ou instalar a impressora no Windows depois).',
                               bg=COR['card'], fg=COR['alerta'], font=(FONTE, fs(9)), justify='left', anchor='w')
            sem_imp.pack(anchor='w', fill='x')
            self._registrar_wrap(sem_imp)
        tk.Label(self.corpo, text='Você pode trocar nas Configurações ou escolher outra na hora de imprimir.',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w', pady=(12, 0))

    # ---------------- tela 5: backup ----------------
    def _tela_5(self):
        self.lbl_dica.configure(text='O backup protege clientes, OS, estoque e financeiro. '
                                      'O banco já sai criptografado e cada cópia é verificada.')
        tk.Label(self.corpo, text='Pasta desta cópia:', bg=COR['card'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
        lbl_backups = tk.Label(self.corpo, text=caminhos.backups(), bg=COR['card'], fg=COR['texto'],
                               font=(FONTE, fs(9)), justify='left', anchor='w')
        lbl_backups.pack(anchor='w', fill='x', pady=(0, 10))
        self._registrar_wrap(lbl_backups)
        tk.Label(self.corpo, text='Pasta externa (opcional: pen drive, HD externo ou nuvem sincronizada):',
                 bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8))).pack(anchor='w')
        linha = tk.Frame(self.corpo, bg=COR['card'])
        linha.pack(fill='x', pady=(2, 10))
        self.lbl_pasta = tk.Label(linha, text=self.dados.get('pasta_externa') or '(nenhuma pasta externa escolhida)',
                                  bg=COR['card'], fg=COR['texto'], font=(FONTE, fs(9)),
                                  justify='left', anchor='w')
        self.lbl_pasta.pack(side='left', fill='x', expand=True)
        linha.bind('<Configure>', lambda e, l=self.lbl_pasta: self._wrap_caixa(l, e.width - 170), add='+')
        botao(linha, 'Escolher pasta...', self._escolher_pasta, 'neutro').pack(side='right', padx=(8, 0))
        self.var_backup = tk.IntVar(value=int(self.dados.get('fazer_backup', 1)))
        tk.Checkbutton(self.corpo, text='Fazer o primeiro backup agora (recomendado)', variable=self.var_backup,
                       bg=COR['card'], fg=COR['texto'], activebackground=COR['card'],
                       font=(FONTE, fs(10)), cursor='hand2').pack(anchor='w', pady=(4, 10))
        lic = tk.Label(self.corpo, text=f'Licença: teste gratuito de {7} dias. Ative depois em Configurações → Licença. '
                                         'Nenhuma cobrança será feita neste computador.',
                       bg=COR['card'], fg=COR['fraco'], font=(FONTE, fs(8)), justify='left', anchor='w')
        lic.pack(anchor='w', fill='x')
        self._registrar_wrap(lic)

    def _escolher_pasta(self):
        p = filedialog.askdirectory(title='Pasta externa de backup')
        if p:
            self.dados['pasta_externa'] = p
            self.lbl_pasta.configure(text=p)

    # ---------------- navegação e validações ----------------
    def _coletar(self):
        i = self.passo
        if i == 0:
            self.dados['nome'] = self.e_nome.get().strip()
            self.dados['telefone'] = self.e_telefone.get().strip()
            self.dados['cor_secundaria'] = self.e_cor_secundaria.get().strip() or '#FF6A00'
            escolhido = self.cbo_tipo.get()
            self.dados['tipo_negocio'] = next(
                (k for k, v in marca.TIPOS_NEGOCIO.items() if v == escolhido), 'ambos')
        elif i == 1:
            self.dados['dono_nome'] = self.e_dono_nome.get().strip()
            self.dados['dono_login'] = self.e_dono_login.get().strip()
            self.dados['dono_senha'] = self.e_dono_senha.get()
            self.dados['dono_senha2'] = self.e_dono_senha2.get()
        elif i == 2:
            self.dados['demo'] = int(self.var_demo.get())
        elif i == 3:
            escolhido = self.cbo_impressora.get()
            self.dados['impressora'] = '' if escolhido.startswith('(') else escolhido
        elif i == 4:
            self.dados['fazer_backup'] = int(self.var_backup.get())

    def _validar(self) -> bool:
        i = self.passo
        self.lbl_erro.configure(text='')
        if i == 0:
            nome = self.e_nome.get().strip()
            if len(nome) > 120:
                self.lbl_erro.configure(text='O nome da loja pode ter no máximo 120 caracteres.')
                return False
            cor = self.e_cor_secundaria.get().strip() or '#FF6A00'
            if marca.normalizar_cor(cor, '') == '':
                self.lbl_erro.configure(text='Cor inválida. Use o formato #FF6A00.')
                return False
        elif i == 1 and not self.sem_dono:
            nome, login = self.e_dono_nome.get().strip(), self.e_dono_login.get().strip()
            senha, senha2 = self.e_dono_senha.get(), self.e_dono_senha2.get()
            if not nome or not login or not senha:
                self.lbl_erro.configure(text='Preencha nome, login e senha do dono (ou escolha usar sem login).')
                return False
            if senha != senha2:
                self.lbl_erro.configure(text='As senhas não conferem.')
                return False
            if len(senha) < 6:
                self.lbl_erro.configure(text='A senha deve ter pelo menos 6 caracteres.')
                return False
            if self.con.execute('SELECT 1 FROM usuarios WHERE login=? COLLATE NOCASE', (login,)).fetchone():
                self.lbl_erro.configure(text='Este login já existe. Escolha outro.')
                return False
        return True

    def voltar(self):
        if self.passo == 0:
            return
        self._coletar()
        self.passo -= 1
        self._mostrar()

    def avancar(self):
        if not self._validar():
            return
        self._coletar()
        if self.passo < len(self.PASSOS) - 1:
            self.passo += 1
            self._mostrar()
            return
        self._concluir()

    def _concluir(self):
        d = self.dados
        try:
            # 1) empresa / marca
            marca.salvar_empresa(self.con, {
                'nome': d['nome'], 'tipo_negocio': d['tipo_negocio'], 'telefone': d['telefone'],
                'cor_secundaria': d['cor_secundaria'], 'cor_primaria': '#111827',
            })
            # 2) usuário dono
            dono = None
            if not self.sem_dono:
                nucleo.criar_usuario(self.con, d['dono_nome'], d['dono_login'],
                                     d['dono_senha'], 'dono')
                dono = nucleo.autenticar(self.con, d['dono_login'], d['dono_senha'])
            # 3) importação de produtos e demonstração
            if self.previa is not None:
                importacao.importar(self.con, self.previa['linhas'])
            if d['demo']:
                ja_tem_demo = False
                try:
                    ja_tem_demo = self.con.execute('SELECT COUNT(*) n FROM demo_ids').fetchone()['n'] > 0
                except Exception:
                    ja_tem_demo = False
                if not ja_tem_demo:
                    demo.carregar(self.con)
            # 4) impressora preferida
            if d['impressora']:
                try:
                    with open(os.path.join(caminhos.dados(), 'impressao.json'), 'w', encoding='utf-8') as f:
                        json.dump({'impressora': d['impressora']}, f)
                except OSError:
                    pass
            # 5) backup
            if d['pasta_externa'] and os.path.isdir(d['pasta_externa']):
                caminhos.definir_pasta_externa(d['pasta_externa'])
            if d['fazer_backup']:
                try:
                    backup.criar(self.con, rotulo='primeiro_uso')
                except Exception:
                    pass
            db.definir_config(self.con, 'primeiro_uso_concluido', '1')
            nucleo.entrar(dono)
        except Exception as e:
            self.lbl_erro.configure(text=f'Não foi possível concluir: {e}')
            return
        self.parou = False
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()

    def _sair(self):
        self.parou = True
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        try:
            self.app.destroy()
        except Exception:
            pass


# nome antigo mantido para quem já importava
PrimeiroAcesso = AssistentePrimeiroUso

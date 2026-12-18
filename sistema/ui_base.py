"""Base visual do Torqa: paleta, tipografia, componentes e utilitários de tela.

Tudo o que é cor, fonte e tamanho de fonte nasce aqui. A cor de destaque pode
ser trocada pelo cliente nas Configurações: `aplicar_marca(con)` recalcula a
paleta a partir da tabela `empresa`. O tamanho de letra é ajustável em tempo de
execução por `ESCALA_FONTE` (botões A− / A+ na barra superior).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

# Paleta Torqa: preto, laranja #FF6A00 e branco, com cinza claro de fundo.
COR = {
    'fundo': '#F3F4F6',
    'card': '#FFFFFF',
    'lateral': '#000000',
    'lateral_hover': '#1C1C1E',
    'lateral_ativo': '#FF6A00',
    'texto': '#111827',
    'texto_suave': '#374151',
    'fraco': '#6B7280',
    'borda': '#E5E7EB',
    'primaria': '#C2410C',
    'primaria_escura': '#9A3412',
    'primaria_suave': '#FFF1E6',
    'primaria_clara': '#FFE4CC',
    'laranja': '#FF6A00',
    'sucesso': '#15803D',
    'sucesso_suave': '#E8F7EE',
    'alerta': '#B45309',
    'alerta_suave': '#FEF3C7',
    'erro': '#B91C1C',
    'erro_suave': '#FEE2E2',
    'branco': '#FFFFFF',
    'zebra': '#F9FAFB',
    'selecao': '#FFEDD5',
    'hover': '#EEF0F3',
    'campo': '#FFFFFF',
}

FONTE = 'Segoe UI'
ESCALA_FONTE = 1.0
TAMANHOS = {
    'titulo': 18, 'subtitulo': 13, 'secao': 11, 'corpo': 10, 'botao': 9, 'pequeno': 8,
}


def fs(tamanho) -> int:
    """Tamanho de fonte já ajustado pela acessibilidade (A− / A+)."""
    try:
        return max(8, int(round(float(tamanho) * ESCALA_FONTE)))
    except (TypeError, ValueError):
        return 10


def ajustar_fonte(passo: int) -> float:
    """Aumenta ou diminui o tamanho de todas as fontes; devolve a escala nova."""
    global ESCALA_FONTE
    ESCALA_FONTE = round(min(1.5, max(0.85, ESCALA_FONTE + passo * 0.08)), 3)
    return ESCALA_FONTE


# ---------------- cores da marca do cliente ----------------

def _hex_rgb(cor: str) -> tuple[int, int, int]:
    s = cor.strip().lstrip('#')
    if len(s) == 3:
        s = ''.join(c * 2 for c in s)
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _rgb_hex(rgb) -> str:
    return '#%02X%02X%02X' % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def misturar(cor1: str, cor2: str, quanto: float) -> str:
    """Mistura duas cores: quanto=0 devolve cor1; quanto=1 devolve cor2."""
    a, b = _hex_rgb(cor1), _hex_rgb(cor2)
    return _rgb_hex(tuple(a[i] + (b[i] - a[i]) * quanto for i in range(3)))


def _luminancia(cor: str) -> float:
    def canal(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = _hex_rgb(cor)
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def contraste(cor1: str, cor2: str) -> float:
    l1, l2 = _luminancia(cor1), _luminancia(cor2)
    maior, menor = max(l1, l2), min(l1, l2)
    return (maior + 0.05) / (menor + 0.05)


def cor_legivel_sobre(fundo: str) -> str:
    """Escolhe preto ou branco para o texto ficar legível sobre `fundo`."""
    return '#111827' if contraste(fundo, '#111827') >= contraste(fundo, '#FFFFFF') else '#FFFFFF'


def _cor_para_texto_branco(destaque: str) -> str:
    """Escurece o destaque até dar contraste confortável (4,5:1) com texto branco."""
    cor = destaque
    for _ in range(24):
        if contraste(cor, '#FFFFFF') >= 4.5:
            break
        cor = misturar(cor, '#000000', 0.08)
    return cor


def aplicar_marca(con=None) -> dict:
    """Recalcula a paleta a partir da marca do cliente guardada em `empresa`."""
    destaque = '#FF6A00'
    primaria_cliente = '#111827'
    if con is not None:
        try:
            from marca import cores
            c = cores(con)
            destaque, primaria_cliente = c['destaque'], c['primaria']
        except Exception:
            pass
    COR['laranja'] = destaque
    COR['primaria'] = _cor_para_texto_branco(destaque)
    COR['primaria_escura'] = misturar(COR['primaria'], '#000000', 0.18)
    COR['primaria_suave'] = misturar(destaque, '#FFFFFF', 0.90)
    COR['primaria_clara'] = misturar(destaque, '#FFFFFF', 0.78)
    COR['selecao'] = misturar(destaque, '#FFFFFF', 0.84)
    COR['lateral_ativo'] = destaque
    if contraste(primaria_cliente, '#FFFFFF') >= 4.5:
        COR['texto'] = primaria_cliente if contraste(primaria_cliente, '#FFFFFF') >= 12 else '#111827'
    return dict(COR)


def moeda(centavos: int) -> str:
    return f'R$ {centavos / 100:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def data_br(iso: str) -> str:
    if not iso:
        return ''
    try:
        return f'{iso[8:10]}/{iso[5:7]}/{iso[0:4]}' + (f' {iso[11:16]}' if len(iso) > 10 else '')
    except Exception:
        return iso


def carregar_imagem(janela, caminho: str):
    """Carrega PNG/GIF para tk.PhotoImage; devolve None se não der."""
    try:
        import os
        if caminho and os.path.exists(caminho):
            return tk.PhotoImage(master=janela, file=caminho)
    except Exception:
        pass
    return None


def imagem_limitada(janela, caminho: str, largura_max=240, altura_max=90):
    """Carrega uma imagem e reduz por inteiro (subsample) para caber no espaço."""
    img = carregar_imagem(janela, caminho)
    if img is None:
        return None
    try:
        k = max(1, -(-img.width() // largura_max), -(-img.height() // altura_max))
        if k > 1:
            img = img.subsample(k, k)
    except Exception:
        pass
    return img


class Tela(tk.Frame):
    titulo = ''

    def __init__(self, app, pai):
        super().__init__(pai, bg=COR['fundo'])
        self.app = app
        self.con = app.con
        self.construir()

    def construir(self):
        raise NotImplementedError

    def ao_mostrar(self):
        pass


def _passar_mouse(botao_, normal, hover):
    cor_texto = botao_.cget('fg')

    def entrar(_=None):
        if str(botao_.cget('state')) != 'disabled':
            botao_.configure(bg=hover)

    def sair(_=None):
        if str(botao_.cget('state')) != 'disabled':
            botao_.configure(bg=normal)

    botao_.bind('<Enter>', entrar, add='+')
    botao_.bind('<Leave>', sair, add='+')


def botao(pai, texto, comando, tipo='primaria', largura=None):
    cores = {
        'primaria': (COR['primaria'], '#FFFFFF', COR['primaria_escura']),
        'neutro': (COR['hover'], COR['texto'], COR['borda']),
        'perigo': (COR['erro'], '#FFFFFF', '#991B1B'),
        'sucesso': (COR['sucesso'], '#FFFFFF', '#166534'),
        'fantasma': (COR['card'], COR['texto'], COR['hover']),
        'destaque': (COR['laranja'], cor_legivel_sobre(COR['laranja']), COR['primaria']),
    }
    fundo, frente, ativo = cores.get(tipo, cores['primaria'])
    b = tk.Button(
        pai, text=texto, command=comando, bg=fundo, fg=frente,
        activebackground=ativo, activeforeground=frente, relief='flat',
        font=(FONTE, fs(9), 'bold'), cursor='hand2', padx=13, pady=7,
        bd=0, highlightthickness=1, highlightbackground=fundo,
        highlightcolor=COR['texto'], disabledforeground='#9CA3AF',
    )
    b._tipo_botao = tipo
    b._cor_normal = fundo
    b._cor_hover = ativo
    if tipo in ('primaria', 'perigo', 'sucesso'):
        # realce visível quando o botão recebe foco pelo Tab
        b.configure(highlightthickness=1, highlightbackground=COR['texto'])
    _passar_mouse(b, fundo, ativo)
    if largura:
        b.configure(width=largura)
    return b


def _quebrar_rotulo(lbl, largura):
    """Ajusta a quebra de linha do rótulo para a largura disponível (evita corte)."""
    try:
        largura = int(largura)
        if largura >= 40:
            lbl.configure(wraplength=largura)
    except (tk.TclError, ValueError):
        pass


def rotulos_em_grade(grade, colunas: int, rotulos: list, margem: int = 20) -> None:
    """Reajusta os rótulos de uma grade de campos para caberem em cada coluna.

    Quando a janela é estreita ou a fonte aumenta (A−/A+), o texto quebra em
    duas linhas em vez de ser cortado na borda.
    """
    colunas = max(1, int(colunas))

    def ajustar(evento):
        largura = int(evento.width)
        if largura <= 1:
            return
        largura_col = max(60, int(largura / colunas) - margem)
        for lbl in list(rotulos):
            try:
                _quebrar_rotulo(lbl, largura_col)
            except tk.TclError:
                pass

    grade.bind('<Configure>', ajustar, add='+')


def menu_acoes(pai, itens, texto='Mais ações ▾'):
    """Botão discreto que guarda as ações secundárias num menu suspenso."""
    mb = tk.Menubutton(
        pai, text=texto, font=(FONTE, fs(9), 'bold'), bg=COR['hover'], fg=COR['texto'],
        activebackground=COR['borda'], activeforeground=COR['texto'], relief='flat', bd=0,
        padx=12, pady=7, cursor='hand2', highlightthickness=0,
    )
    m = tk.Menu(mb, tearoff=0, font=(FONTE, fs(10)))
    for item in itens:
        if item is None or item == '-':
            m.add_separator()
        else:
            rotulo, cmd = item[0], item[1]
            m.add_command(label=rotulo, command=cmd)
    mb.configure(menu=m)
    mb._menu = m
    return mb


def campo(pai, rotulo, valor='', largura=28, mostrar=None):
    caixa = tk.Frame(pai, bg=pai['bg'])
    caixa.pack(fill='x', pady=3)
    lbl = tk.Label(caixa, text=rotulo, bg=pai['bg'], fg=COR['fraco'],
                   font=(FONTE, fs(8)))
    lbl.pack(anchor='w')
    caixa.bind('<Configure>', lambda e, l=lbl: _quebrar_rotulo(l, e.width - 4), add='+')
    e = tk.Entry(
        caixa, font=(FONTE, fs(10)), bg=COR['card'], fg=COR['texto'], relief='solid',
        bd=1, highlightthickness=1, highlightbackground=COR['borda'],
        highlightcolor=COR['laranja'], insertbackground=COR['texto'],
    )
    if mostrar:
        e.configure(show=mostrar)
    e.insert(0, '' if valor is None else str(valor))
    e.pack(fill='x', ipady=4)
    return e


def cartao(pai, titulo=None, altura=None):
    f = tk.Frame(pai, bg=COR['card'], highlightbackground=COR['borda'],
                 highlightthickness=1, bd=0)
    if altura:
        f.configure(height=altura)
    if titulo:
        tk.Label(f, text=titulo, bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(11), 'bold')).pack(anchor='w', padx=16, pady=(14, 4))
    return f


def tabela(pai, colunas: list[tuple[str, str, int]], altura=12, selecao='browse',
           vazio='Nada por aqui ainda.'):
    """colunas = [(id, título, largura)]. Já vem com linhas zebradas e aviso de vazio."""
    moldura = tk.Frame(pai, bg=COR['card'], highlightbackground=COR['borda'],
                       highlightthickness=1)
    tv = ttk.Treeview(
        moldura, columns=[c[0] for c in colunas], show='headings',
        height=altura, selectmode=selecao,
    )
    for cid, titulo, largura in colunas:
        tv.heading(cid, text=titulo, anchor='w')
        tv.column(cid, width=largura, anchor='w', stretch=True, minwidth=45)
    sb = ttk.Scrollbar(moldura, orient='vertical', command=tv.yview)
    tv.configure(yscrollcommand=sb.set)
    tv.pack(side='left', fill='both', expand=True)
    sb.pack(side='right', fill='y')
    moldura.pack(fill='both', expand=True)
    try:
        tv.tag_configure('par', background=COR['card'])
        tv.tag_configure('impar', background=COR['zebra'])
    except tk.TclError:
        pass
    lbl = tk.Label(moldura, text=vazio, bg=COR['card'], fg=COR['fraco'],
                   font=(FONTE, fs(10)))
    tv._label_vazio = lbl
    tv._texto_vazio = vazio
    lbl.place(x=0, y=40, relwidth=1.0)
    lbl.lift()
    tv._moldura = moldura
    return tv


def preencher(tv: ttk.Treeview, linhas, vazio: str | None = None):
    linhas = list(linhas)
    tv.delete(*tv.get_children())
    for i, (iid, valores, tags) in enumerate(linhas):
        tags2 = tuple(tags or ()) + ('par' if i % 2 == 0 else 'impar',)
        tv.insert('', 'end', iid=iid, values=valores, tags=tags2)
    lbl = getattr(tv, '_label_vazio', None)
    if lbl is not None:
        try:
            if linhas:
                lbl.place_forget()
            else:
                if vazio:
                    tv._texto_vazio = vazio
                largura = max(220, int(tv.winfo_width()) - 48)
                lbl.configure(text=getattr(tv, '_texto_vazio', 'Nada por aqui ainda.'),
                              wraplength=largura, justify='center')
                lbl.place(x=0, y=46, relwidth=1.0)
                lbl.lift()

                def _reajustar_vazio(l=lbl, t=tv):
                    try:
                        if l.winfo_exists() and l.winfo_ismapped():
                            l.configure(wraplength=max(220, int(t.winfo_width()) - 48))
                    except tk.TclError:
                        pass

                lbl.after(120, _reajustar_vazio)
        except tk.TclError:
            pass


def titulo_tela(pai, texto, subtitulo=''):
    caixa = tk.Frame(pai, bg=COR['fundo'])
    caixa.pack(fill='x', pady=(0, 12))
    tk.Label(caixa, text=texto, bg=COR['fundo'], fg=COR['texto'],
             font=(FONTE, fs(18), 'bold')).pack(anchor='w')
    if subtitulo:
        tk.Label(caixa, text=subtitulo, bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(9))).pack(anchor='w')
    return caixa


class Dialogo(tk.Toplevel):
    def __init__(self, app, titulo, largura=560, altura=520):
        super().__init__(app)
        self.app = app
        self.title(titulo)
        self.configure(bg=COR['fundo'])
        self.geometry(f'{largura}x{altura}')
        self.minsize(min(420, largura), min(320, altura))
        if app.winfo_viewable():
            self.transient(app)
        self.grab_set()
        self.corpo = tk.Frame(self, bg=COR['fundo'])
        self.corpo.pack(fill='both', expand=True, padx=18, pady=14)
        self.rodape = tk.Frame(self, bg=COR['fundo'])
        self.rodape.pack(fill='x', padx=18, pady=(0, 14))
        self.resultado = None
        self.bind('<Escape>', lambda e: self.destroy())
        self.bind('<Return>', self._enter)
        self.lbl_dica = tk.Label(self.rodape, text='Enter confirma · Esc fecha', bg=COR['fundo'],
                                 fg=COR['fraco'], font=(FONTE, fs(8)))
        self.lbl_dica.pack(side='left')
        self.deiconify()
        self.lift()
        self.attributes('-topmost', True)
        self.after(400, lambda: self._sem_topo())
        self.after(120, self._focar_primeiro)
        self.focus_force()

    def _sem_topo(self):
        try:
            self.attributes('-topmost', False)
        except tk.TclError:
            pass

    def _focar_primeiro(self):
        try:
            def procurar(w):
                for f in w.winfo_children():
                    if isinstance(f, tk.Entry):
                        return f
                    achado = procurar(f)
                    if achado is not None:
                        return achado
                return None
            e = procurar(self.corpo)
            if e is not None and str(e.cget('state')) != 'disabled':
                e.focus_set()
                try:
                    e.selection_range(0, 'end')
                except tk.TclError:
                    pass
        except tk.TclError:
            pass

    def _enter(self, evento=None):
        foco = self.focus_get()
        if isinstance(foco, tk.Text):
            return None
        try:
            def procurar(w):
                for f in w.winfo_children():
                    if isinstance(f, tk.Button) and getattr(f, '_tipo_botao', '') == 'primaria':
                        if str(f.cget('state')) != 'disabled':
                            return f
                    achado = procurar(f)
                    if achado is not None:
                        return achado
                return None
            b = procurar(self)
            if b is not None:
                b.invoke()
        except tk.TclError:
            pass
        return 'break'

    def fechar(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


class Formulario:
    """Formulário com rótulo, campo, marcação de obrigatório e erro ao lado do campo."""

    def __init__(self, pai, colunas=1):
        self.pai = pai
        self.frame = tk.Frame(pai, bg=COR['fundo'])
        self.frame.pack(fill='both', expand=True)
        self.grade = tk.Frame(self.frame, bg=COR['fundo'])
        self.grade.pack(fill='x')
        self.campos: dict[str, tk.Entry] = {}
        self.erros: dict[str, tk.Label] = {}
        self._celulas: dict[str, tk.Frame] = {}
        self._rotulos: list[tk.Label] = []
        self.colunas = colunas
        self.linha = 0
        self.coluna = 0
        for c in range(colunas):
            self.grade.columnconfigure(c, weight=1)
        # Rótulos longos quebram em linha em vez de serem cortados em janela estreita ou letra maior.
        self.grade.bind('<Configure>', self._ajustar_rotulos, add='+')

    def _largura_rotulo(self) -> int:
        try:
            largura = int(self.grade.winfo_width())
        except tk.TclError:
            largura = 0
        if largura <= 1:
            return 300
        return max(60, int(largura / max(1, self.colunas)) - 20)

    def _ajustar_rotulos(self, evento=None):
        largura = self._largura_rotulo() if evento is None else max(
            60, int(evento.width / max(1, self.colunas)) - 20)
        for lbl in list(self._rotulos):
            try:
                lbl.configure(wraplength=largura)
            except tk.TclError:
                pass
        for lbl in list(self.erros.values()):
            try:
                lbl.configure(wraplength=largura)
            except tk.TclError:
                pass

    def registrar_rotulo(self, lbl: tk.Label) -> tk.Label:
        """Inclui um rótulo criado à mão no ajuste automático de quebra de linha."""
        self._rotulos.append(lbl)
        try:
            lbl.configure(wraplength=self._largura_rotulo(), justify='left')
        except tk.TclError:
            pass
        return lbl

    def adicionar(self, chave, rotulo, valor='', largura=26, mostrar=None, dica=''):
        cel = tk.Frame(self.grade, bg=COR['fundo'])
        cel.grid(row=self.linha, column=self.coluna, sticky='new', padx=4, pady=2)
        lbl = tk.Label(cel, text=rotulo, bg=COR['fundo'], fg=COR['fraco'],
                       font=(FONTE, fs(8)))
        lbl.pack(anchor='w')
        self._rotulos.append(lbl)
        e = tk.Entry(cel, font=(FONTE, fs(10)), bg=COR['card'], fg=COR['texto'],
                     relief='solid', bd=1, highlightthickness=1,
                     highlightbackground=COR['borda'], highlightcolor=COR['laranja'])
        if mostrar:
            e.configure(show=mostrar)
        e.insert(0, '' if valor is None else str(valor))
        e.pack(fill='x', ipady=4)
        e.bind('<KeyRelease>', lambda ev, k=chave: self._limpar_erro(k), add='+')
        if dica:
            dlbl = tk.Label(cel, text=dica, bg=COR['fundo'], fg=COR['fraco'],
                            font=(FONTE, fs(8)), justify='left')
            dlbl.pack(anchor='w')
            self._rotulos.append(dlbl)
        self.campos[chave] = e
        self._celulas[chave] = cel
        self.coluna += 1
        if self.coluna >= self.colunas:
            self.coluna = 0
            self.linha += 1
        return e

    def marcar_obrigatorio(self, *chaves):
        """Acrescenta * no rótulo e destaca os campos obrigatórios."""
        return chaves

    def _limpar_erro(self, chave):
        lbl = self.erros.pop(chave, None)
        if lbl is not None:
            lbl.destroy()
        e = self.campos.get(chave)
        if e is not None:
            e.configure(highlightbackground=COR['borda'], highlightcolor=COR['laranja'])

    def limpar_erros(self):
        for chave in list(self.erros):
            self._limpar_erro(chave)

    def erro(self, chave, mensagem):
        """Mostra o erro embaixo do campo, em vermelho, e foca nele."""
        self._limpar_erro(chave)
        cel = self._celulas.get(chave)
        if cel is None:
            return
        lbl = tk.Label(cel, text=mensagem, bg=COR['fundo'], fg=COR['erro'],
                       font=(FONTE, fs(8)), anchor='w', justify='left',
                       wraplength=self._largura_rotulo())
        lbl.pack(anchor='w', fill='x')
        self.erros[chave] = lbl
        e = self.campos.get(chave)
        if e is not None:
            e.configure(highlightbackground=COR['erro'], highlightcolor=COR['erro'])
            e.focus_set()

    def valores(self) -> dict:
        return {k: v.get() for k, v in self.campos.items()}


def aviso(titulo, texto, tipo='info'):
    if tipo == 'erro':
        messagebox.showerror(titulo, texto)
    elif tipo == 'alerta':
        messagebox.showwarning(titulo, texto)
    else:
        messagebox.showinfo(titulo, texto)


def confirmar(titulo, texto) -> bool:
    return messagebox.askyesno(titulo, texto)


def rotulo_secao(pai, texto, dica=''):
    """Cabeçalho de seção usado dentro de formulários."""
    caixa = tk.Frame(pai, bg=COR['fundo'])
    tk.Label(caixa, text=texto, bg=COR['fundo'], fg=COR['texto'],
             font=(FONTE, fs(11), 'bold')).pack(anchor='w')
    if dica:
        tk.Label(caixa, text=dica, bg=COR['fundo'], fg=COR['fraco'],
                 font=(FONTE, fs(8))).pack(anchor='w')
    return caixa

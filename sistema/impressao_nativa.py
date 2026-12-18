"""Impressão nativa no Windows: manda o documento direto para a impressora.

Não passa pelo navegador e não depende de driver de PDF: o programa desenha a
OS/orçamento e as etiquetas na impressora escolhida usando o GDI do Windows.
Assim a impressão funciona igual em impressora matricial, jato de tinta ou laser.

Se o pywin32 não estiver disponível (por exemplo em teste fora do Windows), as
funções avisam e o programa cai no modo HTML.
"""

from __future__ import annotations

import os
import tempfile
import ctypes

import win32con
import win32gui
import win32print
import win32ui

COR_TEXTO = (22, 35, 58)
COR_FRACO = (74, 90, 112)
COR_LINHA = (203, 213, 225)
COR_CLARA = (238, 242, 247)
COR_FUNDO = (248, 250, 252)
COR_AZUL = (37, 99, 235)
COR_RED = (180, 35, 24)
COR_LARANJA = (255, 106, 0)

FONTE = 'Segoe UI'


def _rgb_hex(cor: str) -> tuple[int, int, int]:
    s = (cor or '').strip().lstrip('#')
    if len(s) != 6:
        return (17, 24, 39)
    try:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except ValueError:
        return (17, 24, 39)


def _cores_marca(e: dict) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """(cor de destaque para traços, cor legível para texto) da marca do cliente."""
    try:
        import marca
        destaque = marca.normalizar_cor(e.get('cor_secundaria') or e.get('cor_destaque'),
                                        marca.COR_DESTAQUE_PADRAO)
        legivel = marca.cor_legivel(destaque, '#FFFFFF')
    except Exception:
        destaque, legivel = '#FF6A00', '#C2410C'
    return _rgb_hex(destaque), _rgb_hex(legivel)


def rgb(t):
    """COLORREF no formato do Windows (BGR)."""
    r, g, b = t
    return r | (g << 8) | (b << 16)


def impressoras() -> list[str]:
    """Impressoras instaladas, sem os drivers virtuais de fax."""
    nomes = []
    for p in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL |
                                     win32print.PRINTER_ENUM_CONNECTIONS):
        nome = p[2]
        if 'fax' in nome.lower():
            continue
        nomes.append(nome)
    return nomes


def impressora_padrao() -> str:
    try:
        return win32print.GetDefaultPrinter()
    except win32print.error:
        return ''


# ----------------------------------------------------------------- layout

class Folha:
    """Desenha na página e cuida da quebra automática."""

    def __init__(self, dc, titulo: str, continuacao: str = ''):
        self.dc = dc
        self.titulo = titulo
        self.continuacao = continuacao
        self.dpix = dc.GetDeviceCaps(win32con.LOGPIXELSX)
        self.dpiy = dc.GetDeviceCaps(win32con.LOGPIXELSY)
        self.largura = dc.GetDeviceCaps(win32con.HORZRES)
        self.altura = dc.GetDeviceCaps(win32con.VERTRES)
        self.esq = self.mm(13)
        self.dir = self.largura - self.mm(13)
        self.topo = self.mm(13)
        self.base = self.altura - self.mm(16)
        self.y = self.topo
        self.pagina = 0
        self.emitido = ''
        self._fontes = {}
        self._caneta = None
        self.rodape_loja = ''
        dc.SetBkMode(win32con.TRANSPARENT)
        dc.SetTextColor(rgb(COR_TEXTO))

    # -- unidades e fontes

    def mm(self, valor) -> int:
        return int(round(valor * self.dpiy / 25.4))

    def fonte(self, pt, negrito=False, italico=False, nome=None):
        chave = (round(pt, 1), negrito, italico, nome or FONTE)
        f = self._fontes.get(chave)
        if f is None:
            f = win32ui.CreateFont({
                'name': nome or FONTE,
                'height': -int(round(pt * self.dpiy / 72)),
                'weight': 700 if negrito else 400,
                'italic': italico,
                'charset': win32con.DEFAULT_CHARSET,
            })
            self._fontes[chave] = f
        return f

    def usar(self, f):
        self.dc.SelectObject(f)

    def altura_texto(self, f) -> int:
        self.usar(f)
        return self.dc.GetTextExtent('Ágj')[1]

    def largura_texto(self, texto, f) -> int:
        self.usar(f)
        return self.dc.GetTextExtent(texto)[0]

    def quebrar(self, texto, largura, f) -> list[str]:
        self.usar(f)
        linhas = []
        for paragrafo in str(texto if texto is not None else '').split('\n'):
            atual = ''
            for palavra in paragrafo.split(' '):
                teste = palavra if not atual else atual + ' ' + palavra
                if not atual or self.largura_texto(teste, f) <= largura:
                    atual = teste
                else:
                    linhas.append(atual)
                    atual = palavra
            linhas.append(atual)
        return linhas

    # -- primitivas

    def texto(self, x, y, texto, f, cor=COR_TEXTO):
        self.usar(f)
        self.dc.SetTextColor(rgb(cor))
        self.dc.TextOut(int(x), int(y), str(texto))

    def texto_direita(self, direita, y, texto, f, cor=COR_TEXTO):
        self.texto(direita - self.largura_texto(texto, f), y, texto, f, cor)

    def texto_centro(self, centro, y, texto, f, cor=COR_TEXTO):
        self.texto(centro - self.largura_texto(texto, f) / 2, y, texto, f, cor)

    def retangulo(self, esq, topo, dir_, base, cor=COR_CLARA):
        self.dc.FillSolidRect((int(esq), int(topo), int(dir_), int(base)), rgb(cor))

    def linha(self, x1, y1, x2, y2, cor=COR_LINHA, espessura_mm=0.15):
        caneta = win32ui.CreatePen(win32con.PS_SOLID, max(1, self.mm(espessura_mm)),
                                   rgb(cor))
        antiga = self.dc.SelectObject(caneta)
        self.dc.MoveTo(int(x1), int(y1))
        self.dc.LineTo(int(x2), int(y2))
        self.dc.SelectObject(antiga)
        self._caneta = caneta

    def linha_pontilhada(self, esq, topo, dir_, base, cor=COR_LINHA):
        caneta = win32ui.CreatePen(win32con.PS_DOT, 1, rgb(cor))
        antiga = self.dc.SelectObject(caneta)
        self.dc.MoveTo(int(esq), int(topo))
        self.dc.LineTo(int(dir_), int(topo))
        self.dc.LineTo(int(dir_), int(base))
        self.dc.LineTo(int(esq), int(base))
        self.dc.LineTo(int(esq), int(topo))
        self.dc.SelectObject(antiga)
        self._caneta = caneta

    # -- páginas

    def abrir(self):
        self.dc.StartPage()
        self.pagina += 1
        self.y = self.topo
        if self.pagina > 1 and self.continuacao:
            f = self.fonte(9, True)
            self.texto(self.esq, self.y, self.continuacao, f, COR_FRACO)
            self.y += self.altura_texto(f) + self.mm(2)
            self.linha(self.esq, self.y, self.dir, self.y)
            self.y += self.mm(5)

    def fechar(self):
        f = self.fonte(7.5)
        y = self.altura - self.mm(9)
        self.linha(self.esq, y - self.mm(2), self.dir, y - self.mm(2), COR_LINHA, 0.2)
        esquerda = f'Emitido em {self.emitido}'
        if self.rodape_loja:
            esquerda = f'{self.rodape_loja}  ·  Emitido em {self.emitido}'
        if esquerda:
            for parte in self.quebrar(esquerda, (self.dir - self.esq) * 0.72, f)[:1]:
                self.texto(self.esq, y, parte, f, (120, 130, 145))
        self.texto_direita(self.dir, y, f'Página {self.pagina} · {self.titulo}', f,
                           (120, 130, 145))
        self.dc.EndPage()

    def caber(self, altura) -> bool:
        """Reserva espaço; abre página nova quando não cabe."""
        if self.y + altura > self.base:
            self.fechar()
            self.abrir()
            return False
        return True

    def espaco(self, mm):
        self.y += self.mm(mm)


# ------------------------------------------------------------- documento

def _secao(f: Folha, titulo: str):
    fa = f.fonte(7.8, True)
    f.caber(f.altura_texto(fa) + f.mm(4))
    f.texto(f.esq, f.y, titulo.upper(), fa, (105, 122, 147))
    f.y += f.altura_texto(fa) + f.mm(1.6)


def _bloco_texto(f: Folha, texto: str, pt=9.5, fundo=True):
    fb = f.fonte(pt)
    largura = f.dir - f.esq - f.mm(4)
    linhas = f.quebrar(texto, largura, fb)
    lh = f.altura_texto(fb) * 1.35
    altura = len(linhas) * lh + f.mm(5)
    f.caber(altura)
    topo = f.y
    if fundo:
        f.retangulo(f.esq, topo, f.dir, topo + altura, COR_FUNDO)
    y = topo + f.mm(2.5)
    for linha in linhas:
        f.texto(f.esq + f.mm(2), y, linha, fb)
        y += lh
    f.y = topo + altura + f.mm(4)


def _duas_colunas(f: Folha, esquerda: tuple, direita: tuple):
    """Cada lado é (título, [(texto, pt, negrito, cor)])."""
    ft = f.fonte(7.8, True)
    largura = (f.dir - f.esq - f.mm(8)) / 2
    x2 = f.esq + largura + f.mm(8)
    alturas = []
    for titulo, linhas in (esquerda, direita):
        total = f.altura_texto(ft) + f.mm(1.5)
        for texto, pt, negrito, _ in linhas:
            fb = f.fonte(pt, negrito)
            total += len(f.quebrar(texto, largura, fb)) * f.altura_texto(fb) * 1.3
        alturas.append(total)
    f.caber(max(alturas) + f.mm(4))
    for x, (titulo, linhas) in ((f.esq, esquerda), (x2, direita)):
        y = f.y
        f.texto(x, y, titulo.upper(), ft, (105, 122, 147))
        y += f.altura_texto(ft) + f.mm(1.5)
        for texto, pt, negrito, cor in linhas:
            if not str(texto).strip():
                continue
            fb = f.fonte(pt, negrito)
            lh = f.altura_texto(fb) * 1.3
            for linha in f.quebrar(texto, largura, fb):
                f.texto(x, y, linha, fb, cor)
                y += lh
    f.y += max(alturas) + f.mm(4)


def _tabela(f: Folha, colunas, linhas: list[list[str]]):
    """colunas: [(título, fração da largura, alinhar à direita)]"""
    largura_total = f.dir - f.esq
    larguras = [largura_total * c[1] for c in colunas]
    fh = f.fonte(7.8, True)
    fc = f.fonte(9.2)
    lh = f.altura_texto(fc) * 1.3
    respiro = f.mm(1.6)
    altura_cab = f.altura_texto(fh) + respiro * 2

    def cabecalho():
        f.caber(altura_cab + f.mm(4))
        topo = f.y
        f.retangulo(f.esq, topo, f.dir, topo + altura_cab, COR_CLARA)
        x = f.esq
        for (titulo, _, a_dir), w in zip(colunas, larguras):
            if a_dir:
                f.texto_direita(x + w - f.mm(1.5), topo + respiro, titulo.upper(), fh,
                                (74, 90, 112))
            else:
                f.texto(x + f.mm(1.5), topo + respiro, titulo.upper(), fh, (74, 90, 112))
            x += w
        f.y = topo + altura_cab
        f.linha(f.esq, f.y, f.dir, f.y, COR_LINHA, 0.2)

    cabecalho()
    for linha in linhas:
        celulas = []
        for (_, _, _), w, valor in zip(colunas, larguras, linha):
            celulas.append(f.quebrar(valor, w - f.mm(3), fc))
        altura = max(len(c) for c in celulas) * lh + respiro * 2
        if not f.caber(altura):
            cabecalho()
        topo = f.y
        x = f.esq
        for (_, _, a_dir), w, partes in zip(colunas, larguras, celulas):
            y = topo + respiro
            for parte in partes:
                if a_dir:
                    f.texto_direita(x + w - f.mm(1.5), y, parte, fc)
                else:
                    f.texto(x + f.mm(1.5), y, parte, fc)
                y += lh
            x += w
        f.y = topo + altura
        f.linha(f.esq, f.y, f.dir, f.y, (229, 234, 241), 0.2)
    f.espaco(3)


def _totais(f: Folha, itens, total):
    largura = (f.dir - f.esq) * 0.46
    x = f.dir - largura
    fb = f.fonte(9.5)
    ft = f.fonte(11.5, True)
    altura = (len(itens) + 1) * (f.altura_texto(fb) + f.mm(1.6)) + f.mm(3)
    f.caber(altura)
    y = f.y
    for rotulo, valor in itens:
        f.texto(x, y, rotulo, fb, COR_FRACO)
        f.texto_direita(f.dir, y, valor, fb)
        y += f.altura_texto(fb) + f.mm(1.6)
    f.linha(x, y + f.mm(1), f.dir, y + f.mm(1), COR_TEXTO, 0.4)
    y += f.mm(2.5)
    f.texto(x, y, 'Total', ft)
    f.texto_direita(f.dir, y, total, ft)
    f.y = y + f.altura_texto(ft) + f.mm(6)


def _checklist(f: Folha, itens):
    if not itens:
        return
    _secao(f, 'Checklist de entrada')
    fc = f.fonte(8.6)
    lh = f.altura_texto(fc) * 1.35
    colunas = 4
    espaco = f.mm(3)
    largura = (f.dir - f.esq - espaco * (colunas - 1)) / colunas
    linha_atual = []
    for item in itens:
        marca = '[X]' if item['estado'] != 'na' else '[ ]'
        texto = f'{marca} {item["item"]}'
        if item['observacao']:
            texto += f' — {item["observacao"]}'
        linha_atual.append((texto, item['estado'] == 'avaria'))
        if len(linha_atual) == colunas:
            _linha_check(f, linha_atual, largura, espaco, lh, fc)
            linha_atual = []
    if linha_atual:
        _linha_check(f, linha_atual, largura, espaco, lh, fc)
    f.espaco(3)


def _linha_check(f, itens, largura, espaco, lh, fc):
    partes = [f.quebrar(t, largura, fc) for t, _ in itens]
    altura = max(len(p) for p in partes) * lh
    f.caber(altura + f.mm(2))
    topo = f.y
    for i, ((texto, avaria), linhas) in enumerate(zip(itens, partes)):
        x = f.esq + i * (largura + espaco)
        cor = COR_RED if avaria else COR_TEXTO
        y = topo
        for linha in linhas:
            f.texto(x, y, linha, fc, cor)
            y += lh
    f.y = topo + altura + f.mm(2)


def _assinaturas(f: Folha, cliente: str, oficina: str):
    ft = f.fonte(8.5)
    altura = f.mm(26)
    f.caber(altura + f.mm(4))
    meio = (f.dir - f.esq - f.mm(12)) / 2
    topo = f.y
    y = topo + f.mm(16)
    f.linha(f.esq, y, f.esq + meio, y, COR_TEXTO, 0.2)
    f.linha(f.dir - meio, y, f.dir, y, COR_TEXTO, 0.2)
    y += f.mm(2)
    f.texto_centro(f.esq + meio / 2, y, cliente, ft, COR_FRACO)
    f.texto_centro(f.esq + meio / 2, y + f.altura_texto(ft) * 1.2, 'Cliente', ft,
                   COR_FRACO)
    f.texto_centro(f.dir - meio / 2, y, oficina, ft, COR_FRACO)
    f.texto_centro(f.dir - meio / 2, y + f.altura_texto(ft) * 1.2, 'Responsável', ft,
                   COR_FRACO)
    f.y = topo + altura + f.mm(4)


# ------------------------------------------------------------------- OS

def _desenhar_logo(f: Folha, caminho: str) -> int:
    """Desenha o logo da empresa no topo; devolve a altura usada (0 se não houver)."""
    if not caminho or not os.path.isfile(caminho):
        return 0
    try:
        from PIL import Image
        img = Image.open(caminho)
        img.load()
        img = img.convert('RGB')
    except Exception:
        return 0
    altura = f.mm(14)
    largura = max(1, int(img.width * altura / img.height))
    if largura > f.mm(55):
        largura = f.mm(55)
        altura = max(1, int(img.height * largura / img.width))
    try:
        img = img.resize((largura, altura), Image.LANCZOS)
        temporario = os.path.join(tempfile.gettempdir(), f'of360_logo_{os.getpid()}.bmp')
        img.save(temporario)
        hbmp = win32gui.LoadImage(0, temporario, win32con.IMAGE_BITMAP, 0, 0,
                                  win32con.LR_LOADFROMFILE)
        bmp = win32ui.CreateBitmapFromHandle(hbmp)
        memdc = f.dc.CreateCompatibleDC()
        antigo = memdc.SelectObject(bmp)
        gdi = ctypes.windll.gdi32
        gdi.SetStretchBltMode(f.dc.GetSafeHdc(), win32con.COLORONCOLOR)
        gdi.StretchBlt(f.dc.GetSafeHdc(), int(f.esq), int(f.y), largura, altura,
                       memdc.GetSafeHdc(), 0, 0, largura, altura, win32con.SRCCOPY)
        memdc.SelectObject(antigo)
        memdc.DeleteDC()
        win32gui.DeleteObject(hbmp)
        os.remove(temporario)
    except Exception:
        return 0
    return altura


def _brl(centavos) -> str:
    sinal = '-' if int(centavos) < 0 else ''
    inteiro, resto = divmod(abs(int(centavos)), 100)
    return f'{sinal}R$ {inteiro:,}'.replace(',', '.') + f',{resto:02d}'


def _cabecalho_os(f: Folha, m: dict):
    from impressao import _cnpj, _data
    e = m['empresa']
    f2 = f.fonte(16, True)
    fd = f.fonte(8.3)
    ft = f.fonte(14, True)
    fn = f.fonte(11, True)
    destaque, legivel = _cores_marca(e)
    nome_loja = e.get('nome') or 'Sua loja'
    f.rodape_loja = e.get('rodape') or ''
    f.y = f.topo
    altura_logo = _desenhar_logo(f, e.get('logo_path'))
    if altura_logo:
        f.y += altura_logo + f.mm(2)
        f.texto(f.esq, f.y, nome_loja, f.fonte(11, True))
        y = f.y + f.altura_texto(f.fonte(11, True)) + f.mm(1)
    else:
        f.texto(f.esq, f.y, nome_loja, f2)
        y = f.y + f.altura_texto(f2) + f.mm(1)
    linhas = []
    if e.get('cnpj'):
        linhas.append('CNPJ ' + _cnpj(e['cnpj']))
    if e.get('endereco'):
        linhas.append(e['endereco'])
    contato = ' · '.join(x for x in (
        f'Tel. {e["telefone"]}' if e.get('telefone') else '',
        f'WhatsApp {e["whatsapp"]}' if e.get('whatsapp') else '',
        e.get('email') or '') if x)
    if contato:
        linhas.append(contato)
    if e.get('horario'):
        linhas.append(e['horario'])
    for texto in linhas:
        for parte in f.quebrar(texto, (f.dir - f.esq) * 0.55, fd):
            f.texto(f.esq, y, parte, fd, COR_FRACO)
            y += f.altura_texto(fd) * 1.3

    numero = m['numero'] + (f' · versão {m["versao"]}' if m['versao'] else '')
    yr = f.topo
    f.texto_direita(f.dir, yr, m['tipo'], ft)
    yr += f.altura_texto(ft) + f.mm(1)
    f.texto_direita(f.dir, yr, 'Nº ' + numero, fn, legivel)
    yr += f.altura_texto(fn) + f.mm(1.5)
    for texto in (_data(m['aberta_em']), m['status'],
                  f'Válido até {_data(m["valido_ate"])}' if m['valido_ate'] else ''):
        if not texto:
            continue
        f.texto_direita(f.dir, yr, texto, fd, COR_FRACO)
        yr += f.altura_texto(fd) * 1.3

    f.y = max(y, yr) + f.mm(3)
    f.linha(f.esq, f.y, f.dir, f.y, destaque, 1.1)
    f.espaco(5)
    f.emitido = m['emitido_em']


def _corpo_os(f: Folha, m: dict):
    cli = m['cliente']
    vei = m['veiculo']
    _duas_colunas(
        f,
        ('Cliente', [
            (cli['nome'], 10.5, True, COR_TEXTO),
            ('CPF/CNPJ ' + cli['documento'], 8.5, False, COR_FRACO),
            (cli['telefone'], 8.5, False, COR_FRACO),
            (cli['endereco'], 8.5, False, COR_FRACO),
        ]),
        ('Veículo', [
            (f'{vei["placa"]} — {vei["marca"]} {vei["modelo"]}', 10.5, True, COR_TEXTO),
            (f'Ano {vei["ano_fab"] or "—"}/{vei["ano_mod"] or "—"}'
             + (f' · {vei["motor"]}' if vei['motor'] else '')
             + (f' · {vei["cor"]}' if vei['cor'] else ''), 8.5, False, COR_FRACO),
            (f'KM de entrada: {vei["km"] if vei["km"] is not None else "—"}',
             8.5, False, COR_FRACO),
            (f'Chassi {vei["chassi"].strip()}', 8.5, False, COR_FRACO)
            if str(vei['chassi']).strip() else ('', 8.5, False, COR_FRACO),
        ]),
    )

    _secao(f, 'Queixa do cliente')
    _bloco_texto(f, m['queixa'] or '—')
    if m['diagnostico']:
        _secao(f, 'Diagnóstico')
        _bloco_texto(f, m['diagnostico'])

    _secao(f, 'Serviços')
    _tabela(f, [('Descrição', 0.62, False), ('Horas', 0.13, True),
                ('Mão de obra', 0.25, True)],
            [[s['descricao'], f'{s["horas"]:.1f}h', _brl(s['valor'])]
             for s in m['servicos']] or [['Nenhum serviço lançado.', '', '']])

    _secao(f, 'Peças e materiais')
    _tabela(f, [('Descrição', 0.53, False), ('Qtd', 0.09, True),
                ('Unitário', 0.17, True), ('Subtotal', 0.21, True)],
            [[p['descricao'], str(p['qtd']), _brl(p['unitario']), _brl(p['subtotal'])]
             for p in m['pecas']] or [['Nenhuma peça lançada.', '', '', '']])

    itens = [('Peças', _brl(m['total_pecas'])),
             ('Mão de obra', _brl(m['total_mao_obra']))]
    if m['desconto']:
        itens.append(('Desconto', '- ' + _brl(m['desconto'])))
    _totais(f, itens, _brl(m['total']))

    _checklist(f, m['checklist'])

    if m['observacoes']:
        _secao(f, 'Observações')
        _bloco_texto(f, m['observacoes'])

    fb = f.fonte(8.2)
    linhas = f.quebrar(m['termo'], f.dir - f.esq, fb)
    altura = len(linhas) * f.altura_texto(fb) * 1.4
    if f.caber(altura + f.mm(6)):
        y = f.y + f.mm(4)
        for linha in linhas:
            f.texto(f.esq, y, linha, fb, COR_FRACO)
            y += f.altura_texto(fb) * 1.4
        f.y = y + f.mm(2)

    _assinaturas(f, m['cliente']['nome'], m['empresa'].get('nome') or 'Sua loja')


# -------------------------------------------------------------- etiquetas

def _desenhar_etiquetas(f: Folha, m: dict):
    itens = m['itens']
    if not itens:
        return
    colunas = m['colunas']
    gap = f.mm(4)
    largura = (f.dir - f.esq - gap * (colunas - 1)) / colunas
    altura = f.mm(30)
    destaque, legivel = _cores_marca({'cor_secundaria': m.get('cor_destaque', '#FF6A00')})
    f.rodape_loja = m.get('rodape') or ''
    f.y = f.topo
    linha = f.y
    for i, item in enumerate(itens):
        col = i % colunas
        if col == 0:
            if f.y + altura > f.base:
                f.fechar()
                f.abrir()
            linha = f.y
        x = f.esq + col * (largura + gap)
        y = linha
        f.linha_pontilhada(x, y, x + largura, y + altura)
        f.linha(x, y + f.mm(1), x, y + altura - f.mm(1), destaque, 1.6)
        fl = f.fonte(6.8, True)
        fn = f.fonte(9, True)
        fc = f.fonte(7.2)
        fp = f.fonte(14, True)
        f.texto(x + f.mm(2.5), y + f.mm(2), m['loja'].upper(), fl, legivel)
        ny = y + f.mm(2) + f.altura_texto(fl) * 1.4
        for parte in f.quebrar(item['nome'], largura - f.mm(5), fn)[:2]:
            f.texto(x + f.mm(2.5), ny, parte, fn)
            ny += f.altura_texto(fn) * 1.2
        f.texto(x + f.mm(2.5), y + altura - f.mm(12),
                f.quebrar(item['codigos'] or '—', largura - f.mm(5), fc)[0], fc,
                (90, 100, 115))
        f.texto(x + f.mm(2.5), y + altura - f.mm(9), _brl(item['preco']), fp, legivel)
        if col == colunas - 1 or i == len(itens) - 1:
            f.y = y + altura + gap


# --------------------------------------------------------------- imprimir

def _abrir_dc(nome: str):
    dc = win32ui.CreateDC()
    dc.CreatePrinterDC(nome)
    return dc


def imprimir_os(modelo: dict, impressora: str | None = None, copias: int = 1,
                saida: str | None = None) -> str:
    """Imprime OS/orçamento e devolve o nome da impressora usada."""
    nome = impressora or impressora_padrao()
    if not nome:
        raise RuntimeError('Nenhuma impressora instalada.')
    titulo = f'{modelo["tipo"]} {modelo["numero"]}'
    for _ in range(max(1, int(copias))):
        dc = _abrir_dc(nome)
        try:
            f = Folha(dc, titulo, f'{titulo} — {modelo["cliente"]["nome"]}')
            if saida:
                dc.StartDoc(titulo, saida)
            else:
                dc.StartDoc(titulo)
            f.abrir()
            _cabecalho_os(f, modelo)
            _corpo_os(f, modelo)
            f.fechar()
            dc.EndDoc()
        finally:
            dc.DeleteDC()
    return nome


def _cabecalho_relatorio(f: Folha, empresa: dict | None, titulo: str, subtitulo: str = ''):
    """Cabeçalho com o logotipo e os dados da loja para relatórios, listas e cupons."""
    from datetime import datetime
    from impressao import _cnpj
    e = empresa or {}
    destaque, _legivel = _cores_marca(e)
    f.rodape_loja = e.get('rodape') or ''
    f.y = f.topo
    altura_logo = _desenhar_logo(f, e.get('logo_path') or '')
    f_nome = f.fonte(13, True) if altura_logo else f.fonte(16, True)
    x_texto = f.esq + f.mm(58) if altura_logo else f.esq
    f.texto(f.esq if not altura_logo else x_texto, f.topo if not altura_logo else f.topo + f.mm(1),
            e.get('nome') or 'Sua loja', f_nome, COR_TEXTO)
    y = f.topo + (altura_logo + f.mm(2) if altura_logo else f.altura_texto(f_nome) + f.mm(1))
    fd = f.fonte(8.3)
    info = []
    if e.get('cnpj'):
        info.append('CNPJ ' + _cnpj(e['cnpj']))
    if e.get('endereco'):
        info.append(e['endereco'])
    contato = ' · '.join(x for x in (
        f'Tel. {e["telefone"]}' if e.get('telefone') else '',
        f'WhatsApp {e["whatsapp"]}' if e.get('whatsapp') else '',
        e.get('email') or '') if x)
    if contato:
        info.append(contato)
    if e.get('horario'):
        info.append(e['horario'])
    for texto in info:
        for parte in f.quebrar(texto, max(f.mm(70), (f.dir - x_texto) * 0.62), fd):
            f.texto(x_texto, y, parte, fd, COR_FRACO)
            y += f.altura_texto(fd) * 1.3
    ft = f.fonte(14, True)
    yr = f.topo
    f.texto_direita(f.dir, yr, titulo, ft, COR_TEXTO)
    yr += f.altura_texto(ft) + f.mm(1)
    if subtitulo:
        for parte in f.quebrar(subtitulo, (f.dir - f.esq) * 0.42, fd):
            f.texto_direita(f.dir, yr, parte, fd, COR_FRACO)
            yr += f.altura_texto(fd) * 1.3
    f.emitido = datetime.now().strftime('%d/%m/%Y %H:%M')
    f.y = max(y, yr) + f.mm(3)
    f.linha(f.esq, f.y, f.dir, f.y, destaque, 1.0)
    f.espaco(5)


def imprimir_texto(titulo: str, linhas: list[str], empresa: dict | None = None,
                   subtitulo: str = '', impressora: str | None = None, copias: int = 1,
                   saida: str | None = None, fonte: str = 'Segoe UI', pt: float = 9.5,
                   centralizar_bloco: bool = False, fonte_cabecalho: str | None = None) -> str:
    """Imprime um relatório/lista/cupom em A4 com logo e dados da loja.

    Serve para relatórios do Financeiro, listas de contas e cupons. `saida` é usada
    nos testes com a impressora "Microsoft Print to PDF" para gerar o PDF.
    """
    nome = impressora or impressora_padrao()
    if not nome:
        raise RuntimeError('Nenhuma impressora instalada.')
    for _ in range(max(1, int(copias))):
        dc = _abrir_dc(nome)
        try:
            f = Folha(dc, titulo, titulo)
            if saida:
                dc.StartDoc(titulo, saida)
            else:
                dc.StartDoc(titulo)
            f.abrir()
            _cabecalho_relatorio(f, empresa, titulo, subtitulo)
            fc = f.fonte(pt, nome=fonte)
            lh = f.altura_texto(fc) * 1.38
            largura = f.dir - f.esq
            if centralizar_bloco and linhas:
                bloco = max(f.largura_texto(str(l), fc) for l in linhas) or largura
                x_bloco = max(f.esq, int((f.largura - bloco) / 2))
                largura = min(largura, max(bloco, f.mm(60)))
            else:
                x_bloco = f.esq
            for bruto in linhas:
                s = '' if bruto is None else str(bruto).rstrip('\n')
                if not s.strip():
                    f.caber(lh)
                    f.y += lh * 0.55
                    continue
                partes = f.quebrar(s, largura, fc) if not centralizar_bloco else [s]
                if len(partes) == 1 and not centralizar_bloco:
                    limpo = s.strip()
                    eh_secao = (s.startswith('# ') or (
                        limpo.upper() == limpo and any(c.isalpha() for c in limpo)
                        and not any(c.isdigit() for c in limpo) and ':' not in limpo and len(limpo) > 2))
                    if eh_secao:
                        titulo_sec = s[2:] if s.startswith('# ') else s
                        fsec = f.fonte(pt + 0.5, True)
                        f.caber(f.altura_texto(fsec) + f.mm(5))
                        f.y += f.mm(2)
                        f.texto(f.esq, f.y, titulo_sec.strip(), fsec, COR_TEXTO)
                        f.y += f.altura_texto(fsec) + f.mm(1)
                        f.linha(f.esq, f.y, f.dir, f.y, COR_LINHA, 0.15)
                        f.y += f.mm(1.5)
                        continue
                    f.caber(lh + f.mm(0.4))
                    f.texto(x_bloco, f.y, s, fc, COR_TEXTO)
                    f.y += lh
                else:
                    for parte in partes:
                        f.caber(lh + f.mm(0.4))
                        f.texto(x_bloco, f.y, parte, fc, COR_TEXTO)
                        f.y += lh
            f.fechar()
            dc.EndDoc()
        finally:
            dc.DeleteDC()
    return nome


def imprimir_etiquetas(modelo: dict, impressora: str | None = None, copias: int = 1,
                       saida: str | None = None) -> str:
    nome = impressora or impressora_padrao()
    if not nome:
        raise RuntimeError('Nenhuma impressora instalada.')
    for _ in range(max(1, int(copias))):
        dc = _abrir_dc(nome)
        try:
            f = Folha(dc, 'Etiquetas')
            if saida:
                dc.StartDoc('Etiquetas', saida)
            else:
                dc.StartDoc('Etiquetas')
            f.abrir()
            _desenhar_etiquetas(f, modelo)
            f.fechar()
            dc.EndDoc()
        finally:
            dc.DeleteDC()
    return nome

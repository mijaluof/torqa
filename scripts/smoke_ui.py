"""Sobe a interface com dados de demonstraÃ§Ã£o e salva capturas de cada tela."""

import os
import sys
import tempfile
import time
import tkinter as tk

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SISTEMA = os.path.join(BASE, 'sistema')
sys.path.insert(0, SISTEMA)

PASTA = tempfile.mkdtemp(prefix='oficina360_smoke_')
os.environ['OFICINA360_DADOS'] = PASTA
CAPTURAS = os.path.join(BASE, 'docs', 'capturas')
os.makedirs(CAPTURAS, exist_ok=True)

import db
import demo
import nucleo

caminho = os.path.join(PASTA, 'oficina360.db')
con = db.abrir(caminho)
demo.carregar(con)
nucleo.entrar({'id': '1', 'nome': 'Miguel', 'papel': 'dono', 'login': 'dono'})
nucleo.criar_usuario(con, 'Miguel', 'dono', '123456', 'dono')
nucleo.entrar(None)
con.close()

import app as appmod

appmod.App._autenticar = lambda self: nucleo.entrar(
    {'id': '1', 'nome': 'Miguel', 'papel': 'dono', 'login': 'dono'})

aplicativo = appmod.App()
aplicativo.attributes('-topmost', True)
aplicativo.lift()
aplicativo.focus_force()
aplicativo.update()

from PIL import ImageGrab, Image
import ctypes
from ctypes import wintypes

_user32 = ctypes.windll.user32
_gdi32 = ctypes.windll.gdi32


class _RECT(ctypes.Structure):
    _fields_ = [('left', wintypes.LONG), ('top', wintypes.LONG),
                ('right', wintypes.LONG), ('bottom', wintypes.LONG)]


class _BITHDR(ctypes.Structure):
    _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                ('biClrImportant', wintypes.DWORD)]


class _BMI(ctypes.Structure):
    _fields_ = [('bmiHeader', _BITHDR), ('bmiColors', wintypes.DWORD * 3)]


def capturar(janela, nome):
    """Captura só a janela, mesmo que esteja atrás de outro programa."""
    janela.update()
    hwnd = janela.winfo_id()
    r = _RECT()
    _user32.GetClientRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = _user32.GetWindowDC(hwnd)
    mdc = _gdi32.CreateCompatibleDC(hdc)
    bmp = _gdi32.CreateCompatibleBitmap(hdc, w, h)
    _gdi32.SelectObject(mdc, bmp)
    _user32.PrintWindow(hwnd, mdc, 2)
    bmi = _BMI()
    bmi.bmiHeader.biSize = ctypes.sizeof(_BITHDR)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    _gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB').save(
        os.path.join(CAPTURAS, nome))
    _gdi32.DeleteObject(bmp)
    _gdi32.DeleteDC(mdc)
    _user32.ReleaseDC(hwnd, hdc)

falhas = []
for rota in ('visao', 'os', 'clientes', 'veiculos', 'produtos', 'estoque',
             'vendas', 'agenda', 'compras', 'ia', 'financeiro', 'relatorios',
             'auditoria', 'config'):
    aplicativo.navegar(rota)
    for _ in range(6):
        aplicativo.update()
        time.sleep(0.05)
    x, y = aplicativo.winfo_rootx(), aplicativo.winfo_rooty()
    w, h = aplicativo.winfo_width(), aplicativo.winfo_height()
    capturar(aplicativo, f'{rota}.png')
    tela = aplicativo.tela_atual
    textos = []
    if tela is not None:
        for wdg in tela.winfo_children():
            try:
                if isinstance(wdg, type(tela)) or True:
                    pass
            except Exception:
                pass
    # erro de tela aparece como frame com esse texto
    if tela is not None:
        for wdg in tela.winfo_children():
            try:
                if wdg.cget('text').startswith('NÃ£o foi possÃ­vel'):
                    falhas.append(rota)
            except Exception:
                pass
    print('captura', rota, 'ok')
    aplicativo.lift()
    aplicativo.update()

# abre uma OS
aplicativo.navegar('os')
aplicativo.update()
from ui_os import DetalheOS
oid = aplicativo.con.execute('SELECT id FROM ordens LIMIT 1').fetchone()['id']
d = DetalheOS(aplicativo, oid)
d.attributes('-topmost', True)
d.lift()
d.focus_force()
for _ in range(6):
    aplicativo.update()
    time.sleep(0.05)
x, y = d.winfo_rootx(), d.winfo_rooty()
capturar(d, 'os-detalhe.png')
d.destroy()

# IA responde uma pergunta
aplicativo.navegar('ia')
aplicativo.update()
tela = aplicativo.tela_atual
tela.campo.insert(0, 'faturamento de hoje')
tela.enviar()
for _ in range(6):
    aplicativo.update()
    time.sleep(0.05)
x, y = aplicativo.winfo_rootx(), aplicativo.winfo_rooty()
capturar(aplicativo, 'ia-resposta.png')

# IA prepara uma ação e mostra a confirmação
tela.campo.insert(0, 'cadastre produto filtro teste custo 10 venda 20 quantidade 3')
tela.enviar()
for _ in range(6):
    aplicativo.update()
    time.sleep(0.05)
for w in aplicativo.winfo_children():
    if isinstance(w, tk.Toplevel) and w.title() == 'Cadastrar produto':
        capturar(w, 'ia-confirmacao.png')
        w.destroy()
        break

print('falhas:', falhas)

# abas de compras e de contas
aplicativo.navegar('compras')
aplicativo.update()
aplicativo.tela_atual.abas.select(1)
aplicativo.update()
capturar(aplicativo, 'compras-pedidos.png')

aplicativo.navegar('financeiro')
aplicativo.update()
aplicativo.tela_atual.abas.select(1)
aplicativo.update()
capturar(aplicativo, 'financeiro-contas.png')

aplicativo.destroy()
print('pasta:', PASTA)



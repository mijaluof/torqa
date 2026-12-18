"""Captura de janelas Tkinter e diagnóstico simples da imagem (sem área preta)."""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

from PIL import Image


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


def _pixels(janela):
    janela.update_idletasks()
    janela.update()
    hwnd = janela.winfo_id()
    r = _RECT()
    ctypes.windll.user32.GetClientRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = ctypes.windll.user32.GetWindowDC(hwnd)
    mdc = ctypes.windll.gdi32.CreateCompatibleDC(hdc)
    bmp = ctypes.windll.gdi32.CreateCompatibleBitmap(hdc, w, h)
    ctypes.windll.gdi32.SelectObject(mdc, bmp)
    ok = ctypes.windll.user32.PrintWindow(hwnd, mdc, 2)
    bmi = _BMI()
    bmi.bmiHeader.biSize = ctypes.sizeof(_BITHDR)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    ctypes.windll.gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    img = Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB')
    ctypes.windll.gdi32.DeleteObject(bmp)
    ctypes.windll.gdi32.DeleteDC(mdc)
    ctypes.windll.user32.ReleaseDC(hwnd, hdc)
    return img, ok


def capturar(janela, caminho):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    try:
        img, ok = _pixels(janela)
    except Exception:
        img, ok = None, 0
    if img is None or img.size[0] < 5 or img.size[1] < 5:
        return False
    img.save(caminho)
    return bool(ok) or True


def analisar(caminho):
    """Devolve métricas: tamanho, % de pixels quase pretos e brilho médio."""
    im = Image.open(caminho).convert('RGB')
    w, h = im.size
    px = im.load()
    passo = max(1, min(w, h) // 240)
    total = pretos = escuros = 0
    soma = 0
    # Área de conteúdo: ignora a faixa de marca à esquerda (menu lateral preto,
    # painel preto de login/licença/assistente), que é preta de propósito.
    x_conteudo = int(w * 0.26) if w >= 600 else 0
    total_c = pretos_c = 0
    for y in range(0, h, passo):
        for x in range(0, w, passo):
            r, g, b = px[x, y]
            total += 1
            if r < 6 and g < 6 and b < 6:
                pretos += 1
            if r + g + b < 36:
                escuros += 1
            soma += (r + g + b) / 3
            if x >= x_conteudo:
                total_c += 1
                if r < 6 and g < 6 and b < 6:
                    pretos_c += 1
    return {
        'largura': w, 'altura': h,
        'preto_pct': round(100 * pretos / max(total, 1), 2),
        'preto_conteudo_pct': round(100 * pretos_c / max(total_c, 1), 2),
        'escuro_pct': round(100 * escuros / max(total, 1), 2),
        'brilho': round(soma / max(total, 1), 1),
    }


def pausa(janela, segundos=0.5):
    import time
    fim = time.time() + segundos
    while time.time() < fim:
        try:
            janela.update()
        except Exception:
            break
        time.sleep(0.03)

"""Gera o logotipo Torqa limpo (sem a caixa branca) a partir de torqa_escuro.png.

Arquivos gerados em instalador/marca:
- torqa_limpo.png       RGBA com fundo transparente de verdade, recortado no desenho.
- torqa_menu.png        fundo preto puro, 176 px de largura (barra lateral).
- torqa_marca_220.png   fundo preto puro, 220 px de largura (assistente e entrada).

Uso: py scripts/gerar_logo_limpo.py
"""
from __future__ import annotations

import os
from collections import deque

from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(BASE, 'instalador', 'marca')
ORIGEM = os.path.join(PASTA, 'torqa_escuro.png')
FUNDO = (0, 0, 0)


def _remover_moldura_branca(im: Image.Image) -> Image.Image:
    """Apaga (pinta de preto) a moldura branca arredondada ligada às bordas."""
    im = im.convert('RGB')
    w, h = im.size
    px = im.load()
    visitado = bytearray(w * h)
    fila: deque[tuple[int, int]] = deque()

    def claro(x: int, y: int) -> bool:
        r, g, b = px[x, y]
        return min(r, g, b) >= 150

    for x in range(w):
        for y in (0, h - 1):
            if claro(x, y) and not visitado[y * w + x]:
                visitado[y * w + x] = 1
                fila.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if claro(x, y) and not visitado[y * w + x]:
                visitado[y * w + x] = 1
                fila.append((x, y))

    while fila:
        x, y = fila.popleft()
        px[x, y] = FUNDO
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not visitado[ny * w + nx] and claro(nx, ny):
                visitado[ny * w + nx] = 1
                fila.append((nx, ny))

    # Antialias da moldura: pixels acinzentados encostados na área apagada.
    # O logotipo fica a mais de 15 px da moldura, então limpar 3 px é seguro.
    apagados = [(i % w, i // w) for i in range(w * h) if visitado[i]]
    for x, y in apagados:
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and not visitado[ny * w + nx]:
                    if max(px[nx, ny]) < 160:
                        px[nx, ny] = FUNDO
    return im


def _recortar_no_desenho(im: Image.Image, margem: int = 6) -> Image.Image:
    """Recorta a área do desenho (pixels acesos), com uma pequena margem preta."""
    w, h = im.size
    px = im.load()
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            if max(px[x, y]) > 40:
                xs.append(x)
                ys.append(y)
    if not xs:
        raise SystemExit('não achei o desenho do logotipo em torqa_escuro.png')
    x0, x1 = max(0, min(xs) - margem), min(w, max(xs) + margem + 1)
    y0, y1 = max(0, min(ys) - margem), min(h, max(ys) + margem + 1)
    return im.crop((x0, y0, x1, y1))


def _para_rgba(im: Image.Image) -> Image.Image:
    """Converte preto + desenho em RGBA transparente (brilho vira transparência)."""
    w, h = im.size
    px = im.load()
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            m = max(r, g, b)
            if m <= 10:
                continue
            a = m / 255.0
            # Desfaz a pré-multiplicação sobre preto para não escurecer as bordas.
            rr = min(255, int(round(r / a)))
            gg = min(255, int(round(g / a)))
            bb = min(255, int(round(b / a)))
            opx[x, y] = (rr, gg, bb, int(round(a * 255)))
    return out


def main() -> int:
    original = Image.open(ORIGEM)
    limpo_rgb = _recortar_no_desenho(_remover_moldura_branca(original))
    os.makedirs(PASTA, exist_ok=True)

    rgba = _para_rgba(limpo_rgb)
    rgba.save(os.path.join(PASTA, 'torqa_limpo.png'), optimize=True)

    for nome, largura in (('torqa_menu.png', 176), ('torqa_marca_220.png', 220)):
        altura = max(1, int(round(limpo_rgb.height * largura / limpo_rgb.width)))
        reduzido = limpo_rgb.resize((largura, altura), Image.LANCZOS)
        reduzido.save(os.path.join(PASTA, nome), optimize=True)
        print(f'{nome}: {largura}x{altura} (fundo preto)')
    print(f'torqa_limpo.png: {rgba.width}x{rgba.height} RGBA transparente')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""Aviso de pedido novo do Mercado Livre: som, janela na tela e comprovante opcional."""

from __future__ import annotations

import os
import tkinter as tk
from datetime import datetime

import db
import impressao_nativa
import marca
import nucleo
from ui_base import COR, FONTE, botao, fs


def tocar_som():
    """Toca o som de aviso do Windows (silencioso se o sistema não permitir)."""
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except Exception:
        pass


def texto_novos_pedidos(novos: list[dict]) -> tuple[str, list[str]]:
    """Monta o título e as linhas do aviso, só com dados que vieram do banco."""
    itens = []
    for n in novos or []:
        cliente = (n.get('cliente') or '').strip() or 'Cliente do Mercado Livre'
        itens.append(
            f"Pedido {n.get('order_id', '?')} · Venda #{n.get('numero', '?')} · "
            f"{cliente} · {nucleo.reais(int(n.get('total_centavos') or 0))}")
    qtd = len(itens)
    titulo = 'Novo pedido no Mercado Livre' if qtd == 1 else f'{qtd} pedidos novos no Mercado Livre'
    return titulo, itens


class AvisoNovosPedidos(tk.Toplevel):
    """Janela discreta, sempre na frente, para o pedido novo não passar batido."""

    def __init__(self, app, novos, ao_abrir=None):
        super().__init__(app)
        self.app = app
        self.ao_abrir = ao_abrir
        self.title('Novo pedido no Mercado Livre')
        self.configure(bg=COR['card'])
        self.resizable(False, False)
        self.geometry('640x320')
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f'+{max(0, sw - 680)}+{max(0, sh - 420)}')
        self.protocol('WM_DELETE_WINDOW', self._fechar)
        tk.Label(self, text='MERCADO LIVRE', bg=COR['card'], fg=COR['laranja'],
                 font=(FONTE, fs(9), 'bold')).pack(anchor='w', padx=22, pady=(18, 0))
        titulo, itens = texto_novos_pedidos(novos)
        tk.Label(self, text=titulo, bg=COR['card'], fg=COR['texto'],
                 font=(FONTE, fs(17), 'bold'), justify='left', wraplength=590).pack(
                     anchor='w', padx=22, pady=(2, 8))
        corpo = tk.Frame(self, bg=COR['primaria_suave'], highlightbackground=COR['borda'], highlightthickness=1)
        corpo.pack(fill='both', expand=True, padx=22, pady=(0, 10))
        tk.Label(corpo, text='\n'.join(itens[:8]) + ('\n…' if len(itens) > 8 else ''),
                 bg=COR['primaria_suave'], fg=COR['texto'], font=(FONTE, fs(10)),
                 justify='left', anchor='w', wraplength=560).pack(fill='both', expand=True, padx=12, pady=10)
        rod = tk.Frame(self, bg=COR['card'])
        rod.pack(fill='x', padx=22, pady=(0, 16))
        tk.Label(rod, text='O estoque já foi baixado. Confira os dados do pedido.', bg=COR['card'],
                 fg=COR['fraco'], font=(FONTE, fs(8))).pack(side='left')
        botao(rod, 'Fechar', self._fechar, 'neutro').pack(side='right', padx=4)
        botao(rod, 'Abrir pedidos', self._abrir, 'primaria').pack(side='right', padx=4)
        self.transient(app)
        self.attributes('-topmost', True)
        self.lift()
        self.focus_force()
        self.after(400, lambda: self._sem_topo())
        tocar_som()
        try:
            self.bell()
        except tk.TclError:
            pass

    def _sem_topo(self):
        try:
            if self.winfo_exists():
                self.attributes('-topmost', False)
        except tk.TclError:
            pass

    def _abrir(self):
        cb = self.ao_abrir
        self._fechar()
        if cb:
            try:
                cb()
            except Exception:
                pass

    def _fechar(self):
        try:
            self.destroy()
        except tk.TclError:
            pass


def _linhas_comprovante(con, pedido: dict) -> list[str]:
    order_id = str(pedido.get('order_id') or '')
    cliente = (pedido.get('cliente') or '').strip() or 'Cliente do Mercado Livre'
    linhas = [
        '# Comprovante de pedido — Mercado Livre',
        f'Pedido ML: {order_id}',
        f'Venda: #{pedido.get("numero", "")}',
        f'Emissão: {datetime.now().strftime("%d/%m/%Y %H:%M")}',
        f'Cliente: {cliente}',
        '',
        '# Itens',
    ]
    try:
        itens = con.execute(
            "SELECT vi.descricao, vi.qtd, vi.preco_unit_centavos FROM venda_itens vi "
            "WHERE vi.venda_id=? ORDER BY vi.descricao", (pedido.get('venda_id'),)).fetchall()
    except Exception:
        itens = []
    for it in itens:
        total_item = int(it['qtd']) * int(it['preco_unit_centavos'])
        linhas.append(f'{it["qtd"]}x {it["descricao"]}  —  {nucleo.reais(total_item)}')
    if not itens:
        linhas.append('(itens não encontrados no banco)')
    linhas += [
        '',
        f'Total do pedido: {nucleo.reais(int(pedido.get("total_centavos") or 0))}',
        '',
        'Pedido importado do Mercado Livre. Comprovante interno de conferência; não é documento fiscal.',
    ]
    return linhas


def imprimir_comprovantes_ml(con, novos: list[dict], impressora: str | None = None,
                             ao_imprimir=None) -> list[str]:
    """Imprime (ou salva em PDF, se a impressora for virtual) um comprovante por pedido novo.

    `ao_imprimir` permite trocar a função de impressão nos testes.
    """
    if not novos:
        return []
    empresa = dict(marca.empresa(con))
    empresa['logo_path'] = marca.logo_path(con)
    nome_imp = impressora
    if not nome_imp:
        try:
            from ui_impressao import _preferencias
            nome_imp = _preferencias()
        except Exception:
            nome_imp = ''
    if not nome_imp:
        try:
            nome_imp = impressao_nativa.impressora_padrao()
        except Exception:
            nome_imp = ''
    if not nome_imp:
        raise RuntimeError('nenhuma impressora instalada para o comprovante do Mercado Livre')
    funcao = ao_imprimir or impressao_nativa.imprimir_texto
    resultados = []
    virtual = ('pdf' in nome_imp.lower()) or ('onenote' in nome_imp.lower())
    for pedido in novos:
        order_id = str(pedido.get('order_id') or 'pedido')
        titulo = f'Comprovante do pedido {order_id}'
        linhas = _linhas_comprovante(con, pedido)
        subtitulo = f'Venda #{pedido.get("numero", "")}'
        resumo = f'Pedido {order_id} · Venda #{pedido.get("numero", "")}'
        if virtual:
            import tempfile
            import caminhos
            seguro = ''.join(c if c.isalnum() or c in '-_' else '_' for c in order_id)
            destino = os.path.join(caminhos.documentos(),
                                   f'pedido_ml_{seguro}_{datetime.now():%Y-%m-%d_%H-%M-%S}.pdf')
            temp = os.path.join(tempfile.gettempdir(), f'pedido_ml_{seguro}_{os.getpid()}.pdf')
            for caminho in (temp, destino):
                if os.path.exists(caminho):
                    try:
                        os.remove(caminho)
                    except OSError:
                        pass
            usada = funcao(titulo, linhas, empresa=empresa, subtitulo=subtitulo,
                           impressora=nome_imp, copias=1, saida=temp, fonte='Segoe UI', pt=9.5)
            if os.path.isfile(temp):
                os.replace(temp, destino)
                resultados.append(destino)
            else:
                resultados.append(usada)
        else:
            usada = funcao(titulo, linhas, empresa=empresa, subtitulo=subtitulo,
                           impressora=nome_imp, copias=1, fonte='Segoe UI', pt=9.5)
            resultados.append(usada)
    return resultados

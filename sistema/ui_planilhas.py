"""Diálogos de exportar/importar planilhas e mapear colunas desconhecidas."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

import exportacao
import importacao
from ui_base import (COR, FONTE, Dialogo, aviso, botao, confirmar, fs, preencher, tabela)


def exportar(app, entidade: str):
    """Pergunta onde salvar e exporta CSV (; UTF-8) ou XLSX."""
    try:
        sugestao = exportacao.nome_sugerido(entidade)
        titulo = exportacao.EXPORTADORES[entidade][2]
    except KeyError:
        aviso('Exportar', 'tipo de planilha desconhecido', 'erro')
        return ''
    caminho = filedialog.asksaveasfilename(
        parent=app, title=f'Exportar {titulo}', initialfile=sugestao,
        defaultextension='.csv',
        filetypes=[('Planilha CSV (;)', '*.csv'), ('Planilha Excel', '*.xlsx')])
    if not caminho:
        return ''
    try:
        r = exportacao.exportar(app.con, entidade, caminho)
    except Exception as e:
        aviso('Exportar', f'Não consegui exportar: {e}', 'erro')
        return ''
    aviso('Exportar', f'{r["titulo"]}: {r["linhas"]} linha(s) exportada(s) para\n{r["caminho"]}')
    return caminho


def baixar_modelo(entidade: str):
    """Gera o modelo em branco (só cabeçalho) para a entidade."""
    caminho = filedialog.asksaveasfilename(
        title='Baixar modelo de planilha', initialfile=f'modelo_{entidade}.csv',
        defaultextension='.csv',
        filetypes=[('Planilha CSV (;)', '*.csv'), ('Planilha Excel', '*.xlsx')])
    if not caminho:
        return ''
    try:
        exportacao.gerar_modelo(entidade, caminho)
    except Exception as e:
        aviso('Modelo', f'Não consegui gerar o modelo: {e}', 'erro')
        return ''
    aviso('Modelo', f'Modelo em branco salvo em:\n{caminho}')
    return caminho


class MapearColunasDialogo(Dialogo):
    """Deixa escolher qual campo do sistema corresponde a cada coluna da planilha."""

    def __init__(self, app, titulo, cabecalho, mapa_atual, campos, rotulos, ao_aplicar):
        super().__init__(app, titulo, 720, 580)
        self.cabecalho = cabecalho
        self.mapa_atual = dict(mapa_atual or {})
        self.campos = campos
        self.rotulos = rotulos
        self.ao_aplicar = ao_aplicar
        self.combos = {}
        tk.Label(self.corpo, text='Conferir colunas da planilha', bg=COR['fundo'], fg=COR['texto'],
                 font=(FONTE, fs(14), 'bold')).pack(anchor='w')
        tk.Label(self.corpo, text='O sistema já reconheceu alguns títulos sozinho. Se alguma coluna ficou '
                                  'como “(ignorar)” e você sabe o que ela significa, escolha o campo certo. '
                                  'Colunas realmente desconhecidas podem continuar ignoradas.',
                 bg=COR['fundo'], fg=COR['fraco'], font=(FONTE, fs(9)), justify='left',
                 wraplength=650).pack(anchor='w', pady=(2, 10))
        area = tk.Frame(self.corpo, bg=COR['card'], highlightbackground=COR['borda'], highlightthickness=1)
        area.pack(fill='both', expand=True)
        canvas = tk.Canvas(area, bg=COR['card'], highlightthickness=0)
        sb = ttk.Scrollbar(area, orient='vertical', command=canvas.yview)
        miolo = tk.Frame(canvas, bg=COR['card'])
        miolo.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=miolo, anchor='nw')
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        opcoes = ['(ignorar)'] + [self.rotulos.get(c, c) for c in self.campos]
        self._rotulo_para_campo = {'(ignorar)': ''}
        self._rotulo_para_campo.update({self.rotulos.get(c, c): c for c in self.campos})
        for i, titulo in enumerate(cabecalho):
            tk.Label(miolo, text=f'Coluna {i + 1}:  {titulo or "(sem título)"}', bg=COR['card'],
                     fg=COR['texto'], font=(FONTE, fs(9)), anchor='w', width=36).grid(
                         row=i, column=0, sticky='w', padx=(12, 8), pady=4)
            cb = ttk.Combobox(miolo, values=opcoes, state='readonly', font=(FONTE, fs(9)), width=32)
            campo = self.mapa_atual.get(i) or self.mapa_atual.get(str(i)) or ''
            cb.set(self.rotulos.get(campo, '(ignorar)') if campo else '(ignorar)')
            cb.grid(row=i, column=1, sticky='w', padx=(0, 12), pady=4)
            self.combos[i] = cb
        self.lbl_erro = tk.Label(self.corpo, text='', bg=COR['fundo'], fg=COR['erro'], font=(FONTE, fs(9)))
        self.lbl_erro.pack(anchor='w', pady=(6, 0))
        botao(self.rodape, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        botao(self.rodape, 'Aplicar e ver prévia', self.aplicar, 'primaria').pack(side='right')

    def aplicar(self):
        mapa = {}
        usados = set()
        for i, cb in self.combos.items():
            campo = self._rotulo_para_campo.get(cb.get(), '')
            if campo:
                if campo in usados:
                    self.lbl_erro.configure(text=f'O campo “{cb.get()}” foi escolhido em duas colunas. '
                                                 'Deixe só uma.')
                    return
                usados.add(campo)
                mapa[i] = campo
        self.fechar()
        self.ao_aplicar(mapa)


class ImportacaoDialogo(Dialogo):
    """Prévia de importação com novos/atualizados/inválidos, mapeamento e confirmação."""

    def __init__(self, app, entidade, caminho, ao_importar):
        titulos = {'produtos': 'produtos', 'clientes': 'clientes', 'veiculos': 'veículos'}
        super().__init__(app, 'Importar planilha', 920, 640)
        self.app = app
        self.entidade = entidade
        self.caminho = caminho
        self.ao_importar = ao_importar
        self.mapeamento = None
        self.previa = {}
        self._titulo_ent = titulos.get(entidade, entidade)
        self.lbl_topo = tk.Label(self.corpo, text='Confira antes de gravar', bg=COR['fundo'],
                                 fg=COR['texto'], font=(FONTE, fs(15), 'bold'))
        self.lbl_topo.pack(anchor='w')
        barra = tk.Frame(self.corpo, bg=COR['fundo'])
        barra.pack(fill='x', pady=(2, 8))
        self.lbl_resumo = tk.Label(barra, text='', bg=COR['fundo'], fg=COR['fraco'],
                                   font=(FONTE, fs(9)), justify='left')
        self.lbl_resumo.pack(side='left')
        botao(barra, 'Mapear colunas...', self.mapear, 'neutro').pack(side='right')
        self.lbl_aviso = tk.Label(self.corpo, text='', bg=COR['fundo'], fg=COR['alerta'],
                                  font=(FONTE, fs(9)), justify='left', wraplength=840)
        self.lbl_aviso.pack(anchor='w')
        self.tv = tabela(self.corpo, [
            ('linha', 'Linha', 55), ('nome', 'Nome / placa', 280), ('extra', 'Detalhe', 150),
            ('status', 'Situação', 110), ('motivo', 'Observação', 220),
        ], altura=15)
        self.rodape_btn = tk.Frame(self.rodape, bg=COR['fundo'])
        self.rodape_btn.pack(fill='x')
        botao(self.rodape_btn, 'Cancelar', self.fechar, 'neutro').pack(side='right', padx=4)
        self.btn_importar = botao(self.rodape_btn, 'Importar', self.importar, 'primaria')
        self.btn_importar.pack(side='right', padx=4)
        self._recalcular()

    def _recalcular(self):
        try:
            self.previa = importacao.prever_entidade(self.app.con, self.entidade, self.caminho,
                                                     mapeamento=self.mapeamento, atualizar=True)
        except Exception as e:
            self.previa = {'linhas': [], 'novos': 0, 'atualizados': 0, 'duplicados': 0,
                           'invalidos': 0, 'erro': str(e), 'cabecalho': [], 'mapa': {}}
        p = self.previa
        self.mapeamento = p.get('mapa') or self.mapeamento
        linhas = []
        for i, it in enumerate(p.get('linhas', [])):
            d = it['dados']
            nome = d.get('nome') or ('%s — %s' % (d.get('placa', ''), d.get('cliente', '')) if self.entidade == 'veiculos' else '')
            extras = []
            if self.entidade == 'produtos':
                extras = [d.get('sku', ''), d.get('preco', '')]
            elif self.entidade == 'clientes':
                extras = [d.get('documento', ''), d.get('telefone', '')]
            else:
                extras = [d.get('modelo', ''), d.get('ano_fab', '')]
            rot = {'novo': 'Novo', 'atualizado': 'Atualizado', 'duplicado': 'Duplicado (fora)',
                   'invalido': 'Inválido'}.get(it['status'], it['status'])
            linhas.append((str(i), (str(it['linha']), nome, ' · '.join(x for x in extras if x), rot,
                                    it.get('motivo', '')), ()))
        preencher(self.tv, linhas, vazio=p.get('erro') or 'Nenhuma linha na planilha.')
        if p.get('erro'):
            self.lbl_resumo.configure(text=f'Planilha de {self._titulo_ent}')
            self.lbl_aviso.configure(text=f'{p["erro"]}. Use “Mapear colunas...” para indicar onde está o nome/placa.',
                                     fg=COR['erro'])
        else:
            self.lbl_resumo.configure(
                text=f'{p.get("novos", 0)} novo(s) · {p.get("atualizados", 0)} atualizado(s) · '
                     f'{p.get("duplicados", 0)} repetido(s) no arquivo · {p.get("invalidos", 0)} inválido(s)')
            self.lbl_aviso.configure(
                text='Nada é apagado. Os novos são criados; os atualizados têm os campos preenchidos '
                     'da planilha corrigidos (campos vazios mantêm o que já está cadastrado). '
                     'Só grava depois que você clicar em Importar.', fg=COR['fraco'])
        total = int(p.get('novos', 0)) + int(p.get('atualizados', 0))
        self.btn_importar.configure(text=f'Importar {total} linha(s)',
                                    state='normal' if total > 0 else 'disabled')

    def mapear(self):
        titulo = {'produtos': 'Mapear colunas de produtos', 'clientes': 'Mapear colunas de clientes',
                  'veiculos': 'Mapear colunas de veículos'}.get(self.entidade, 'Mapear colunas')
        MapearColunasDialogo(
            self.app, titulo, self.previa.get('cabecalho') or [], self.previa.get('mapa') or {},
            self.previa.get('campos') or list(importacao.SINONIMOS_POR_ENTIDADE[self.entidade].keys()),
            self.previa.get('rotulos') or importacao.ROTULOS_CAMPOS,
            self._aplicar_mapa)

    def _aplicar_mapa(self, mapa):
        self.mapeamento = mapa
        self._recalcular()

    def importar(self):
        p = self.previa
        total = int(p.get('novos', 0)) + int(p.get('atualizados', 0))
        if total <= 0:
            return
        if not confirmar('Importar planilha',
                         f'Gravar {p.get("novos", 0)} novo(s) e atualizar {p.get("atualizados", 0)} '
                         f'registro(s) de {self._titulo_ent}?\n\nNenhum cadastro existente será apagado.'):
            return
        try:
            r = importacao.importar_entidade(self.app.con, self.entidade, p.get('linhas', []),
                                             atualizar=True)
        except Exception as e:
            aviso('Importação', f'Não consegui importar: {e}', 'erro')
            return
        self.ao_importar()
        self.fechar()
        texto = f'{r.get("criados", 0)} criado(s), {r.get("atualizados", 0)} atualizado(s).'
        if r.get('unidades'):
            texto += f' {r["unidades"]} unidade(s) de estoque.'
        if r.get('erros'):
            texto += '\n\nErros:\n' + '\n'.join(r['erros'][:10])
        aviso('Importação concluída', texto)


def abrir_importacao(app, entidade: str, ao_importar):
    """Escolhe a planilha e abre a prévia com mapeamento e confirmação."""
    caminho = filedialog.askopenfilename(
        parent=app, title='Importar planilha',
        filetypes=[('Planilhas', '*.csv *.xlsx *.xlsm'), ('Todos', '*.*')])
    if not caminho:
        return None
    if not os.path.isfile(caminho):
        aviso('Importação', 'arquivo não encontrado', 'erro')
        return None
    try:
        linhas = importacao.ler(caminho)
        if not linhas:
            aviso('Importação', 'planilha vazia', 'erro')
            return None
    except Exception as e:
        aviso('Importação', f'Não consegui ler a planilha: {e}', 'erro')
        return None
    return ImportacaoDialogo(app, entidade, caminho, ao_importar)

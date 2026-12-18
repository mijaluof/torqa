"""Captura todas as telas com dados de demonstração temporários e mede área preta.

Uso:
    py scripts/smoke_visual.py [--dir PASTA_SAIDA]

Nunca toca no banco real: usa pastas temporárias via OFICINA360_DADOS e não grava
marca de licença no registro do Windows (TORQA_LICENCA_SEM_REGISTRO=1).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'sistema'))
sys.path.insert(0, os.path.join(BASE, 'scripts'))

parser = argparse.ArgumentParser()
parser.add_argument('--dir', default=os.path.join(BASE, 'docs', 'capturas', 'atual'))
parser.add_argument('--rapido', action='store_true', help='só telas principais')
args = parser.parse_args()
SAIDA = os.path.abspath(args.dir)
os.makedirs(SAIDA, exist_ok=True)

PASTA = tempfile.mkdtemp(prefix='oficina360_visual_')
os.environ['OFICINA360_DADOS'] = PASTA
os.environ['TORQA_LICENCA_SEM_REGISTRO'] = '1'

import visao  # noqa: E402

resultados = []


def cortes_de_texto(janela):
    """Aponta rótulos/botões com texto maior do que o espaço que receberam (corte provável)."""
    achados = []
    try:
        jx, jy = janela.winfo_rootx(), janela.winfo_rooty()
        jw, jh = janela.winfo_width(), janela.winfo_height()

        def percorrer(w):
            for c in w.winfo_children():
                try:
                    if c.winfo_ismapped() and c.winfo_class() in (
                            'Label', 'Button', 'TCheckbutton', 'TRadiobutton', 'TButton'):
                        texto = str(c.cget('text') or '').strip()
                        if texto and len(texto) > 1:
                            req, real = c.winfo_reqwidth(), c.winfo_width()
                            x, y = c.winfo_rootx(), c.winfo_rooty()
                            h = c.winfo_height()
                            fora = (x + real > jx + jw + 1 or y + h > jy + jh + 1 or
                                    x < jx - 1 or y < jy - 1)
                            if real + 1 < req or fora:
                                achados.append(texto[:70])
                except Exception:
                    pass
                percorrer(c)

        percorrer(janela)
    except Exception:
        pass
    return achados


def snap(janela, nome):
    caminho = os.path.join(SAIDA, nome + '.png')
    try:
        visao.pausa(janela, 0.35)
        ok = visao.capturar(janela, caminho)
        m = visao.analisar(caminho) if ok else {}
    except Exception as e:
        ok, m = False, {'erro': str(e)}
    cortes = cortes_de_texto(janela)
    if cortes:
        m['cortes'] = cortes
    resultados.append({'nome': nome, 'ok': ok, **m})
    print(f'{nome}: ok={ok} {m}')


def preparar_banco():
    import db
    import demo
    import nucleo
    import vendas

    con = db.abrir(os.path.join(PASTA, 'oficina360.db'))
    desde = '2026-11-26 09:00:00'
    con.execute(
        "UPDATE empresa SET nome=?, tipo_negocio=?, cor_primaria=?, cor_secundaria=?, "
        'telefone=?, endereco=?, horario=?, rodape=? WHERE id=1',
        ('FMG Peças', 'ambos', '#111827', '#FF6A00', '(11) 98765-4321',
         'Av. das Peças, 360 — São Paulo/SP', 'Seg a Sex 8h–18h · Sáb 8h–12h',
         'FMG Peças · Obrigado pela preferência · (11) 98765-4321'))
    demo.carregar(con)
    dono = {'id': '1', 'nome': 'Miguel', 'papel': 'dono', 'login': 'dono'}
    nucleo.entrar(dono)
    forns = ['Bosch', 'Tecfil', 'Mobil', 'Gates', 'NGK', 'Monroe', 'Moura', 'Philips']
    datas = ['2026-09-12', '2026-10-03', '2026-10-18', '2026-11-05',
             '2026-11-20', '2026-11-26', '2026-12-02', '2026-12-10']
    prods = con.execute('SELECT id, nome FROM produtos ORDER BY sku').fetchall()
    for i, p in enumerate(prods):
        con.execute('UPDATE produtos SET fornecedor=?, data_compra=? WHERE id=?',
                    (forns[i % len(forns)], datas[i % len(datas)], p['id']))
    con.execute("UPDATE produtos SET estoque_min=25 WHERE nome LIKE 'Amortecedor%'")
    con.execute("UPDATE ordens SET mecanico='Carlos', responsavel='Miguel', diagnostico=? WHERE numero=1",
                ('Folga nas pastilhas e sensor de oxigênio desconectado; trocar pastilhas e revisar chicote.',))
    pid = {p['nome']: p['id'] for p in prods}
    vendas.abrir_caixa(con, '150,00')
    vendas.finalizar_venda(
        con,
        [{'produto_id': pid['Pastilha de freio dianteira'], 'qtd': 2},
         {'produto_id': pid['Óleo 5W30 sintético 1L'], 'qtd': 1}],
        [{'forma': 'pix', 'valor': '352,90'}])
    vendas.finalizar_venda(
        con,
        [{'produto_id': pid['Filtro de óleo'], 'qtd': 1},
         {'produto_id': pid['Vela de ignição'], 'qtd': 2}],
        [{'forma': 'dinheiro', 'valor': '120,00'}])
    con.execute('PRAGMA wal_checkpoint(FULL)')
    con.close()
    return dono


def capturar_config(app):
    try:
        app.navegar('config')
        visao.pausa(app, 0.4)
        tela = app.tela_atual
        nomes = ['empresa', 'aparencia', 'usuarios', 'backup', 'licenca', 'atualizacao',
                 'suporte', 'marketplace', 'demo']
        for i, nome in enumerate(nomes):
            try:
                tela.abas.select(i)
                visao.pausa(app, 0.25)
                snap(app, f'config-{nome}')
            except Exception as e:
                print('aba config', nome, e)
    except Exception as e:
        print('erro config', e)


def main():
    dono = preparar_banco()
    import tkinter as tk
    import nucleo
    import app as appmod

    # Mediante DPI real, como o executável: a captura mostra o tamanho de fonte
    # que o cliente vê em telas com escala 125%/150%.
    appmod._dpi_consciente()
    appmod.App._autenticar = lambda self: nucleo.entrar(dono)
    app = appmod.App()
    app.attributes('-topmost', True)
    app.lift()
    visao.pausa(app, 0.9)

    for rota in list(app.botoes_menu.keys()):
        if rota == 'config':
            continue
        try:
            app.navegar(rota)
            visao.pausa(app, 0.5)
            snap(app, f'tela-{rota}')
        except Exception as e:
            print('erro na rota', rota, e)

    # Diálogo de produto (com data da compra, fornecedor e NCM)
    try:
        app.navegar('produtos')
        visao.pausa(app, 0.4)
        tela = app.tela_atual
        filhos = tela.tv.get_children()
        if filhos:
            tela.tv.selection_set(filhos[0])
            tela.tv.focus(filhos[0])
            tela.editar()
            visao.pausa(app, 0.4)
            for w in app.winfo_children():
                if isinstance(w, tk.Toplevel) and w.title() == 'Produto':
                    snap(w, 'dialogo-produto')
                    try:
                        w.grab_release()
                    except Exception:
                        pass
                    w.destroy()
                    break
    except Exception as e:
        print('erro dialogo produto', e)

    # Diálogo de cliente (autorização de contato e contas em aberto)
    try:
        app.navegar('clientes')
        visao.pausa(app, 0.35)
        tela = app.tela_atual
        filhos = tela.tv.get_children()
        if filhos:
            tela.tv.selection_set(filhos[0])
            tela.tv.focus(filhos[0])
            tela.editar()
            visao.pausa(app, 0.4)
            for w in app.winfo_children():
                if isinstance(w, tk.Toplevel) and w.title() == 'Cliente':
                    snap(w, 'dialogo-cliente')
                    try:
                        w.grab_release()
                    except Exception:
                        pass
                    w.destroy()
                    break
    except Exception as e:
        print('erro dialogo cliente', e)

    # Ajuda do Marketplace numa janela à parte
    try:
        app.navegar('marketplace')
        visao.pausa(app, 0.35)
        app.tela_atual.abrir_ajuda()
        visao.pausa(app, 0.4)
        for w in app.winfo_children():
            if isinstance(w, tk.Toplevel) and 'Ajuda' in w.title():
                snap(w, 'marketplace-ajuda')
                try:
                    w.grab_release()
                except Exception:
                    pass
                w.destroy()
                break
    except Exception as e:
        print('erro ajuda marketplace', e)

    # Sobre e licença
    try:
        from ui_sobre import SobreDialogo
        s = SobreDialogo(app)
        snap(s, 'sobre')
        s._fechar()
    except Exception as e:
        print('erro sobre', e)
    try:
        from tela_licenca import TelaLicenca
        import licenciamento
        t = TelaLicenca(app, bloqueado=False, info=licenciamento.status())
        snap(t, 'licenca')
        t._fechar()
    except Exception as e:
        print('erro licenca', e)
    try:
        from ui_sobre import AjudaDialogo
        a = AjudaDialogo(app)
        snap(a, 'ajuda')
        a._fechar()
    except Exception as e:
        print('erro ajuda', e)

    capturar_config(app)

    # Ficha da OS em seis passos
    try:
        from ui_os import DetalheOS
        oid = app.con.execute('SELECT id FROM ordens ORDER BY numero LIMIT 1').fetchone()['id']
        d = DetalheOS(app, oid)
        d.attributes('-topmost', True)
        d.lift()
        visao.pausa(app, 0.4)
        for i in range(6):
            d.ir_para(i)
            snap(d, f'os-passo-{i + 1}')
        d.destroy()
    except Exception as e:
        print('erro detalhe os', e)

    try:
        app._fechando = True
        app._ml_parar.set()
        if getattr(app, '_ml_after_id', None):
            app.after_cancel(app._ml_after_id)
    except Exception:
        pass
    app.destroy()

    if not args.rapido:
        # Tela de entrada com a marca do cliente
        try:
            import db
            root = tk.Tk()
            root.withdraw()
            con = db.abrir(os.path.join(PASTA, 'oficina360.db'))
            dlg = appmod.LoginDialog(root, con)
            snap(dlg, 'entrada-login')
            dlg.destroy()
            con.close()
            root.destroy()
        except Exception as e:
            print('erro login', e)

        # Assistente de primeiro uso (banco temporário novo)
        try:
            import db
            from assistente import AssistentePrimeiroUso
            pasta2 = tempfile.mkdtemp(prefix='oficina360_wizard_')
            con2 = db.abrir(os.path.join(pasta2, 'novo.db'))
            root = tk.Tk()
            root.withdraw()
            wiz = AssistentePrimeiroUso(root, con2)
            for i, nome in enumerate(['empresa', 'dono', 'produtos', 'impressora', 'backup']):
                if i > 0:
                    wiz.passo = i
                    wiz._mostrar()
                snap(wiz, f'assistente-{i + 1}-{nome}')
            try:
                wiz.grab_release()
            except Exception:
                pass
            wiz.destroy()
            con2.close()
            root.destroy()
        except Exception as e:
            print('erro assistente', e)

    with open(os.path.join(SAIDA, 'relatorio.json'), 'w', encoding='utf-8') as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2)
    # Telas com painel preto de marca à esquerda (login, licença, assistente) têm
    # ~5-11% de preto na área medida; área preta por defeito daria muito mais.
    problemas = [r for r in resultados if not r.get('ok') or r.get('preto_conteudo_pct', 0) > 15
                 or r.get('brilho', 100) < 8]
    com_corte = [(r['nome'], r.get('cortes')) for r in resultados if r.get('cortes')]
    print('capturas:', len(resultados), '| suspeitas:',
          [(r['nome'], r.get('preto_conteudo_pct'), r.get('brilho')) for r in problemas])
    print('textos cortados:', com_corte or 'nenhum')
    print('pasta:', PASTA)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""Pedido novo do Mercado Livre: aviso, som, comprovante automático e intervalo de 2 min."""

from types import SimpleNamespace

import db
import mercado_livre
import notificacoes


def test_intervalo_de_checagem_e_2_minutos():
    assert mercado_livre.INTERVALO_SYNC == 120


def test_texto_do_aviso_de_pedido_novo():
    titulo, itens = notificacoes.texto_novos_pedidos([
        {'order_id': '2000123', 'numero': 7, 'cliente': '', 'total_centavos': 19990}])
    assert 'Novo pedido' in titulo and '2000123' in itens[0] and 'R$ 199,90' in itens[0]


def test_imprime_comprovante_do_pedido_novo(con, dados, monkeypatch, tmp_path):
    import estoque
    import vendas
    estoque.entrada(con, dados['produto'], 2, 5000)
    res = vendas.finalizar_venda(con, [{'produto_id': dados['produto'], 'qtd': 1}],
                                 [{'forma': 'pix', 'valor': '100,00'}])
    v = res['venda']
    con.execute(
        "INSERT INTO ml_pedidos (order_id, status, payload, importado_em, venda_id) VALUES (?, 'paid', '{}', ?, ?)",
        ('2000999', db.agora(), v['id']))
    chamadas = []

    def falso(titulo, linhas, empresa=None, subtitulo='', impressora=None, copias=1, saida=None,
              fonte='Segoe UI', pt=9.5, **kw):
        chamadas.append({'titulo': titulo, 'linhas': linhas, 'empresa': empresa, 'impressora': impressora})
        return impressora

    texto = '\n'.join(x for c in [{'titulo': 'x', 'linhas': []}] for x in c['linhas'])
    novos = [{'order_id': '2000999', 'venda_id': v['id'], 'numero': v['numero'],
              'cliente': '', 'total_centavos': 10000}]
    r = notificacoes.imprimir_comprovantes_ml(con, novos, impressora='Impressora Teste', ao_imprimir=falso)
    assert r == ['Impressora Teste'] and len(chamadas) == 1
    c = chamadas[0]
    assert '2000999' in c['titulo'] and 'Impressora Teste' in c['impressora']
    corpo = '\n'.join(c['linhas'])
    assert '2000999' in corpo and 'Pastilha de freio' in corpo and 'R$ 100,00' in corpo
    assert 'empresa' in c and c['empresa'].get('nome') is not None


def test_configuracao_manda_imprimir_so_quando_ligada(con, monkeypatch):
    import app as appmod
    chamadas = []
    monkeypatch.setattr(notificacoes, 'imprimir_comprovantes_ml',
                        lambda con, novos, **kw: chamadas.append(novos) or [])
    app_falso = SimpleNamespace(con=con)
    novos = [{'order_id': '1', 'numero': 1, 'total_centavos': 100}]
    db.definir_config(con, 'ml_imprimir_pedido', '0')
    appmod.App._tratar_resultado_ml(app_falso, {'novos_pedidos': novos}, mostrar=False)
    assert chamadas == []
    db.definir_config(con, 'ml_imprimir_pedido', '1')
    appmod.App._tratar_resultado_ml(app_falso, {'novos_pedidos': novos}, mostrar=False)
    assert len(chamadas) == 1
    appmod.App._tratar_resultado_ml(app_falso, {'novos_pedidos': []}, mostrar=False)
    assert len(chamadas) == 1

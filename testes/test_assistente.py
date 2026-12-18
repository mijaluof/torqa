"""Assistente de primeiro uso: 5 telas gravam loja, dono, demo e conclusão."""

import pytest

import db
import marca
import nucleo


def test_assistente_cria_loja_dono_demo_e_conclui(tmp_path, monkeypatch):
    monkeypatch.setenv('OFICINA360_DADOS', str(tmp_path))
    monkeypatch.setenv('TORQA_LICENCA_SEM_REGISTRO', '1')
    try:
        import tkinter as tk
        root = tk.Tk()
    except Exception as exc:  # sem ambiente gráfico
        pytest.skip(f'sem display para Tk: {exc}')
    root.withdraw()
    con = db.abrir(str(tmp_path / 'novo.db'))
    try:
        from assistente import AssistentePrimeiroUso
        wiz = AssistentePrimeiroUso(root, con)
        assert wiz.passo == 0
        wiz.e_nome.insert(0, 'Mecânica Nova')
        wiz.e_telefone.insert(0, '(11) 99999-0000')
        wiz.cbo_tipo.set(marca.TIPOS_NEGOCIO['oficina'])
        wiz.avancar()
        assert wiz.passo == 1

        # validação com erro não avança e não cria usuário
        wiz.avancar()
        assert wiz.passo == 1 and not nucleo.existe_usuario(con)
        wiz.e_dono_nome.insert(0, 'Ana Souza')
        wiz.e_dono_login.insert(0, 'ana')
        wiz.e_dono_senha.insert(0, 'segredo1')
        wiz.e_dono_senha2.insert(0, 'confere')
        wiz.avancar()
        assert wiz.passo == 1
        wiz.e_dono_senha2.delete(0, 'end')
        wiz.e_dono_senha2.insert(0, 'segredo1')
        wiz.avancar()
        assert wiz.passo == 2

        wiz.var_demo.set(1)
        wiz.avancar()
        assert wiz.passo == 3
        wiz.avancar()
        assert wiz.passo == 4
        wiz.var_backup.set(0)
        wiz.avancar()

        assert wiz.parou is False
        assert marca.nome_loja(con) == 'Mecânica Nova'
        assert marca.tipo_negocio(con) == 'oficina'
        assert nucleo.existe_usuario(con)
        assert nucleo.usuario()['papel'] == 'dono'
        assert con.execute('SELECT COUNT(*) n FROM demo_ids').fetchone()['n'] > 0
        assert db.config(con, 'primeiro_uso_concluido') == '1'
        acoes = [r['acao'] for r in nucleo.listar_auditoria(con, 20)]
        assert 'empresa_editada' in acoes and 'usuario_criado' in acoes
    finally:
        nucleo.entrar(None)
        con.close()
        try:
            root.destroy()
        except Exception:
            pass

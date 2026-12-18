"""Documentos do Oficina 360: OS, orçamento e etiquetas.

O conteúdo é montado uma única vez em um dicionário (`documento_os`,
`documento_etiquetas`). A partir dele saem duas saídas:

* impressão nativa do Windows (`impressao_nativa`), que manda direto para a
  impressora sem passar pelo navegador;
* HTML, para exportar em PDF ou abrir no navegador quando não há impressora.

Tudo é local: o logo vai embutido e não há imagem ou fonte buscada na internet.
"""

from __future__ import annotations

import base64
import html
import mimetypes
import os
import subprocess
from datetime import datetime

import caminhos
import db


# ------------------------------------------------------------------ formato

def _brl(centavos) -> str:
    sinal = '-' if int(centavos) < 0 else ''
    inteiro, resto = divmod(abs(int(centavos)), 100)
    milhar = f'{inteiro:,}'.replace(',', '.')
    return f'{sinal}R$ {milhar},{resto:02d}'


def _data(valor) -> str:
    texto = str(valor or '')
    if len(texto) >= 10 and texto[4] == '-' and texto[7] == '-':
        return f'{texto[8:10]}/{texto[5:7]}/{texto[0:4]}' + (f' {texto[11:16]}' if len(texto) > 10 else '')
    return texto or '—'


def _esc(valor) -> str:
    return html.escape('' if valor is None else str(valor))


def _logo_data_uri(caminho: str) -> str:
    try:
        if caminho and os.path.isfile(caminho):
            tipo = mimetypes.guess_type(caminho)[0] or 'image/png'
            with open(caminho, 'rb') as f:
                dados = base64.b64encode(f.read()).decode('ascii')
            return f'data:{tipo};base64,{dados}'
    except OSError:
        pass
    return ''


def _cnpj(doc) -> str:
    doc = ''.join(c for c in str(doc or '') if c.isdigit())
    if len(doc) == 14:
        return f'{doc[:2]}.{doc[2:5]}.{doc[5:8]}/{doc[8:12]}-{doc[12:]}'
    return str(doc)


def _cpf_cnpj(doc) -> str:
    doc = ''.join(c for c in str(doc or '') if c.isdigit())
    if len(doc) == 11:
        return f'{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}'
    return _cnpj(doc)


CSS = """
@page { size: A4; margin: 14mm 13mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; color: #16233A; font-size: 10.5pt;
       margin: 0 auto; max-width: 184mm; padding: 10mm 4mm; }
@media print { body { max-width: none; padding: 0; margin: 0; } }
.cab { display: flex; justify-content: space-between; align-items: flex-start;
       border-bottom: 3px solid #FF6A00; padding-bottom: 8px; }
.logo { max-height: 58px; max-width: 180px; }
.oficina { font-size: 17pt; font-weight: 700; letter-spacing: .3px; }
.dados { color: #4A5A70; font-size: 9pt; line-height: 1.45; }
.tipo { text-align: right; }
.tipo h1 { font-size: 15pt; margin: 0 0 2px; letter-spacing: .5px; }
.tipo .num { font-size: 12pt; font-weight: 700; color: #C2410C; }
.bloco { margin-top: 12px; }
.bloco h2 { font-size: 9pt; text-transform: uppercase; letter-spacing: .7px;
            color: #697A93; margin: 0 0 4px; }
.duas { display: flex; gap: 14px; }
.duas > div { flex: 1; }
table { width: 100%; border-collapse: collapse; margin-top: 4px; }
th { background: #EEF2F7; text-align: left; font-size: 8.5pt; text-transform: uppercase;
     letter-spacing: .4px; color: #4A5A70; padding: 5px 6px; border-bottom: 1px solid #CBD5E1; }
td { padding: 5px 6px; border-bottom: 1px solid #E5EAF1; vertical-align: top; }
tr { page-break-inside: avoid; }
td.num, th.num { text-align: right; white-space: nowrap; }
.totais { margin-left: auto; width: 46%; margin-top: 8px; page-break-inside: avoid; }
.totais td { border: none; padding: 3px 6px; }
.totais tr.total td { font-size: 12pt; font-weight: 700; border-top: 2px solid #FF6A00;
                      padding-top: 6px; }
.selo { display: inline-block; padding: 2px 8px; border-radius: 10px; background: #EEF2F7;
        font-size: 8.5pt; color: #4A5A70; }
.check { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3px 12px;
         font-size: 9pt; margin-top: 4px; }
.check span.avaria { color: #B42318; font-weight: 600; }
.obs { background: #F8FAFC; border: 1px solid #E5EAF1; padding: 8px; font-size: 9.5pt;
       min-height: 44px; white-space: pre-wrap; }
.termo { margin-top: 18px; font-size: 8.5pt; color: #4A5A70; line-height: 1.5; }
.assin { display: flex; gap: 40px; margin-top: 42px; page-break-inside: avoid; }
.assin div { flex: 1; border-top: 1px solid #16233A; padding-top: 3px; font-size: 8.5pt;
             text-align: center; color: #4A5A70; }
.rodape { margin-top: 20px; border-top: 1px solid #E5EAF1; padding-top: 5px;
          font-size: 7.5pt; color: #94A3B8; display: flex; justify-content: space-between; }
.etiquetas { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; }
.etiqueta { border: 1px dashed #94A3B8; border-left: 5px solid #FF6A00; border-radius: 4px;
            padding: 6px 8px; height: 30mm; display: flex; flex-direction: column;
            justify-content: space-between; page-break-inside: avoid; }
.etiqueta .loja { font-size: 7pt; text-transform: uppercase; letter-spacing: .5px; color: #C2410C; }
.etiqueta .topo { display: flex; justify-content: space-between; align-items: center; gap: 4px; }
.logo_etq { max-height: 14px; max-width: 80px; }
.etiqueta .nome { font-size: 9pt; font-weight: 600; line-height: 1.2; max-height: 24px;
                  overflow: hidden; }
.etiqueta .cod { font-size: 7.5pt; color: #697A93; }
.etiqueta .preco { font-size: 15pt; font-weight: 700; }
"""


# ---------------------------------------------------------------- empresa

def _empresa(con) -> dict:
    import marca as _marca
    try:
        e = dict(_marca.empresa(con))
    except Exception:
        e = {}
    for campo in ('nome', 'cnpj', 'endereco', 'telefone', 'whatsapp', 'email', 'horario', 'logo_path'):
        e.setdefault(campo, '')
    e['cor_primaria'] = _marca.normalizar_cor(e.get('cor_primaria'), _marca.COR_PRIMARIA_PADRAO)
    e['cor_secundaria'] = _marca.normalizar_cor(e.get('cor_secundaria'), _marca.COR_DESTAQUE_PADRAO)
    try:
        e['rodape'] = _marca.rodape(con)
    except Exception:
        e['rodape'] = ''
    return e


STATUS = {
    'aberta': 'Aberta', 'em_diagnostico': 'Em diagnóstico',
    'aguardando_aprovacao': 'Aguardando aprovação', 'aguardando_pecas': 'Aguardando peças',
    'aprovada': 'Aprovada', 'em_execucao': 'Em execução', 'inspecao': 'Inspeção final',
    'concluida': 'Concluída', 'entregue': 'Entregue', 'cancelada': 'Cancelada',
}


# ------------------------------------------------------------- documento

def documento_os(con, os_id: str, orcamento_id: str | None = None) -> dict:
    """Junta tudo que a OS/orçamento mostra, sem se preocupar com o formato."""
    o = con.execute(
        'SELECT o.*, c.nome AS cliente_nome, c.documento AS cliente_doc, '
        'c.telefone AS cliente_telefone, c.endereco AS cliente_endereco, '
        'v.placa, v.marca, v.modelo, v.ano_fab, v.ano_mod, v.motor, v.cor, v.chassi, '
        'v.km FROM ordens o JOIN clientes c ON c.id=o.cliente_id '
        'JOIN veiculos v ON v.id=o.veiculo_id WHERE o.id=?', (os_id,)
    ).fetchone()
    if not o:
        raise ValueError('OS não encontrada')

    servicos = con.execute(
        'SELECT * FROM os_servicos WHERE os_id=? ORDER BY rowid', (os_id,)).fetchall()
    pecas = con.execute(
        'SELECT * FROM os_pecas WHERE os_id=? ORDER BY rowid', (os_id,)).fetchall()
    checklist = con.execute(
        'SELECT * FROM os_checklist WHERE os_id=? ORDER BY rowid', (os_id,)).fetchall()

    orc = None
    if orcamento_id:
        orc = con.execute('SELECT * FROM orcamentos WHERE id=? AND os_id=?',
                          (orcamento_id, os_id)).fetchone()
    if orc is None:
        orc = con.execute(
            'SELECT * FROM orcamentos WHERE os_id=? ORDER BY versao DESC LIMIT 1',
            (os_id,)).fetchone()

    total_pecas = sum(int(p['qtd']) * int(p['preco_unit_centavos']) for p in pecas)
    total_mao = sum(int(s['valor_mao_obra_centavos']) for s in servicos)
    desconto = int(orc['desconto_centavos']) if orc else 0
    total = int(orc['total_centavos']) if orc else total_pecas + total_mao

    eh_orcamento = bool(orcamento_id) or bool(orc and orc['status'] != 'aprovado')
    termo = (
        'Orçamento sem valor fiscal. Os valores acima incluem as peças e a mão de obra '
        'descritas. A execução só começa após a aprovação do cliente. Peças não '
        'aplicadas voltam ao estoque. Garantia de 90 dias sobre o serviço executado, '
        'conforme o Código de Defesa do Consumidor.'
        if eh_orcamento else
        'Documento sem valor fiscal. Serviço executado conforme orçamento aprovado pelo '
        'cliente. Garantia de 90 dias sobre o serviço, contados da entrega, excluídos '
        'desgaste natural e mau uso. O veículo pode ser retirado após a quitação.'
    )

    return {
        'tipo': 'ORÇAMENTO' if eh_orcamento else 'ORDEM DE SERVIÇO',
        'numero': str(o['numero']),
        'versao': int(orc['versao']) if eh_orcamento and orc else None,
        'status': STATUS.get(o['status'], o['status']),
        'aberta_em': o['aberta_em'],
        'valido_ate': orc['valido_ate'] if eh_orcamento and orc else '',
        'empresa': _empresa(con),
        'cliente': {
            'nome': o['cliente_nome'] or '',
            'documento': _cpf_cnpj(o['cliente_doc']),
            'telefone': o['cliente_telefone'] or '',
            'endereco': o['cliente_endereco'] or '',
        },
        'veiculo': {
            'placa': o['placa'] or '',
            'marca': o['marca'] or '',
            'modelo': o['modelo'] or '',
            'ano_fab': o['ano_fab'],
            'ano_mod': o['ano_mod'],
            'motor': o['motor'] or '',
            'cor': o['cor'] or '',
            'chassi': o['chassi'] or '',
            'km': o['km_entrada'] if o['km_entrada'] is not None else o['km'],
        },
        'queixa': o['queixa'] or '',
        'diagnostico': o['diagnostico'] or '',
        'observacoes': o['observacoes'] or '',
        'servicos': [{'descricao': s['descricao'], 'horas': float(s['horas'] or 0),
                      'valor': int(s['valor_mao_obra_centavos'])} for s in servicos],
        'pecas': [{'descricao': p['descricao'], 'qtd': int(p['qtd']),
                   'unitario': int(p['preco_unit_centavos']),
                   'subtotal': int(p['qtd']) * int(p['preco_unit_centavos'])} for p in pecas],
        'total_pecas': total_pecas,
        'total_mao_obra': total_mao,
        'desconto': desconto,
        'total': total,
        'checklist': [{'item': c['item'], 'estado': c['estado'],
                       'observacao': c['observacao'] or ''} for c in checklist],
        'termo': termo,
        'emitido_em': datetime.now().strftime('%d/%m/%Y %H:%M'),
        'rotulo': f'{"orcamento" if eh_orcamento else "os"}_{o["numero"]}',
    }


def documento_etiquetas(con, produtos, por_linha: int = 3) -> dict:
    e = _empresa(con)
    itens = []
    for p in produtos:
        codigos = ' · '.join(x for x in (
            f'Cód. {p["sku"]}' if p['sku'] else '',
            f'EAN {p["ean"]}' if p['ean'] else '',
            p['marca'] if p['marca'] else '') if x)
        itens.append({'nome': p['nome'], 'codigos': codigos,
                      'preco': int(p['preco_centavos'])})
    return {'loja': e.get('nome') or 'Sua loja',
            'rodape': e.get('rodape') or '',
            'logo_path': e.get('logo_path') or '',
            'cor_primaria': e.get('cor_primaria') or '#111827',
            'cor_destaque': e.get('cor_secundaria') or '#FF6A00',
            'colunas': max(1, min(int(por_linha), 5)),
            'itens': itens}


def _cores_css(e: dict) -> str:
    """Troca as cores fixas do CSS pelas cores da loja (validadas em hex)."""
    import marca as _marca
    prim = _marca.normalizar_cor(e.get('cor_primaria'), _marca.COR_PRIMARIA_PADRAO)
    dest = _marca.normalizar_cor(e.get('cor_secundaria') or e.get('cor_destaque'),
                                 _marca.COR_DESTAQUE_PADRAO)
    legivel = _marca.cor_legivel(dest, '#FFFFFF')
    return (CSS.replace('#FF6A00', dest).replace('#C2410C', legivel)
            .replace('#1B2A41', prim))


# ------------------------------------------------------------------- HTML

def html_os(con, os_id: str, orcamento_id: str | None = None) -> str:
    d = documento_os(con, os_id, orcamento_id)
    e = d['empresa']
    logo = _logo_data_uri(e.get('logo_path', ''))
    nome = _esc(e.get('nome') or 'Sua loja')

    linhas = []
    if e.get('cnpj'):
        linhas.append(f'CNPJ {_esc(_cnpj(e["cnpj"]))}')
    if e.get('endereco'):
        linhas.append(_esc(e['endereco']))
    contato = ' · '.join(x for x in (
        f'Tel. {_esc(e["telefone"])}' if e.get('telefone') else '',
        f'WhatsApp {_esc(e["whatsapp"])}' if e.get('whatsapp') else '',
        _esc(e['email']) if e.get('email') else '') if x)
    if contato:
        linhas.append(contato)
    if e.get('horario'):
        linhas.append(_esc(e['horario']))

    marca = f'<img class="logo" src="{logo}" alt="">' if logo else \
            f'<div class="oficina">{nome}</div>'
    nome_extra = f'<div class="oficina" style="font-size:12pt;margin-top:4px">{nome}</div>' \
        if logo else ''
    numero = d['numero'] + (f' · versão {d["versao"]}' if d['versao'] else '')
    extra = (f'{_data(d["aberta_em"])}<br>'
             f'<span class="selo">{_esc(d["status"])}</span>')
    if d['valido_ate']:
        extra += f'<br>Válido até {_data(d["valido_ate"])}'

    linha_serv = ''.join(
        f'<tr><td>{_esc(s["descricao"])}</td>'
        f'<td class="num">{s["horas"]:.1f}h</td>'
        f'<td class="num">{_brl(s["valor"])}</td></tr>'
        for s in d['servicos']) or '<tr><td colspan="3">Nenhum serviço lançado.</td></tr>'
    linha_peca = ''.join(
        f'<tr><td>{_esc(p["descricao"])}</td><td class="num">{p["qtd"]}</td>'
        f'<td class="num">{_brl(p["unitario"])}</td>'
        f'<td class="num">{_brl(p["subtotal"])}</td></tr>'
        for p in d['pecas']) or '<tr><td colspan="4">Nenhuma peça lançada.</td></tr>'

    check = ''.join(
        f'<span class="{"avaria" if c["estado"] == "avaria" else ""}">'
        f'{"☑" if c["estado"] != "na" else "☐"} {_esc(c["item"])}'
        f'{(" — " + _esc(c["observacao"])) if c["observacao"] else ""}</span>'
        for c in d['checklist'])
    check_bloco = f'<div class="bloco"><h2>Checklist de entrada</h2><div class="check">{check}</div></div>' \
        if d['checklist'] else ''

    cli, vei = d['cliente'], d['veiculo']
    empresa_nome = _esc(nome) if d['tipo'] else 'Oficina'
    rodape_loja = _esc(e.get('rodape') or '')
    cores = _cores_css(e)

    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>{_esc(d['tipo'])} {_esc(d['numero'])} — {_esc(cli['nome'])}</title>
<style>{cores}</style></head><body>
<div class="cab">
  <div>
    {marca}
    {nome_extra}
    <div class="dados">{'<br>'.join(linhas)}</div>
  </div>
  <div class="tipo">
    <h1>{_esc(d['tipo'])}</h1>
    <div class="num">Nº {_esc(numero)}</div>
    <div class="dados">{extra}</div>
  </div>
</div>

<div class="bloco duas">
  <div>
    <h2>Cliente</h2>
    <strong>{_esc(cli['nome'])}</strong><br>
    <span class="dados">
      {('CPF/CNPJ ' + _esc(cli['documento']) + '<br>') if cli['documento'] else ''}
      {(_esc(cli['telefone']) + '<br>') if cli['telefone'] else ''}
      {_esc(cli['endereco']) if cli['endereco'] else ''}
    </span>
  </div>
  <div>
    <h2>Veículo</h2>
    <strong>{_esc(vei['placa'])} — {_esc(vei['marca'])} {_esc(vei['modelo'])}</strong><br>
    <span class="dados">
      Ano {_esc(vei['ano_fab'] or '—')}/{_esc(vei['ano_mod'] or '—')}
      {(' · ' + _esc(vei['motor'])) if vei['motor'] else ''}
      {(' · ' + _esc(vei['cor'])) if vei['cor'] else ''}<br>
      KM de entrada: {_esc(vei['km'] if vei['km'] is not None else '—')}
      {(' · Chassi ' + _esc(vei['chassi'])) if vei['chassi'] else ''}
    </span>
  </div>
</div>

<div class="bloco">
  <h2>Queixa do cliente</h2>
  <div class="obs">{_esc(d['queixa'])}</div>
</div>
{('<div class="bloco"><h2>Diagnóstico</h2><div class="obs">' + _esc(d['diagnostico']) + '</div></div>')
 if d['diagnostico'] else ''}

<div class="bloco">
  <h2>Serviços</h2>
  <table><thead><tr><th>Descrição</th><th class="num">Horas</th><th class="num">Mão de obra</th></tr></thead>
  <tbody>{linha_serv}</tbody></table>
</div>

<div class="bloco">
  <h2>Peças e materiais</h2>
  <table><thead><tr><th>Descrição</th><th class="num">Qtd</th><th class="num">Unitário</th>
  <th class="num">Subtotal</th></tr></thead><tbody>{linha_peca}</tbody></table>
</div>

<table class="totais">
  <tr><td>Peças</td><td class="num">{_brl(d['total_pecas'])}</td></tr>
  <tr><td>Mão de obra</td><td class="num">{_brl(d['total_mao_obra'])}</td></tr>
  {f'<tr><td>Desconto</td><td class="num">- {_brl(d["desconto"])}</td></tr>' if d['desconto'] else ''}
  <tr class="total"><td>Total</td><td class="num">{_brl(d['total'])}</td></tr>
</table>

{check_bloco}

{('<div class="bloco"><h2>Observações</h2><div class="obs">' + _esc(d['observacoes']) + '</div></div>')
 if d['observacoes'] else ''}

<div class="termo">{d['termo']}</div>

<div class="assin">
  <div>{_esc(cli['nome'])}<br>Cliente</div>
  <div>{empresa_nome}<br>Responsável</div>
</div>

<div class="rodape">
  <span>{rodape_loja or ('Emitido em ' + d['emitido_em'])}</span>
  <span>Emitido em {d['emitido_em']} · {_esc(d['tipo'])} {_esc(d['numero'])}</span>
</div>
</body></html>"""


def html_etiquetas(con, produtos, por_linha: int = 3) -> str:
    d = documento_etiquetas(con, produtos, por_linha)
    logo = _logo_data_uri(d.get('logo_path', ''))
    logo_img = f'<img class="logo_etq" src="{logo}" alt="">' if logo else ''
    cartoes = ''.join(f"""
        <div class="etiqueta">
          <div class="topo"><div class="loja">{_esc(d['loja'])}</div>{logo_img}</div>
          <div class="nome">{_esc(i['nome'])}</div>
          <div class="cod">{_esc(i['codigos']) or '—'}</div>
          <div class="preco">{_brl(i['preco'])}</div>
        </div>""" for i in d['itens'])
    cores = _cores_css(d)
    rodape = _esc(d.get('rodape') or '')
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Etiquetas — {_esc(d['loja'])}</title>
<style>{cores} .etiquetas {{ grid-template-columns: repeat({d['colunas']}, 1fr); }}</style>
</head><body>
<div class="etiquetas">{cartoes}</div>
<div class="rodape"><span>{rodape}</span><span>{_esc(d['loja'])}</span></div>
</body></html>"""


# ------------------------------------------------------------- arquivo

def salvar(conteudo: str, nome_base: str) -> str:
    seguro = ''.join(c if c.isalnum() or c in '-_' else '_' for c in nome_base)[:60]
    caminho = os.path.join(caminhos.documentos(),
                           f'{seguro}_{datetime.now():%Y-%m-%d_%H-%M-%S}.html')
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write(conteudo)
    return caminho


def abrir(caminho: str) -> None:
    """Abre no navegador padrão; de lá o usuário imprime ou salva em PDF."""
    try:
        os.startfile(caminho)  # type: ignore[attr-defined]
    except AttributeError:  # fora do Windows
        import webbrowser
        webbrowser.open('file://' + caminho.replace('\\', '/'))


def _edge() -> str:
    for raiz in (os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)'),
                 os.environ.get('ProgramFiles', r'C:\Program Files'),
                 os.environ.get('LOCALAPPDATA', '')):
        if not raiz:
            continue
        caminho = os.path.join(raiz, 'Microsoft', 'Edge', 'Application', 'msedge.exe')
        if os.path.isfile(caminho):
            return caminho
    return ''


def exportar_pdf(conteudo_html: str, nome_base: str) -> str:
    """Gera um PDF a partir do HTML, sem abrir janela (usa o Edge do Windows)."""
    html_path = salvar(conteudo_html, nome_base)
    pdf_path = html_path[:-5] + '.pdf'
    edge = _edge()
    if not edge:
        return ''
    try:
        subprocess.run([edge, '--headless', '--disable-gpu', '--no-pdf-header-footer',
                        f'--print-to-pdf={pdf_path}', 'file:///' + html_path.replace('\\', '/')],
                       timeout=45, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        return ''
    return pdf_path if os.path.isfile(pdf_path) else ''


def imprimir_os(con, os_id: str, orcamento_id: str | None = None) -> str:
    """Mantido para quem só quer o HTML (modo compatibilidade)."""
    d = documento_os(con, os_id, orcamento_id)
    caminho = salvar(html_os(con, os_id, orcamento_id), d['rotulo'])
    abrir(caminho)
    return caminho


def imprimir_etiquetas(con, produtos, por_linha: int = 3) -> str:
    caminho = salvar(html_etiquetas(con, produtos, por_linha), 'etiquetas')
    abrir(caminho)
    return caminho

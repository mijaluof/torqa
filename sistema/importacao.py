"""Importação por CSV ou Excel com prévia obrigatória: produtos, clientes e veículos.

Nada é gravado na prévia. O usuário vê o que é novo, o que será atualizado, o que
está duplicado no arquivo e o que está inválido, e só importa o que aprovar.

Regras: arquivo até 5 MB e 5.000 linhas; cabeçalho reconhecido por sinônimos comuns
de outros sistemas; colunas não reconhecidas podem ser mapeadas na tela; nada é
apagado; toda importação fica na auditoria.
"""

from __future__ import annotations

import csv
import io
import os
import unicodedata

import cadastros
import db
import estoque
import nucleo

LIMITE_BYTES = 5 * 1024 * 1024
LIMITE_LINHAS = 5000

# Sinônimos (já normalizados por _norm: sem acento, minúsculo, espaço simples).
SINONIMOS = {
    'nome': ('nome', 'produto', 'descricao', 'descricao do produto', 'item', 'descricao item',
             'nome produto', 'nome do produto'),
    'sku': ('sku', 'codigo', 'cod', 'codigo interno', 'cod interno', 'ref', 'referencia',
            'referencia interna', 'codigo produto', 'codigo do produto'),
    'ean': ('ean', 'ean13', 'codigo de barras', 'cod barras', 'barras', 'gtin', 'gtin13',
            'codigo barras'),
    'oem': ('oem', 'codigo oem', 'original', 'cod original', 'codigo original'),
    'cod_fabricante': ('cod fabricante', 'codigo fabricante', 'ref fabricante',
                       'referencia fabricante', 'codigo do fabricante'),
    'ncm': ('ncm', 'ncm shs', 'ncm sh', 'codigo ncm', 'cod ncm'),
    'marca': ('marca', 'fabricante', 'marca fabricante'),
    'categoria': ('categoria', 'grupo', 'setor', 'familia', 'familia produto', 'linha'),
    'unidade': ('unidade', 'un', 'unid', 'unidade medida', 'unidade de medida', 'umed'),
    'custo': ('custo', 'custo unitario', 'valor de compra', 'preco de compra', 'preco compra',
              'valor compra', 'compra', 'valor custo', 'custo compra'),
    'preco': ('preco', 'preco venda', 'preco de venda', 'valor', 'valor de venda',
              'valor venda', 'valor unitario', 'venda', 'preco unitario', 'preco a vista',
              'valor a vista'),
    'data_compra': ('data da compra', 'data de compra', 'data compra', 'data_compra',
                    'comprado em', 'data', 'dt compra', 'data aquisicao'),
    'estoque_min': ('estoque minimo', 'estoque_min', 'estoque min', 'minimo', 'min',
                    'qtd minima', 'quantidade minima', 'estoque de seguranca'),
    'estoque_max': ('estoque maximo', 'estoque_max', 'estoque max', 'maximo', 'max',
                    'qtd maxima', 'quantidade maxima'),
    'quantidade': ('quantidade', 'qtd', 'qtde', 'qte', 'estoque', 'estoque atual', 'saldo',
                   'saldo atual', 'inicial', 'estoque inicial', 'quantidade estoque', 'quantidade atual'),
    'localizacao': ('localizacao', 'local', 'prateleira', 'endereco estoque', 'lugar',
                    'posicao estoque', 'local estoque'),
    'fornecedor': ('fornecedor', 'fornecedores', 'distribuidor'),
}

SINONIMOS_CLIENTES = {
    'nome': ('nome', 'cliente', 'nome cliente', 'nome do cliente', 'razao social',
             'razao social cliente', 'nome completo', 'nome razao social', 'fantasia'),
    'tipo': ('tipo', 'tipo pessoa', 'pf pj', 'pf/pj', 'pessoa'),
    'documento': ('documento', 'doc', 'cpf', 'cnpj', 'cpf cnpj', 'cpf/cnpj', 'cpf ou cnpj'),
    'telefone': ('telefone', 'fone', 'tel', 'celular', 'telefone celular', 'telefone fixo'),
    'whatsapp': ('whatsapp', 'zap', 'whats', 'whats app'),
    'email': ('email', 'e mail', 'correio eletronico'),
    'endereco': ('endereco', 'logradouro', 'rua', 'endereco completo'),
    'observacoes': ('observacoes', 'obs', 'anotacoes', 'notas', 'comentarios'),
    'consentimento': ('consentimento', 'autoriza contato', 'autorizacao contato',
                      'autorizacao de contato', 'aceite', 'lgpd', 'opt in', 'optin'),
}

SINONIMOS_VEICULOS = {
    'cliente': ('cliente', 'proprietario', 'nome cliente', 'nome do cliente', 'dono'),
    'placa': ('placa', 'placa veiculo', 'placa do veiculo'),
    'marca': ('marca', 'fabricante', 'montadora'),
    'modelo': ('modelo', 'modelo veiculo'),
    'versao': ('versao', 'versao modelo', 'motorizacao versao'),
    'ano_fab': ('ano fab', 'ano fabricacao', 'ano de fabricacao', 'ano', 'ano fab'),
    'ano_mod': ('ano mod', 'ano modelo', 'ano model', 'ano modelo veiculo'),
    'motor': ('motor', 'motorizacao', 'cilindrada', 'motorizacao cilindrada'),
    'combustivel': ('combustivel', 'combustivel veiculo'),
    'cambio': ('cambio', 'transmissao'),
    'km': ('km', 'quilometragem', 'odometro', 'km atual'),
    'chassi': ('chassi', 'numero chassi'),
    'cor': ('cor', 'cor veiculo'),
    'observacoes': ('observacoes', 'obs', 'anotacoes', 'notas'),
}

SINONIMOS_POR_ENTIDADE = {
    'produtos': SINONIMOS,
    'clientes': SINONIMOS_CLIENTES,
    'veiculos': SINONIMOS_VEICULOS,
}

ROTULOS_CAMPOS = {
    'nome': 'Nome / descrição', 'sku': 'Código / SKU', 'ean': 'EAN / código de barras',
    'oem': 'Código OEM', 'cod_fabricante': 'Código do fabricante', 'ncm': 'NCM',
    'marca': 'Marca', 'categoria': 'Categoria', 'unidade': 'Unidade',
    'custo': 'Custo / preço de compra', 'preco': 'Preço de venda / valor',
    'data_compra': 'Data da compra', 'estoque_min': 'Estoque mínimo',
    'estoque_max': 'Estoque máximo', 'quantidade': 'Quantidade / estoque',
    'localizacao': 'Localização', 'fornecedor': 'Fornecedor',
    'tipo': 'Tipo (PF/PJ)', 'documento': 'CPF / CNPJ', 'telefone': 'Telefone',
    'whatsapp': 'WhatsApp', 'email': 'E-mail', 'endereco': 'Endereço',
    'observacoes': 'Observações', 'consentimento': 'Autoriza contato',
    'cliente': 'Cliente (nome)', 'placa': 'Placa', 'versao': 'Versão',
    'ano_fab': 'Ano de fabricação', 'ano_mod': 'Ano modelo', 'motor': 'Motor',
    'combustivel': 'Combustível', 'cambio': 'Câmbio', 'km': 'Quilometragem',
    'chassi': 'Chassi', 'cor': 'Cor',
}

CABECALHO_MODELO = ('nome;sku;ean;oem;marca;categoria;unidade;custo;preco;'
                     'estoque_min;estoque_max;quantidade;localizacao;fornecedor;data_compra')


def _norm(s: str) -> str:
    s = unicodedata.normalize('NFKD', str(s or ''))
    s = ''.join(c for c in s if not unicodedata.combining(c)).strip().lower()
    for ch in ('_', '-', '.', '/'):
        s = s.replace(ch, ' ')
    return ' '.join(s.split())


def _mapa_colunas(cabecalho: list[str], sinonimos: dict | None = None) -> dict[int, str]:
    sinonimos = sinonimos or SINONIMOS
    mapa = {}
    for i, titulo in enumerate(cabecalho):
        t = _norm(titulo)
        for campo, nomes in sinonimos.items():
            if t in [_norm(n) for n in nomes]:
                mapa[i] = campo
                break
    return mapa


# Alias público para a tela de mapeamento.
mapa_colunas = _mapa_colunas


def _ler_csv(caminho: str) -> list[list]:
    with open(caminho, 'rb') as f:
        bruto = f.read(LIMITE_BYTES + 1)
    if len(bruto) > LIMITE_BYTES:
        raise ValueError('arquivo maior que 5 MB; divida a planilha')
    texto = None
    for enc in ('utf-8-sig', 'latin-1'):
        try:
            texto = bruto.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if texto is None:
        raise ValueError('não foi possível ler o arquivo')
    amostra = texto[:4096]
    try:
        dialeto = csv.Sniffer().sniff(amostra, delimiters=';,|\t')
        delim = dialeto.delimiter
    except csv.Error:
        delim = ';' if amostra.count(';') >= amostra.count(',') else ','
    return list(csv.reader(io.StringIO(texto), delimiter=delim))


def _ler_xlsx(caminho: str) -> list[list]:
    try:
        import openpyxl
    except ImportError:
        raise ValueError('para Excel, instale openpyxl ou salve como CSV')
    if os.path.getsize(caminho) > LIMITE_BYTES:
        raise ValueError('arquivo maior que 5 MB; divida a planilha')
    wb = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
    ws = wb.active
    linhas = []
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i >= LIMITE_LINHAS + 1:
            break
        linhas.append(['' if v is None else str(v) for v in row])
    wb.close()
    return linhas


def ler(caminho: str) -> list[list]:
    ext = os.path.splitext(caminho)[1].lower()
    if ext in ('.xlsx', '.xlsm'):
        return _ler_xlsx(caminho)
    if ext == '.csv':
        return _ler_csv(caminho)
    raise ValueError('formato não suportado; use .csv ou .xlsx')


# --------------------------------------------------------------- produtos

def _chaves_duplicidade(d: dict):
    """Chaves que identificam um produto, na mesma regra de `_duplicado`."""
    ean = nucleo.somente_digitos(d.get('ean'))
    sku = (d.get('sku') or '').strip().lower()
    nome = (d.get('nome') or '').strip().lower()
    marca = (d.get('marca') or '').strip().lower()
    return [
        ('ean', ean),
        ('sku', sku),
        ('nome', f'{nome}|{marca}' if nome else ''),
    ]


def _duplicado(con, d: dict):
    ean = nucleo.somente_digitos(d.get('ean'))
    sku = (d.get('sku') or '').strip()
    nome = (d.get('nome') or '').strip()
    marca = (d.get('marca') or '').strip()
    if ean:
        r = con.execute('SELECT id FROM produtos WHERE ean=? AND ativo=1', (ean,)).fetchone()
        if r:
            return r
    if sku:
        r = con.execute('SELECT id FROM produtos WHERE sku=? COLLATE NOCASE AND ativo=1',
                        (sku,)).fetchone()
        if r:
            return r
    if nome:
        r = con.execute(
            'SELECT id FROM produtos WHERE nome=? COLLATE NOCASE AND marca=? COLLATE NOCASE '
            'AND ativo=1', (nome, marca)).fetchone()
        if r:
            return r
    return None


def _validar_linha_produto(d: dict) -> tuple[str, str]:
    nome = d.get('nome', '').strip()
    if not nome:
        return 'sem nome', ''
    try:
        custo = nucleo.para_centavos(d.get('custo') or 0)
        preco = nucleo.para_centavos(d.get('preco') or 0)
        if custo < 0 or preco < 0:
            raise ValueError
    except ValueError:
        return 'custo/preço inválido', ''
    if preco <= 0:
        return 'sem preço de venda', ''
    if d.get('data_compra'):
        try:
            d['data_compra'] = cadastros.data_iso(d['data_compra'], 'data da compra')
        except ValueError:
            return 'data da compra inválida', ''
    if d.get('quantidade') not in (None, ''):
        try:
            nucleo.inteiro(d['quantidade'], 'quantidade', 0, 1_000_000)
        except ValueError:
            return 'quantidade inválida', ''
    return '', ''


# --------------------------------------------------------------- clientes

def _consentimento_valor(valor) -> str:
    s = _norm(valor)
    if s in ('sim', 's', '1', 'true', 'verdadeiro', 'yes', 'y', 'autorizado', 'aceito'):
        return 'sim'
    if s in ('nao', 'n', '0', 'false', 'falso', 'no', 'negado'):
        return 'nao'
    return ''


def _validar_linha_cliente(d: dict) -> tuple[str, str]:
    nome = (d.get('nome') or '').strip()
    if not nome:
        return 'sem nome', ''
    doc = nucleo.somente_digitos(d.get('documento'))
    if doc and not nucleo.documento_valido(doc):
        return 'CPF/CNPJ inválido', ''
    if d.get('email') and not nucleo.email_valido(d['email']):
        return 'e-mail inválido', ''
    if not d.get('tipo'):
        d['tipo'] = 'PJ' if len(doc) == 14 else 'PF'
    d['documento'] = doc
    cons = _consentimento_valor(d.get('consentimento'))
    if cons:
        d['consentimento'] = cons
    elif 'consentimento' in d:
        d['consentimento'] = 'nao'
    return '', ''


def _cliente_existente(con, d: dict):
    doc = nucleo.somente_digitos(d.get('documento'))
    if doc:
        r = con.execute('SELECT * FROM clientes WHERE documento=? AND ativo=1', (doc,)).fetchone()
        if r:
            return r
    nome = (d.get('nome') or '').strip()
    if nome:
        return con.execute('SELECT * FROM clientes WHERE nome=? COLLATE NOCASE AND ativo=1',
                           (nome,)).fetchone()
    return None


# --------------------------------------------------------------- veículos

def _validar_linha_veiculo(con, d: dict) -> tuple[str, str, dict | None]:
    placa = nucleo.placa_normalizada(d.get('placa') or '')
    if not placa:
        return 'sem placa', '', None
    d['placa'] = placa
    nome_cli = (d.get('cliente') or '').strip()
    cli = con.execute('SELECT * FROM clientes WHERE nome=? COLLATE NOCASE AND ativo=1',
                      (nome_cli,)).fetchone() if nome_cli else None
    if not cli:
        return ('cliente não encontrado' if nome_cli else 'sem cliente'), '', None
    for campo, rotulo in (('ano_fab', 'ano de fabricação'), ('ano_mod', 'ano modelo')):
        if d.get(campo) not in (None, ''):
            try:
                if not (1900 <= int(float(str(d[campo]).replace(',', '.'))) <= 2100):
                    raise ValueError
                d[campo] = str(int(float(str(d[campo]).replace(',', '.'))))
            except ValueError:
                return f'{rotulo} inválido', '', None
    if d.get('km') not in (None, ''):
        try:
            d['km'] = str(nucleo.inteiro(str(d['km']).replace('.', '').replace(',', ''),
                                         'quilometragem', 0, 5_000_000))
        except ValueError:
            return 'quilometragem inválida', '', None
    return '', '', cli


# --------------------------------------------------------------- prévia

def prever_entidade(con, entidade: str, caminho: str, mapeamento: dict | None = None,
                    atualizar: bool = True) -> dict:
    """Lê a planilha e devolve a prévia sem gravar nada. Erros de cabeçalho viram `erro`."""
    if entidade not in SINONIMOS_POR_ENTIDADE:
        raise ValueError('tipo de importação desconhecido')
    sinonimos = SINONIMOS_POR_ENTIDADE[entidade]
    linhas = ler(caminho)
    cabecalho = linhas[0] if linhas else []
    if mapeamento is None:
        mapa = _mapa_colunas(cabecalho, sinonimos)
    else:
        mapa = {int(k): v for k, v in (mapeamento or {}).items() if v}
    if not isinstance(con, dict):
        # compatibilidade: em alguns lugares antigos só se usa o preview; con é conexão
        pass
    resultado = {
        'entidade': entidade, 'cabecalho': cabecalho, 'mapa': mapa,
        'campos': list(sinonimos.keys()),
        'rotulos': {c: ROTULOS_CAMPOS.get(c, c) for c in sinonimos},
        'linhas': [], 'novos': 0, 'atualizados': 0, 'duplicados': 0, 'invalidos': 0,
        'erro': '', 'cabecalho_modelo': CABECALHO_MODELO,
    }
    if not linhas:
        resultado['erro'] = 'planilha vazia'
        return resultado
    exigido = 'placa' if entidade == 'veiculos' else 'nome'
    if exigido not in mapa.values():
        falta = 'uma coluna de placa' if entidade == 'veiculos' else 'uma coluna "nome" ou "produto"'
        resultado['erro'] = f'a planilha precisa de {falta}'
        return resultado

    vistos = {'ean': set(), 'sku': set(), 'nome': set(), 'documento': set(), 'placa': set()}
    for n, bruta in enumerate(linhas[1:LIMITE_LINHAS + 1], start=2):
        if not any(str(c).strip() for c in bruta):
            continue
        d = {campo: (bruta[i] if i < len(bruta) else '') for i, campo in mapa.items()}
        d = {k: ('' if v is None else str(v).strip()) for k, v in d.items()}
        item = {'linha': n, 'dados': d, 'status': 'novo', 'motivo': '', 'id': ''}
        achado = None
        if entidade == 'produtos':
            motivo, _ = _validar_linha_produto(d)
            if motivo:
                item.update(status='invalido', motivo=motivo)
            else:
                chaves = _chaves_duplicidade(d)
                if any(vistos[tipo] and chave and chave in vistos[tipo] for tipo, chave in chaves):
                    item.update(status='duplicado', motivo='repetido no arquivo')
                else:
                    achado = _duplicado(con, d)
                    if achado:
                        item.update(status='atualizado' if atualizar else 'duplicado',
                                    motivo='já cadastrado' if atualizar else 'já cadastrado',
                                    id=achado['id'])
                    else:
                        for tipo, chave in chaves:
                            if chave:
                                vistos[tipo].add(chave)
        elif entidade == 'clientes':
            motivo, _ = _validar_linha_cliente(d)
            if motivo:
                item.update(status='invalido', motivo=motivo)
            else:
                doc = nucleo.somente_digitos(d.get('documento'))
                nome = (d.get('nome') or '').strip().lower()
                chaves = [('documento', doc), ('nome', nome)]
                if any(vistos[t] and k and k in vistos[t] for t, k in chaves):
                    item.update(status='duplicado', motivo='repetido no arquivo')
                else:
                    achado = _cliente_existente(con, d)
                    if achado:
                        item.update(status='atualizado' if atualizar else 'duplicado',
                                    motivo='já cadastrado', id=achado['id'])
                    else:
                        for t, k in chaves:
                            if k:
                                vistos[t].add(k)
        else:
            motivo, _cli, _ = _validar_linha_veiculo(con, d)
            if motivo:
                item.update(status='invalido', motivo=motivo)
            else:
                placa = d['placa']
                if placa in vistos['placa']:
                    item.update(status='duplicado', motivo='repetido no arquivo')
                else:
                    vistos['placa'].add(placa)
                    achado = con.execute('SELECT id FROM veiculos WHERE placa=? AND ativo=1',
                                         (placa,)).fetchone()
                    if achado:
                        item.update(status='atualizado' if atualizar else 'duplicado',
                                    motivo='já cadastrado', id=achado['id'])
        resultado['linhas'].append(item)
        chave = {'novo': 'novos', 'atualizado': 'atualizados', 'duplicado': 'duplicados',
                 'invalido': 'invalidos'}[item['status']]
        resultado[chave] += 1
    return resultado


def prever(con, caminho: str) -> dict:
    """Prévia de produtos (compatível com a versão anterior: duplicados ficam de fora)."""
    r = prever_entidade(con, 'produtos', caminho, atualizar=False)
    if r.get('erro'):
        raise ValueError(r['erro'])
    return r


# --------------------------------------------------------------- gravação

def _mesclar(dados_existentes: dict, novos: dict, ignorar=()) -> dict:
    base = dict(dados_existentes)
    for k, v in (novos or {}).items():
        if k in ignorar:
            continue
        if v is None:
            continue
        if isinstance(v, str) and not v.strip():
            continue
        base[k] = v
    return base


def _produto_form(row) -> dict:
    def reais(c):
        return f'{int(c or 0) / 100:.2f}'.replace('.', ',')
    return {
        'nome': row['nome'], 'marca': row['marca'], 'categoria': row['categoria'],
        'unidade': row['unidade'], 'sku': row['sku'], 'ean': row['ean'], 'oem': row['oem'],
        'cod_fabricante': row['cod_fabricante'], 'ncm': row['ncm'] if 'ncm' in row.keys() else '',
        'custo': reais(row['custo_centavos']), 'preco': reais(row['preco_centavos']),
        'estoque_min': str(row['estoque_min']), 'estoque_max': str(row['estoque_max']),
        'localizacao': row['localizacao'], 'fornecedor': row['fornecedor'],
        'data_compra': row['data_compra'] or '',
    }


def importar(con, itens: list[dict], atualizar: bool = False) -> dict:
    """Grava apenas as linhas aprovadas: 'novo' (e 'atualizado' quando atualizar=True)."""
    nucleo.exigir('produto_editar')
    criados = atualizados = entradas = 0
    erros = []
    for item in itens:
        status = item.get('status')
        if status == 'novo':
            d = item.get('dados', {})
            try:
                pid = cadastros.salvar_produto(con, d)
                criados += 1
                qtd = nucleo.inteiro(d.get('quantidade'), 'quantidade', 0, 1_000_000)
                if qtd > 0:
                    custo = nucleo.para_centavos(d.get('custo') or 0)
                    estoque.entrada(con, pid, qtd, custo, 'Carga inicial por importação',
                                    'importacao', '')
                    entradas += qtd
            except Exception as e:
                erros.append(f'linha {item.get("linha")}: {e}')
        elif status == 'atualizado' and atualizar:
            try:
                row = con.execute('SELECT * FROM produtos WHERE id=?', (item.get('id'),)).fetchone()
                if not row:
                    raise ValueError('produto não encontrado')
                merged = _mesclar(_produto_form(row), item.get('dados', {}), ignorar=('quantidade',))
                cadastros.salvar_produto(con, merged, row['id'])
                atualizados += 1
            except Exception as e:
                erros.append(f'linha {item.get("linha")}: {e}')
    with db.transacao(con):
        nucleo.auditar(con, 'importacao_produtos', 'produto', '',
                       f'{criados} criados, {atualizados} atualizados, {entradas} unidades, {len(erros)} erros')
    return {'criados': criados, 'atualizados': atualizados, 'unidades': entradas, 'erros': erros}


def _cliente_form(row) -> dict:
    return {
        'nome': row['nome'], 'tipo': row['tipo'], 'documento': row['documento'],
        'telefone': row['telefone'], 'whatsapp': row['whatsapp'], 'email': row['email'],
        'endereco': row['endereco'], 'observacoes': row['observacoes'],
        'consentimento': 'sim' if row['consentimento'] else 'nao',
    }


def _veiculo_form(row) -> dict:
    return {
        'cliente_id': row['cliente_id'], 'placa': row['placa'], 'marca': row['marca'],
        'modelo': row['modelo'], 'versao': row['versao'], 'ano_fab': row['ano_fab'] or '',
        'ano_mod': row['ano_mod'] or '', 'motor': row['motor'], 'combustivel': row['combustivel'],
        'cambio': row['cambio'], 'km': row['km'] if row['km'] is not None else '',
        'chassi': row['chassi'], 'cor': row['cor'], 'observacoes': row['observacoes'],
    }


def importar_clientes(con, itens: list[dict], atualizar: bool = True) -> dict:
    nucleo.exigir('cliente_editar')
    criados = atualizados = 0
    erros = []
    for item in itens:
        status = item.get('status')
        if status not in ('novo', 'atualizado'):
            continue
        if status == 'atualizado' and not atualizar:
            continue
        d = item.get('dados', {})
        try:
            if status == 'novo':
                dados = {k: v for k, v in d.items() if k != 'consentimento'}
                dados['consentimento'] = 1 if _consentimento_valor(d.get('consentimento')) == 'sim' else 0
                cadastros.salvar_cliente(con, dados)
                criados += 1
            else:
                row = cadastros.cliente(con, item.get('id'))
                if not row:
                    raise ValueError('cliente não encontrado')
                merged = _mesclar(_cliente_form(row), d, ignorar=('consentimento',))
                cons = _consentimento_valor(d.get('consentimento'))
                merged['consentimento'] = (1 if cons == 'sim' else 0) if cons else int(row['consentimento'])
                cadastros.salvar_cliente(con, merged, row['id'])
                atualizados += 1
        except Exception as e:
            erros.append(f'linha {item.get("linha")}: {e}')
    with db.transacao(con):
        nucleo.auditar(con, 'importacao_clientes', 'cliente', '',
                       f'{criados} criados, {atualizados} atualizados, {len(erros)} erros')
    return {'criados': criados, 'atualizados': atualizados, 'erros': erros}


def importar_veiculos(con, itens: list[dict], atualizar: bool = True) -> dict:
    nucleo.exigir('cliente_editar')
    criados = atualizados = 0
    erros = []
    for item in itens:
        status = item.get('status')
        if status not in ('novo', 'atualizado'):
            continue
        if status == 'atualizado' and not atualizar:
            continue
        d = item.get('dados', {})
        try:
            motivo, _cli, cli = _validar_linha_veiculo(con, dict(d))
            if motivo or cli is None:
                raise ValueError(motivo or 'cliente não encontrado')
            if status == 'novo':
                dados = dict(d)
                dados['cliente_id'] = cli['id']
                cadastros.salvar_veiculo(con, dados)
                criados += 1
            else:
                row = cadastros.veiculo(con, item.get('id'))
                if not row:
                    raise ValueError('veículo não encontrado')
                merged = _mesclar(_veiculo_form(row), d, ignorar=('cliente', 'placa'))
                merged['cliente_id'] = cli['id']
                cadastros.salvar_veiculo(con, merged, row['id'])
                atualizados += 1
        except Exception as e:
            erros.append(f'linha {item.get("linha")}: {e}')
    with db.transacao(con):
        nucleo.auditar(con, 'importacao_veiculos', 'veiculo', '',
                       f'{criados} criados, {atualizados} atualizados, {len(erros)} erros')
    return {'criados': criados, 'atualizados': atualizados, 'erros': erros}


def importar_entidade(con, entidade: str, itens: list[dict], atualizar: bool = True) -> dict:
    if entidade == 'produtos':
        return importar(con, itens, atualizar=atualizar)
    if entidade == 'clientes':
        return importar_clientes(con, itens, atualizar=atualizar)
    if entidade == 'veiculos':
        return importar_veiculos(con, itens, atualizar=atualizar)
    raise ValueError('tipo de importação desconhecido')

# Catálogo de peças da FMG Peças: padrão de preenchimento

Padrão para o responsável pelo estoque organizar as peças da **autopeças FMG Peças** e carregar no **Oficina 360**. A planilha modelo está em:

`C:\Users\mifer\OpenBot\Shared\oficina360\modelo_produtos.csv`

> **Regra de ouro:** só entra código, aplicação, marca e valor confirmados. Se não souber, deixe o campo vazio e escreva `[A CONFIRMAR]` no fim do nome do produto. Nunca complete um código OEM, EAN ou aplicação "no chute".

As três linhas do arquivo modelo são fictícias, estão marcadas com `[EXEMPLO]` e servem só para mostrar o formato. Apague-as antes de importar o estoque real.

## 1. Uma linha por produto

Cada linha da planilha é **um produto vendável**, identificado por um SKU. Não é uma linha por carro nem uma linha por fornecedor.

- A mesma peça que serve em vários veículos é um produto só. A lista de veículos vai para a aba **Compatibilidade** do cadastro, depois da importação, e não nesta planilha.
- Marca diferente, medida diferente, lado esquerdo/direito ou dianteiro/traseiro são produtos diferentes quando forem itens distintos de venda.
- Um kit vendido junto recebe um SKU só. Se as peças também são vendidas separadas, cada uma tem o seu SKU.
- O mesmo produto comprado de dois fornecedores continua sendo um produto só.

## 2. Categorias

Use exatamente o nome de uma das categorias abaixo na coluna `categoria`. Uma peça fica em uma categoria só, pela função principal.

| Categoria | Prefixo do SKU | O que entra | Exemplos de tipo de peça |
|---|---|---|---|
| Freios | FRE | Componentes do sistema de freio | pastilha, disco, tambor, lona, cilindro de roda, pinça, flexível |
| Suspensão e direção | SUS | Suspensão, rodas e direção | amortecedor, mola, bandeja, pivô, terminal, bieleta, coxim, rolamento de roda, caixa de direção |
| Filtros | FIL | Filtros de qualquer sistema | filtro de óleo, de ar, de combustível, de cabine, de câmbio |
| Motor | MOT | Peças internas e acessórios do motor | correia dentada, tensor, junta, retentor, bomba de combustível, suporte de motor |
| Arrefecimento | ARR | Sistema que controla a temperatura do motor | radiador, mangueira, válvula termostática, bomba d'água, eletroventilador, reservatório |
| Elétrica e ignição | ELE | Energia, partida, carga, sensores e ignição | bateria, alternador, motor de partida, vela, cabo de vela, bobina, sensor, lâmpada avulsa, fusível |
| Transmissão e embreagem | TRA | Embreagem, câmbio e transmissão | disco de embreagem, platô, atuador, rolamento, homocinética, coifa, peças internas de câmbio |
| Lubrificantes e fluidos | LUB | Óleos, graxas e líquidos | óleo de motor, óleo de câmbio, fluido de freio, fluido de direção, aditivo de radiador, graxa |
| Ar-condicionado | ACD | Sistema de climatização, sem os filtros | compressor, condensador, evaporador, válvula de expansão, mangueira, gás refrigerante |
| Carroceria e acabamento | CAR | Lataria, peças externas e acabamento | para-choque, capô, paralama, farol completo, lanterna completa, grade, retrovisor, maçaneta, friso |
| Universais e acessórios | UNI | Itens vendidos sem aplicação por veículo | parafuso, porca, arruela, abraçadeira, palheta universal, terminal elétrico de uso geral |

Regras para não misturar categorias:

- Fluido de freio fica em **Lubrificantes e fluidos**. Fluido de arrefecimento também.
- Filtro de cabine fica em **Filtros**, não em Ar-condicionado.
- Lâmpada avulsa fica em **Elétrica e ignição**. Farol ou lanterna completo fica em **Carroceria e acabamento**.
- Palheta com encaixe para um veículo específico não é universal: vai para a categoria do sistema ou para **Universais e acessórios** apenas se realmente não tiver aplicação. Na dúvida, deixe `[A CONFIRMAR]`.
- A lista de categorias é fechada. Se aparecer uma família que não cabe em nenhuma, fale com o responsável pelo catálogo antes de criar uma categoria nova.
- Serviços de mão de obra não entram nesta planilha.

## 3. Nome do produto: tipo + aplicação + marca

Para peça específica, use três blocos separados por hífen com espaços:

```text
Tipo e variante - Aplicação - Marca da peça
```

- **Tipo e variante:** o nome pelo qual o balcão procura, começando pelo tipo de peça. Ex.: "Filtro de óleo", "Pastilha de freio dianteira", "Amortecedor traseiro esquerdo". Inclua a característica que distingue uma variante da outra (posição, lado, medida, quantidade de pinos, com ou sem suporte) quando ela existir e estiver confirmada.
- **Aplicação:** marca e modelo do veículo, motorização e faixa de anos, só quando confirmados em fonte. Ex.: `<marca do veículo> <modelo> <motorização> <ano inicial> a <ano final>`. Se forem muitas aplicações, coloque no nome a principal ou uma descrição curta e estável, e cadastre as demais na aba **Compatibilidade**.
- **Marca da peça:** o fabricante do componente, não a marca do carro. Ex.: "Marca Exemplo". Se a peça não tiver marca identificada, deixe `marca` vazio e marque `[A CONFIRMAR]`.

Para peça universal, a aplicação é a **característica técnica** que permite escolher a peça, nunca um carro:

```text
Tipo e medida ou especificação - Marca da peça
```

Cuidados com o texto:

- O nome deve ficar com no máximo **120 caracteres**, contando espaços e o marcador `[A CONFIRMAR]`. Prefira nomes curtos e específicos.
- Não use `;` dentro de um campo: ele é o separador do arquivo. Use vírgula ou hífen se precisar.
- Não coloque preço, fornecedor, promoção, prateleira, garantia nem "oferta" no nome.
- "Original", "genuína", "linha leve" ou "linha pesada" só entram se forem verdade e ajudarem a identificar a peça. Não use como enfeite.
- A aplicação escrita no nome é uma descrição comercial. Ela **não** confirma compatibilidade no sistema: a confirmação fica na aba **Compatibilidade**, com marca, modelo, ano, motorização e posição preenchidos a partir de fonte segura.

Exemplos fictícios somente para mostrar o formato:

| Situação | Exemplo |
|---|---|
| Específica | `Pastilha de freio dianteira - Veículo Exemplo 2.0 2018 a 2020 - Marca Exemplo` |
| Universal | `Abraçadeira de nylon 200 mm - Marca Exemplo` |
| Dado ainda não confirmado | `Filtro de combustível - Marca Exemplo [A CONFIRMAR]` |

"Veículo Exemplo" e "Marca Exemplo" são fictícios. Não use esses nomes no cadastro real.

## 4. Unidades e quantidade

A coluna `unidade` é só um rótulo de como a peça é vendida. Ela não muda a conta do estoque e não permite vender meia unidade.

| Código | Usar quando a venda for | Exemplo de uso |
|---|---|---|
| UN | Uma unidade avulsa ou uma embalagem individual. É o padrão se a coluna ficar vazia | um filtro, uma bateria, uma caixa fechada com 10 parafusos |
| PAR | O produto é vendido como par | um par de amortecedores cadastrado como um item só |
| JG | Um jogo de peças relacionadas, vendido junto | jogo de pastilhas de freio |
| KIT | Um kit montado ou completo, vendido como um item | kit de embreagem, kit de correia dentada |
| L | Litro de líquido vendido a granel | óleo por litro, somente em litros inteiros |
| KG | Quilograma vendido a granel | graxa por quilo, somente em quilos inteiros |
| M | Metro de produto vendido por metro | mangueira ou cabo, somente em metros inteiros |

Regras práticas:

- Óleo ou fluido em embalagem fechada de 1 L vendido como frasco: use **UN** e escreva "1 L" no nome. Use **L** só para venda medida em litros inteiros.
- Produto vendido por metro ou quilo também só aceita quantidade inteira. Não escreva `0,5`, `1,5` ou `2 kg` na coluna `quantidade`.
- Para caixa fechada, use **UN** e registre o conteúdo no nome, por exemplo "caixa com 10 unidades".
- `quantidade` é o saldo inicial, em número inteiro de 0 a 1.000.000. Vazio ou 0 cadastra o produto sem movimentar estoque. Acima de zero, a importação lança uma entrada de carga inicial com o custo informado.

## 5. Padrão de SKU

O SKU é o código interno da FMG Peças. Ele não é o código OEM, não é o EAN e não é o código do fornecedor.

```text
<prefixo da categoria>-<quatro dígitos>
```

- O prefixo está na tabela de categorias da seção 2. Exemplos de formato: `FRE-0001`, `FIL-0001`, `SUS-0001`.
- Os quatro dígitos são um número sequencial dentro da categoria, começando em `0001`.
- Use maiúsculas, dígitos e hífen, sem espaços e sem acentos. O SKU pode ter até 40 caracteres, mas o padrão curto basta.
- Um SKU pertence a um único produto. Não mude o código de uma peça já cadastrada para "arrumar" o padrão.
- Se a peça sair de linha, não reutilize o código dela em outra peça. O próximo item usa o número seguinte.
- Kit ou jogo usa o prefixo da categoria principal: kit de embreagem em `TRA`, kit de correia dentada em `MOT`.
- SKU é único mesmo se mudarem maiúsculas e minúsculas. `fre-0001` e `FRE-0001` contam como o mesmo código na importação.
- Os códigos `EXE-...` do arquivo modelo são reservados aos exemplos fictícios. Apague essas linhas; não use `EXE` em peça real.

## 6. Planilha modelo: coluna por coluna

Arquivo: `C:\Users\mifer\OpenBot\Shared\oficina360\modelo_produtos.csv`
Codificação: **UTF-8**. Separador: **ponto e vírgula (`;`)**. A primeira linha é o cabeçalho e não deve ser alterada nem apagada.

Cabeçalho do arquivo:

```text
nome;marca;categoria;unidade;sku;ean;oem;custo;preço venda;quantidade;fornecedor;data da compra
```

> **Atenção ao nome da coluna de preço:** no arquivo ela está como `preço venda`, sem o "de". É a grafia que a importação atual reconhece. Se você renomear para `preço de venda`, a coluna é ignorada e todas as linhas ficam sem preço. O campo continua sendo o preço de venda do produto. A coluna `unidade` foi incluída porque o importador já a aceita; se ficar vazia, o sistema usa `UN`.

| Coluna | Como preencher | O que o sistema faz |
|---|---|---|
| `nome` | Siga a seção 3. Máximo de 120 caracteres. Se faltar dado, termine com `[A CONFIRMAR]` | Campo obrigatório. Guarda o nome do produto |
| `marca` | Marca de quem fabrica a peça, não a marca do veículo. Sem marca confirmada, deixe vazio e marque `[A CONFIRMAR]` no nome. Máximo de 60 caracteres | Guarda a marca no produto |
| `categoria` | Um nome exato da seção 2. Máximo de 60 caracteres | Guarda a categoria. A importação não obriga a usar a lista, então a disciplina é manual |
| `unidade` | Um código da seção 4: `UN`, `PAR`, `JG`, `KIT`, `L`, `KG` ou `M`. Vazio vira `UN`. Máximo de 6 caracteres | Guarda a unidade de venda |
| `sku` | Código interno no padrão `CAT-NNNN`, único. Máximo de 40 caracteres | Identifica o produto. SKU repetido de produto já ativo faz a linha ser tratada como duplicada |
| `ean` | Código de barras da embalagem, só se estiver legível na peça ou na nota. Se não houver, deixe vazio. Nunca invente dígitos | Guarda o EAN. No Excel, formate a coluna como Texto antes de digitar para não perder zeros à esquerda |
| `oem` | Código da montadora, somente copiado de etiqueta, catálogo confiável ou documento do veículo. Se não tiver certeza, deixe vazio e marque `[A CONFIRMAR]` no nome | Guarda o OEM no produto. OEM é diferente de SKU, EAN e código do fornecedor |
| `custo` | Quanto custou uma unidade, em reais. Use vírgula para centavos: `18,90`. Se não estiver confirmado, deixe vazio; o sistema lê vazio como zero | Custo unitário. Só use margem depois de confirmar, pois custo vazio distorce a margem |
| `preço venda` | Preço de venda de uma unidade, em reais, com vírgula: `29,90`. É obrigatório e precisa ser maior que zero para a linha entrar | Preço de venda. Linha sem preço ou com zero fica inválida na prévia e não é importada. Se ainda não sabe o preço, deixe vazio e marque `[A CONFIRMAR]`; importe só quando definir |
| `quantidade` | Saldo inicial em número inteiro de unidades de venda: `0`, `1`, `12`. Não use vírgula, ponto, "unidades" nem "a confirmar". Máximo de 1.000.000 | Vazio vale zero. Acima de zero, gera entrada de estoque "Carga inicial por importação" com a data e hora do momento da importação |
| `fornecedor` | Nome do fornecedor que vendeu a mercadoria, de forma padronizada. Se não souber, deixe vazio e marque `[A CONFIRMAR]` no nome. Máximo de 80 caracteres | Guarda só um texto no cadastro do produto. Não cria fornecedor nem compra |
| `data da compra` | Data em que a mercadoria foi comprada, no formato `DD/MM/AAAA`, por exemplo `05/03/2026`. Só preencha se for a data real | **Não é lido pela importação nesta versão.** A data fica só na sua planilha. O cadastro do produto já tem o campo "Data da compra", mas a importação ainda não o preenche. Veja a seção 8 |

Sobre dinheiro:

- Escreva os valores com vírgula decimal e sem símbolo de moeda: `18,90`, `1234,56`. Pode usar ponto de milhar em valores grandes: `1.234,56`.
- Não use `R$` dentro da célula por rotina; o importador até remove o símbolo, mas é mais seguro digitar só o número.
- Não use negativo, texto ou "a confirmar" nas colunas `custo`, `preço venda` e `quantidade`.

Sobre campos vazios e `[A CONFIRMAR]`:

- O marcador `[A CONFIRMAR]` vai no fim do `nome`, porque é o único lugar visível na tela e nas etiquetas sem criar coluna nova. Ele começa a valer para todo dado ainda pendente do produto. Ex.: `Filtro de combustível - Marca Exemplo [A CONFIRMAR]`.
- Deixe o campo duvidoso realmente vazio na coluna dele. Nunca escreva "a confirmar" em `custo`, `preço venda`, `quantidade` ou `ean`: esses campos precisam de número ou ficam vazios.
- Remova o marcador do nome quando os dados pendentes forem confirmados. Se a peça não tem OEM porque não se aplica, o OEM pode ficar vazio sem marcador; o marcador é para informação que falta descobrir.
- Dado confirmado substitui o vazio. Não copie o número do anúncio sem conferir a fonte.

## 7. Como preencher e importar com segurança

1. **Faça uma cópia da planilha modelo** com o nome da loja e a data, para manter a original limpa.
2. **Apague as três linhas `[EXEMPLO]`**. Elas são fictícias e não podem ir para o sistema real.
3. **Preencha uma peça por linha**, conferindo na peça, etiqueta, embalagem ou nota. Na dúvida, deixe o campo vazio e use `[A CONFIRMAR]` no nome.
4. **Confira o SKU**: todo produto real deve ter um código único no padrão. Verifique também se o mesmo EAN ou o mesmo par nome + marca não aparece em duas linhas do arquivo. A prévia não acusa repetição dentro do próprio arquivo.
5. **Confira os números**: preço de venda maior que zero, custo não negativo, quantidade inteira. O custo não pode ser maior que dez vezes o preço de venda; o sistema recusa essa linha na gravação.
6. **Salve como CSV UTF-8 com ponto e vírgula.** No Excel, abra por **Dados → Obter dados → De texto/CSV**, escolha codificação UTF-8 e delimitador `;`. Evite salvar como "CSV comum" se ele trocar a codificação ou o separador. Se os acentos aparecerem trocados, não salve: reabra como UTF-8. Confira no Bloco de Notas se a primeira linha ainda tem todos os nomes separados por `;` e com `preço venda` sem o "de".
7. **Abra Oficina 360 → Produtos e peças → Importar planilha** e escolha o arquivo. O limite é de 5 MB e 5.000 linhas; acima disso, divida a planilha.
8. **Leia a prévia antes de confirmar.** Ela mostra linhas novas, duplicadas e inválidas. Só as novas entram. Linhas com preço vazio ficam inválidas com o motivo "sem preço de venda": complete o preço na planilha e importe de novo quando estiver confirmado.
9. **Confirme a importação** apenas com as linhas novas que você reconhece. Esta carga é de produto e saldo inicial, não de compra: o fornecedor fica só no cadastro do produto e a data da compra é ignorada pela importação nesta versão.
10. **Complete o cadastro no sistema** com o que a planilha não leva: estoque mínimo, estoque máximo, localização, código do fabricante e compatibilidade confirmada, quando fizer sentido. A compatibilidade é cadastrada à mão, na tela do produto, somente com fonte segura.

O que a importação considera duplicado: EAN já existente em produto ativo, SKU já existente (sem diferenciar maiúsculas) ou mesmo nome + marca de produto ativo. Duplicado não atualiza o produto existente; para corrigir um produto já cadastrado, edite-o na tela.

## 8. Lacunas da importação atual (para o oficina dev)

Conferido em `sistema/importacao.py`, `sistema/cadastros.py`, `sistema/nucleo.py`, `sistema/estoque.py` e `sistema/db.py` em 18/12/2026.

| Coluna pedida | Situação atual | Efeito | O que falta |
|---|---|---|---|
| `preço venda` (assim no modelo) | Aceita. Normalizada vira `preco venda`, que está em `SINONIMOS['preco']` | Preço lido e gravado corretamente | Nada para esta grafia. O modelo a usa para ser compatível hoje |
| `preço de venda` (com "de") | **Não lida.** Normalizada vira `preco de venda`, que não está em `SINONIMOS['preco']` | A coluna é ignorada em silêncio; toda linha fica inválida por "sem preço de venda". O mesmo vale para `preco de venda` | Incluir `preço de venda` e `preco de venda` nos sinônimos de `preco`, ou rejeitar cabeçalho desconhecido com aviso |
| `data da compra` | **Não lida pela importação.** Não existe sinônimo para ela em `SINONIMOS`. O destino já foi criado no cadastro: a migração v5 adicionou `produtos.data_compra`, `cadastros.salvar_produto` aceita `DD/MM/AAAA` e grava `AAAA-MM-DD`, e a tela já mostra o campo "Data da compra" | A coluna é descartada em silêncio na prévia. Mesmo com a data preenchida na planilha, o produto importado fica com `data_compra` vazia. A entrada de estoque da carga inicial usa a data e hora do momento da importação (`db.agora()`) e não cria registro em `compras` | Ligar a coluna ao campo que já existe: incluir `data da compra` (e `data_compra`) nos sinônimos, validar na prévia com a mesma regra do cadastro e repassar `data_compra` a `cadastros.salvar_produto` em `importar()`. Nenhuma coluna nova no banco é necessária para isso |

Também aceitas pelo importador, embora não estejam no modelo: `cod_fabricante` (código do fabricante), `estoque_min`, `estoque_max` e `localizacao`. O modelo usa `unidade`, que também é aceita. `data da compra` é a única coluna do modelo sem leitura.

Outros pontos observados no mesmo código, fora do escopo desta planilha:

- `prever()` não valida `quantidade` como inteiro. Em `importar()`, o produto é salvo antes da conversão da quantidade; uma quantidade inválida pode criar o produto e ainda entrar na lista de erros.
- Repetição de SKU, EAN ou nome + marca dentro do mesmo arquivo não é acusada na prévia, pois a busca de duplicados consulta apenas o banco. Duas linhas iguais no mesmo arquivo podem ser criadas.
- Comprimento máximo de campos e regra de custo maior que dez vezes o preço só são cobrados na gravação, não na prévia. Por isso a conferência manual da seção 7 importa.

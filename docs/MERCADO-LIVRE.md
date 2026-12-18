# Mercado Livre: núcleo local

Esta fatia entrega o **núcleo** da integração dentro do aplicativo desktop, sem
credenciais reais e sem publicar anúncio. Ela não substitui o backend descrito em
`Shared/oficina360/mercado-livre-requisitos.md`: a arquitetura recomendada mantém
tokens e webhook no servidor. Aqui o desktop fala direto com a API para permitir
teste e uso assistido; os limites estão no fim deste documento.

## O que está implementado

| Peça | Onde | Comportamento |
|---|---|---|
| Migração v4 | `sistema/db.py` | `produtos.ml_item_id/ml_variation_id/ml_status`, `vendas.canal/venda_externa_id`, `ml_config`, `ml_pedidos` |
| OAuth | `sistema/mercado_livre.py` | `auth_url` (PKCE S256 + `state`), `exchange_code` (aceita `code` puro, `code=...` ou a URL de retorno; envia `code_verifier`), `refresh`, `api` com renovação em 401 |
| Estoque | `push_stock` | lê o saldo do livro de movimentações: ≤ 0 → `paused`; > 0 → `active` + `available_quantity` |
| Pedidos | `pull_orders` | `GET /orders/search` dos últimos 7 dias, `seller_sku` → produto, venda `canal='ml'` e baixa única |
| Sincronização | `sync_all` | puxa pedidos e depois envia o saldo de todos os produtos vinculados |
| Tela | `sistema/ui_marketplace.py` | conexão, vínculo produto → MLB, sincronizar agora, pedidos, log, status e botão **Ajuda** com o passo a passo em janela própria |
| Thread | `sistema/app.py` | sincronização a cada **2 minutos** (`INTERVALO_SYNC = 120`), só para dono/gerente; pedido novo dispara aviso na tela com som (`notificacoes.py`) e comprovante automático se ligado em Configurações → Marketplace |

## Regras respeitadas

- **Dinheiro em centavos**: `unit_price` do ML é convertido com arredondamento para centavos.
- **Estoque é livro**: a venda do ML usa `estoque.reservar_para_venda`; nada edita saldo.
- **Uma venda baixa uma vez**: `ml_pedidos.order_id` (PK) + `vendas.venda_externa_id` (único)
  + checagem dentro da transação.
- **Cancelamento preserva histórico**: cancelar a venda do ML pela tela de vendas devolve
  o estoque pelo fluxo já existente; o pedido continua registrado.
- **Auditoria**: vínculo, envio de estoque, conexão e importação de pedido geram linha.
- **Sem anúncio novo**: o código só faz `GET` e `PUT` em item existente; não há `POST /items`.
- **Sem segredo em texto**: Secret e tokens passam pelo cofre DPAPI (`cofre.cifrar`).
- **PKCE sem gravar segredo**: o `code_verifier` fica só na memória, nunca vai para URL, log ou banco.

## OAuth: PKCE e retorno pelo Google (consultado em 18/12/2026)

Fontes oficiais:

- [Autenticação e Autorização](https://developers.mercadolivre.com.br/pt_br/autenticacao-e-autorizacao), atualizada em 07/12/2026.
- [Crie uma aplicação no Mercado Livre](https://developers.mercadolivre.com.br/pt_br/crie-uma-aplicacao-no-mercado-livre), atualizada em 14/12/2026.
- [Recomendações de Autenticação e Token](https://developers.mercadolivre.com.br/pt_br/desenvolvimento-seguro), atualizada em 30/12/2025.

**O PKCE é exigido para apps novos?** A documentação não cria uma regra por data para todo aplicativo novo. Ela diz que `code_challenge` e `code_challenge_method` (na autorização) e `code_verifier` (na troca do `code`) são opcionais e só se aplicam se o fluxo **PKCE** estiver habilitado no aplicativo; **quando habilitado, o envio passa a ser obrigatório**. O DevCenter do aplicativo da FMG Peças mostra "PKCE necessário", então para este aplicativo o PKCE está ativo e precisa ser enviado. Método usado: `S256` (SHA-256); a documentação desaconselha `plain`.

**O que o Oficina 360 faz agora:**

- `auth_url` gera um `code_verifier` aleatório (`secrets.token_urlsafe(64)`, 86 caracteres), calcula `code_challenge = BASE64URL(SHA-256(code_verifier))` sem o `=` final e inclui `code_challenge`, `code_challenge_method=S256` e `state` aleatório na URL.
- O verificador fica só na memória do aplicativo. Fechar o Oficina 360 ou salvar o aplicativo descarta a tentativa, e é preciso clicar em "Gerar URL" de novo.
- `exchange_code` envia `code_verifier` no corpo do `POST /oauth/token`, junto de `code`, `redirect_uri`, `client_id`, `client_secret` e `grant_type=authorization_code`. Em sucesso, descarta o verificador e grava os tokens cifrados; em falha, não grava tokens.
- `refresh` não muda: continua usando `grant_type=refresh_token`, sem `code_verifier`.

**A Redirect URI `https://www.google.com/` funciona?**

- A documentação exige que `redirect_uri` seja exatamente igual ao cadastrado, sem parte variável. O ML acrescenta `?code=TG-...&state=...` a essa URL. Em tese o navegador vai para `https://www.google.com/?code=TG-...&state=...`; a página do Google abre e o `code` fica na barra de endereços para copiar. Isso **não foi testado com chamada real** nesta tarefa: o aplicativo está em revisão e os testes são mockados.
- Serve para colar manualmente, mas é frágil: o Google pode redirecionar para o domínio do país, pedir captcha ou alterar a URL, e o endereço não é controlado pela loja. Uma página HTTPS estática da própria loja (que só mostre "pode fechar esta página") é mais segura. Não sabemos se trocar a Redirect URI agora reinicia a revisão do DevCenter; o mais seguro é esperar a aprovação.
- Na tela, o campo "Código ou endereço de retorno" aceita o `code` puro (`TG-...`), o trecho `code=TG-...&state=...` ou a barra de endereços inteira. O sistema extrai `code` e `state`; se o endereço não tiver `code=`, avisa e não chama o ML. Se você colar só o `code` puro, não há como conferir o `state`; se colar a URL, o `state` é comparado com o da última URL gerada.

## O que o dono precisa fornecer

1. Conta **administradora** de vendedor no ML, dados validados, site MLB.
2. Aplicativo **aprovado** no DevCenter com **App ID**, **Secret Key** e **Redirect URI** exata (HTTPS). O app já criado está "Em revisão", com PKCE habilitado, e a Redirect URI registrada é `https://www.google.com/`. O Secret só aparece depois da aprovação; é digitado na tela e fica cifrado, não vai para arquivo, log nem chat.
3. Autorização feita uma vez pelo dono: abrir a URL gerada logado como administrador, aprovar e colar o endereço de retorno (ou o `code`) sem fechar o aplicativo.
4. Para publicar de verdade, os itens da Parte B: catálogo com GTIN (ou motivo de isenção), fotos, peso e dimensões da embalagem, modo de estoque, envio, fiscal e responsável por pedido sem cota.

## Checklist depois da aprovação do aplicativo

Enquanto o aplicativo está "Em revisão", a documentação diz que os fluxos de início de sessão e de emissão de tokens retornam erro; a análise leva até **3 dias úteis**. Os passos abaixo só valem depois que ele aparecer aprovado (aba Produção habilitada). Se for rejeitado, as razões não são informadas e é possível criar um novo aplicativo.

- [ ] **1. Esperar a aprovação no DevCenter.** Não tente autorizar antes: o ML recusa a emissão de token para app em revisão.
- [ ] **2. Pegar o Secret Key.** No app aprovado, copie o Secret Key (Client Secret). Confira também o App ID (o já conhecido é `6591952961940128`) e a Redirect URI cadastrada (se ainda for a mesma, `https://www.google.com/`).
- [ ] **3. Salvar o aplicativo no Oficina 360.** Em Marketplace → Aplicativo do Mercado Livre, cole App ID, Secret Key e Redirect URI e clique em "Salvar aplicativo". O Secret fica cifrado no cofre DPAPI e nunca é exibido de volta, gravado em log ou em arquivo. Não envie o Secret por chat.
- [ ] **4. Autorizar uma vez.** Clique em "Gerar URL", abra a URL no navegador logado como administrador da conta da FMG Peças (não como operador) e aprove as permissões. Sem fechar o Oficina 360, copie a barra de endereços da página de retorno, cole no campo "Código ou endereço de retorno" e clique em "Conectar". O `code` expira rápido e só vale uma vez; se o Google abrir sem mostrar `code=TG-...` na barra, gere outra URL.
- [ ] **5. Conferir a conexão.** O status deve mostrar "Conectado (vendedor ...)". Se aparecer "autorização recusada (400)", leia a mensagem e gere uma nova URL antes de colar outro `code`.
- [ ] **6. Vincular os anúncios MLB existentes.** Em "Produtos e anúncios", selecione um produto, informe o MLB (ex.: `MLB1234567890`) e a variação, se houver; clique em "Vincular". O Oficina 360 não cria anúncio novo. Deixe o SKU do anúncio igual ao SKU do produto: é por ele que o pedido vira venda local; sem SKU no anúncio, o sistema tenta pelo MLB vinculado.
- [ ] **7. Testar estoque e pedido.** Clique em "Enviar estoque agora" em um produto vinculado e confira no ML se status e quantidade mudaram. Depois, com um pedido pago de teste, clique em "Sincronizar agora": ele deve virar uma venda local e baixar o estoque uma única vez.
- [ ] **8. Permissões e webhook.** O código atual usa `GET /users/me`, `GET /orders/search` e `PUT /items` (e variações); as permissões já escolhidas (Usuários leitura/escrita, Publicação e sincronização leitura/escrita, Venda e envios leitura) cobrem esse uso. Na 2.0.1 não há webhook público: a sincronização roda a cada 2 minutos e pelo botão manual; pedido novo gera aviso na tela com som e, se ligado em Configurações → Marketplace, um comprovante interno impresso automaticamente (ou salvo em PDF).

## O que o ML exige para publicar uma peça (consultado em 18/12/2026)

O Oficina 360 ainda **não publica anúncio** (não existe `POST /items`). Esta lista serve para preparar o cadastro e publicar manualmente na conta ou numa etapa futura. A documentação atual orienta novos desenvolvimentos de publicação a usar o modelo **User Products** ([User Products](https://developers.mercadolivre.com.br/pt_br/user-products), 17/06/2026); o código atual só altera estoque e status de anúncio existente.

| Item | O que o ML pede | Fonte oficial |
|---|---|---|
| Categoria e atributos | Categoria válida do site MLB e todos os atributos obrigatórios da categoria (marca, modelo, condição etc.). Em autopeças, a compatibilidade usa marca, modelo, ano, versão e motor do veículo; publique com as compatibilidades corretas. | [Publicar produtos](https://developers.mercadolivre.com.br/pt_br/publicacao-de-produtos) (09/01/2026); [Referências para Autopeças](https://developers.mercadolivre.com.br/pt_br/referencias-de-dominios-produtos-e-atributos-para-autopecas) (15/06/2026); [Compatibilidades de Autopeças](https://developers.mercadolivre.com.br/pt_br/compatibilidades-itens-e-produtos-de-autopecas) (12/11/2026) |
| GTIN | Consulte `GET /categories/$CATEGORY_ID/attributes`. Se `GTIN` tem `required`, é obrigatório sempre. Se tem `conditional_required`, priorize o GTIN; sem GTIN, informe `EMPTY_GTIN_REASON` (Artesanal, Kit, Não registrado ou Outro). Se a marca já tem 30 ou mais GTINs publicados, o GTIN passa a ser exigido. Em autopeças, o Part Number também é um identificador válido. Anúncio sem GTIN quando exigido pode ser moderado ou pausado. | [Identificadores de produtos](https://developers.mercadolivre.com.br/pt_br/identificadores-de-produtos) (29/12/2025) |
| Fotos | JPG, JPEG ou PNG; quantidade máxima conforme a categoria (`max_pictures_per_item`); até 10 MB por arquivo; recomendado 1200 x 1200 px; máximo 1920 x 1920 px e mínimo 500 x 500 px. Dependendo do tipo de anúncio, a foto é obrigatória. | [Imagens](https://developers.mercadolivre.com.br/pt_br/trabalhar-com-imagens) (24/03/2026) |
| Peso e dimensões | Peso e medidas da **embalagem**: `SELLER_PACKAGE_HEIGHT`, `SELLER_PACKAGE_WIDTH` e `SELLER_PACKAGE_LENGTH` em centímetros, `SELLER_PACKAGE_WEIGHT` em gramas inteiro, como texto numérico puro (ex.: `"69"`, não `"69cm"`). Em `shipping.dimensions`, formato AxBxC e peso. A categoria pode exigir; medidas irreais são rejeitadas e alguns modos de envio não permitem alterar depois. | [Itens: atributos de envio e dimensões](https://developers.mercadolivre.com.br/pt_br/guia-para-produtos/itens-atributos-de-envio-e-dimensoes) (14/08/2026) |
| Nota fiscal | Não aparece como campo obrigatório do anúncio na documentação de publicação, mas a venda exige NF-e e os anúncios precisam estar com os dados fiscais preenchidos. Para emitir, o ML pede CNPJ habilitado na Sefaz do estado, certificado digital válido e empresa registrada como MEI, Simples Nacional ou regime Normal; ele oferece emissor gratuito. Em logísticas como `drop_off`, `cross_docking` e `xd_drop_off`, a importação da NF-e é necessária para liberar a etiqueta; a partir de 01/01/2027 vale o novo fluxo de importação da NF-e emitida fora do ML. | [Como emitir as notas fiscais](https://vendedores.mercadolivre.com.br/aprender/nota/como-emitir-as-notas-fiscais-das-minhas-vendas); [Como enviar suas notas fiscais](https://vendedores.mercadolivre.com.br/nota/como-informar-as-notas-fiscais-no-mercado-livre); [Anexar Nota Fiscal](https://developers.mercadolivre.com.br/pt_br/anexar-nota-fiscal) (07/12/2026) |

Além desses itens, a publicação pede título dentro do limite da categoria (sem preço, frete ou "estoque" no título), condição do item (nova, usada ou recondicionada), preço e moeda, estoque disponível, tipo de publicação e descrição enviada depois por `POST /items/$ITEM_ID/description`. Anúncio novo não faz parte do código atual.

## Limites conhecidos desta fatia

- **Sem webhook público**: pedidos entram na varredura de 2 minutos enquanto o programa está
  aberto; o aviso é uma janela na frente com som e o comprovante automático é opcional
  (Configurações → Marketplace). O ML pode demorar a refletir; a arquitetura definitiva usa
  notificações no backend.
- **Refresh token de uso único** roda no desktop: dois computadores ou uma cópia do
  banco podem invalidar a autorização. O certo é um único desktop autorizado; para
  várias lojas, migrar para o backend.
- **Só estoque simples**: anúncio com variação recebe a quantidade na variação, mas
  contas **multiorigem** (`/user-products`) e **Full** não são tratadas.
- **Preço não é enviado**: alterar preço no ML continua manual; só status e
  quantidade são sincronizados.
- **Pedido com frete/desconto do ML**: a venda usa o preço dos itens; comissão e
  frete não entram no DRE.
- **Cancelar venda do ML no Oficina 360** devolve o estoque local, mas **não**
  cancela o pedido no Mercado Livre: isso continua sendo feito no site.
- **Sem nota fiscal** e sem etiqueta de envio.
- **Redirect URI em domínio de terceiro**: hoje é `https://www.google.com/`. Serve para copiar o `code` da barra de endereços, mas o Google pode mudar a URL e o endereço não é da loja. O teste real só será possível depois da aprovação do app.
- **PKCE vale por uma sessão**: gerar a URL e conectar precisam acontecer no mesmo Oficina 360 aberto. Fechar o app ou salvar o aplicativo obriga a gerar nova URL; o `refresh` não usa PKCE.
- **Aplicativo em revisão**: o ML recusa login e emissão de tokens enquanto o app não é aprovado.
- Testes usam HTTP mockado; nenhuma chamada real à API do ML foi feita nesta tarefa.

## Como testar sem conta

```
py -m pytest testes -q
```

`testes/test_mercado_livre.py` cobre: venda local zera e pausa, estoque volta e
reativa, pedido ML baixa uma vez e não duplica, pedido sem estoque espera e entra
depois, `sync_all` sem publicar anúncio, segredo/token cifrados, ausência de
conexão, PKCE S256 (desafio na URL, verificador só na memória e enviado na troca,
state de outra tentativa recusado, falha sem gravar token nem vazar segredo) e
extração do `code` a partir do código puro, de `code=...` ou da URL de retorno.

# Roadmap — o que está entregue e o que falta

Produto: **Torqa 2.0.1** (nome de trabalho; conferir marca e domínio antes de vender).
O Torqa é um produto comercial para várias oficinas e autopeças: a marca de cada cliente
(nome, logotipo, cor de destaque, rodapé e tipo de negócio) vem das Configurações. A FMG
Peças é a primeira cliente, não a marca do produto. O caminho de dados
`%LOCALAPPDATA%\Oficina360` e o nome `oficina360.db` foram mantidos de propósito para não
perder banco, backups nem a chave ligada ao computador.

O plano de 28 passos está em `CRONOGRAMA-UX-UI.md`; o que mudou em cada fase está em
`NOTAS-VERSAO-2.0.0.md` e o pacote de correções e pedidos do dono está em `NOTAS-VERSAO-2.0.1.md`.

## Entregue na 2.0.1 (Torqa) — 18/12/2026

- **Interface:** assistente de primeiro uso maior e centralizado, rótulos com quebra automática
  em todos os formulários, logo Torqa limpo sem a caixa branca no menu/assistente/login/licença/
  instalador, ícones do menu padronizados (laranja no ativo, cinza claro nos demais), Visão geral
  com quatro quadros compactos (OS, estoque, últimas vendas de hoje, contas a vencer em 7 dias).
- **Sem IA:** Oficina AI removida do menu, telas, Configurações, atalhos e código; dados e
  auditoria antigos preservados. Importação por planilha mantida.
- **Aparência:** A−/A+ em Configurações → Aparência, tela cheia com F11 e opção na mesma aba;
  barra superior só com "+ Novo" e os indicadores.
- **Cadastros:** CRUD completo com Novo/Editar/Excluir e auditoria em Clientes (autorização de
  contato e saldo a receber visível), Veículos, Produtos, Serviços (catálogo novo, `servicos`,
  migração v7), Fornecedores e Agenda. Exclusão segura: com histórico desativa/anonimiza; sem
  histórico apaga de verdade.
- **Financeiro:** impressão do relatório do período e das listas de contas a pagar/receber com
  logo e dados da loja (impressora ou PDF nativo); "Marcar como recebido/pago" com valor total
  ou parcial direto na lista, gerando o saldo restante em aberto.
- **Balcão:** valor recebido e desconto; pagamento parcial cria automaticamente conta a receber
  do cliente com vencimento em 30 dias; cancelamento devolve estoque e encerra a conta.
- **Impressão:** cupom nativo com cabeçalho da loja e PDF; conferência visual dos PDFs de cupom,
  OS, relatório e contas gerados por "Microsoft Print to PDF".
- **Layout:** cabeçalhos com título/subtítulo, ações principais em destaque e secundárias em
  "Mais ações ▾"; Relatórios com Produtos mais vendidos, OS por etapa e Clientes sem retorno
  com filtro de dias.
- **Marketplace:** tela limpa com botão Ajuda para as instruções; checagem a cada 2 minutos;
  aviso de pedido novo com janela e som; opção em Configurações → Marketplace de imprimir
  automaticamente um comprovante do pedido (ou salvar PDF). Sem chamadas reais à API.
- **Planilhas:** exportar CSV (`;`, UTF-8 com BOM) ou XLSX em Produtos, Clientes, Veículos,
  Fornecedores, Contas a pagar e Contas a receber; importar com prévia (novos/atualizados/
  duplicados/inválidos), mapeamento de colunas, atualização sem duplicar e sem apagar;
  "Baixar modelo de planilha" para produtos, clientes e veículos. Produtos ganharam `ncm`.
- **Entrega:** 120 testes verdes, 42 capturas sem suspeitas e sem textos cortados, instalador e
  executável 2.0.1 em `entrega/`; anteriores guardados como `*_v2.0.0_anterior.exe`.
- **Fora do escopo:** fiscal/NFC-e (aguarda o contador); webhook público do Mercado Livre e
  credenciais reais; assinatura de código.

| Fase | Estado | Observação |
|---|---|---|
| 0 — Plano | entregue | ver `ARQUITETURA.md` |
| 0.5 — Adendo | entregue | esquema, autoridade de estoque, conflito, IA |
| 1 — Fundação, estoque e balcão | **entregue** | base desde a 1.0.0, renovada na 2.0.0 |
| 2 — Oficina (OS, orçamento, agenda) | **entregue** | ficha em 6 passos na 2.0.0 |
| 3 — IA consulta e preparação | **entregue** | motor local + provedor opcional |
| 4 — Mercado Livre | **núcleo entregue** | OAuth, vínculo, estoque e pedidos; falta conta/app reais e backend para webhook |
| 5 — Compras e financeiro completo | **entregue** | fornecedores, compras, contas, DRE, Painel |
| 6 — IA execução | **parcial, entregue na 1.2.0** | produto, OS e preço em lote; catálogo em conversa em evolução pelo agente de IA |
| 7 — PWA do mecânico e portal | não iniciada | depende de backend |
| 8 — Amazon, Shopee, fiscal | não iniciada | cadastro de desenvolvedor e contador |
| 9 — Cronograma UX/UI (fases A–D, passos 1–20) | **entregue na 2.0.0** | ver `NOTAS-VERSAO-2.0.0.md` |
| 10 — Produto comercial em escala (fase E, passos 21–28) | **entregue na 2.0.0, com pendências do dono** | marca configurável, nome único, tipo de negócio, assistente, licença, atualização, suporte, pacote de venda |

## Próxima fatia recomendada

1. **Validar marca, preços e textos legais** (Torqa é nome de trabalho; política de
   privacidade é minuta; planos têm valores sugeridos). Depende do dono e de advogado(a).
2. **Backend mínimo** (autorização + webhook + cota + servidor de licenças) para o Mercado
   Livre, renovação automática e portal/PWA.
3. **Assinatura de código do `.exe`** para reduzir o aviso do Windows.
4. **NFC-e / fiscal** — depende de certificado digital e contador.

## Entregue na 2.0.0 (Torqa) — 18/12/2026

### 1.5.0 (base desta entrega)
- Produto com **data da compra** (migração v5, `produtos.data_compra`, texto ISO) e
  fornecedor visível na lista e no cadastro. Importação de planilha lê "data da compra" e
  aceita "preço de venda"; duplicados repetidos no mesmo arquivo e quantidade inválida são
  barrados na prévia.
- **Excluir produto = desativar** (exclusão lógica `ativo=0`): some das vendas, OS, compras
  e buscas novas; cadastro, saldo e histórico de estoque/vendas/OS ficam intactos. Dá para
  reativar em "Mostrar desativados". Permissão `produto_editar`, auditoria
  `produto_desativado` / `produto_reativado`.
- **Ficha da OS em 6 passos**: Cliente, Carro, Problema, Peças e serviços, Valor, Concluir.
  Menos botões, botão principal indica o próximo passo, "Mais ações" guarda Cancelar/Excluir.
  Queixa e diagnóstico passam a ser editáveis e auditados (`os_diagnostico`).
- Correção de DPI (escala 125–150%) mantida; Excluir OS encerrada mantido.

### Fase A — Base visual
- Auditoria das telas em `AUDITORIA-UI.md` com capturas em `capturas/atual/`.
- Paleta Torqa (preto, laranja #FF6A00, branco, cinza claro) e tipografia centralizadas em
  `ui_base.COR` / `FONTE` / `fs()`.
- Janela maximizada em telas normais, layout responsivo em telas pequenas.
- Ícone oficial Torqa no executável e no instalador (`instalador/torqa.ico`; o antigo ficou
  como `oficina360_anterior.ico`). Logotipos do produto na entrada, menu lateral e "Sobre".
- Tela de entrada e primeiro acesso com marca, logotipo/nome da loja e mensagens claras.

### Fase B — Navegação
- Menu lateral com ícones, grupos recolhíveis e item ativo marcado em laranja.
- Visão geral com cartões grandes (OS, contas vencidas, caixa de hoje, estoque baixo) que
  abrem a tela correspondente, ações rápidas e tabelas com atalho.
- Busca global (F2) em clientes, veículos, peças e OS, com resultado clicável/Enter.
- Atalhos de teclado visíveis na barra inferior (F1/F2/F4/F5/F6/F7, Ctrl+N/B/P, Alt+←).
- "+ Novo" na barra superior e botões nas telas: Nova OS, Nova venda, Novo produto e Novo
  cliente em um clique.

### Fase C — Telas principais
- OS simples em 6 passos (ver 1.5.0).
- Produtos com nome, valor de venda, valor de compra, data da compra, fornecedor e exclusão
  segura.
- Balcão renovado: leitor em destaque, total grande, troco grande no cupom, filtros e dica
  de uso, histórico com busca e cupom da loja.
- Tabelas com linhas mais altas, cores alternadas, colunas ajustáveis e mensagem amigável
  quando vazias; filtros visíveis.
- Formulários com obrigatórios marcados (`*`), Enter confirma / Esc fecha, foco no primeiro
  campo e erro ao lado do campo nos cadastros principais.
- Oficina AI: painel e catálogo em conversa são evoluídos em paralelo pelo agente de IA
  (fora do escopo editado aqui).

### Fase D — Acabamento
- Impressos (HTML e GDI nativo): logo, nome, cores e rodapé da loja; etiquetas com logo e
  destaque.
- Estados e avisos padronizados; confirmação antes de apagar (OS, produto, backup etc.).
- Acessibilidade: contraste (texto de botão sobre laranja ajustado para 4,5:1), botões
  A− / A+ para tamanho de letras, foco visível e navegação por Tab/Enter.
- Entrega: suíte completa, capturas em `capturas/v2.0.0/`, `entrega/Torqa.exe`,
  `entrega/Instalar_Torqa.exe` e notas da versão.

### Fase E — Produto comercial em escala
21. Marca configurável por cliente: nome, logotipo (PNG copiado para a pasta de dados),
    cor de destaque (hex validado; paleta recalculada com contraste), rodapé e tipo de
    negócio. Nada de FMG/Oficina 360 fixo no código do produto. Migração v6 adiciona
    `empresa.rodape` e `empresa.tipo_negocio` e atualiza a dupla azul antiga para preto/
    laranja só quando as cores ainda eram as padrão antigas.
22. Nome e versão em `sistema/produto.py` (`PRODUTO_NOME`, `PRODUTO_VERSAO`), usados em
    título, instalador, executável, ícone, ajuda e "Sobre". `versao.txt` do PyInstaller
    acompanha a versão 2.0.0.
23. Tipo de negócio: `oficina` esconde o Balcão; `autopecas` esconde OS, Agenda e Veículos;
    `ambos` mostra tudo. Configurável em Configurações → Empresa e marca e no assistente.
24. Primeiro uso guiado (`assistente.py`): 5 telas — Empresa, Acesso do dono, Produtos
    (importar CSV/Excel + dados de demonstração removíveis), Impressora, Backup. Nada é
    gravado antes de "Concluir". Instalações que já escolheram usar sem login não repetem
    o assistente.
25. Licença e planos (`licenca_core.py`, `licenciamento.py`, `tela_licenca.py`,
    `vendedor/licencas_torqa.py`): token Ed25519 `TRQ1...` por cliente e computador,
    chave pública embutida, teste de 7 dias com três marcas, aviso a 5 dias (licença) ou
    2 dias (teste), bloqueio total depois do prazo, relógio com tolerância de 12 h,
    renovação manual e carência offline de 5 dias reservada para futuro servidor. Sem
    cobrança real. Limites offline documentados em `LICENCIAMENTO.md`.
26. Atualização segura (`atualizacao.py`, aba Atualização): versão do produto e do banco,
    cópia automática antes de migrar (já existia em `db.abrir`), verificação opcional de
    nova versão sem baixar nada, restauração da cópia anterior à migração e passos para
    abrir com o executável `_anterior`. Ver `ATUALIZACAO.md`.
27. Suporte em escala (`diagnostico.py`, aba Suporte): diagnóstico com versões, ambiente
    e contagens, sem dados de clientes; salvar/copiar; nada enviado automaticamente.
    Base de ajuda (`AJUDA.md` e F1) e acesso remoto documentado (`ACESSO-REMOTO.md`).
28. Pacote de venda: `Torqa.exe` e `Instalar_Torqa.exe` na versão 2.0.0, página de
    apresentação (`apresentacao.html` + `APRESENTACAO.md`), planos sugeridos (valores a
    validar) e minuta de privacidade/LGPD para revisão jurídica (`POLITICA-PRIVACIDADE.md`).

## Pendências do dono (fase E e anteriores)

- Conferir marca e domínio "Torqa" (ou escolher outro nome) e registrar.
- Validar preços/planos sugeridos e textos comerciais; contratar assinatura de código.
- Revisar a política de privacidade/LGPD com advogado(a) e publicar quando houver domínio.
- Mercado Livre: App ID, Secret, Redirect URI, autorização e backend para webhook.
- Catálogo em conversa da Oficina AI (em andamento pelo agente de IA).
- Instalar/testar em um computador limpo de cliente com dados reais somente após backup.

## Entregue na 1.4.0

- Impressão direta na impressora (GDI do Windows): lista de impressoras, cópias, prévia e
  salvar PDF. Sem navegador.
- OS, orçamento e etiquetas em A4 com quebra de página automática e rodapé com número da
  página. Ícone próprio, versão 1.4.0 e última impressora lembrada.

## Entregue na 1.3.0

- Banco local criptografado (SQLCipher) com chave derivada do ID da máquina; backups
  criptografados; conversão automática e verificada de SQLite comum.
- Ferramenta do suporte (`vendedor/abrir_banco.py`) e ID copiável em Configurações → Backup.
- Impressão A4 de OS/orçamento com logo e etiquetas de gôndola.

## Entregue na 1.2.0

- Oficina AI executa com prévia/confirmação: cadastrar produto, abrir OS, reajustar preço
  em lote com desfazer; visão geral e produtos com total de unidades.

## Entregue na 1.1.0

- Fornecedores, pedido de compra, recebimento parcial conferido, conta a pagar automática,
  contas parceladas, importação CSV/Excel com prévia, bloqueio de login por 5 minutos.

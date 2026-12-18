# Notas da versão 2.0.0 — Torqa

Data: 18/12/2026 · Produto: **Torqa** (nome de trabalho; conferir marca e domínio antes de
vender). A FMG Peças é a primeira cliente; o nome, o logotipo, a cor e o rodapé da loja
saem das Configurações, não do código.

## Resultado dos testes

`py -m pytest testes -q` → **157 passed** (suíte completa, 35 s, banco temporário; nenhum
teste abriu o banco real do cliente). Capturas: `py scripts/smoke_visual.py --dir
docs/capturas/v2.0.0` → **39 capturas**, **0 suspeitas** de área preta ou brilho baixo.
Executável final aberto com pasta temporária: tela de entrada e tela principal conferidas
(`docs/capturas/v2.0.0/exe-01-entrada.png`, `exe-02-principal.png`; na principal,
`preto_conteudo_pct = 0,01%`, brilho 217). O instalador foi conferido por metadados:
`ProductName=Torqa`, `FileVersion=2.0.0`, `ProductVersion=2.0.0`.

## O que entrou, passo a passo

### Base 1.5.0 (pedido anterior do pai)
- **Produtos:** `produtos.data_compra` em texto ISO `AAAA-MM-DD` (migração **v5**; vazio =
  não informada); aceita `DD/MM/AAAA` na tela e importação; data inválida é recusada sem
  gravar. Fornecedor e data da compra aparecem na lista e no cadastro.
- **Excluir produto com segurança:** `cadastros.desativar_produto` / `reativar_produto`
  (exclusão lógica `ativo=0`, permissão `produto_editar`, auditoria `produto_desativado` /
  `produto_reativado`). O histórico de estoque, vendas e OS fica intacto; o produto some de
  vendas/OS/compras/buscas novas. Tela: botão "Excluir produto"/"Reativar produto" +
  "Mostrar desativados".
- **Ficha da OS (`ui_os.py`):** fluxo em 6 passos (Cliente, Carro, Problema, Peças e
  serviços, Valor, Concluir), menos botões, um botão principal com o próximo passo, "Mais
  ações" para Cancelar/Excluir, queixa e diagnóstico editáveis e auditados
  (`os_modulo.salvar_diagnostico`, auditoria `os_diagnostico`). Excluir OS encerrada mantido.
- **Importação:** lê `data da compra` e `preço de venda`; bloqueia na prévia data inválida,
  quantidade inválida e duplicado repetido no mesmo arquivo.
- **Instalador 1.5.0** gerado em `entrega/` (hoje guardado como `*_v1.5.0_anterior.exe`).

### Fase A — Base visual (passos 1–5)
1. Auditoria das telas com captura de todas as telas → `docs/AUDITORIA-UI.md` e
   `docs/capturas/atual/`.
2. Paleta preto/laranja #FF6A00/branco e tipografia centralizadas em `ui_base.py`; contraste
   de botão ajustado para 4,5:1; cores da marca recalculam a paleta.
3. DPI mantido; janela abre maximizada em tela normal (≥1200×700), ocupa a área útil em
   tela pequena; layout em 2×2 que não corta em largura menor; rodapé do menu reservado
   antes da lista.
4. Ícone Torqa aplicado no executável e no instalador (`instalador/torqa.ico`; o antigo
   virou `oficina360_anterior.ico`); logotipos Torqa na entrada, menu lateral, "Sobre",
   licença e assistente (via `instalador/marca`, embutidos em `_MEIPASS/marca`).
5. Entrada e primeiro acesso com painel preto + logo escuro, nome e logotipo da loja,
   saudação e mensagens claras.

### Fase B — Navegação (passos 6–10)
6. Menu lateral com ícones, grupos recolhíveis (clique no grupo), item ativo em laranja.
7. Visão geral com 4 cartões grandes clicáveis (OS em andamento, contas vencidas, caixa de
   hoje, estoque baixo), ações rápidas e tabelas com duplo clique.
8. Busca global (F2) em clientes, veículos, peças e OS, com busca dinâmica e Enter/duplo
   clique para abrir.
9. Atalhos F1, F2, F4, F5, F6, F7, Ctrl+N, Ctrl+B, Ctrl+P, Alt+←, Enter/Esc nos diálogos e
   dica visível na barra inferior.
10. Botão "+ Novo ▾" na barra superior e ações "+ Nova OS / + Nova venda / + Novo produto /
    + Novo cliente" na Visão geral e nas telas.

### Fase C — Telas principais (passos 11–16)
11. OS simples em 6 passos (ver 1.5.0) + "Mais ações".
12. Produtos com data da compra, fornecedor, exclusão segura e reativação.
13. Balcão com leitor destacado, total grande, troco grande no cupom, carrinho com estado
    vazio amigável, histórico com filtro e cupom com dados/rodapé da loja.
14. Tabelas com linhas de ~32 px, cores alternadas, colunas redimensionáveis, cabeçalhos
    alinhados e mensagem no centro quando vazias.
15. Formulários: obrigatórios com `*`, Enter confirma/Esc fecha, foco inicial no primeiro
    campo e erro ao lado do campo em Cliente, Veículo, Produto, Pagamento, Caixa e OS.
16. Oficina AI: o painel e o catálogo em conversa foram desenvolvidos em paralelo pelo
    agente `oficina ia` (`ia.py`, `ia_acoes.py`, `ia_catalogo.py`, `ui_ia.py`), arquivos
    que não foram editados nesta entrega; a suíte inclui os testes deles.

### Fase D — Acabamento (passos 17–20)
17. Impressos HTML e nativos (GDI) com nome, logotipo, cores e rodapé da loja; etiquetas
    com logo e destaque; OS/orçamento com número e aviso de página.
18. Avisos e confirmações padronizados; retorno inline em Configurações, licença e
    atualização; confirmação antes de excluir OS/produto, cancelar venda e restaurar cópia.
19. Acessibilidade: contraste, botões A− / A+ (escala 0,85× a 1,5× em `fs()`), foco visível
    nos campos e botões, Enter/Esc/Tab, ajuda F1.
20. Entrega: 157 testes, 39 capturas, `entrega/Torqa.exe`, `entrega/Instalar_Torqa.exe`,
    `Torqa_v2.0.0.zip` e estas notas.

### Fase E — Produto comercial em escala (passos 21–28)
21. Marca configurável por cliente (migração **v6**: `empresa.rodape`,
    `empresa.tipo_negocio`; cores padrão antigas migradas para preto/laranja só quando
    ainda eram as de fábrica). Logo PNG copiado para a pasta de dados; cor hex validada.
22. `sistema/produto.py` com `PRODUTO_NOME='Torqa'` e `PRODUTO_VERSAO='2.0.0'`, usado em
    título, instalador, executável, ícone, ajuda, "Sobre" e versão do CSV do painel.
23. Tipo de negócio: `oficina` esconde Balcão; `autopecas` esconde OS/Agenda/Veículos;
    `ambos` mostra tudo. Vale para menu, "+ Novo" e Visão geral.
24. Assistente de primeiro uso em 5 telas (`sistema/assistente.py`), com importação de
    planilha, demonstração removível, impressora e primeiro backup; nada é gravado antes
    de "Concluir".
25. Licença offline (`licenca_core.py`, `licenciamento.py`, `tela_licenca.py`): token
    Ed25519 `TRQ1...`, chave pública embutida, máquina, 7 dias de teste com 3 marcas,
    aviso, bloqueio total, tolerância de relógio 12 h, renovação manual, carência offline
    reservada. Ferramenta do vendedor: `vendedor/licencas_torqa.py`. Sem cobrança real.
26. Atualização segura (`atualizacao.py` + aba Atualização): versões, cópia antes de
    migrar, verificação opcional sem baixar, restauração da cópia anterior à migração.
27. Diagnóstico de suporte (`diagnostico.py` + aba Suporte): sem dados do cliente, salvar
    ou copiar, nada enviado sozinho; ajuda F1 e `AJUDA.md`.
28. Pacote de venda: `docs/apresentacao.html`, `docs/APRESENTACAO.md`,
    `docs/POLITICA-PRIVACIDADE.md` (minuta para advogado) e executáveis com nome Torqa.

## Arquivos principais alterados/criados

- Núcleo: `sistema/db.py` (v5 e v6), `sistema/cadastros.py`, `sistema/importacao.py`,
  `sistema/os_modulo.py`, `sistema/demo.py`, `sistema/painel.py`, `sistema/impressao.py`,
  `sistema/impressao_nativa.py`, `sistema/produto.py`, `sistema/marca.py`,
  `sistema/licenca_core.py`, `sistema/licenciamento.py`, `sistema/tela_licenca.py`,
  `sistema/atualizacao.py`, `sistema/diagnostico.py`, `sistema/assistente.py`,
  `sistema/ui_sobre.py`, `sistema/caminhos.py` (só comentário; caminho mantido).
- Interface: `sistema/ui_base.py` (reescrito), `sistema/app.py` (reescrito),
  `sistema/ui_admin.py`, `sistema/ui_os.py`, `sistema/ui_cadastros.py`,
  `sistema/ui_balcao.py`, e ajuste mecânico de fontes (`fs()`) em `ui_compras.py`,
  `ui_impressao.py`, `ui_marketplace.py`, `ui_painel.py`.
- Distribuição: `instalador/instalar.py`, `instalador/versao.txt`, `instalador/torqa.ico`,
  `build/Torqa.spec`, `build_inst/Instalar_Torqa.spec`, specs antigos com ícone novo.
- Vendedor: `vendedor/licencas_torqa.py`, chaves de exemplo em `vendedor/chaves/`
  (a privada NÃO vai no executável nem no zip de entrega).
- Testes novos: `test_produtos.py`, `test_marca.py`, `test_licenca.py`,
  `test_diagnostico.py`, `test_atualizacao.py`, `test_assistente.py`; atualizados
  `test_compras_importacao.py`, `test_seguranca_impressao.py`, `test_os_exclusao.py`,
  `test_painel.py`.
- Scripts: `scripts/visao.py`, `scripts/smoke_visual.py`. Docs: `AUDITORIA-UI.md`,
  `LICENCIAMENTO.md`, `ATUALIZACAO.md`, `AJUDA.md`, `APRESENTACAO.md`,
  `apresentacao.html`, `POLITICA-PRIVACIDADE.md`, `ROADMAP.md`, `README.md`,
  `LEIA-ME.txt`, `vendedor/LICENCAS.md`.

## O que ficou de fora / pendências do dono

- **Marca e domínio "Torqa":** nome de trabalho; falta busca de disponibilidade e registro.
  O domínio não foi publicado e não há URL oficial de atualização configurada.
- **Preços e textos da apresentação:** valores sugeridos na página e em `APRESENTACAO.md`
  precisam de validação do dono; não são oferta publicada.
- **Política de privacidade/LGPD:** minuta para revisão de advogado(a); Encarregado (DPO) e
  contato da empresa ficaram como `[a preencher]`.
- **Licenciamento:** limites do modo offline (relógio congelado dentro da tolerância,
  apagar as três marcas, sem revogação), chave privada de exemplo guardada em
  `vendedor/chaves/` (trocar por chave forte/sigilosa antes de vender), sem servidor de
  licenças, sem cobrança recorrente e sem assinatura de código do `.exe`.
- **Marketplace:** núcleo do Mercado Livre mantido; sem credenciais reais, sem backend para
  webhook, sem publicação automática. Portal/PWA/fiscal/Amazon/Shopee não iniciados.
- **Oficina AI (passo 16):** entregue em paralelo pelo agente `oficina ia`; não auditada
  visualmente nesta entrega além da captura `tela-ia.png`.
- **Instalador:** não foi executado nesta máquina para não sobrescrever a instalação local
  nem rodar como instalação real; foi conferido por metadados e pelo mesmo código de
  instalação já usado nas versões anteriores. Testar em computador limpo antes de vender.
- **Logo PNG no GDI:** usa Pillow (incluído no executável); se Pillow faltar em algum build
  alternativo, o logo nativo é omitido e o restante do impresso continua.
- **Executável:** não assinado; o Windows pode mostrar aviso na primeira execução.
- **`ui_ia.py`** não recebeu o ajuste de fonte `fs()` (A−/A+) para não colidir com edições
  simultâneas do agente de IA.

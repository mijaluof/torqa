# Cronograma de 20 passos: UX, UI e beleza do Oficina 360

**Nome do produto: Torqa** (nome de trabalho, precisa de checagem de marca e domínio antes de vender).
Alternativas: Mecaniq, Pitstop Gestão, Garagem360.
Torqa é o sistema; cada cliente (oficina ou autopeças) coloca o próprio nome e logo. A FMG Peças é a primeira cliente, não a marca do produto.
Cores base do produto: preto, laranja (ou vermelho) e branco, com cinza claro de fundo.
Cuidado de dados: a pasta de dados atual é `%LOCALAPPDATA%\Oficina360`. Ao trocar o nome, NÃO mudar esse caminho sem migração que copie e confira o banco, os backups e a chave do computador.
Regra: cada fase termina com testes (`py -m pytest testes -q`) e uma captura de tela conferida.

## Fase A. Base visual (passos 1 a 5)
1. **Auditoria das telas:** capturar todas as telas e listar o que está feio, confuso ou lento.
2. **Paleta e tipografia:** definir cores, fonte e tamanhos em um só lugar (`COR` e `FONTE` em `ui_base.py`).
3. **Escala e janela:** manter a correção de DPI, abrir maximizada, respeitar telas pequenas e grandes.
4. **Ícone do aplicativo:** novo ícone da FMG Peças (`instalador/oficina360.ico`), também na barra de tarefas e no instalador.
5. **Tela de entrada:** login e primeiro acesso com logo, nome da loja e mensagens claras.

## Fase B. Navegação (passos 6 a 10)
6. **Menu lateral:** ícones simples ao lado de cada item, grupos recolhíveis, item ativo bem marcado.
7. **Visão geral útil:** cartões grandes com o que importa hoje (OS abertas, estoque baixo, contas vencendo, caixa).
8. **Busca global:** atalho F2 que acha cliente, placa, peça e OS, com resultado clicável.
9. **Atalhos de teclado:** novo, salvar, buscar, voltar, com dica visível na tela.
10. **Caminhos curtos:** de qualquer tela chegar a "Nova OS", "Nova venda" e "Novo produto" em um clique.

## Fase C. Telas principais (passos 11 a 16)
11. **Ordem de serviço simples:** fluxo cliente, carro, problema, peças e serviços, valor, concluir. Excluir OS encerrada.
12. **Produtos:** cadastro com nome, valor de venda, valor de compra e data da compra; excluir ou desativar com segurança.
13. **Balcão:** tela de venda rápida, leitor de código de barras em destaque, troco grande e claro.
14. **Tabelas:** linhas mais altas, cores alternadas, colunas ajustáveis, filtros visíveis, vazio com mensagem amigável.
15. **Formulários:** campos agrupados, obrigatórios marcados, erros ao lado do campo, sem janelas de aviso demais.
16. **Oficina AI:** chat bonito, catalogação em conversa com prévia e confirmação.

## Fase D. Acabamento (passos 17 a 20)
17. **Impressos:** OS, orçamento e etiquetas com logo, cores e rodapé da loja.
18. **Estados e avisos:** carregando, salvo, erro e sucesso padronizados, com confirmação antes de apagar.
19. **Acessibilidade:** contraste, tamanho de letra ajustável, foco visível com Tab.
20. **Entrega:** testes completos, capturas de todas as telas, instalador e executável novos, notas da versão.

## Entrega final
- `entrega\Instalar_Oficina360.exe` e `entrega\Oficina360.exe` na versão nova.
- Documento com o que mudou e o que ficou de fora.

## Fase E. Produto comercial em escala (passos 21 a 28)
21. **Marca configurável por cliente:** nome da loja, logo, cores e rodapé nas Configurações; impressos e cabeçalho usam isso. Nada de "FMG" ou "Oficina 360" fixo no código.
22. **Nome do produto em um só lugar:** `PRODUTO_NOME` e `PRODUTO_VERSAO` (título da janela, instalador, executável, ícone, "Sobre").
23. **Tipo de negócio:** perfis "oficina", "autopeças" ou "os dois", que mostram só os menus que fazem sentido.
24. **Primeiro uso guiado:** assistente de 5 telas (empresa, usuário dono, importar produtos, impressora, backup) e dados de demonstração removíveis.
25. **Licença e planos:** chave de licença por cliente, período de teste, bloqueio gracioso e renovação (reaproveitar o modelo do Mercadinho: `mercado licenças`).
26. **Atualização segura:** verificação de versão, backup automático antes de migrar o banco e como voltar atrás.
27. **Suporte em escala:** tela "Enviar diagnóstico" (sem dados do cliente), base de ajuda e acesso remoto documentado.
28. **Pacote de venda:** instalador com nome Torqa, página de apresentação, preços e política de privacidade/LGPD (revisar com um profissional).

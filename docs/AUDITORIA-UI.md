# Auditoria de telas (passo 1 do cronograma UX/UI)

Data: 18/12/2026. Método: `py scripts/smoke_visual.py --dir docs/capturas/atual` abriu o
sistema com dados de demonstração **temporários** (pasta `%TEMP%`, nunca o banco real),
percorreu as 16 telas do menu, a ficha da OS (6 passos) e o diálogo de produto, capturou
cada janela e mediu pixels pretos e brilho (`scripts/visao.py`). Nenhuma tela tinha área
preta de defeito; o problema era visual e de aproveitamento.

## O que estava feio, confuso ou lento

| # | Onde | Problema encontrado | Passo que corrigiu |
|---|---|---|---|
| 1 | Todas as telas | Paleta azul-marinho genérica; nada da marca Torqa nem da loja do cliente | 2, 21, 22 |
| 2 | Janela principal | Abria em 1360x820 e, em tela menor (aqui 1536x864 com escala 125%), cortava o 4º cartão e o menu lateral (Configurações ficava fora) | 3, 7 |
| 3 | Menu lateral | Só texto, sem ícones, grupos fixos, item ativo discreto; marca "OFICINA 360" fixa no código | 6, 22 |
| 4 | Visão geral | 4 cartões pequenos só de números; sem contas vencidas, caixa ou ações rápidas; duas tabelas gigantes vazias sem mensagem | 7, 10, 14 |
| 5 | Barra superior | Busca com dica só dentro do campo; sem botão de novo, sem atalhos visíveis, sem acesso a "Sobre"/ajuda | 8, 9, 10 |
| 6 | Entrada (login) | Formulário simples, sem logo, sem nome da loja, sem dica de senha esquecida | 5, 21 |
| 7 | Primeiro uso | Um único diálogo pedia o dono e pronto: sem empresa, produtos, impressora ou backup | 24 |
| 8 | Produtos | Botão vermelho "Excluir produto" competindo com "+ Novo produto"; sem data da compra; sem filtro de desativados | 12 |
| 9 | Ficha da OS | 7 botões no topo + abas + botões dentro de cada aba; orçamento escondido em janela separada | 11 |
| 10 | Balcão | Campo de busca pequeno e sem destaque para leitor de código de barras; total pequeno; troco só no texto do cupom | 13 |
| 11 | Tabelas | Linhas de 27 px, sem zebra, sem mensagem quando vazias | 14 |
| 12 | Formulários | Erros só em caixa de aviso; sem foco automático; sem indicação de obrigatório | 15 |
| 13 | Avisos e estados | Mistura de janelas de aviso, sem retorno de "salvo" na própria tela | 15, 18 |
| 14 | Acessibilidade | Tamanho de letra fixo, sem controle de zoom, foco pouco visível | 19 |
| 15 | Impressos | Nome e cores fixos no HTML/GDI; rodapé sem dados da loja; etiquetas sem logo | 17, 21 |
| 16 | Produto | Nome, versão, ícone e título espalhados em textos fixos; instalador e exe com nome antigo | 22 |
| 17 | Licença / atualização / suporte | Não existiam | 25, 26, 27 |
| 18 | Telas da IA | Painel simples, sem conversa visual (a cargo do agente de IA) | 16 |

## O que foi mantido de propósito

- `%LOCALAPPDATA%\Oficina360\oficina360.db` e o nome do arquivo de backup continuam iguais
  em todas as versões (regra de dados: a chave do banco depende do computador e o cliente
  não pode perder o banco numa atualização de marca).
- O estoque continua sendo livro de movimentações; nenhuma tela edita saldo.
- O visual escuro do painel lateral (preto) e os painéis pretos de login/licença/assistente
  são intencionais (marca preta + laranja). O medidor de área preta olha só a região de
  conteúdo (`preto_conteudo_pct`) para não confundir marca com defeito.

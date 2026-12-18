# Política de Privacidade e LGPD — Torqa (minuta)

> **Minuta para revisão jurídica.** Este texto descreve o que o software faz hoje, sem
> prometer nada que não foi implementado. Precisa ser revisado por advogado(a) e adaptado
> ao contrato de cada cliente antes de ser publicado ou entregue como política oficial.

Última revisão: 18/12/2026 · Produto: Torqa (nome de trabalho) · Versão 2.0.0

## 1. Como o Torqa funciona

O Torqa é um programa local para Windows. O banco de dados fica no computador da loja
(`%LOCALAPPDATA%\Oficina360\oficina360.db`) e **não é enviado ao fabricante**. O sistema
funciona offline; a checagem de licença é feita por assinatura digital no próprio
computador, sem consulta a servidor.

## 2. Dados tratados no computador da loja

- **Clientes:** nome, tipo (PF/PJ), CPF ou CNPJ, telefone, WhatsApp, e-mail, endereço,
  observações e consentimento de contato (LGPD).
- **Veículos:** placa, marca, modelo, anos, motor, combustível, câmbio, quilometragem,
  chassi, cor e observações.
- **Produtos e estoque:** nome, marca, códigos, custos, preços, fornecedor, data da compra e
  movimentações.
- **Vendas, ordens de serviço, orçamentos, contas e caixa:** itens, valores, pagamentos,
  datas, operador/usuário e checklist.
- **Usuários:** nome, login, perfil e senha guardada só como resumo criptográfico (PBKDF2),
  nunca em texto.
- **Auditoria:** quem fez cada operação sensível, quando e o quê.

A loja é a **controladora** desses dados; o fabricante do Torqa não recebe cópia. Quem opera
o sistema deve informar os clientes e atender pedidos de acesso, correção ou exclusão.

## 3. Segurança

- O banco local é criptografado com SQLCipher usando chave derivada do ID do computador e
  de um segredo do fabricante. Copiar o arquivo para outro computador não abre o banco.
- Os backups saem com a mesma proteção.
- Perfis de acesso (dono, gerente, atendente, mecânico, financeiro, estoquista) limitam o
  que cada usuário vê e faz; a Oficina AI herda exatamente as permissões do usuário.
- Excluir um produto é uma desativação lógica: o histórico é mantido.

## 4. O que o fabricante/suporte recebe

**Nada automaticamente.** O Torqa não tem telemetria, não envia e-mails, não publica dados
em marketplace sem integração configurada e autorizada pela loja e não faz cobrança
automática.

- **Diagnóstico de suporte:** só é gerado quando a própria loja clica em Configurações →
  Suporte → Gerar e salvar diagnóstico. O arquivo contém versões, ambiente do Windows,
  contagens e estados; **não contém** nome de cliente, CPF/CNPJ, telefone, endereço, nome de
  produto, preços, nome da loja nem texto digitado. O envio é feito pela loja pelo canal que
  ela escolher.
- **Acesso remoto:** só acontece com autorização da loja e pelo programa de acesso remoto
  escolhido por ela (ver `docs/ACESSO-REMOTO.md`).
- **Verificação de versão (opcional):** se a loja informar um endereço em Configurações →
  Atualização, o programa faz uma consulta HTTPS mostrando apenas um identificador técnico
  padrão do aplicativo; nenhum dado de cliente é enviado.
- **Licença:** o código de licença é verificado offline e contém nome da loja, plano e preço
  combinado; não é enviado a lugar nenhum.

## 5. Marketplace e integrações

A integração com Mercado Livre só sai do computador quando a loja configura credenciais e
manda conectar/sincronizar. Nesse caso os dados necessários para atualizar anúncios e
importar pedidos são enviados ao Mercado Livre, conforme os termos dele. A publicação de
anúncios novos exige confirmação. Outras integrações (WhatsApp, e-mail, emissão fiscal) não
estão incluídas nesta versão.

## 6. Retenção, eliminação e backups

Os dados ficam no computador da loja pelo tempo que ela determinar. Backups locais são
mantidos (os 30 mais recentes, além da pasta externa opcional). A exclusão de um cliente ou
de dados pessoais deve ser feita pela loja no sistema e nos backups que ela guardar; o
histórico de vendas e ordens pode precisar ser retido por obrigação legal (fiscal, civil),
a critério do contador e do advogado da loja.

## 7. Titular dos dados

Para exercer direitos da LGPD, o titular deve procurar a loja onde fez a compra ou o
serviço. A loja usa o próprio canal de contato informado nas Configurações da empresa.

## 8. Encarregado (DPO) e contato

`[a preencher pela empresa que comercializa o Torqa: nome, e-mail e telefone do encarregado
ou responsável pelo tratamento]`. A indicação de encarregado depende do porte e da natureza
do tratamento; avaliar com o jurídico.

## 9. Alterações

Mudanças nesta política devem ser registradas em `docs/NOTAS-VERSAO-*.md` e comunicadas
aos clientes antes de novas versões que mudem o tratamento de dados.

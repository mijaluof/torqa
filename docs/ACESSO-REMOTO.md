# Acesso remoto ao Oficina 360

> **Em uma frase:** o Oficina 360 continua no PC do seu pai, e você vê e controla a tela desse PC de longe. O banco de dados não é copiado nem movido.

Este guia foi escrito para o dono seguir no próprio computador e conduzir o pai por telefone, uma etapa de cada vez. As telas mudam um pouco entre versões; os nomes entre aspas ajudam a localizar os botões.

O banco do Oficina 360 fica em `%LOCALAPPDATA%\Oficina360\oficina360.db`, é criptografado e só abre com o ID daquele computador. Por isso a solução é dar acesso remoto à tela do PC da oficina, não levar o arquivo para outro lugar.

## 1. Qual ferramenta escolher

Legenda: **✓** atende bem; **—** não atende. A tabela considera o uso comercial na oficina: no AnyDesk, 2FA e lista de IDs são recursos pagos; no Chrome Remote Desktop, o "sim" de senha fixa é um PIN, e a segurança extra vem da Conta Google, não de uma etapa própria na conexão.

| Critério | RustDesk | AnyDesk | Chrome Remote Desktop |
|---|:---:|:---:|:---:|
| Custo zero para a oficina | ✓ | — | ✓ |
| Senha fixa | ✓ | ✓ | ✓ |
| Abre com o Windows pelo instalador | ✓ | ✓ | ✓ |
| 2FA por aplicativo autenticador na conexão remota | ✓ | ✓ | — |
| Lista configurável de aparelhos autorizados | ✓ | ✓ | — |
| Instalação simples para um leigo | ✓ | ✓ | — |

**O que cada um entrega na prática:**

- **RustDesk:** cliente grátis e servidor público grátis. Tem senha permanente, 2FA por aplicativo autenticador (código de 6 dígitos), lista de IDs permitidos e serviço que inicia com o Windows. A lista de IDs existe desde a versão 1.5.0. Para conectar pelo servidor público, quem controla precisa entrar uma vez com conta Google ou GitHub, de graça. Hoje, seu pai não precisa criar conta.
- **AnyDesk:** tem acesso não assistido com senha fixa, 2FA e lista de IDs (chamada de ACL) nos planos pagos. O gratuito é só para uso pessoal, sem atividade comercial; portanto, não serve para a oficina. O Solo custa R$ 99,92 por mês no plano anual, cerca de R$ 1.199,04 por ano, sem impostos (valor conferido em 18/12/2026, com desconto promocional).
- **Chrome Remote Desktop:** grátis com uma Conta Google. No PC que será acessado, o serviço costuma iniciar com o Windows, e o acesso usa um PIN fixo de pelo menos 6 dígitos. A segurança depende da Conta Google (ative a verificação em duas etapas) mais o PIN. Não tem uma lista configurável de aparelhos por ID; o acesso fica vinculado à Conta Google que registrou o PC, e essa conta precisa estar configurada também no seu aparelho.

**Segurança, sem promessa mágica:** o RustDesk tem código aberto e 2FA no aparelho, mas o servidor público tem a ressalva logo abaixo. O AnyDesk é de código fechado e divulgou em fevereiro de 2024 um incidente de segurança em sistemas de produção; mantenha a versão atual e a 2FA. O Chrome Remote Desktop é fechado e depende da saúde da sua Conta Google. Nas três, atualize sempre e nunca use senha curta.

### Recomendação

**Use RustDesk.** É a opção gratuita que atende aos quatro pedidos ao mesmo tempo: senha fixa, abrir com o Windows, 2FA e lista de quem pode conectar. Para o seu pai é a mais fácil: depois da instalação, ele não precisa abrir o programa nem decorar senha.

**Ressalva importante, dita com todas as letras:** o próprio wiki do RustDesk informa que o servidor público é oferecido para demonstração e testes e pede para não ser usado em trabalho de produção ou sensível. Para uma oficina, o bom senso é:

1. Usar o servidor público apenas como **piloto de 30 dias**, com todas as travas deste guia, poucos acessos e nenhuma mudança arriscada.
2. No dia 30, decidir com calma: montar um servidor RustDesk próprio (o software é grátis, mas a hospedagem e a configuração técnica custam), contratar o AnyDesk Solo ou continuar no servidor público assumindo o risco de forma consciente.
3. Se a oficina não quiser depender de servidor público, a alternativa gratuita mais simples é o Chrome Remote Desktop, com uma Conta Google dedicada, verificação em duas etapas ativada e PIN forte. Ela abre mão da lista de IDs por aparelho.

```text
[PC do seu pai, na oficina]                  [seu PC, a 200 km]
Oficina 360 + banco criptografado            RustDesk + aplicativo autenticador
RustDesk como serviço  <--- internet --->    só o seu ID pode conectar
      |
      +--> pasta do OneDrive/Drive: backup .db criptografado
```

## 2. No seu computador, antes de ligar para seu pai

1. **Baixe o RustDesk apenas do site oficial:** `https://rustdesk.com`. Aceite somente o instalador para Windows 64 bits. Não use anúncio patrocinado nem site de download com instalador extra.
2. **Anote o seu ID do RustDesk.** Abra o programa e veja o número que aparece na parte de cima. Esse é o ID que vai ser autorizado no PC do seu pai.
3. **Entre com Google ou GitHub.** No canto superior, escolha a opção de login do RustDesk. O servidor público exige login de quem controla, e o login é gratuito. Ative também a verificação em duas etapas na sua conta Google ou GitHub; ela é a primeira porta da chave.
4. **Prepare o celular.** Instale um aplicativo autenticador, como Microsoft Authenticator, Google Authenticator, Authy ou outro de sua confiança. Proteja o celular com PIN ou biometria.
5. **Separe um cofre de senhas.** Pode ser um gerenciador de senhas ou um caderno guardado em local seguro. Você vai guardar ali:
   - o ID do RustDesk do seu pai e o seu próprio ID;
   - a senha fixa que será criada;
   - o segredo da 2FA, para o caso de trocar de celular;
   - o ID do computador do Oficina 360, que é explicado na seção 6.
6. **Tenha o seu próprio login no Oficina 360.** Use um usuário de perfil dono só seu. Se hoje só existe o login do seu pai, crie o seu antes de começar e guarde a senha. Isso mantém a auditoria correta.
7. **Reserve cerca de uma hora.** Faça a instalação em horário calmo, com seu pai na frente do PC e os dois com sinal de internet estável.

## 3. Instalar no PC do seu pai, pelo telefone

Leia uma etapa por vez, espere a confirmação e só então passe para a próxima.

1. **Site certo.** Peça: "Abra o navegador e digite `rustdesk.com`." Se aparecer pesquisa do Google com anúncios, prefira digitar o endereço direto na barra.
2. **Download.** Clique no botão de download para Windows 64 bits e abra o instalador baixado. Se o Windows perguntar se o aplicativo pode fazer alterações, clique em "Sim". Isso é necessário para o RustDesk funcionar como serviço e iniciar junto com o Windows.
   - Se o Windows pedir senha de administrador que seu pai não tenha, pare e chame quem cuida do computador.
   - Se aparecer aviso de programa desconhecido, confirme primeiro que o download veio de `rustdesk.com` e que o arquivo é um instalador com nome parecido com `rustdesk-...-x86_64.exe`. Só continue se veio do site oficial.
3. **Abra o RustDesk.** Se aparecer a escolha de idioma, selecione português do Brasil. Na tela inicial aparecem um ID e uma senha temporária, que muda de tempos em tempos.
4. **Peça os dois dados.** Seu pai lê em voz alta o ID e a senha temporária. A senha temporária serve só para esta primeira conexão; se demorar e ela mudar, peça a nova.
5. **Confirme o serviço.** Pergunte se aparece "Serviço está em execução". Se não aparecer, peça para clicar em "Iniciar Serviço" ou "Habilitar Serviço". Sem esse serviço, o acesso para de funcionar depois que o PC reinicia.
6. **Faça a primeira conexão.** No seu RustDesk, digite o ID do seu pai e clique em conectar. Ele vai ouvir um pedido; peça para clicar em "Aceitar". Mantenha a ligação telefônica ativa e a sessão aberta durante a configuração.
7. **Assuma o teclado com calma.** A partir daqui, faça você mesmo as configurações nas seções 4 e 5, dizendo ao seu pai o que está fazendo. Peça para ele não mexer no mouse nem no teclado enquanto você trabalha.

## 4. Deixar o PC sempre disponível depois de encerrar a sessão

Faça estas alterações dentro da primeira sessão remota, começando pelas configurações de energia, para o PC não dormir no meio do serviço.

### 4.1 Energia e suspensão

No Windows 11: **Configurações → Sistema → Energia e bateria → Tela e suspensão**. No Windows 10: **Configurações → Sistema → Energia e suspensão**.

- Em **"Suspender"**, escolha **"Nunca"** na opção de energia ligada à tomada. Hibernar também está fora de cogitação.
- Em **"Desligar minha tela"**, pode escolher 10 ou 15 minutos. Isso apaga só a tela; o PC continua ligado e acessível.
- Se for notebook, deixe-o sempre na tomada e, em **"Ao fechar a tampa"**, escolha **"Não fazer nada"** quando estiver ligado à tomada, ou mantenha a tampa aberta em local ventilado. No Windows 10, essa opção fica em "Configurações de energia adicionais".
- Em **Personalização → Tela de bloqueio → Proteção de tela**, escolha **"Nenhuma"** para o PC não bloquear sozinho com protetor de tela.
- Deixe o PC fora de filtros de linha que costumam ser desligados no fim do dia. Não use o botão de ligar para "dormir".

### 4.2 RustDesk junto com o Windows

1. Abra **Configurações** do RustDesk (ícone de engrenagem) **→ Geral**.
2. Confirme que aparece **"Serviço está em execução"**. Se houver a opção **"Iniciar na Inicialização"**, deixe ligada.
3. Se o serviço estiver parado, clique em **"Iniciar Serviço"** ou **"Habilitar Serviço"** e autorize a permissão do Windows se for pedida.
4. Ainda em Geral, ative **"Atualização automática"** se essa opção existir. Programas de acesso remoto precisam de atualizações de segurança; reinicie o RustDesk quando ele pedir.

### 4.3 Senha fixa e forte

1. No RustDesk, abra **Configurações → Segurança**. Se os campos estiverem bloqueados, clique em **"Desbloquear configurações de segurança"**.
2. Em senha, escolha **"Utilizar senha permanente"** e clique em **"Configurar senha permanente"**.
3. Crie uma senha longa e única, com 16 caracteres ou mais. Uma boa ideia é juntar quatro palavras aleatórias sem relação com a oficina, mais um número e um símbolo. Não use o nome da oficina, nome de pessoa, data de nascimento ou `oficina360`, nem reaproveite a senha do Windows, do e-mail ou do seu usuário no Oficina 360.
4. Salve a senha no seu cofre de senhas. Seu pai não precisa decorá-la. Nunca mande essa senha por WhatsApp ou e-mail.
5. Em **"Aceitar sessões"**, deixe **"Aceitar sessões via senha"** ou **"Aceitar sessões de ambos os modos"**. Se ficar apenas "via clique", você dependerá de alguém clicar na tela a cada conexão.

### 4.4 Autenticação em duas etapas (2FA)

A 2FA é um segundo cadeado: além da senha, o aplicativo do seu celular gera um código novo de 6 dígitos a cada 30 segundos.

1. Ainda em **Configurações → Segurança**, procure **"Habilitar autenticação em duas etapas"** e marque. O RustDesk vai mostrar um código QR.
2. No seu celular, abra o aplicativo autenticador, escolha adicionar uma conta e escaneie o QR que aparece na sua tela. Digite no RustDesk o código de 6 dígitos gerado e confirme.
3. Deixe **"Habilitar dispositivos confiáveis"** desmarcado. Se houver dispositivos na lista de confiáveis, remova todos. Nunca marque "Confiar neste dispositivo" no seu PC. Assim, todo acesso novo pede o código.
4. Guarde o segredo da 2FA, ou o backup do aplicativo autenticador, em local seguro. Sem isso, a perda do celular pode deixar você sem acesso.
5. Nunca leia o código de 6 dígitos em voz alta para ninguém, nem para alguém dizendo ser do suporte.

### 4.5 Lista de quem pode conectar

1. Ainda em **Configurações → Segurança**, marque **"Utilizar lista de IDs permitidos"**. Se essa opção não aparecer, atualize o RustDesk pelo site oficial; ela existe desde a versão 1.5.0.
2. Copie o **seu ID do RustDesk**, que aparece na janela do seu computador, e cole no campo. Se você também vai controlar por um segundo computador ou celular seu, acrescente o ID dele. Não use `*` nem `?`. Não coloque ali o ID do seu pai.
3. Não ligue a lista de IPs. O endereço de internet do seu computador muda; a lista de IDs funciona de qualquer rede.
4. Entenda o limite: a lista reduz muito o risco, mas o ID é informado pelo aparelho que se conecta. Ela não substitui senha nem 2FA. Por isso os três ficam ligados.

### 4.6 Permissões e mínimo necessário

Em **Configurações → Segurança → Permissões**, deixe ligado apenas o que você realmente usa: controle de teclado e mouse, área de transferência e, se precisar, transferência de arquivos. Desligue terminal, túnel, câmera, impressora remota, gravação de sessão e **"Habilitar modificação remota de configuração"**. Com essa última desligada, qualquer ajuste futuro no RustDesk terá de ser feito no PC do seu pai por alguém autorizado, e a permissão deve ser desligada logo em seguida.

## 5. Teste de verdade antes de confiar

Não pule esta parte. É ela que prova que o acesso funciona sem ninguém do outro lado e que a 2FA está sendo cobrada.

1. **Desconecte a sessão.** Feche a janela remota no seu PC e aguarde alguns segundos. Não peça nada ao seu pai.
2. **Conecte de novo.** Informe o ID do seu pai, a senha permanente e o código atual da 2FA. O acesso deve abrir sem pedir clique ao seu pai.
3. **Confirme a 2FA.** Se conectar só com a senha ou sem pedir o código, pare. Confira se "Habilitar dispositivos confiáveis" está desmarcado, remova dispositivos confiáveis e tente outra vez. Se precisar, atualize o RustDesk nos dois PCs e refaça a 2FA. Se continuar sem pedir código, não deixe apenas com senha: use "Aceitar sessões via clique" até resolver ou escolha outra ferramenta.
4. **Reinicie o PC do seu pai.** Antes, combine com ele a senha do Windows e, se o PC usar BitLocker, tenha em mãos o PIN ou a chave de recuperação. Peça para ele clicar em Iniciar → Reiniciar e digitar o que o Windows pedir. Espere dois minutos e tente conectar sem pedir para ele abrir o RustDesk. O serviço deve estar rodando sozinho. Se não funcionar, volte em Configurações → Geral e confira o serviço e a opção de iniciar na inicialização.
5. **Teste um ID não autorizado, se puder.** De outro aparelho com RustDesk, usando um ID que não esteja na lista, tente conectar. Deve ser bloqueado.
6. **Encerre ao terminar.** Desconecte, confirme que a tela do seu pai saiu do controle remoto e tranque o Windows do seu PC com `Win + L`.

## 6. Backup diário na nuvem e ID do computador

O banco do Oficina 360 é criptografado com o ID do PC. O backup também nasce criptografado. A nuvem serve para guardar uma cópia fora da oficina, não para abrir o sistema em outro PC.

### 6.1 Configure a pasta externa na nuvem

Recomendação: **OneDrive**, que já vem com o Windows. Se a oficina preferir Google Drive, instale o "Google Drive para desktop" e deixe-o sincronizando.

1. No PC do seu pai, abra o **Explorador de Arquivos** e entre na pasta sincronizada do OneDrive ou do Google Drive. Se o serviço ainda não estiver conectado, peça ao seu pai para entrar com a conta dele; ele mesmo digita a senha.
2. Crie uma pasta chamada `Oficina360-backups` dentro dessa pasta sincronizada. Ela precisa estar no PC, e não ser apenas um atalho para a internet.
3. No Oficina 360, entre com um usuário de perfil dono ou gerente e abra **Configurações → Backup**.
4. Clique em **"Escolher pasta externa"** e selecione `Oficina360-backups`.
5. Clique em **"Fazer backup agora"**. O programa deve avisar que o backup foi "criado e verificado".
6. Confira na pasta `Oficina360-backups` se apareceu um arquivo `.db` com a data e a hora de hoje, igual ao nome do arquivo local. O nome segue o modelo `oficina360_AAAA-MM-DD_HH-MM-SS.db`.
7. Veja se o OneDrive ou o Google Drive terminou de enviar. No OneDrive, o ícone da nuvem fica verde e aparece "Atualizado". No Google Drive, a sincronização precisa estar concluída. Só desligue o PC depois disso.

### 6.2 Rotina diária de backup

O backup automático do Oficina 360 roda **uma vez por dia, quando o programa é aberto**. Se o programa ficar aberto uma semana, não nascem sete backups. Por isso:

- **Ao chegar à oficina:** se o Oficina 360 já estiver aberto desde ontem, feche e abra de novo. O backup automático só acontece na abertura do dia. Confira em Visão geral se o backup está em dia.
- **Ao fechar o caixa:** com o movimento encerrado, abra **Configurações → Backup → Fazer backup agora**. Espere a confirmação de backup verificado.
- **Antes de desligar o PC:** confirme que o arquivo de hoje está na pasta da nuvem e que a sincronização terminou.
- **Uma vez por semana:** abra a pasta da nuvem pelo navegador ou pelo celular e confirme que os arquivos dos últimos dias estão lá, não só no PC.
- **Antes de mudança grande ou atualização:** faça um backup manual, espere subir para a nuvem e só então mexa.

Se o backup externo falhar, o programa pode não avisar direito. Por isso a confirmação na pasta da nuvem faz parte da rotina.

### 6.3 Guarde o ID do computador do Oficina 360

1. No PC do seu pai, com o seu login no Oficina 360, abra **Configurações → Backup**.
2. Clique em **"Copiar ID do computador"**. O código tem o formato de cinco blocos, como `XXXX-XXXX-XXXX-XXXX-XXXX`, e não é uma senha.
3. Cole em uma nota segura do seu cofre de senhas, com o título "Oficina 360, ID do PC do meu pai".
4. Guarde uma segunda via em papel, em local seguro na oficina, longe do PC. Envie uma cópia ao suporte somente se já houver um canal combinado para isso.
5. **Não confunda** com o ID do RustDesk. O ID do computador do Oficina 360 é o que abre o banco criptografado; sem ele, nem o suporte consegue recuperar os dados.

### 6.4 O que a nuvem resolve e o que não resolve

- **Resolve:** perda do PC por roubo, incêndio, disco queimado ou arquivo apagado. A cópia fica fora da oficina.
- **Não resolve sozinha:** abrir o banco em outro PC ou depois de reinstalar o Windows. O ID do computador muda nessas situações. A recuperação num PC novo exige o ID antigo e o trabalho do suporte para exportar e importar os dados. Não tente restaurar uma cópia criptografada em outro PC por conta própria.
- **No mesmo PC:** para restaurar uma cópia que só está na nuvem, copie o arquivo `.db` para `%LOCALAPPDATA%\Oficina360\backups\`, abra o Oficina 360 e use **Configurações → Backup → Restaurar backup**. A restauração substitui tudo pelo estado daquela cópia; o que foi feito depois se perde.
- **Teste de restauração:** faça antes de começar a usar para valer e depois a cada 90 dias, em horário sem movimento. Faça um backup manual, anote os totais de clientes, produtos e vendas, selecione essa cópia recém-feita em Restaurar backup, confirme, feche e abra o programa e confira os mesmos totais. Se algo não bater, pare e chame o suporte. Nunca teste no meio do expediente.

## 7. Cuidados de uso

- **Avise antes de conectar.** Ligue ou mande mensagem e só conecte depois do "pode". Se seu pai estiver com cliente, não conecte. Se ele pedir para parar, desconecte na hora.
- **Combine horários.** Mantenha ajustes e correções para fora do expediente. Urgência se resolve com aviso, não com surpresa.
- **Entre no Oficina 360 com o seu login.** Não faça alterações usando o login do seu pai, ainda que o programa esteja aberto nele. A auditoria precisa registrar quem realmente agiu. Ao terminar, saia do seu usuário e deixe seu pai entrar com o dele.
- **Backup antes de mudanças grandes.** Não abra o banco em outro programa, não copie o `oficina360.db` em uso e não altere arquivos do sistema por fora. Correção de estoque, caixa ou OS se faz pelas telas do Oficina 360.
- **Seu computador é a chave.** Tranque o Windows sempre que se afastar, não use computador público ou emprestado para controlar a oficina e não compartilhe o código de 6 dígitos com ninguém.
- **Feche a sessão ao terminar.** Clique em desconectar e confirme que o acesso foi encerrado. Não deixe a janela aberta "só por garantia".
- **Desconfie de ligação não pedida.** Oficina 360, RustDesk e bancos não ligam pedindo para instalar programa de acesso remoto. Se alguém desconhecido pedir isso, desligue.
- **Privacidade dos clientes.** Acesse só o necessário, evite gravar a tela sem motivo e não exponha dados de clientes na sala. O acesso remoto não muda as regras de LGPD nem as senhas do Oficina 360.

## 8. Se a internet cair ou o PC desligar

```text
Não conseguiu conectar?
  |
  +-- Seu RustDesk diz offline ou nem acha o ID?
  |      |
  |      +-- Internet/energia do PC do seu pai --> ligue para ele
  |             |
  |             +-- Roteador sem luz? Reinicie e aguarde 2 min
  |             +-- PC apagado? Alguém precisa ligar no botão
  |             +-- PC ligado e internet ok? Veja o serviço do RustDesk
  |
  +-- Internet caiu no meio da sessão?
         --> espere voltar, reconecte e confira o último lançamento
```

| Situação | O que fazer |
|---|---|
| **Internet da oficina caiu** | O Oficina 360 continua funcionando no PC, sem internet. O RustDesk fica fora do ar e a sincronização da nuvem espera. Peça ao seu pai para conferir a luz do roteador, reinicie o aparelho e aguarde dois minutos. Quando voltar, reconecte, confira o último lançamento e faça "Fazer backup agora" até a nuvem ficar verde. |
| **Caiu a sua internet, não a da oficina** | Teste pelo celular como roteador (4G/5G) ou tente de outro lugar. O PC do seu pai não precisa de nada. |
| **Queda de energia ou PC desligado** | Não dá para ligar o PC pelo RustDesk. Peça ao seu pai para ligar no botão, aguardar a tela do Windows e, se aparecer senha do Windows ou BitLocker, digitá-la. Depois tente conectar de novo. |
| **O PC reiniciou por atualização do Windows** | Aguarde alguns minutos. O RustDesk em modo serviço deve aparecer de novo, mesmo na tela de login. Se o Windows pedir senha, seu pai digita. Se aparecer BitLocker antes do Windows, só quem está na frente do PC consegue liberar. |
| **A sessão caiu no meio de uma venda ou OS** | Reconecte e confira no Oficina 360 se o lançamento foi salvo antes de repetir. Se a gravação estava no meio, ela pode não ter sido concluída; não clique duas vezes sem necessidade. Se houver duplicidade, use o cancelamento com motivo ou chame o suporte. |
| **RustDesk aparece offline, mas a internet está ok** | Peça ao seu pai para abrir o RustDesk e ver se "Serviço está em execução". Se não estiver, mande clicar em "Iniciar Serviço". Se mesmo assim não aparecer, reinicie o PC e espere dois minutos. |
| **Tela preta ao conectar** | Peça para alguém mexer no mouse ou pressionar uma tecla. Se for tela de bloqueio, seu pai precisa entrar. Se continuar preta, desconecte, reinicie o serviço ou o PC e tente outra vez. |
| **Código de 2FA recusado** | O código muda a cada 30 segundos e vale uma vez só. Veja se o relógio do celular está automático, espere o próximo código e digite de novo. Se persistir, confira se a data e a hora do PC do seu pai estão automáticas e se o código é da conta certa. |
| **OneDrive ou Drive não sincroniza** | Confira internet, espaço na nuvem e se o aplicativo está aberto e conectado. Não mova a pasta. Faça "Fazer backup agora" novamente e espere a confirmação de sincronização antes de desligar o PC. |
| **O PC não liga mais** | Não há acesso remoto que resolva. Chame a assistência local. Para recuperar o sistema, você vai precisar do arquivo de backup na nuvem e do ID antigo do computador do Oficina 360, com apoio do suporte. |

## 9. Checklist dos primeiros 30 dias

### Antes do dia 1

- [ ] Converse com seu pai: para que serve o acesso, em que horários pode, como avisar antes e que ele pode pedir para encerrar a qualquer momento.
- [ ] Instale o RustDesk no seu PC, entre com Google ou GitHub e anote o seu ID.
- [ ] Instale e teste o aplicativo autenticador no celular. Ative 2FA também na conta Google ou GitHub usada para entrar no RustDesk.
- [ ] Instale o RustDesk no PC do seu pai pelo instalador oficial e confirme o serviço rodando.
- [ ] Coloque energia e suspensão em "Nunca", desligue o protetor de tela e deixe o RustDesk iniciar com o Windows.
- [ ] Crie a senha permanente longa, guarde no cofre e ative a 2FA com "dispositivos confiáveis" desligado.
- [ ] Ative a lista de IDs permitidos com o seu ID e deixe as permissões no mínimo necessário.
- [ ] Guarde o ID do computador do Oficina 360 em dois lugares seguros.
- [ ] Configure a pasta `Oficina360-backups` no OneDrive ou Google Drive, faça o primeiro backup manual e confirme o arquivo na nuvem.
- [ ] Agende com o suporte um teste de restauração para um horário sem movimento.

### Dias 1 a 7

- [ ] Conecte com seu pai avisado, usando senha permanente e código 2FA.
- [ ] Reinicie o PC do seu pai e conecte de novo sem ninguém abrir o RustDesk.
- [ ] Feche e abra o Oficina 360 ao menos uma vez por dia e confirme o backup do dia na Visão geral.
- [ ] Faça "Fazer backup agora" no fim de cinco dias úteis e confirme os cinco arquivos na pasta da nuvem.
- [ ] Use o controle remoto para uma tarefa real de baixo risco, como consultar uma OS e conferir um relatório, sem alterar dados.
- [ ] Anote no celular ou num caderno qualquer dificuldade: conexão lenta, tela preta, dúvida de menu.

### Dias 8 a 14

- [ ] Teste a conexão de outra rede, por exemplo usando o celular como roteador Wi-Fi.
- [ ] Se tiver um segundo aparelho com RustDesk, confirme que um ID fora da lista é bloqueado.
- [ ] Confira se a senha não está em papel solto, bloco de notas compartilhado, conversa de WhatsApp ou e-mail.
- [ ] Confirme que a atualização automática do RustDesk está ligada e que o Windows continua recebendo atualizações.
- [ ] Confira se a lista de IDs permitidos tem só os seus aparelhos e nenhum curinga.

### Dias 15 a 21

- [ ] Faça um backup manual antes de qualquer mudança maior de cadastro, preço ou estoque.
- [ ] Abra a pasta da nuvem pelo celular ou navegador e confirme que os backups continuam subindo.
- [ ] Remova dispositivos confiáveis, se houver algum, e confirme que a 2FA é pedida em todo acesso novo.
- [ ] Converse com seu pai sobre o ritmo: ele se sentiu seguro? Prefere aprovação por clique em cada conexão? Ajuste o combinado.

### Dias 22 a 30

- [ ] Faça o teste de restauração combinado, com backup recém-feito e sem movimento. Registre a data e o resultado.
- [ ] Refaça o teste de reconexão depois de reiniciar o PC do seu pai. Anote se ele pediu senha do Windows ou BitLocker.
- [ ] Revise o que deu errado e decida o rumo do acesso: continuar no servidor público do RustDesk, montar servidor próprio, migrar para o AnyDesk Solo ou usar Chrome Remote Desktop.
- [ ] Se houve qualquer suspeita de vazamento, troque a senha permanente e refaça a 2FA.
- [ ] Atualize este guia com ID do RustDesk, ID do computador do Oficina 360 e data da última revisão, nunca com a senha.

### Depois do dia 30, todo mês

- [ ] Conferir pelo menos três backups recentes na nuvem.
- [ ] Atualizar o RustDesk e o Windows em horário combinado.
- [ ] Revisar a lista de IDs permitidos e remover quem não precisa mais.
- [ ] Repetir o teste de restauração a cada 90 dias.

## 10. Dúvidas rápidas

**Preciso deixar o RustDesk aberto na tela do meu pai?**
Não. O serviço roda em segundo plano e inicia com o Windows. O PC precisa estar ligado, desperto e com internet. Se o Windows pedir senha na tela de login, seu pai digita; se aparecer BitLocker antes do Windows, ele precisa liberar no PC.

**Meu pai precisa saber a senha permanente?**
Não. Ela é do dono. Se outra pessoa de confiança for conectar, o ID dela entra na lista, mas ela também precisará receber a senha e o código 2FA na hora. Por isso, o mais simples é só você controlar.

**Posso usar AnyDesk grátis na oficina?**
Não. Os termos do AnyDesk restringem o gratuito a uso pessoal e não comercial. Para a oficina, o AnyDesk exige licença paga.

**O backup na nuvem fica legível para quem invadir minha conta?**
O arquivo é criptografado e depende do ID do computador. Ainda assim, proteja a conta da nuvem com senha forte e 2FA, não compartilhe a pasta com estranhos e guarde bem o ID do computador.

**Posso copiar o banco direto para o meu PC?**
Não. O banco é preso ao ID do PC do seu pai e é convertido em arquivo ilegível para outro computador. O caminho é o backup pelo próprio Oficina 360 e, se precisar trocar de PC, a recuperação com o suporte.

**E se eu perder o celular da 2FA?**
Use o segredo guardado no cofre para cadastrar o novo celular. Se não tiver guardado, será preciso alguém no PC do seu pai para abrir o RustDesk e reconfigurar a 2FA. Não deixe o acesso sem 2FA por muito tempo.

**RustDesk pede login para mim. Meu pai também precisa entrar?**
Pela regra atual, não. O login gratuito com Google ou GitHub é exigido de quem controla. O PC do seu pai só precisa do ID, da senha permanente e da 2FA configurados.

**O que fazer se um ID desconhecido aparecer tentando conectar?**
A lista de IDs permitidos deve bloquear antes. Se aparecer algum pedido estranho na tela, não clique em aceitar; desconecte, troque a senha permanente e revise a lista e a 2FA.

**Consigo ligar o PC do meu pai pelo RustDesk?**
Não. O RustDesk alcança um PC ligado e desperto. Ligar depois de desligar exigiria outro recurso, como Wake-on-LAN, que fica fora deste guia.

## 11. Fontes conferidas em 18/12/2026

- RustDesk, documentação do cliente e configurações avançadas: https://rustdesk.com/docs/en/client/ e https://rustdesk.com/docs/en/self-host/client-configuration/advanced-settings/
- RustDesk, guia de acesso não assistido (senha permanente, serviço, início com o Windows): https://rustdesk.com/blog/rustdesk-unattended-access-setup
- RustDesk, segurança em dispositivos controlados (2FA, lista de IPs e de IDs a partir da 1.5.0): https://rustdesk.com/blog/rustdesk-and-remote-access-scams
- RustDesk, login obrigatório no servidor público e ressalva de uso: https://github.com/rustdesk/rustdesk/wiki/Login-required-for-public-server
- RustDesk, preços do servidor próprio: https://rustdesk.com/pricing
- AnyDesk, uso pessoal e uso profissional: https://anydesk.com/en/professional-use
- AnyDesk, preços em reais, Solo e recursos de 2FA e ACL: https://anydesk.com/en/pricing
- AnyDesk, início automático com o Windows: https://support.anydesk.com/docs/command-line-interface-for-windows
- AnyDesk, comunicado de incidente de 02/02/2024: https://anydesk.com/en/public-statement-2-2-2024
- Google, Área de trabalho remota do Chrome em português: https://support.google.com/chrome/answer/1649523?hl=pt-BR
- Oficina 360, documentos e código que definem o banco local criptografado e o backup: `README.md`, `docs/ACESSO-AO-BANCO.md`, `sistema/maquina.py`, `sistema/backup.py` e `sistema/app.py`.

Valores, menus e políticas podem mudar. Antes de decidir comprar ou trocar de ferramenta, confira os links oficiais.

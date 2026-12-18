# Atualização segura e volta atrás

## O que o Torqa garante

- O programa **não se atualiza sozinho** e não baixa nem executa arquivos.
- Antes de qualquer migração de esquema, `db.abrir` grava uma cópia consistente
  `oficina360.db.antes_vN_de_vM` ao lado do banco (por exemplo, `antes_v6_de_v5`).
- O banco e os backups continuam em `%LOCALAPPDATA%\Oficina360` em todas as versões. O
  caminho antigo é mantido de propósito para o cliente não perder dados nem a chave ligada
  ao computador.
- Configurações → **Atualização** mostra a versão do programa, a versão da estrutura do
  banco, as cópias anteriores à migração e um campo opcional de endereço de verificação.

## Como atualizar

1. O cliente faz um backup manual em Configurações → Backup (pasta externa é opcional).
2. Executa o `Instalar_Torqa.exe` novo por cima da instalação. O instalador copia o
   `Torqa.exe` para `%LOCALAPPDATA%\Oficina360` e atualiza os atalhos. Os dados ficam onde
   estão.
3. Na primeira abertura, o banco é migrado; a cópia `.antes_vN_de_vM` fica ao lado dele.
4. Se o vendedor guardou o executável anterior (sufixo `_anterior`), também é possível
   voltar a versão.

## Como voltar atrás

1. Feche o Torqa e guarde uma cópia da pasta `%LOCALAPPDATA%\Oficina360`.
2. Abra o Torqa atual em Configurações → Atualização; escolha a cópia anterior à migração e
   clique em **Restaurar cópia anterior à migração**. Confirme. O sistema confere a
   integridade antes de substituir o banco.
3. Feche o Torqa. Troque o executável pelo da versão anterior (`*_anterior.exe` guardado
   pelo suporte) e abra. O banco volta à estrutura anterior.
4. Se voltar a atualizar depois, a migração roda de novo (e gera nova cópia de segurança).

## Verificação de versão (opcional)

Em Configurações → Atualização dá para informar um endereço HTTPS que devolva um JSON
pequeno, por exemplo `{"versao": "2.0.1", "notas": "Correção de..."}`. O Torqa só **lê e
compara** com a versão instalada; não baixa o instalador. Sem endereço, sem internet ou
com endereço fora do ar, a tela explica e o sistema continua funcionando normalmente.
Não há URL oficial publicada neste pacote; o vendedor decide se e quando configurar uma.

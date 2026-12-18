# Abrir o banco de um cliente (suporte)

O banco do Oficina 360 é criptografado com **este computador + segredo do
fabricante**. O cliente não abre o arquivo em DB Browser, Excel ou Python.

## Antes de tudo

- Peça ao cliente o **ID do computador**: Configurações → Backup → **Copiar ID
  do computador** (formato `XXXX-XXXX-XXXX-XXXX-XXXX`).
- Guarde o ID no cadastro do cliente. Sem ele, o banco é irrecuperável.

## Conferir um arquivo

```
py abrir_banco.py --info "C:\Cliente\oficina360.db"
```

## Abrir e exportar

```
py abrir_banco.py --banco "C:\Cliente\oficina360.db" ^
                  --maquina 1234-ABCD-5678-EF90-1234 ^
                  --saida "C:\Temp\cliente_aberto.db"
```

O resultado é um SQLite comum, legível em DB Browser, Excel (via exportação
CSV) e Python. **Não devolva esse arquivo ao cliente**: ele perde a proteção.

## Listar tabelas

```
py abrir_banco.py --listar "C:\Temp\cliente_aberto.db"
```

## Se o cliente trocou de computador

1. Peça o **banco antigo** e o **ID do computador antigo**.
2. Exporte com o ID antigo (comando acima).
3. O banco exportado é importado no computador novo pelo suporte; a chave nova
   é gerada com o ID novo.

Não existe recuperação sem o ID antigo — é o custo de manter o arquivo
ilegível para quem copiar.

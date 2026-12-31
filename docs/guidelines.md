# Boas práticas

Os princípios comuns de código estão na [especificação 14](https://github.com/trilhei/trilhei-web/blob/main/docs/specs/14-engineering-rules.md). Aqui fica o que é próprio do servidor.

## Código

- Tipo em tudo, com o mypy no modo estrito. `Any` é recusado, e uma exceção leva o motivo ao lado.
- Uma decisão sem banco fica em uma função que recebe valores e devolve valores.
- Nada que trava dentro de `async def`. Conta pesada vai para outra thread.
- Classe em `PascalCase`, função em `snake_case`, e valor fixo como `StrEnum`.
- Comentário só quando explica um motivo que o código não mostra.
- Arquivo de até 250 linhas, com um assunto só.
- Camada, arquivo ou biblioteca nova só com um problema de hoje.

## Endereços

As [convenções da API](specs/13-trilhei-api.md#convenções-da-api) dizem como nomear, gravar, listar e recusar. Uma mudança que quebra o app segue os [três passos](specs/13-trilhei-api.md#uc-04-mudar-um-endereço-que-o-app-usa).

## Migração

1. Mude o `models.py`.
2. Rode `uv run poe db`, `uv run poe migrate` e `uv run poe create-migration --message "add task table"`.
3. Leia o arquivo criado. O Alembic não percebe tudo, como uma coluna que mudou de nome.
4. Em uma coluna com `StrEnum`, confira duas coisas: os valores gravados precisam ser os do contrato, como `high`, e o `downgrade` precisa apagar o tipo. O Alembic erra as duas.
5. Rode `uv run poe format` e os testes.

Uma migração que já entrou na `main` não é editada. A correção é uma migração nova.

## Segurança

- Consulta sempre pelo SQLAlchemy, com parâmetros. Texto montado à mão é proibido.
- Segredo só por configuração. Um valor novo entra em `Settings` e no `.env.example`, com um valor que só serve no computador.
- Mensagem de erro para fora não leva detalhe interno.

## Testes

- O teste vem antes do código e falha pelo motivo certo. O nome leva o número do critério, como em `test_api_01_3_refuses_and_changes_nothing`.
- Banco de verdade, nunca um falso. Correção de erro começa por um teste que o reproduz.
- Para saber se um teste protege, quebre a regra em uma cópia e veja ele falhar.

## Pronto quando

- [ ] Resolve o que foi pedido, sem nada sobrando
- [ ] Cada critério de aceite tem um teste
- [ ] `uv run poe check` passa, e os sete jobs também
- [ ] `uv run poe up` sobe em uma cópia nova
- [ ] Nenhum dado da pessoa aparece no registro
- [ ] Os documentos mudaram no mesmo PR
- [ ] O que não foi testado está dito

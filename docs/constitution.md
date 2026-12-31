# Constituição

Os princípios do servidor. Os do app, como "Simples na tela", ficam na [constituição do `trilhei-web`](https://github.com/trilhei/trilhei-web/blob/main/docs/constitution.md) e valem aqui quando o assunto é o produto.

## Princípios

1. **Nenhum dado se perde.** Cada pedido grava tudo ou nada. O banco só muda por migração testada, e uma coluna sai em duas entregas.
2. **Os dados são da pessoa.** O servidor guarda só o que uma especificação aprovada pede. O registro diz o que aconteceu, e nunca o conteúdo.
3. **O app funciona sem o servidor.** Uma falha aqui atrasa a sincronização, e nunca impede alguém de usar o app.
4. **O contrato é combinado antes.** O `openapi.json` acompanha o código, e uma mudança aceita o formato antigo e o novo até o app trocar.
5. **Simples de manter.** Um servidor só, e nenhuma biblioteca nova sem explicação e aprovação. Código sem uso é apagado.
6. **Teste antes do código.** Cada critério de aceite tem um teste, com um PostgreSQL de verdade. O que não foi testado é dito com clareza.
7. **Nenhum segredo no repositório.** Ele chega por configuração, um para cada ambiente.
8. **A pessoa responsável decide.** Merge, produção e gasto só com o pedido dela.

## Qual documento vale

Quando dois discordarem, vale o que está mais acima:

| Ordem | Documento | O que responde |
| ----- | --------- | -------------- |
| 1 | `docs/constitution.md` | O que nunca pode ser quebrado |
| 2 | [`docs/decisions.md`](decisions.md) | O que foi decidido e por quê |
| 3 | [`docs/product.md`](product.md) e `openapi.json` | O que o servidor faz hoje |
| 4 | [`docs/architecture.md`](architecture.md) e [`docs/guidelines.md`](guidelines.md) | Como o código é organizado e escrito |
| 5 | [`docs/specs/`](specs/README.md) | O que foi aprovado em cada entrega |
| 6 | [`docs/roadmap.md`](roadmap.md) | O que vem e em que ordem |

Uma regra sobre o contrato mora aqui, e uma sobre o produto, no `trilhei-web`. O outro repositório aponta para ela.

## Como mudar esta página

Só com aprovação da pessoa responsável, registrada em `docs/decisions.md`.

# Plano

O que vem para o servidor: só o login e a sincronização, dentro dos [limites do app](https://github.com/trilhei/trilhei-web/blob/main/docs/product.md#limites-do-app). As tarefas, com os pré-requisitos, estão em [`tasks.md`](https://github.com/trilhei/trilhei-web/blob/main/docs/tasks.md). A ordem geral, com o app, fica no [`trilhei-web`](https://github.com/trilhei/trilhei-web/blob/main/docs/roadmap.md).

| Ordem | Entrega | Especificação | Situação |
| ----- | ------- | ------------- | -------- |
| 1 | Base que sobe com um comando | [13, parte 1](specs/13-trilhei-api.md) | Pronta em 30/12/2026, na `main` e com a verificação passando |
| 2 | Conta por convite, desligada | [8, parte 3](https://github.com/trilhei/trilhei-web/blob/main/docs/specs/08-account-and-sync.md), com o [plano](https://github.com/trilhei/trilhei-web/blob/main/docs/plans/account.md) | Pronta em 01/01/2027, na `main` e com a verificação passando |
| 3 | Servidor na Vercel e banco no Neon | [13, parte 2](specs/13-trilhei-api.md) | Aprovada, falta o plano |
| 4 | Contrato com o app | [13, parte 3](specs/13-trilhei-api.md) | Aprovada, falta o plano |
| 5 | Conta ligada no ambiente de teste, com as telas | O mesmo plano, C-02f e C-03 | Depois da 3 e da 4 |
| 6 | Sincronizar tarefas e focos | [8, parte 4](https://github.com/trilhei/trilhei-web/blob/main/docs/specs/08-account-and-sync.md) | Depois da conta |
| 7 | Mudança para a AWS | Sem especificação | Depois de 30 dias de sincronização sem problema |

A conta passou para antes da hospedagem porque nenhuma regra dela depende da Vercel nem do Neon (decisão 84). Ela fica desligada em produção até a revisão de segurança.

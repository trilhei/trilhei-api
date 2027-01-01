# O que o servidor faz hoje

| Endereço | Resposta |
| -------- | -------- |
| `GET /api/health` | 200 com `{"status":"ok"}` se o banco responde, e 503 se não responde em até 10 segundos |
| Endereços da conta, em `/api/v1` | Só existem com `ACCOUNTS_ENABLED=true`. Sem isso, respondem 404 |
| `/docs`, `/redoc` e `/openapi.json` | A lista de endereços. Fechados em produção |

O contrato completo está em [`openapi.json`](../openapi.json).

## Conta

As regras vêm da [especificação 8, parte 3](https://github.com/trilhei/trilhei-web/blob/main/docs/specs/08-account-and-sync.md).

| Endereço | O que faz | Sessão |
| -------- | --------- | ------ |
| `POST /link-checks` | Diz se um link ainda vale, e se é convite ou troca de senha | Não |
| `POST /accounts` | Cria a conta com o convite, o aceite do aviso de privacidade e a confirmação de 18 anos | Não |
| `POST /password-changes` | Troca a senha com o link e encerra todas as sessões. Não entra na conta | Não |
| `POST /sessions` | Entra com e-mail, senha e, se ligado, o código do autenticador | Não |
| `GET /sessions` | Lista os navegadores conectados e marca o atual | Sim |
| `DELETE /sessions/current`, `/sessions/{session_id}` e `/sessions` | Sai, encerra um ou encerra todos | Sim |
| `GET /accounts/me` | E-mail, papel e se o autenticador está ligado | Sim |
| `POST /accounts/me/authenticator` | Confere a senha e mostra a chave, ainda desligada | Sim, também a limitada |
| `PUT /accounts/me/authenticator` | Liga com um código certo | Sim, também a limitada |
| `GET /accounts/me/export` | O que o servidor guarda da pessoa, sem o que é segredo | Sim |
| `POST /accounts/me/deletion` | Exclui a conta na hora, com a senha e o código do autenticador ligado | Sim |

- **Convite:** vale 7 dias e uma vez. No máximo 10, somando convidados e convites que ainda valem. Deixa de valer depois de 5 tentativas com um e-mail que já tem conta.
- **Senha:** de 15 a 128 caracteres, com pelo menos 5 diferentes, e não pode ser o e-mail.
- **Sessão:** fica em um cookie que o JavaScript não lê. Termina com 7 dias sem uso ou 30 dias de vida.
- **Erros seguidos:** depois de 5, a espera é de 1 minuto e dobra até 15. Conta por e-mail, com ou sem conta, e vale também para ligar o autenticador e para excluir. Entrar com sucesso ou trocar a senha a zera. As sessões abertas continuam.
- **Autenticador:** é obrigatório para a pessoa responsável. Sem ele, a sessão dela dura 10 minutos e só serve para ligá-lo. Cada código vale uma vez.
- **Quem chama:** um pedido que grava só é aceito vindo do app.

## Vale para todo endereço

- **Código do pedido:** vem em `X-Request-Id` e acha a linha no registro. Quem chama não escolhe o código.
- **Erro:** segue o [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457), com `code`, que o app usa para decidir, e `requestId`. Campo inválido aparece pelo nome, sem o valor enviado.
- **Tamanho:** corpo acima de 1 MB recebe 413.
- **Campo desconhecido:** recusado com 422.
- **Cache:** nenhuma resposta é guardada pelo navegador.

| Situação | Resposta | `code` |
| -------- | -------- | ------ |
| Endereço que não existe | 404 | `not_found` |
| E-mail, senha ou código errado, sem dizer qual | 401 | `wrong_credentials` |
| Sem sessão, ou com ela encerrada | 401 | `no_session` |
| Sessão que ainda precisa ligar o autenticador | 403 | `authenticator_required` |
| Pedido que grava, vindo de fora do app | 403 | `not_from_app` |
| Link vencido, usado ou inventado, sem dizer qual | 404 | `invalid_link` |
| Sessão que não existe ou é de outra conta | 404 | `session_not_found` |
| E-mail que já tem conta | 409 | `email_taken` |
| Autenticador já ligado | 409 | `authenticator_already_on` |
| Código enviado antes de pedir a chave | 409 | `authenticator_without_key` |
| Senha nova igual ao e-mail | 422 | `password_is_email` |
| Erros seguidos demais. `Retry-After` diz quantos segundos esperar | 429 | `too_many_attempts` |
| Método errado | 405 | `method_not_allowed` |
| Corpo grande demais | 413 | `body_too_large` |
| Formato errado | 422, ou 400 se o corpo não puder ser lido como texto | `invalid_request` |
| Erro inesperado | 500 | `unexpected_error` |
| Banco fora, mudo ou com a conexão perdida no meio do pedido | 503 | `database_unavailable` |

## O que não faz

Não sincroniza e não guarda tarefa. Isso vem com a [especificação 8](https://github.com/trilhei/trilhei-web/blob/main/docs/specs/08-account-and-sync.md). Não envia e-mail: os links são entregues por quem é responsável.

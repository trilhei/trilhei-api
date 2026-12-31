# O que o servidor faz hoje

| Endereço | Resposta |
| -------- | -------- |
| `GET /api/health` | 200 com `{"status":"ok"}` se o banco responde, e 503 se não responde em até 10 segundos |
| `/docs`, `/redoc` e `/openapi.json` | A lista de endereços. Fechados em produção |

O contrato completo está em [`openapi.json`](../openapi.json).

## Vale para todo endereço

- **Código do pedido:** vem em `X-Request-Id` e acha a linha no registro. Quem chama não escolhe o código.
- **Erro:** segue o [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457), com `code`, que o app usa para decidir, e `requestId`. Campo inválido aparece pelo nome, sem o valor enviado.
- **Tamanho:** corpo acima de 1 MB recebe 413.
- **Campo desconhecido:** recusado com 422.
- **Cache:** nenhuma resposta é guardada pelo navegador.

| Situação | Resposta | `code` |
| -------- | -------- | ------ |
| Endereço que não existe | 404 | `not_found` |
| Método errado | 405 | `method_not_allowed` |
| Corpo grande demais | 413 | `body_too_large` |
| Formato errado | 422, ou 400 se o corpo não puder ser lido como texto | `invalid_request` |
| Erro inesperado | 500 | `unexpected_error` |
| Banco fora, mudo ou com a conexão perdida no meio do pedido | 503 | `database_unavailable` |

## O que não faz

Não tem conta, não sincroniza e não guarda dado. Isso vem com a [especificação 8](https://github.com/trilhei/trilhei-web/blob/main/docs/specs/08-account-and-sync.md).

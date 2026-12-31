# Arquitetura

Um monólito modular: um programa só, com uma pasta por domínio.

## Mapa

| Lugar | O que tem |
| ----- | --------- |
| `src/server.py` | Ponto de entrada do Uvicorn. Lê a configuração e cria a aplicação |
| `src/main.py` | `create_app()`, que junta tudo, e `/api/health` |
| `src/api.py` | Junta os módulos em `/api/v1` |
| `src/config.py` | `Settings`, da API, e `MigrationSettings`, do dono das tabelas |
| `src/database.py` | Engine, `DbSession` e a conferência do banco |
| `src/models.py` | `Base` das tabelas e os nomes das regras do banco |
| `src/schemas.py` | `ApiModel`, base de entrada e saída, e o formato do erro |
| `src/exceptions.py` | `ApiError`, base dos erros, e a resposta de cada um |
| `src/observability.py` | Código do pedido, linha do registro e erro inesperado |
| `src/body_limit.py` | Limite de 1 MB |
| `src/<módulo>/` | Um domínio. Ainda não existe nenhum |
| `migrations/` | Mudanças do banco, em ordem |
| `scripts/` | Criar módulo e guardar o contrato |
| `tests/` | Mesma divisão de `src/` |
| `docker/init.sql` | Cria o usuário da API no banco do computador |

A divisão dentro de um módulo e quem pode chamar quem estão na [especificação 13](specs/13-trilhei-api.md#camadas).

## Caminho de um pedido

1. `RequestLog` cria o código do pedido
2. `BodyLimit` recusa o corpo grande
3. O FastAPI acha a rota e confere a entrada
4. `DbSession` abre a conexão. Se o banco não responde, a resposta é 503
5. O `router.py` chama o `service.py`
6. O commit termina, e só então a resposta sai
7. `RequestLog` grava uma linha, com o tempo e o resultado

Um erro até o passo 6 desfaz o que o pedido gravou. Se o banco parar de responder em qualquer consulta, a resposta é 503 em até 10 segundos: 8 de espera e até 2 para o SQLAlchemy fechar a conexão.

## Banco

| Usuário | Pode | Quem usa |
| ------- | ---- | -------- |
| `trilhei_owner` | Criar e mudar tabelas | Só as migrações, por `MIGRATION_URL` |
| `trilhei_api` | Ler e gravar linhas | A API, por `DATABASE_URL` |

A primeira migração dá à API o acesso a toda tabela criada depois. No computador, `poe up` roda as migrações antes de subir a API.

## Testes

- `poe test` cria o banco `trilhei_test` do zero a cada execução. O banco de uso, `trilhei`, não é tocado.
- A fixture `session` desfaz tudo no fim do teste, mesmo depois de um commit. `database_app` faz as rotas usarem essa sessão.
- A tabela `sample`, de `tests/migrations/`, só existe no banco dos testes.

## Armadilhas

- **`TimeoutError` dentro de uma rota vira 503 de banco.** Um módulo que chamar outro serviço trata a demora dele antes, no `service.py`.
- **O commit e a resposta.** No padrão do FastAPI, a resposta sai antes do commit, e a pessoa veria 200 em um commit que falhou. `DbSession` usa `scope="function"` por isso.
- **O limite de tamanho do FastAPI** responde em texto puro, sem o código do pedido. Não use `max_body_size`.
- **A rota no registro.** A rota de um módulo só conhece a parte dela. O endereço inteiro vem de um dado interno do FastAPI, em `route_template()`. Se uma versão nova mudar esse lugar, `test_log_has_one_line_without_personal_data` falha.
- **O tipo do erro no contrato.** O `openapi.json` descreve o erro como `application/json`, e a resposta sai como `application/problem+json`. O corpo é o mesmo. A parte 3 resolve isso ao gerar os tipos do app.
- **O volume do PostgreSQL 18** fica em `/var/lib/postgresql`. Nas versões antigas era em `/var/lib/postgresql/data`.
- **`docker/init.sql` só roda quando o volume nasce.** Mudar o arquivo não muda um banco que já existe.

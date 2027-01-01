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
| `src/same_origin.py` | Recusa o pedido que grava e não vem do app |
| `src/auth/` | A conta, o primeiro módulo |
| `migrations/` | Mudanças do banco, em ordem |
| `scripts/` | Criar módulo e guardar o contrato |
| `tests/` | Mesma divisão de `src/` |
| `docker/init.sql` | Cria o usuário da API no banco do computador |

A divisão dentro de um módulo e quem pode chamar quem estão na [especificação 13](specs/13-trilhei-api.md#camadas).

## Conta

`src/auth/` tem uma pasta por assunto, com `router.py`, `schemas.py` e `service.py`: `links/`, `accounts/`, `password_changes/`, `sessions/` e `authenticator/`. O que elas dividem fica solto na pasta:

| Arquivo | O que tem |
| ------- | --------- |
| `models.py` | As quatro tabelas: `accounts`, `sessions`, `links` e `login_attempts` |
| `credentials.py` | A conferência de e-mail, senha e código. Entrar, criar a chave do autenticador e excluir passam por aqui |
| `attempts.py` | A contagem dos erros e a espera |
| `passwords.py` | Regra da senha e Argon2id, fora da fila principal e no máximo quatro por vez |
| `tokens.py` | Os códigos dos links e do cookie. A tabela só guarda o hash |
| `secret.py` | Uma chave para cada uso, a partir de `APP_SECRET` |
| `dependencies.py` e `cookie.py` | Quem está fazendo o pedido, e o cookie |
| `cleanup.py` | Apaga o que venceu. Roda a cada login |
| `commands.py` | Os comandos de quem administra |

Um endereço novo que precisa de sessão recebe `CurrentSession`. `tests/auth/test_every_address.py` falha se ele responder sem uma, e pede o teste com o id de outra conta. Uma tabela ou coluna nova ligada à conta falha em `test_account_data.py` até entrar na exportação ou ter um motivo para ficar fora.

Quando outro módulo precisar da conta, ele a usa por `src/auth/service.py`, que nasce nesse primeiro uso.

## Caminho de um pedido

1. `RequestLog` cria o código do pedido
2. `BodyLimit` recusa o corpo grande
3. O FastAPI acha a rota e confere a entrada
4. `DbSession` abre a conexão. Se o banco não responde, a resposta é 503
5. O `router.py` chama o `service.py`
6. O commit termina, e só então a resposta sai
7. `RequestLog` grava uma linha, com o tempo e o resultado

Um erro até o passo 6 desfaz o que o pedido gravou. Se o banco parar de responder em qualquer consulta, a resposta é 503 em até 10 segundos: 8 de espera e até 2 para o SQLAlchemy fechar a conexão.

### O que é gravado mesmo quando o pedido falha

São as três únicas exceções a "grava tudo ou nada". Sem as duas primeiras, o erro desfaria a própria contagem, e daria para tentar sem limite:

- **Tentativa de senha ou de código**, em `attempts.py`. Ela é somada e gravada antes da conferência, em uma instrução só. Por isso vários pedidos juntos não passam de 5 conferências.
- **Recusa de um convite**, em `accounts/service.py`, quando o e-mail já tem conta.
- **Hora do último uso da sessão**, em `sessions/service.py`. Ela é gravada no começo do pedido, para soltar a linha. Dois aparelhos que encerrassem todas as sessões juntos ficariam um à espera do outro.

O commit da tentativa também grava o que o pedido fez antes dele. Não grave nada antes de chamar `check_credentials`.

Ele também devolve a conexão ao banco durante a conferência da senha. Por isso a conta é lida antes da contagem, e de novo, com trava, depois da conferência. Com uma consulta entre a contagem e a conferência, 15 logins na fila ocupariam todas as conexões.

### Ordem das travas

Quem muda a conta trava primeiro a linha dela, e só depois mexe em link ou sessão. Uma ordem diferente pode fazer dois pedidos esperarem um pelo outro. Depois da trava, leia de novo o que foi conferido antes dela, porque a senha e as sessões podem ter mudado. `tests/auth/test_simultaneous.py` força essas ordens.

## Banco

| Usuário | Pode | Quem usa |
| ------- | ---- | -------- |
| `trilhei_owner` | Criar e mudar tabelas | Só as migrações, por `MIGRATION_URL` |
| `trilhei_api` | Ler e gravar linhas | A API, por `DATABASE_URL` |

A primeira migração dá à API o acesso a toda tabela criada depois. No computador, `poe up` roda as migrações antes de subir a API.

## Testes

- `poe test` cria o banco `trilhei_test` do zero a cada execução. O banco de uso, `trilhei`, não é tocado.
- A fixture `session` desfaz tudo no fim do teste, mesmo depois de um commit. `database_app` faz as rotas usarem essa sessão.
- Os testes da conta, em `tests/auth/`, gravam de verdade e apagam tudo no fim. A sessão que desfaz esconderia um erro nas contagens. Eles também leem o registro de cada teste e falham se acharem e-mail, senha, chave ou código.
- O relógio dos testes de validade e de espera é o `time-machine`.
- A tabela `sample`, de `tests/migrations/`, só existe no banco dos testes.

## Armadilhas

- **Perder `APP_SECRET`** impede abrir as chaves dos autenticadores. Cada pessoa precisa ligar o seu de novo, depois de `disable-authenticator`. Trocar o segredo tem o mesmo efeito. Até lá, entrar responde 401 `wrong_credentials`, como um código errado, para não confirmar a senha a um invasor.
- **O tempo da resposta mostra um pouco.** Com o autenticador ligado, a senha certa com o código errado demora cerca de 4 ms a mais que a senha errada, na medição de 01/01/2027. A variação é de 8 ms, e a espera depois de 5 erros impede repetir o bastante para notar. E-mail com e sem conta demoram o mesmo.
- **O cookie é `Secure`.** O Chrome e o Firefox o aceitam em `http://localhost`, e o Safari recusa.
- **`TimeoutError` dentro de uma rota vira 503 de banco.** Um módulo que chamar outro serviço trata a demora dele antes, no `service.py`.
- **O commit e a resposta.** No padrão do FastAPI, a resposta sai antes do commit, e a pessoa veria 200 em um commit que falhou. `DbSession` usa `scope="function"` por isso.
- **O limite de tamanho do FastAPI** responde em texto puro, sem o código do pedido. Não use `max_body_size`.
- **A rota no registro.** A rota de um módulo só conhece a parte dela. O endereço inteiro vem de um dado interno do FastAPI, em `route_template()`. Se uma versão nova mudar esse lugar, `test_log_has_one_line_without_personal_data` falha.
- **O tipo do erro no contrato.** O `openapi.json` descreve o erro como `application/json`, e a resposta sai como `application/problem+json`. O corpo é o mesmo. A parte 3 resolve isso ao gerar os tipos do app.
- **O volume do PostgreSQL 18** fica em `/var/lib/postgresql`. Nas versões antigas era em `/var/lib/postgresql/data`.
- **`docker/init.sql` só roda quando o volume nasce.** Mudar o arquivo não muda um banco que já existe.

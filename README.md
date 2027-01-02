# Trilhei API

Servidor do [Trilhei](https://github.com/trilhei/trilhei-web), o app que ajuda a escolher o foco, a trabalhar em uma tarefa por vez e a revisar os estudos. Feito com Python, FastAPI e PostgreSQL.

Ele já tem a conta por convite, desligada por padrão. A sincronização ainda não existe, e nenhuma tarefa é guardada aqui.

## Rodando no computador

Precisa do [Docker](https://docs.docker.com/get-started/get-docker/) com o Compose e do [uv](https://docs.astral.sh/uv/getting-started/installation/), que baixa o Python certo.

```bash
cp .env.example .env
uv run poe up
```

Abra <http://localhost:8000/api/health>. A resposta é `{"status":"ok"}`. A lista de endereços fica em <http://localhost:8000/docs>.

Se uma porta já estiver em uso, mude `API_PORT` ou `DB_PORT` no `.env` e rode de novo.

## Comandos

Todos começam com `uv run poe`.

| Comando | O que faz |
| ------- | --------- |
| `up` e `down` | Sobe e para a API e o banco. Parar mantém os dados |
| `db` | Sobe só o banco |
| `test` | Sobe o banco, roda os testes e mostra as linhas de `src/` sem teste |
| `lint`, `types` e `format` | Procura erros, confere os tipos e formata |
| `check` | Todas as verificações, antes do push |
| `create-module --module <nome>` | Cria um módulo no formato do projeto |
| `migrate` | Aplica as migrações no banco do `.env` |
| `create-migration --message "<texto>"` | Cria a migração com a diferença entre os modelos e o banco |
| `openapi` | Atualiza o `openapi.json` |

### Conta

O `.env.example` já vem com a conta ligada. Em um `.env` antigo, copie dele `ACCOUNTS_ENABLED`, `APP_URL` e `APP_SECRET`. Rode `uv run poe up` antes, porque estes comandos usam o banco.

| Comando | O que faz |
| ------- | --------- |
| `create-invitation` | Mostra um link de convite, que vale 7 dias e uma vez |
| `create-owner --email <e-mail>` | Cria a conta responsável, que é uma só, e mostra o link para escolher a senha |
| `create-password-link --email <e-mail>` | Mostra um link para trocar a senha, que vale 1 hora e uma vez |
| `disable-authenticator --email <e-mail>` | Desliga o autenticador de quem perdeu o celular e encerra as sessões |

O link aparece uma vez só. Quem o tem usa o convite ou troca a senha, então entregue-o direto à pessoa. As telas que abrem esses links ainda não existem no app.

No contêiner, o mesmo comando é `docker compose exec api python -m src.auth.commands create-invitation`.

## Verificação automática

Cada PR passa por sete jobs no GitHub Actions (`.github/workflows/ci.yml`).

| Job | O que confere |
| --- | ------------- |
| Lint, Format e Types | `poe lint`, `poe format-check` e `poe types` |
| Tests | `poe test`, com um PostgreSQL de verdade |
| Build | A imagem sobe com o Compose, e `/api/health` responde |
| Contract | O `openapi.json` acompanha o código |
| Security | Nenhuma biblioteca com falha conhecida |

## Documentos

| Arquivo | O que tem |
| ------- | --------- |
| [`docs/constitution.md`](docs/constitution.md) | O que nunca pode ser quebrado |
| [`docs/product.md`](docs/product.md) | O que o servidor faz hoje |
| [`docs/architecture.md`](docs/architecture.md) | Mapa do código, caminho de um pedido e armadilhas |
| [`docs/guidelines.md`](docs/guidelines.md) | Como escrever código, migração e teste |
| [`docs/decisions.md`](docs/decisions.md) | O que foi decidido, por quê e o que custa |
| [`docs/roadmap.md`](docs/roadmap.md) | O que vem e em que ordem |
| [`docs/specs/`](docs/specs/README.md) e [`docs/plans/`](docs/plans/README.md) | O que foi aprovado e como construir |
| [`AGENTS.md`](AGENTS.md) | Regras para qualquer assistente de IA. O `CLAUDE.md` só aponta para ele |

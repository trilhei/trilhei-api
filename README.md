# Trilhei API

Servidor do [Trilhei](https://github.com/trilhei/trilhei-web), o app que ajuda a escolher o foco, a trabalhar em uma tarefa por vez e a revisar os estudos. Feito com Python, FastAPI e PostgreSQL.

Por enquanto ele só responde se está funcionando. A conta e a sincronização ainda não existem, e nenhum dado é guardado.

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
| [`CLAUDE.md`](CLAUDE.md) e [`AGENTS.md`](AGENTS.md) | Regras para assistentes de IA |

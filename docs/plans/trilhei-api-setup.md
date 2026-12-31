# Plano: Trilhei API, parte 1, a base do servidor

**Objetivo:** uma pasta `trilhei-api` em que um comando sobe o servidor e o banco no computador, e em que cada módulo novo nasce no mesmo formato. Sem dado pessoal, sem conta e sem publicação.

**Especificação:** [13, parte 1](../specs/13-trilhei-api.md#entregas) (API-01) e [14](https://github.com/trilhei/trilhei-web/blob/main/docs/specs/14-engineering-rules.md) (COM-01 e COM-02)

**Situação:** aprovado em 30/12/2026. Tarefas 1 a 6 prontas no computador, falta a 7

**Arquitetura:** um projeto Python com FastAPI, dividido por domínio. A imagem do `Dockerfile` é a mesma no computador, na Vercel e, depois, na AWS. O repositório nasce na máquina e vai para o GitHub no fim.

## O que muda para a pessoa

| O quê | Mudança |
| ----- | ------- |
| App em uso | Nenhuma. O app só fala com o servidor na parte 3 |
| Dados | Nenhum dado real. O banco do computador nasce sem tabelas |
| Custo | Zero. Nada é publicado nem contratado nesta parte |
| No computador | Pasta nova `trilhei-api`, ao lado das outras, e cerca de 200 MB da imagem no Docker, fora a do PostgreSQL |

## O que mudou na construção

| Mudança | Por quê |
| ------- | ------- |
| Os jobs `Build` e `Contract` entraram nas tarefas 4 e 5, junto com o que conferem | Um job sem nada para conferir passaria sempre |
| `src/body_limit.py`, uma camada própria para o limite de 1 MB | O limite do FastAPI responde em texto puro, sem o código do erro nem o do pedido |
| O `docker/init.sql` só cria o usuário da API. A permissão dele fica na primeira migração | Ela vale por banco, e o de teste e o do Neon também precisam dela |
| `poe down` para os contêineres, sem apagá-los | Os dados continuam lá, sem depender de nenhuma opção |
| O `.env.example` entrou na tarefa 3 | O banco dos testes já o usa |
| Um limite também para cada consulta, e o banco mudo vira 503 | A revisão mostrou um pedido preso por 60 segundos quando o banco parava no meio dele |
| O registro aponta a última linha do nosso código | Em todo erro de banco, a linha era a mesma, dentro da biblioteca |
| A verificação usa `uv sync --locked` | Com `--frozen`, uma biblioteca fora do `uv.lock` passava sem aviso |
| De outro módulo, só o `service.py` pode ser importado | Importar o módulo inteiro escapava do teste de camadas |

## Cinco pontos que mudam o texto aprovado

Aprovados junto com o plano. A especificação é corrigida na tarefa 6.

1. **Cinco critérios da parte 2 já são feitos e testados aqui.** Subir com um comando pede `/api/health`, configuração, erros e registro. São os critérios API-02.1 e API-02.4 a 7. Do API-02.3 entra o que não precisa de tabela. A parte 2 repete tudo no endereço publicado e separa os bancos.
2. **O `openapi.json` entra agora.** O caso de uso de criar um módulo termina com ele atualizado. O aviso de que uma mudança quebra o app continua na parte 3.
3. **`pagination.py` e os mixins de tabela ficam para o primeiro uso.** Nenhuma lista ou tabela existe nesta parte, e código sem uso é apagado pela própria regra do projeto.
4. **`src/schemas.py` é um arquivo a mais.** Ele guarda a base de toda entrada e saída: campos em `camelCase` e recusa de campo desconhecido.
5. **Duas trocas nas ferramentas.** Entra o `httpx2`, usado só nos testes, porque o `httpx` foi marcado como antigo pela biblioteca do FastAPI. O `time-machine` espera a conta, que é a primeira regra com relógio.

## Versões

| Peça | Versão | Motivo |
| ---- | ------ | ------ |
| Python | 3.15 | A estável mais nova. Todas as bibliotecas instalaram nela, e a [Vercel também a aceita sem contêiner](https://vercel.com/docs/functions/runtimes/python) |
| PostgreSQL | 18 | É o [padrão do Neon](https://neon.com/docs/reference/compatibility) para projeto novo |
| FastAPI, SQLAlchemy e Alembic | 0.170, 2.1 e 1.20 | As que passaram no ensaio. O `uv.lock` fixa todas |

## Regras de todas as tarefas

- O teste vem antes do código e falha pelo motivo certo. O nome dele tem o número do critério, como `test_api_01_3_refuses_existing_module`
- Nomes em inglês. Comentários, documentos e descrição do PR em português (decisão 77)
- `Any` é recusado pelo mypy. Uma exceção leva o motivo ao lado
- Nenhum valor real em arquivo. A senha do banco do computador é `local-only`, e a porta só aceita o próprio computador
- Durante a tarefa rodam os testes dela, e no fim da entrega roda tudo (decisão 36)

## Comandos

| Comando | O que faz |
| ------- | --------- |
| `uv run poe up` e `poe down` | Sobe e para a API e o banco. Parar mantém os dados |
| `poe test`, `poe lint`, `poe types` e `poe format` | Um por verificação |
| `poe check` | Todas as verificações, antes do push |
| `poe create-module --module <nome>` | Cria um módulo |
| `poe create-migration --message <texto>` e `poe migrate` | Cria e aplica uma migração |
| `poe openapi` | Atualiza o `openapi.json` |

## Tarefas

Cada tarefa é uma branch criada a partir da anterior, e um PR.

### Tarefa 1: projeto e verificação

**Branch:** `chore/project-setup`
**Arquivos:** `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, `.github/workflows/ci.yml`, `src/__init__.py`, `tests/`

- [x] Criar a pasta com `git init`, a `main` e o e-mail privado do GitHub configurado nela
- [x] ruff com as regras de erro, imports, segurança, código assíncrono e tipos. mypy em modo estrito
- [x] Jobs `Lint`, `Format`, `Types`, `Tests`, `Build`, `Security` e `Contract`, com as actions fixadas por commit e o token só de leitura
- [x] `Tests` sobe o banco pelo mesmo `compose.yaml` do computador, para não existirem duas definições
- [x] Provar a verificação: um erro de tipo, um import sem uso e um teste quebrado, em cópia descartável, precisam falhar

### Tarefa 2: servidor, erros e registro

**Branch:** `feat/app-factory`
**Arquivos:** `src/main.py`, `src/api.py`, `src/config.py`, `src/exceptions.py`, `src/observability.py`, `src/schemas.py`, `src/server.py`

**Assinaturas**

- `create_app(settings: Settings) -> FastAPI`
- `class Settings(BaseSettings)`: `environment: Environment`, `database_url: PostgresDsn`, `database_timeout: float = 10`
- `class ApiError(Exception)`: `status: int`, `code: str`, `title: str`. Cada módulo cria os seus a partir dela
- `class RequestLog`: camada mais externa, que cria o código do pedido e grava a linha do registro
- `class ApiModel(BaseModel)`: `camelCase` e `extra="forbid"`

**Testes**

- [x] API-02.4. *Dado* um ambiente sem `DATABASE_URL`, *quando* o servidor inicia, *então* ele para com o nome do campo. Com um valor errado, o valor não aparece na mensagem
- [x] API-02.5. *Dado* um pedido, *quando* ele termina, *então* `X-Request-Id` e a linha do registro têm o mesmo código. Um código enviado por quem chama é ignorado
- [x] API-02.6. *Dado* uma rota que falha com um texto secreto, *quando* ela é chamada, *então* a resposta é 500 no formato de erro, e o texto não aparece nem na resposta nem no registro
- [x] Registro: uma linha em JSON por pedido, com horário, código, rota, resultado e duração. Cookie, cabeçalho de acesso, corpo e endereço de internet não aparecem. A rota aparece como modelo, `/tasks/{task_id}`, sem o id
- [x] API-02.7. *Dado* o ambiente de produção, *quando* `/docs`, `/redoc` ou `/openapi.json` é aberto, *então* a resposta é 404
- [x] 404, 405, 413 acima de 1 MB e 422 seguem o RFC 9457. O 422 traz o nome do campo, sem o valor
- [x] Toda resposta tem `Cache-Control: no-store` e `X-Content-Type-Options`, e nenhuma diz a versão do servidor

**Escolha com custo:** o registro de um erro inesperado guarda só o tipo, o arquivo e a linha. A mensagem fica de fora porque um erro de banco pode carregar o texto de uma tarefa. Investigar depende do código do pedido e da linha.

### Tarefa 3: banco e migrações

**Branch:** `feat/database`
**Arquivos:** `src/database.py`, `src/models.py`, `alembic.ini`, `migrations/env.py`, `compose.yaml` (serviço `db`), `docker/init.sql`, `tests/conftest.py`

**Assinaturas**

- `create_engine(settings: Settings) -> AsyncEngine`, com a mensagem de erro sem os valores da consulta
- `get_db(request: Request) -> AsyncIterator[AsyncSession]`: grava no fim do pedido ou desfaz tudo
- `is_available(engine: AsyncEngine, limit: float) -> bool`
- `class Base(DeclarativeBase)`, com os sufixos `_pkey`, `_fkey`, `_key`, `_idx` e `_check`

O banco tem dois usuários. `trilhei_owner` é dono das tabelas e só roda migrações, com `MIGRATION_URL`. `trilhei_api` lê e grava, com `DATABASE_URL`. A API não recebe o endereço do dono.

**Testes**

- [x] API-02.1. *Dado* o banco no ar, *quando* `/api/health` é chamado, *então* responde 200. Com o banco parado, 503
- [x] *Dado* um banco que aceita a conexão e nunca responde, *quando* o limite passa, *então* a resposta é 503. O teste usa um limite de 1 segundo, e o padrão é 10
- [x] *Dado* um banco que demora 2 segundos para acordar, *quando* `/api/health` é chamado, *então* a API espera e responde 200
- [x] *Dado* uma rota de teste que grava e depois falha, *quando* ela é chamada, *então* nada fica gravado
- [x] *Dado* o usuário da API, *quando* ele tenta criar, mudar ou apagar uma tabela, *então* o banco recusa
- [x] Dois testes gravam a mesma linha sem se atrapalhar, porque cada um desfaz a própria transação
- [x] API-02.3, no que cabe sem tabela: as migrações têm uma ponta só, os modelos e as migrações batem, e subir do zero funciona. Uma migração de exemplo, dentro da pasta de testes, confere também a passagem da versão anterior

### Tarefa 4: contêineres

**Branch:** `build/containers`
**Arquivos:** `Dockerfile`, `.dockerignore`, `compose.yaml`, `.env.example`

- [x] Imagem em duas etapas, com um usuário sem privilégio e a porta vinda de `PORT`, que é o que a [Vercel usa](https://vercel.com/docs/functions/runtimes/container)
- [x] O Compose sobe o banco, roda as migrações uma vez e então sobe a API
- [x] API-01.1. *Dado* uma cópia nova com o `.env` copiado do exemplo, *quando* `poe up` roda, *então* `/api/health` responde 200. É o que o job `Build` confere
- [x] *Dado* `API_PORT` e `DB_PORT` trocados no `.env`, *quando* `poe up` roda, *então* o servidor responde na porta nova
- [x] API-01.6. Um teste recusa qualquer arquivo `.env` rastreado, fora o de exemplo

### Tarefa 5: módulo novo, camadas e contrato

**Branch:** `feat/create-module`
**Arquivos:** `scripts/create_module.py`, `scripts/templates/`, `scripts/export_openapi.py`, `openapi.json`, `tests/test_layers.py`

**Assinaturas**

- `create_module(name: str, root: Path) -> None`: cria tudo ou nada, e registra o router em `src/api.py`
- `forbidden_imports(root: Path) -> list[str]`: um texto por erro, como `src/a/service.py -> src/b/models.py`

**Testes**

- [x] API-01.2. *Dado* uma cópia do projeto, *quando* `poe create-module --module sample` roda, *então* existem os nove arquivos, e o teste criado, o lint e os tipos passam
- [x] API-01.3. *Dado* um módulo que já existe, *quando* o comando roda, *então* ele recusa e nenhum arquivo muda. Vale também para nome inválido, como `../x`, e para nome de arquivo da base, como `main`
- [x] API-01.5. *Dado* um módulo que importa `models` ou `router` de outro, *quando* a verificação roda, *então* ela falha com os dois arquivos
- [x] As outras linhas da tabela de [camadas](../specs/13-trilhei-api.md#camadas): `router` não importa SQLAlchemy, `service` não importa FastAPI, e `models` não importa `schemas`
- [x] API-03.1 e API-03.2. *Dado* uma rota nova sem `poe openapi`, *quando* a verificação roda, *então* o job `Contract` falha

### Tarefa 6: documentos

**Branch:** `docs/project-docs`
**Arquivos:** `README.md`, `CLAUDE.md`, `AGENTS.md`, `docs/`

- [x] Os mesmos arquivos do `trilhei-web`, com o que vale para o servidor. Uma regra que já está lá vira link
- [x] A especificação 13, corrigida pelos cinco pontos acima, e este plano passam a morar aqui
- [x] As decisões do servidor começam em `API-D1`: versões, dois usuários do banco, registro sem a mensagem do erro e bibliotecas fora do plano original
- [x] No `trilhei-web`, um PR pequeno: o princípio 6 da constituição com o texto já aprovado, o link da especificação 13 e a situação no roadmap

### Tarefa 7: GitHub

- [ ] Criar `trilhei/trilhei-api`, público, sem licença, com a recusa de segredos no push e o alerta de biblioteca vulnerável ligados
- [ ] Proteger a `main`: só por PR, com os jobs obrigatórios e a branch atualizada antes do merge. Assim, dois PRs com migração ao mesmo tempo não passam juntos
- [ ] Exigir cinco jobs no começo. `Build` e `Contract` passam a ser exigidos quando entrarem na `main`, porque um job obrigatório que o PR não tem espera para sempre
- [ ] Enviar as branches e abrir os PRs, com a revisão do segundo agente
- [ ] Provar a proteção com um PR de teste quebrado, que é fechado sem merge

Esta tarefa espera o GitHub Actions voltar a rodar, como os PRs do `trilhei-web`. As tarefas 1 a 6 não dependem dele.

## Casos fáceis de esquecer

| Caso | Esperado | Tarefa |
| ---- | -------- | ------ |
| Porta 5432 já usada por outro PostgreSQL | Trocar `DB_PORT` no `.env` resolve | 4 |
| `poe up` sem o `.env` | Para e diz para copiar o arquivo de exemplo | 4 |
| Encerrar o servidor no meio de um pedido | O banco volta ao que era antes dele | 3 |
| Pedido para um endereço que não existe | 404 no formato de erro, e o registro não guarda o endereço digitado | 2 |
| Uma senha dentro de `DATABASE_URL` | Não aparece em erro nem em registro | 2 e 3 |

## O que fica para depois

- **Parte 2:** contas na Vercel e no Neon, criadas pela pessoa. Lá são testados o contêiner em beta, a conexão agrupada com o asyncpg e o tempo do primeiro pedido
- **Parte 3:** repasse de `/api`, cookie nos dois sentidos, recusa de quem não vem pelo app, tipos gerados e aviso de quebra
- **Primeiro módulo de verdade:** a conta, na [especificação 8](https://github.com/trilhei/trilhei-web/blob/main/docs/specs/08-account-and-sync.md), depois do nome e do endereço novos

## Testado antes de escrever

Em uma pasta descartável, em 30/12/2026:

- Todas as bibliotecas instalaram no Python 3.15, sem compilar nada, e o `pip-audit` não achou falha conhecida
- `poe up` levou 72 segundos na primeira vez, com os downloads, e `/api/health` respondeu 200. A imagem da API ficou com 191 MB
- Com o banco parado, a resposta foi 503. Com um banco mudo, 503 no limite escolhido
- No caminho comum, o FastAPI manda o erro inteiro para o registro, com a mensagem interna. Por isso a camada de registro fica por fora de tudo
- O usuário da API não conseguiu criar, mudar nem apagar tabela
- Os testes rodaram com o `httpx2`, sem o aviso de biblioteca antiga
- A migração subiu, desceu e subiu de novo, e a transação de cada teste foi desfeita
- Sem configuração, o servidor não iniciou, e o valor errado não apareceu na mensagem

**Não testado:** `poe create-module`, a execução das migrações pelo Compose, a execução no GitHub e tudo o que depende da Vercel e do Neon.

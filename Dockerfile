FROM python:3.15-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
WORKDIR /app
# Só estes dois mudam as bibliotecas, então a camada é reaproveitada quando o código muda
COPY pyproject.toml uv.lock ./
RUN uv sync --locked

FROM python:3.15-slim
RUN useradd --no-create-home --uid 1000 api
WORKDIR /app
COPY --from=builder /app/.venv .venv
COPY alembic.ini ./
COPY migrations migrations
COPY src src
USER api
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PORT=8000
# O exec faz o Uvicorn receber o aviso de parada, e terminar os pedidos abertos.
# --no-access-log: o registro é nosso, sem endereço de internet
CMD ["sh", "-c", "exec uvicorn src.server:app --host 0.0.0.0 --port $PORT --no-access-log --no-server-header"]

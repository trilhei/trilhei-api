"""Ponto de entrada do servidor. Os testes usam `create_app` com a própria configuração."""

from src.config import Settings
from src.main import create_app
from src.observability import configure_logging

configure_logging()
app = create_app(Settings())

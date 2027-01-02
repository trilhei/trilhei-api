"""Guarda o contrato em openapi.json. Com --check, só diz se ele acompanha o código."""

import json
import sys
from pathlib import Path

from fastapi import FastAPI

from src.config import EXAMPLE_SECRET, Environment, Settings
from src.main import create_app

CONTRACT = Path(__file__).parent.parent / "openapi.json"


def render_openapi(app: FastAPI) -> str:
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def is_current(app: FastAPI, contract: Path) -> bool:
    return contract.exists() and contract.read_text() == render_openapi(app)


def main() -> None:
    # O contrato não usa o banco, então o endereço só precisa ter o formato certo
    settings = Settings.model_validate(
        {
            "environment": Environment.LOCAL,
            "database_url": "postgresql+asyncpg://localhost/none",
            # O contrato mostra a conta mesmo enquanto ela está desligada na hospedagem
            "accounts_enabled": True,
            "app_url": "http://localhost",
            "app_secret": EXAMPLE_SECRET,
        }
    )
    app = create_app(settings)
    if "--check" not in sys.argv:
        CONTRACT.write_text(render_openapi(app))
    elif not is_current(app, CONTRACT):
        sys.exit("O openapi.json não acompanha o código. Rode: uv run poe openapi")


if __name__ == "__main__":
    main()

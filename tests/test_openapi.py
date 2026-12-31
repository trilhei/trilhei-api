from pathlib import Path

import pytest
from fastapi import FastAPI

from scripts.export_openapi import is_current, render_openapi

ROOT = Path(__file__).parent.parent


def test_api_03_1_stored_contract_matches_the_code(app: FastAPI) -> None:
    assert (ROOT / "openapi.json").read_text() == render_openapi(app)


def test_api_03_2_a_new_route_makes_the_contract_outdated(app: FastAPI, tmp_path: Path) -> None:
    stored = tmp_path / "openapi.json"
    stored.write_text(render_openapi(app))
    assert is_current(app, stored)

    app.openapi_schema = None
    app.add_api_route("/api/v1/new", lambda: None)

    assert not is_current(app, stored)


@pytest.mark.parametrize("content", [None, "{}"])
def test_api_03_2_missing_or_empty_contract_is_outdated(
    app: FastAPI, tmp_path: Path, content: str | None
) -> None:
    stored = tmp_path / "openapi.json"
    if content:
        stored.write_text(content)

    assert not is_current(app, stored)

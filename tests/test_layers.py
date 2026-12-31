"""Confere a tabela de camadas da especificação 13 pelos imports de cada módulo."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

LIBRARIES = {
    "router": ("sqlalchemy",),
    "service": ("fastapi", "starlette"),
}
SAME_MODULE = {
    "router": ("models",),
    "models": ("schemas", "service"),
    "schemas": ("models",),
}


def imported_names(file: Path, package: str) -> set[str]:
    """Todo nome importado, por inteiro: `from src.a import models` vira `src.a.models`."""
    names = set()
    for node in ast.walk(ast.parse(file.read_text())):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = package.rsplit(".", node.level - 1)[0] if node.level else ""
            source = ".".join(part for part in (base, node.module) if part)
            names |= {f"{source}.{alias.name}" for alias in node.names}
    return names


def is_inside(name: str, target: str) -> bool:
    return name == target or name.startswith(f"{target}.")


def forbidden_place(name: str, module: str, layer: str, modules: set[str]) -> str | None:
    """Biblioteca ou arquivo que esta camada não pode usar, ou `None` se ela pode."""
    for library in LIBRARIES.get(layer, ()):
        if is_inside(name, library):
            return library
    _, target, part = (*name.split("."), "", "", "")[:3]
    if not name.startswith("src.") or target not in modules:
        return None
    # De outro módulo, só o serviço. O módulo inteiro também daria acesso ao resto
    allowed = part not in SAME_MODULE.get(layer, ()) if target == module else part == "service"
    if allowed:
        return None
    return f"src/{target}/{part}.py" if part.isidentifier() else f"src/{target}"


def forbidden_imports(root: Path) -> list[str]:
    source = root / "src"
    modules = {folder.name for folder in source.iterdir() if folder.is_dir()}
    errors = set()
    for file in source.glob("*/**/*.py"):
        parts = file.relative_to(root).parts
        for name in imported_names(file, ".".join(parts[:-1])):
            if place := forbidden_place(name, parts[1], file.stem, modules):
                errors.add(f"{file.relative_to(root)} -> {place}")
    return sorted(errors)


def test_api_01_5_project_respects_the_layers() -> None:
    assert forbidden_imports(ROOT) == []


@pytest.mark.parametrize(
    ("layer", "line", "error"),
    [
        ("service", "from src.b.models import Item", "src/b/models.py"),
        ("service", "from src.b import models", "src/b/models.py"),
        ("service", "import src.b.router", "src/b/router.py"),
        ("service", "from ..b import router", "src/b/router.py"),
        ("service", "from fastapi import HTTPException", "fastapi"),
        ("service", "from starlette.requests import Request", "starlette"),
        ("router", "from sqlalchemy import select", "sqlalchemy"),
        ("router", "from .models import Item", "src/a/models.py"),
        ("models", "from src.a.schemas import ItemOut", "src/a/schemas.py"),
        ("models", "from src.a import service", "src/a/service.py"),
        ("schemas", "from src.a.models import Item", "src/a/models.py"),
        ("service", "from src import b", "src/b"),
        ("service", "import src.b as other", "src/b"),
        ("service", "from src.b import *", "src/b"),
        ("router", "from src.b.utils import clean", "src/b/utils.py"),
        ("sub/service", "from src.b.models import Item", "src/b/models.py"),
        ("sub/service", "from fastapi import HTTPException", "fastapi"),
    ],
)
def test_api_01_5_names_both_files(tmp_path: Path, layer: str, line: str, error: str) -> None:
    for module in ("a", "b"):
        (tmp_path / "src" / module).mkdir(parents=True)
    file = tmp_path / "src" / "a" / f"{layer}.py"
    file.parent.mkdir(exist_ok=True)
    file.write_text(line)

    assert forbidden_imports(tmp_path) == [f"src/a/{layer}.py -> {error}"]


def test_a_service_can_use_another_service_and_its_own_models(tmp_path: Path) -> None:
    for module in ("a", "b"):
        (tmp_path / "src" / module).mkdir(parents=True)
    (tmp_path / "src" / "a" / "service.py").write_text(
        "from src.a.models import Item\nfrom src.b import service\nfrom src.models import Base\n"
    )

    assert forbidden_imports(tmp_path) == []

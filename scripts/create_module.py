"""Cria um módulo no formato do projeto: uv run poe create-module --module <nome>"""

import argparse
import keyword
import re
import shutil
import subprocess
import sys
from pathlib import Path
from string import Template

ROOT = Path(__file__).parent.parent
TEMPLATES = Path(__file__).parent / "templates"
TEST_TEMPLATE = "test_router.py"


class ModuleRefusedError(Exception):
    """O módulo não pode ser criado, e nada mudou."""


def check_name(name: str, root: Path) -> None:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or keyword.iskeyword(name):
        raise ModuleRefusedError(
            f"Nome inválido: {name!r}. Use letras minúsculas, números e _, como em study_plans"
        )
    for place in (root / "src" / name, root / "src" / f"{name}.py", root / "tests" / name):
        if place.exists():
            raise ModuleRefusedError(f"Já existe: {place.relative_to(root)}")


def render_files(name: str, root: Path) -> dict[Path, str]:
    files = {root / "tests" / name / "__init__.py": ""}
    for template in sorted(TEMPLATES.glob("*.tmpl")):
        file = template.name.removesuffix(".tmpl")
        folder = "tests" if file == TEST_TEMPLATE else "src"
        text = Template(template.read_text()).substitute(name=name, path=name.replace("_", "-"))
        files[root / folder / name / file] = text
    return files


def register_router(api: str, name: str) -> str:
    """Põe o import e a linha do módulo. A ordem dos imports fica com o ruff."""
    import_line = f"from src.{name}.router import router as {name}_router\n"
    return f"{import_line}{api.rstrip()}\nrouter.include_router({name}_router)\n"


def create_module(name: str, root: Path) -> None:
    """Cria os arquivos e registra o endereço. Se algo falha no meio, desfaz tudo."""
    check_name(name, root)
    api_file = root / "src" / "api.py"
    api = api_file.read_text()
    files = render_files(name, root)
    created: list[Path] = []
    try:
        for folder in (root / "src" / name, root / "tests" / name):
            folder.mkdir()
            created.append(folder)
        for file, text in files.items():
            file.write_text(text)
        api_file.write_text(register_router(api, name))
    except OSError:
        for folder in created:
            shutil.rmtree(folder)
        api_file.write_text(api)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", required=True, help="nome em inglês, como tasks")
    name = parser.parse_args().module
    try:
        create_module(name, ROOT)
    except ModuleRefusedError as error:
        sys.exit(str(error))
    api_file = str(ROOT / "src" / "api.py")
    for command in (["check", "--quiet", "--select", "I", "--fix"], ["format", "--quiet"]):
        subprocess.run([sys.executable, "-m", "ruff", *command, api_file], check=True)
    print(f"Módulo criado em src/{name} e tests/{name}")


if __name__ == "__main__":
    main()

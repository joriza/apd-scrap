"""Verifica el workflow de CI en PRs (odd/tasks/ci-pr.md, S1-S4, S7)."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
WORKFLOW = RAIZ / ".github" / "workflows" / "ci.yml"
TEST_MODULAR = RAIZ / "tests" / "test_modular.py"
TEST_CONFIG_CLI = RAIZ / "tests" / "test_config_informe_cli.py"


def _cargar_workflow() -> tuple[str, dict]:
    texto = WORKFLOW.read_text(encoding="utf-8")
    datos = yaml.safe_load(texto)
    assert isinstance(datos, dict), "ci.yml debe ser un mapeo YAML"
    return texto, datos


def _on(datos: dict):
    # PyYAML interpreta la clave `on` como booleano True (YAML 1.1).
    if "on" in datos:
        return datos["on"]
    return datos.get(True)


def _pasos(datos: dict) -> list[dict]:
    pasos = []
    for job in datos.get("jobs", {}).values():
        pasos.extend(job.get("steps", []))
    return pasos


def _texto_runs(datos: dict) -> str:
    return "\n".join(str(paso.get("run", "")) for paso in _pasos(datos))


def test_triggers_sin_schedule():
    _, datos = _cargar_workflow()
    on = _on(datos)
    assert isinstance(on, dict), "on debe definir los triggers"

    pull_request = on.get("pull_request")
    assert pull_request is not None, "debe dispararse en pull_request"
    if isinstance(pull_request, dict):
        tipos = pull_request.get("types", [])
        for tipo in ("opened", "synchronize", "reopened"):
            assert tipo in tipos, f"pull_request debe incluir {tipo}"

    push = on.get("push")
    assert isinstance(push, dict), "push debe configurar branches"
    assert "main" in push.get("branches", []), "push debe apuntar a main"

    assert "workflow_dispatch" in on, "debe permitir workflow_dispatch"
    assert "schedule" not in on, "no debe agregar schedule"


def test_concurrency_cancela_en_curso():
    _, datos = _cargar_workflow()
    concurrency = datos.get("concurrency")
    assert isinstance(concurrency, dict), "debe definir concurrency por ref"
    assert concurrency.get("group"), "concurrency debe tener group"
    assert "ref" in str(concurrency["group"]), "el group debe depender del ref"
    assert concurrency.get("cancel-in-progress") is True


def test_runner_y_timeout_acotado():
    _, datos = _cargar_workflow()
    jobs = datos.get("jobs", {})
    assert jobs, "debe definir al menos un job"
    for job in jobs.values():
        assert job.get("runs-on") == "ubuntu-latest"
        timeout = job.get("timeout-minutes")
        assert isinstance(timeout, int) and timeout <= 20, "timeout-minutes debe ser <= 20"


def test_python_311():
    _, datos = _cargar_workflow()
    versiones = [
        str(paso.get("with", {}).get("python-version", ""))
        for paso in _pasos(datos)
        if "setup-python" in str(paso.get("uses", ""))
    ]
    assert any(version.startswith("3.11") for version in versiones), "debe usar Python 3.11"


def test_instala_dependencias_y_fuente():
    _, datos = _cargar_workflow()
    texto = _texto_runs(datos)
    assert "requirements.txt" in texto, "debe instalar requirements.txt"
    assert "requirements-prod.txt" in texto, "debe instalar requirements-prod.txt"
    assert "fonts-dejavu-core" in texto, "debe instalar fonts-dejavu-core"


def test_ejecuta_pytest_sin_test_de_red():
    _, datos = _cargar_workflow()
    texto = _texto_runs(datos)
    assert "pytest --deselect tests/test_modular.py::test_scraper" in texto
    texto_completo = WORKFLOW.read_text(encoding="utf-8")
    assert "ruff" not in texto_completo, "no debe ejecutar ruff"
    assert "mypy" not in texto_completo, "no debe ejecutar mypy"


def test_sin_secretos_ni_tokens():
    texto, _ = _cargar_workflow()
    minusculas = texto.lower()
    assert "secrets" not in minusculas, "no debe referenciar secrets"
    assert "telegram" not in minusculas, "no debe referenciar TELEGRAM_*"
    assert "token" not in minusculas, "no debe referenciar tokens"


def test_test_scraper_existe_en_test_modular():
    contenido = TEST_MODULAR.read_text(encoding="utf-8")
    assert "def test_scraper(" in contenido, "el deselect debe apuntar a un test real"


def test_escuchar_arranca_listener_pasa_en_entorno_limpio():
    """S7: el test focal pasa en un cwd sin .env y sin TELEGRAM_BOT_TOKEN."""
    entrada = f"{TEST_CONFIG_CLI}::TestMainEscuchar::test_escuchar_arranca_listener"
    entorno = os.environ.copy()
    entorno.pop("TELEGRAM_BOT_TOKEN", None)
    pythonpath = entorno.get("PYTHONPATH")
    entorno["PYTHONPATH"] = str(RAIZ) if not pythonpath else f"{RAIZ}{os.pathsep}{pythonpath}"
    with tempfile.TemporaryDirectory() as cwd:
        resultado = subprocess.run(
            [sys.executable, "-m", "pytest", entrada, "-q", "-p", "no:cacheprovider"],
            cwd=cwd,
            env=entorno,
            capture_output=True,
            text=True,
        )
    assert resultado.returncode == 0, (
        f"exit {resultado.returncode}\nSTDOUT:\n{resultado.stdout}\nSTDERR:\n{resultado.stderr}"
    )

"""
Versión del proyecto para trazabilidad de reportes.

La fuente de verdad es `apd_scrap.__version__` (SemVer, tags vX.Y.Z en
main). Se agrega el hash corto del commit cuando hay repositorio git
disponible (corridas locales, homeserver, GitHub Actions checkout), para
saber exactamente a qué código corresponde cada reporte.
"""

import subprocess


def commit_corto() -> str:
    """Devuelve el hash corto del HEAD, o "" fuera de un repo git."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        return out.stdout.strip()
    except Exception:  # noqa: BLE001 - sin git o sin repo: solo versión
        return ""


def version_texto() -> str:
    """Cadena de versión para reportes, ej. ``v2.0.0 (a1b2c3d)``."""
    from apd_scrap import __version__

    commit = commit_corto()
    return f"v{__version__}" + (f" ({commit})" if commit else "")

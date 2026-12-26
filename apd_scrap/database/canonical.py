"""Canonicalización de textos para catálogos normalizados (Fase 0).

Determinista y sin dependencias: normaliza Unicode a NFC, colapsa espacios y
elige una descripción canónica entre variantes (prefiriendo las que no traen
el carácter de reemplazo U+FFFD de los históricos con encoding roto).
"""

from __future__ import annotations

import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

_CARACTER_ROTO = "\ufffd"


def canonical_texto(valor: object) -> str:
    """NFC, sin espacios al borde y con espacios internos colapsados.

    None o no-string devuelven "".
    """
    if valor is None:
        return ""
    texto = unicodedata.normalize("NFC", str(valor))
    return " ".join(texto.split())


def canonical_key(valor: object) -> str | None:
    """Clave de catálogo: texto canónico en mayúsculas; vacío -> None."""
    texto = canonical_texto(valor).upper()
    return texto or None


def canonical_descripcion(valores: Iterable[object]) -> str | None:
    """Descripción canónica entre variantes de un mismo código.

    Prefiere variantes sin U+FFFD; entre las limpias elige la más frecuente
    (empate: la primera en aparecer). Sin valores útiles devuelve None.
    """
    limpios = [canonical_texto(v) for v in valores]
    limpios = [v for v in limpios if v]
    if not limpios:
        return None
    sin_rotos = [v for v in limpios if _CARACTER_ROTO not in v]
    candidatos = sin_rotos or limpios
    conteo: dict[str, int] = {}
    for v in candidatos:
        conteo[v] = conteo.get(v, 0) + 1
    # más frecuente; empate conserva el orden de primera aparición
    return max(candidatos, key=lambda v: (conteo[v], -candidatos.index(v)))

"""Comparación de escalafón del docente contra postulantes (T7.2).

Fuente de puntaje: oblea de Puntaje Ingreso a la Docencia (ServaDDo),
parseada por apd_scrap/oblea.py y persistida como artefacto JSON en
docentes/obleas/{slug}-{anio}.json (fuera de git, datos personales).

Mapeo oferta → fila de oblea:
- `areaincumbencia` de la oferta = `cargoarea` de la fila;
- `descnivelmodalidad` de la oferta ("SECUNDARIA", "ADULTOS y CENS", ...)
  = prefijo de la denominación de la fila ("SECUNDARIA (E)" → rama E).
  Match exacto tras normalizar (mayúsculas, sin acentos): si no hay
  match (ej. "SECUNDARIA ADULTOS", "INICIAL"), no hay dato — fallo suave,
  nunca se inventa puntaje.

Bono residencia (dato del usuario 2026-12-24, verificado ige 4445751):
el distrito de residencia otorga +5 puntos. El docente con
`distrito_residencia` declarado en su YAML y coincidente con el distrito
de la oferta compite con +5. Sin residencia declarada: sin bono
(conservador). El `puntaje` del postulante de la API ya es total
(incluye su propio pun_res), así que se compara contra ese total.

Empates: un postulante con puntaje igual no desplaza al docente
(posición = 1 + cantidad de postulantes estrictamente mayores).
Privacidad: el CUIL/DNI nunca se loguea.
"""

from __future__ import annotations

import json
import logging
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from apd_scrap.oblea import FilaOblea

logger = logging.getLogger("apd_scrap")

BONO_RESIDENCIA = 5.0


@dataclass
class PuntajeDocente:
    """Puntaje del docente para una incumbencia en un nivel/rama."""

    cargoarea: str
    rama: str
    base: float  # "Por Título" de la oblea
    bono: float  # +5 si residencia coincide con el distrito de la oferta
    total: float


def normalizar_nivel(texto: str | None) -> str:
    """Mayúsculas, sin acentos, espacios colapsados ('' si es nulo)."""
    if not texto:
        return ""
    limpio = unicodedata.normalize("NFKD", str(texto))
    limpio = "".join(c for c in limpio if not unicodedata.combining(c))
    return " ".join(limpio.upper().split())


def _nivel_de_denominacion(denominacion: str) -> str:
    """Prefijo de nivel de la denominación: 'SECUNDARIA (E)' -> 'SECUNDARIA'."""
    base = denominacion.split("(", 1)[0] if "(" in denominacion else denominacion
    return normalizar_nivel(base)


def materias_de_oblea(filas: list[dict[str, str | None]]) -> set[str]:
    """Códigos de incumbencia (cargoarea) presentes en la oblea (S1).

    Las incumbencias reales del docente son las filas de su oblea de
    Puntaje Ingreso a la Docencia; define el piso de materias informables.
    Ignora filas ilegibles o sin cargoarea. Códigos normalizados a mayúsculas.
    """
    out: set[str] = set()
    for fila in filas or []:
        ca = (fila.get("cargoarea") or "").strip() if isinstance(fila, dict) else ""
        if ca:
            out.add(ca.upper())
    return out


def cargar_filas_oblea(ruta: str | Path) -> list[dict[str, str | None]]:
    """Lee el artefacto JSON de la oblea. Fallo suave: [] si no existe
    o está corrupto (con warning; nunca loguea datos del docente)."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        filas = datos.get("filas")
        return filas if isinstance(filas, list) else []
    except FileNotFoundError:
        logger.warning("Oblea no encontrada en %s; comparación de escalafón omitida", ruta)
        return []
    except (ValueError, OSError) as e:
        logger.warning("Oblea ilegible en %s (%s); escalafón omitido", ruta, e)
        return []


def indice_puntajes(filas: list[dict[str, str | None]]) -> dict[tuple[str, str], FilaOblea]:
    """Índice (cargoarea, nivel normalizado) → fila de oblea.

    Filas sin cargoarea, denominación o total no entran al índice.
    """
    indice: dict[tuple[str, str], FilaOblea] = {}
    for fila in filas:
        cargoarea = (fila.get("cargoarea") or "").strip() if isinstance(fila, dict) else ""
        total = fila.get("total")
        denominacion = fila.get("denominacion") or ""
        if not cargoarea or not total or not denominacion:
            continue
        nivel = _nivel_de_denominacion(str(denominacion))
        if not nivel:
            continue
        indice[(cargoarea, nivel)] = FilaOblea(
            cargoarea=cargoarea,
            rama=str(fila.get("rama") or ""),
            denominacion=str(denominacion),
            puntaje_base=fila.get("puntaje_base"),
            total=str(total),
        )
    return indice


def puntaje_para(
    indice: dict[tuple[str, str], FilaOblea],
    cargoarea: str | None,
    nivelmodalidad: str | None,
    residencia: str | None,
    distrito_oferta: str | None,
) -> PuntajeDocente | None:
    """Puntaje del docente para la incumbencia/nivel de una oferta.

    None si no hay fila para ese par (fallo suave). Bono +5 solo si
    residencia declarada y coincide con el distrito de la oferta.
    """
    nivel = normalizar_nivel(nivelmodalidad)
    clave = ((cargoarea or "").strip().upper(), nivel)
    fila = indice.get(clave) if nivel else None
    if fila is None or not fila.total:
        return None
    try:
        total_base = float(fila.total)
    except ValueError:
        logger.warning("Oblea: total no numérico para %s/%s; escalafón omitido", clave[0], clave[1])
        return None
    try:
        base = float(fila.puntaje_base) if fila.puntaje_base else total_base
    except ValueError:
        base = total_base
    bono = (
        BONO_RESIDENCIA
        if residencia
        and distrito_oferta
        and normalizar_nivel(residencia) == normalizar_nivel(distrito_oferta)
        else 0.0
    )
    return PuntajeDocente(
        cargoarea=fila.cargoarea,
        rama=fila.rama,
        base=base,
        bono=bono,
        total=total_base + bono,
    )


def posicion_estimada(
    docente_total: float, puntajes_postulantes: list[float]
) -> tuple[int | None, int]:
    """Posición estimada del docente entre los postulantes de la oferta.

    Posición = 1 + cantidad de postulantes con puntaje estrictamente
    mayor (un empate no desplaza). Sin postulantes → (None, 0).
    """
    if not puntajes_postulantes:
        return (None, 0)
    mayores = sum(1 for p in puntajes_postulantes if p > docente_total)
    return (mayores + 1, len(puntajes_postulantes))

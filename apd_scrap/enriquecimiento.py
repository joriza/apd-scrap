"""Enriquecimiento del informe con datos de postulantes (Fase 2, Etapa 7).

Spec S14 de odd/tasks/multi-docente-fase2.md:
- cantidad de postulantes por oferta elegible (apd.oferta.postulante);
- ganador vía check/offer (por iddetalle, una llamada por corrida);
- mis.postulaciones (ya postulado) PENDIENTE: requiere sesión del
  docente (302 -> login, verificado 2026-12-24); campo reservado;
- fallo suave: un dato no disponible queda None, no rompe el informe.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger("apd_scrap")


@dataclass
class InfoElegido:
    """Datos frescos de una oferta elegible para el informe."""

    postulantes: int | None = None
    ganador: str | None = None
    ya_postulado: bool | None = None  # pendiente sesión (mis.postulaciones)


def enriquecer_elegidos(
    scraper: Any,
    elegidos: list[tuple[Any, str, Any]],
    rows_by_ige: Mapping[Any, Mapping[str, Any]],
) -> dict[Any, InfoElegido]:
    """Consulta postulantes y ganador de cada oferta elegible.

    - postulantes: numFound de apd.oferta.postulante (1 llamada por ige).
    - ganador: UNA llamada a check/offer con los iddetalle de todas las
      elegibles; mapea nombreganador por iddetalle.
    - Fallo suave: cada dato no disponible queda None.
    """
    info: dict[Any, InfoElegido] = {
        ige: InfoElegido() for ige, _esc, _fr in elegidos
    }

    # cantidad de postulantes (1 llamada por oferta)
    for ige, _esc, _fr in elegidos:
        try:
            data = scraper.fetch_postulantes(ige)
            n = (data or {}).get("response", {}).get("numFound")
            info[ige].postulantes = int(n) if n is not None else None
        except Exception as e:  # noqa: BLE001 - fallo suave
            logger.warning("Postulantes de ige=%s no disponibles: %s", ige, e)

    # ganador: un solo llamado a check/offer por iddetalle
    iddetalle_por_ige = {
        ige: rows_by_ige.get(ige, {}).get("iddetalle") for ige, _e, _f in elegidos
    }
    ids = [i for i in iddetalle_por_ige.values() if i is not None]
    if ids:
        try:
            checks = scraper.fetch_check_offer(ids) or []
            por_iddetalle = {
                c.get("iddetalle"): c for c in checks if isinstance(c, Mapping)
            }
            for ige, iddetalle in iddetalle_por_ige.items():
                c = por_iddetalle.get(iddetalle)
                if c and c.get("nombreganador"):
                    info[ige].ganador = str(c["nombreganador"])
        except Exception as e:  # noqa: BLE001 - fallo suave
            logger.warning("check/offer no disponible para el informe: %s", e)

    return info


def texto_postulantes(info: InfoElegido) -> str:
    """Celda de la columna Postul. del informe."""
    partes: list[str] = []
    partes.append("?" if info.postulantes is None else str(info.postulantes))
    if info.ganador:
        partes.append(f"Ganador: {info.ganador}")
    if info.ya_postulado:
        partes.append("[ya postulado]")
    return " · ".join(partes)

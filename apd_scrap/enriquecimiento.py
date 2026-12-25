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
    puntaje_docente: Any = None  # PuntajeDocente (escalafón); None sin oblea
    posicion: int | None = None  # posición estimada del docente
    postulantes_con_puntaje: int = 0


def enriquecer_elegidos(
    scraper: Any,
    elegidos: list[tuple[Any, str, Any]],
    rows_by_ige: Mapping[Any, Mapping[str, Any]],
    indice_puntajes_oblea: dict[tuple[str, str], Any] | None = None,
    residencia_docente: str | None = None,
) -> dict[Any, InfoElegido]:
    """Consulta postulantes y ganador de cada oferta elegible.

    - postulantes: numFound de apd.oferta.postulante (1 llamada por ige).
    - ganador: UNA llamada a check/offer con los iddetalle de todas las
      elegibles; mapea nombreganador por iddetalle.
    - escalafón (T7.2): con índice de oblea y residencia del docente,
      puntaje propio + posición estimada entre los postulantes.
    - Fallo suave: cada dato no disponible queda None.
    """
    info: dict[Any, InfoElegido] = {ige: InfoElegido() for ige, _esc, _fr in elegidos}

    # cantidad de postulantes (1 llamada por oferta)
    for ige, _esc, _fr in elegidos:
        try:
            data = scraper.fetch_postulantes(ige)
            n = (data or {}).get("response", {}).get("numFound")
            info[ige].postulantes = int(n) if n is not None else None
            # escalafón: puntajes de los postulantes (el 'puntaje' de la API
            # es total, incluye el pun_res de cada postulante)
            if indice_puntajes_oblea:
                fila_oferta = rows_by_ige.get(ige, {})
                from apd_scrap.escalafon import posicion_estimada, puntaje_para

                p = puntaje_para(
                    indice_puntajes_oblea,
                    fila_oferta.get("areaincumbencia"),
                    fila_oferta.get("descnivelmodalidad"),
                    residencia=residencia_docente,
                    distrito_oferta=fila_oferta.get("descdistrito"),
                )
                if p is not None:
                    info[ige].puntaje_docente = p
                    puntajes = [
                        float(d["puntaje"])
                        for d in (data or {}).get("response", {}).get("docs", [])
                        if isinstance(d, Mapping) and d.get("puntaje") is not None
                    ]
                    info[ige].posicion, info[ige].postulantes_con_puntaje = posicion_estimada(
                        p.total, puntajes
                    )
        except Exception as e:  # noqa: BLE001 - fallo suave
            logger.warning("Postulantes de ige=%s no disponibles: %s", ige, e)

    # ganador: un solo llamado a check/offer por iddetalle
    iddetalle_por_ige = {ige: rows_by_ige.get(ige, {}).get("iddetalle") for ige, _e, _f in elegidos}
    ids = [i for i in iddetalle_por_ige.values() if i is not None]
    if ids:
        try:
            checks = scraper.fetch_check_offer(ids) or []
            por_iddetalle = {c.get("iddetalle"): c for c in checks if isinstance(c, Mapping)}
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
    p = info.puntaje_docente
    if p is not None:
        celda = f"Vos: {p.total:.2f}"
        if p.bono:
            celda += " (+5 residencia)"
        if info.posicion is not None:
            celda += f" (pos. est. {info.posicion}/{info.postulantes_con_puntaje})"
        partes.append(celda)
    return " · ".join(partes)

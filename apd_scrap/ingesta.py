"""Ingesta robusta de ofertas (Fase 2, Etapa 1).

Specs S4-S5 de odd/tasks/multi-docente-fase2.md:
- plan de bloques con tamaño aleatorio +-10% (no dejar firma de paginación
  constante);
- techo de paginación detectado con certeza (truncamiento silencioso vs
  fin de resultados) antes del fallback "techo - 20%";
- deduplicación por ige conservando la primera lectura (duplicado con
  datos distintos = inconsistencia severa: warning máximo, no corta).
"""

from __future__ import annotations

import logging
import random
from typing import Any

logger = logging.getLogger("apd_scrap")

_MAX_BLOQUES = 10000  # barrera anti-loop de bloques


def _tam_aleatorio(page_size: int, rng: Any) -> int:
    """Tamaño de bloque aleatorio +-10% alrededor del tamaño pedido."""
    return max(1, int(page_size * rng.uniform(0.9, 1.1)))


def plan_bloques(
    total: int, page_size: int, rng: Any = None
) -> list[int]:
    """Plan de tamaños de bloque que cubre `total` registros.

    Cada bloque completo pide page_size +-10% (aleatorio por bloque); el
    último se recorta al restante. total <= 0 -> plan vacío.
    """
    azar: Any = rng if rng is not None else random
    if total <= 0 or page_size <= 0:
        return []
    plan: list[int] = []
    restante = total
    while restante > 0:
        n = (
            _tam_aleatorio(page_size, azar)
            if restante >= page_size
            else restante
        )
        n = min(n, restante)
        plan.append(n)
        restante -= n
    return plan


def detectar_techo(
    recibidos: int, pedidos: int, num_found: int, start: int = 0
) -> int | None:
    """Detección del techo real de paginación del server.

    Truncamiento silencioso: se pidieron `pedidos`, llegaron menos y aún
    quedan documentos por encima del truncamiento -> el server impone un
    tope y ese tope es el techo real. Si lo que llegó agota numFound desde
    `start`, fue fin de resultados (sin techo). Si llegó todo lo pedido,
    tampoco hay techo.
    """
    disponibles = num_found - start
    if recibidos < pedidos and recibidos < disponibles:
        return recibidos
    return None


def deduplicar_por_ige(
    docs: list[dict[str, Any]], log: logging.Logger | None = None
) -> list[dict[str, Any]]:
    """Conserva la primera lectura de cada ige; avisa ante duplicados.

    Duplicado con datos distintos = inconsistencia severa de datos
    (7ª ronda): warning de severidad máxima, se conserva la primera
    lectura y la corrida NO se corta. Duplicado idéntico: debug.
    """
    log = log or logger
    vistos: dict[Any, dict[str, Any]] = {}
    resultado: list[dict[str, Any]] = []
    for d in docs:
        ige = d.get("ige")
        if ige is None:
            resultado.append(d)
            continue
        if ige not in vistos:
            vistos[ige] = d
            resultado.append(d)
        elif vistos[ige] != d:
            log.warning(
                "INCONSISTENCIA SEVERA: ige duplicado con datos distintos "
                "(ige=%s); se conserva la primera lectura. Investigar.",
                ige,
            )
        else:
            log.debug("ige duplicado idéntico ignorado: %s", ige)
    return resultado


def obtener_distrito_en_bloques(
    scraper: Any,
    distrito: str,
    estado: str | None = "publicada",
    page_size: int = 5000,
    guardia: Any = None,
    log: logging.Logger | None = None,
    pagina_fija: bool = False,
    rng: Any = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Lee un distrito en bloques paginados hasta agotar numFound.

    - Tamaños de bloque aleatorios +-10% (pagina_fija=True los fija, para
      tests); tras detectar un techo real T, los bloques posteriores piden
      int(T - 20%) registros (con certeza de que el server los acepta).
    - Verifica la guardia de corrida antes de cada bloque.
    - Deduplica por ige (primera lectura; warning ante inconsistencia).

    Returns:
        (docs deduplicados, info con techo/bloques/num_found/duplicados)
    """
    log = log or logger
    azar: Any = rng if rng is not None else random
    docs: list[dict[str, Any]] = []
    start = 0
    bloques = 0
    techo: int | None = None
    num_found = 0

    while True:
        if guardia is not None:
            guardia.verificar()
        if pagina_fija or techo is not None:
            rows = page_size if techo is None else max(1, int(techo * 0.8))
        else:
            rows = _tam_aleatorio(page_size, azar)
        num_found, bloque = scraper.fetch_bloque(distrito, start, rows, estado)
        docs.extend(bloque)
        start += len(bloque)
        bloques += 1
        if techo is None:
            t = detectar_techo(len(bloque), rows, num_found, start)
            if t is not None:
                techo = t
                log.warning(
                    "Techo de paginación detectado con certeza en %s: el server "
                    "corta en %d registros; fallback %d por bloque",
                    distrito,
                    techo,
                    max(1, int(techo * 0.8)),
                )
        if start >= num_found:
            break
        if bloques >= _MAX_BLOQUES:
            raise ValueError(
                f"Ingesta de {distrito}: barrera de {_MAX_BLOQUES} bloques "
                "alcanzada (posible loop)"
            )

    resultado = deduplicar_por_ige(docs, log)
    duplicados = len(docs) - len(resultado)
    info = {
        "techo": techo,
        "bloques": bloques,
        "num_found": num_found,
        "duplicados": duplicados,
    }
    log.info(
        "Ingesta %s: %d docs en %d bloques (techo=%s, duplicados=%d)",
        distrito,
        len(resultado),
        bloques,
        techo,
        duplicados,
    )
    return resultado, info

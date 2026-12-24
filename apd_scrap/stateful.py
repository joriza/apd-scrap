"""Persistencia stateful y frescura de estados (Fase 2, Etapa 2).

Specs S7-S9 de odd/tasks/multi-docente-fase2.md:
- persistencia BD solo para `persistencia_distritos` (el resto es lectura
  efímera);
- volcado recipiente -> tabla ofertas en el sentido más seguro: la tabla
  nunca se degrada ni borra por un fallo de corrida; fallo de un distrito
  no afecta a los demás;
- frescura de estados por `check/offer` por lote (re-lectura completa
  solo como reingreso tras fallo);
- informes de tabla ∪ recipiente: distritos faltantes se completan desde
  la BD.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

from apd_scrap.database.repositories import OfertaRepository

logger = logging.getLogger("apd_scrap")

# Tamaño máximo de lote por llamada a check/offer (la app usa 6; el tope
# real del server está a validar — el chunking lo hace seguro igual).
CHECK_OFFER_LOTE = 100

DEFAULT_PERSISTENCIA = ["MERLO"]


def distritos_persistibles(cfg: Mapping[str, Any] | None) -> list[str]:
    """Lista explícita de distritos con persistencia completa en BD (S7)."""
    if not cfg:
        return list(DEFAULT_PERSISTENCIA)
    lista = cfg.get("persistencia_distritos", DEFAULT_PERSISTENCIA)
    return [str(d).upper() for d in (lista or [])]


def iges_con_cambio_estado(
    previos: Mapping[int, str], docs: Iterable[Mapping[str, Any]]
) -> list[int]:
    """IGEs cuyo estado cambió respecto al snapshot previo (solo existentes)."""
    cambiados: set[int] = set()
    for doc in docs:
        ige = doc.get("ige")
        estado = doc.get("estado")
        if not ige or not estado:
            continue
        anterior = previos.get(int(ige))
        if anterior is not None and anterior != estado:
            cambiados.add(int(ige))
    return sorted(cambiados)


def volcar_a_tabla(
    db_factory: Callable[[], Any],
    docs_por_distrito: Mapping[str, list[dict[str, Any]]],
    distritos_persistir: list[str],
) -> dict[str, dict[str, Any]]:
    """Vuelca el recipiente a la tabla ofertas (S8), distrito por distrito.

    Semántica "más segura": cada distrito vuelca en su propia conexión; un
    fallo de un distrito NO degrada la tabla ni corta a los demás (se
    registra en `fallos`). Nunca se borran registros: save_ofertas usa
    INSERT OR REPLACE. Los cambios de estado se registran con el patrón
    detectar_cambios (congeladas / a revisar postulantes).

    Returns:
        {"guardados": {distrito: n}, "cambiados": {distrito: [iges]},
         "fallos": {distrito: mensaje}}
    """
    objetivo = {d.upper() for d in distritos_persistir}
    resultado: dict[str, dict[str, Any]] = {
        "guardados": {},
        "cambiados": {},
        "fallos": {},
    }
    for distrito in sorted(objetivo):
        docs = docs_por_distrito.get(distrito) or []
        if not docs:
            logger.debug("Sin docs de %s para volcar a tabla", distrito)
            resultado["guardados"][distrito] = 0
            continue
        try:
            with db_factory() as db:
                db.initialize_schema()
                db.populate_estados()
                repo = OfertaRepository(db)
                previos = repo.estados_vigentes()
                guardados = db.save_ofertas(docs, distrito)
                cambiados = iges_con_cambio_estado(previos, docs)
                congeladas, a_revisar = repo.clasificar_cambios_estado(
                    cambiados, datetime.now(timezone.utc).isoformat()
                )
            resultado["guardados"][distrito] = guardados
            resultado["cambiados"][distrito] = cambiados
            logger.info(
                "Volcado %s: %d guardados, %d cambios de estado "
                "(congeladas %d, a revisar %d)",
                distrito,
                guardados,
                len(cambiados),
                len(congeladas),
                len(a_revisar),
            )
        except Exception as e:  # noqa: BLE001 - fallo suave por distrito
            logger.error(
                "Fallo volcando %s a la tabla (no se degrada la tabla ni "
                "afecta a otros distritos): %s",
                distrito,
                e,
                exc_info=True,
            )
            resultado["fallos"][distrito] = str(e)
    return resultado


def completar_desde_bd(
    docs_por_distrito: Mapping[str, list[dict[str, Any]]],
    distritos_persistir: list[str],
    db_factory: Callable[[], Any],
) -> dict[str, list[dict[str, Any]]]:
    """Completa distritos persistibles ausentes del recipiente desde la BD (S7).

    Los distritos que la corrida sí trajo no se pisan: el recipiente es la
    fuente más fresca. Los faltantes (fallos de ingesta) se leen de la
    tabla con estado Publicada.
    """
    merged = {k: list(v) for k, v in docs_por_distrito.items()}
    faltantes = [
        d.upper()
        for d in distritos_persistir
        if not merged.get(d.upper())
    ]
    if not faltantes:
        return merged
    try:
        with db_factory() as db:
            for distrito in faltantes:
                de_bd = db.get_ofertas_by_estado_distrito("Publicada", distrito)
                if de_bd:
                    logger.info(
                        "Distrito %s ausente del recipiente: %d ofertas "
                        "completadas desde la BD",
                        distrito,
                        len(de_bd),
                    )
                merged[distrito] = list(de_bd)
    except Exception as e:  # noqa: BLE001 - la BD puede no existir aún
        logger.warning("No se pudo completar desde la BD: %s", e)
        for distrito in faltantes:
            merged.setdefault(distrito, [])
    return merged

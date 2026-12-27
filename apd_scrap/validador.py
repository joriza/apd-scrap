"""Validador de consistencia oferta↔designados (apd_scrap.validador).

Reglas definidas por el usuario (2026-12-21, docs semántica de estados):
- DESIGNADA / RENUNCIADA: 1 designado. 0 = REVISAR (posible asignación
  externa); >=2 = ERROR (regla estructural: cero casos en toda la BD).
- Publicada / Desierta / Finalizada: 0 designados. >0 = ERROR (oferta
  activa con designado). Caso confirmado con el usuario (2026-12-24):
  ige 3802530 (MORÓN) figura Desierta con 1 designado también en la
  app oficial — anomalía real de la plataforma, el ERROR es el
  comportamiento esperado del validador, no un defecto.
- Anulada: sin regla (puede tener designado por anulación posterior).
- Cerrada: sin regla (semántica aún desconocida, 7 casos).

Verificabilidad en dos niveles (decisión 2026-12-21):
- ige < UMBRAL_IGE_VERIFICABLE (3794000): fuera de la ventana de la API,
  nunca sirvió postulantes -> NO_VERIFICABLE, sin llamar ni juzgar.
- ige >= umbral pero sin filas en postulantes: hueco individual de la API
  -> NO_VERIFICABLE (lista de trabajo, no error).

Uso: python -m apd_scrap.validador [-d MERLO] [--db data/apd.db]
"""

import argparse
import json
import logging
import sqlite3
from typing import Any

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.repositories import OfertaRepository
from apd_scrap.exceptions import DatabaseError

logger = logging.getLogger("apd_scrap.validador")

UMBRAL_IGE_VERIFICABLE = 3794000

# designados esperados por estado: (min, max); None = sin regla
REGLAS: dict[str, tuple[int, int]] = {
    "DESIGNADA": (1, 1),
    "RENUNCIADA": (1, 1),
    "Publicada": (0, 0),
    "Desierta": (0, 0),
    "Finalizada": (0, 0),
}
ESTADOS_SIN_REGLA = {"Anulada", "Cerrada"}


class _ConexionAdapter:
    """Adapta una sqlite3.Connection cruda al contrato DatabaseLike."""

    def __init__(self, con: sqlite3.Connection) -> None:
        self._con = con

    def connect(self) -> sqlite3.Connection:
        return self._con


def _repositorio(con: Any) -> OfertaRepository:
    if isinstance(con, sqlite3.Connection):
        return OfertaRepository(_ConexionAdapter(con))
    if hasattr(con, "connect"):
        return OfertaRepository(con)
    return OfertaRepository(_ConexionAdapter(con))


def _clasificar(ige: int, estado: str, n_postulantes: int, n_designados: int) -> tuple[str, str]:
    if estado in ESTADOS_SIN_REGLA:
        return "OK", "sin regla (anulada)" if estado == "Anulada" else "sin regla (cerrada)"
    if estado not in REGLAS:
        return "NO_VERIFICABLE", f"estado sin regla: {estado}"
    if ige < UMBRAL_IGE_VERIFICABLE:
        return "NO_VERIFICABLE", "fuera de ventana API"
    if n_postulantes == 0:
        return "NO_VERIFICABLE", "sin datos de postulantes"

    minimo, maximo = REGLAS[estado]
    if n_designados < minimo:
        return "REVISAR", "sin designado"
    if n_designados > maximo:
        return (
            "ERROR",
            f"{n_designados} designado" if n_designados == 1 else f"{n_designados} designados",
        )
    return "OK", f"{n_designados} designado" if n_designados else "sin designados"


def clasificar(con: Any, ige: int, estado: str) -> tuple[str, str]:
    """Clasifica una oferta: (clase, detalle).

    Acepta una ``DatabaseConnection`` (o equivalente con ``connect``) o una
    ``sqlite3.Connection`` cruda por compatibilidad. Clases: OK, ERROR,
    REVISAR, NO_VERIFICABLE.
    """
    n_postulantes, n_designados = _repositorio(con).get_conteo_postulantes(ige)
    return _clasificar(ige, estado, n_postulantes, n_designados)


def auditar(con: Any, distrito: str | None = None) -> dict[str, Any]:
    """Audita las ofertas clasificadas según sus reglas.

    Consulta todos los conteos en una sola operación agregada del repositorio
    (sin N+1). Con `distrito`, filtra en SQL por `descdistrito`.
    """
    errores: list[dict[str, Any]] = []
    revisar: list[dict[str, Any]] = []
    no_verificables: list[dict[str, Any]] = []
    verificadas = 0
    ok = 0
    ok_iges: list[int] = []

    filas = _repositorio(con).get_ofertas_con_conteo_postulantes(distrito)
    for ige, estado, n_postulantes, n_designados in filas:
        clase, detalle = _clasificar(ige, estado, n_postulantes, n_designados)
        if clase == "OK":
            ok += 1
            ok_iges.append(ige)
        elif clase == "ERROR":
            errores.append({"ige": ige, "estado": estado, "detalle": detalle})
        elif clase == "REVISAR":
            revisar.append({"ige": ige, "estado": estado})
        else:
            no_verificables.append({"ige": ige, "motivo": detalle})
        if clase in ("OK", "ERROR", "REVISAR"):
            verificadas += 1

    return {
        "verificadas": verificadas,
        "ok": ok,
        "ok_iges": ok_iges,
        "errores": errores,
        "revisar": revisar,
        "no_verificables": no_verificables,
    }


def auditar_filtrado(con: Any, distrito: str) -> dict[str, Any]:
    """Audita solo las ofertas de un distrito (filtro en SQL).

    Mantiene la forma de salida previa del filtrado: sin `ok_iges`.
    """
    rep = auditar(con, distrito)
    rep.pop("ok_iges", None)
    return rep


MAX_REVISAR_DETALLE = 20  # REVISAR listadas por alerta; el resto, solo conteo


def registrar_alertas(rep: dict[str, Any], distrito: str) -> None:
    """Deja las alertas del validador en el log unificado (apd_scrap.log).

    Cada línea lleva el prefijo ALERTA-VALIDADOR para poder filtrar con
    grep sin depender de la consola de la corrida (que en ejecución
    automática se pierde). Los ERROR se listan siempre; REVISAR hasta
    MAX_REVISAR_DETALLE y el resto como conteo.
    """
    log = logging.getLogger("apd_scrap.validador")
    log.info(
        "ALERTA-VALIDADOR [%s] Verificadas %d | OK %d | Errores %d | Revisar %d | No verificables %d",
        distrito,
        rep["verificadas"],
        rep["ok"],
        len(rep["errores"]),
        len(rep["revisar"]),
        len(rep["no_verificables"]),
    )
    for e in rep["errores"]:
        log.warning(
            "ALERTA-VALIDADOR [%s] ERROR %s  %s: %s", distrito, e["ige"], e["estado"], e["detalle"]
        )
    for r in rep["revisar"][:MAX_REVISAR_DETALLE]:
        log.warning(
            "ALERTA-VALIDADOR [%s] REVISAR %s  %s: sin designado", distrito, r["ige"], r["estado"]
        )
    if len(rep["revisar"]) > MAX_REVISAR_DETALLE:
        log.warning(
            "ALERTA-VALIDADOR [%s] ... y %d REVISAR más (ver python -m apd_scrap.validador -d %s --json)",
            distrito,
            len(rep["revisar"]) - MAX_REVISAR_DETALLE,
            distrito,
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validador de consistencia oferta↔designados (reglas 2026-12-21)"
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Ruta de la base de datos (defecto: la resuelta por Config, data/apd.db)",
    )
    parser.add_argument("-d", "--distrito", default=None, help="Filtrar por distrito")
    parser.add_argument("--json", action="store_true", help="Salida JSON completa")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    log = logging.getLogger("apd_scrap.validador")
    from apd_scrap.config import resolve_db_path

    try:
        with DatabaseConnection(resolve_db_path(args.db)) as db:
            if args.distrito:
                rep = auditar_filtrado(db, args.distrito.upper())
            else:
                rep = auditar(db)
    except DatabaseError as e:
        log.error("Error de base de datos: %s", e)
        return 1

    if args.json:
        log.info(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0

    log.info(
        "Verificadas: %d  |  OK: %d  |  Errores: %d  |  Revisar: %d  |  No verificables: %d",
        rep["verificadas"],
        rep["ok"],
        len(rep["errores"]),
        len(rep["revisar"]),
        len(rep["no_verificables"]),
    )
    for err in rep["errores"]:
        log.info("  ERROR   %s  %s: %s", err["ige"], err["estado"], err["detalle"])
    for r in rep["revisar"]:
        log.info("  REVISAR %s  %s: sin designado", r["ige"], r["estado"])
    registrar_alertas(rep, args.distrito or "TODOS")
    return 0 if not rep["errores"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

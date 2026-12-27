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


def clasificar(con: sqlite3.Connection, ige: int, estado: str) -> tuple[str, str]:
    """Clasifica una oferta: (clase, detalle).

    Clases: OK, ERROR, REVISAR, NO_VERIFICABLE.
    """
    row = con.execute(
        "SELECT count(*), coalesce(sum(designado='S'), 0) FROM postulantes WHERE ige=?", (ige,)
    ).fetchone()
    n_postulantes, n_designados = int(row[0] or 0), int(row[1] or 0)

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


def auditar(con: sqlite3.Connection, distrito: str | None = None) -> dict[str, Any]:
    """Audita las ofertas clasificadas según sus reglas.

    Con `distrito`, filtra en SQL por `descdistrito` (evita auditar toda la
    tabla y descartar después).
    """
    errores: list[dict[str, Any]] = []
    revisar: list[dict[str, Any]] = []
    no_verificables: list[dict[str, Any]] = []
    verificadas = 0
    ok = 0
    ok_iges: list[int] = []

    if distrito:
        filas = con.execute(
            "SELECT ige, coalesce(estado,'') FROM ofertas WHERE descdistrito=?", (distrito,)
        )
    else:
        filas = con.execute("SELECT ige, coalesce(estado,'') FROM ofertas")
    for ige, estado in filas:
        clase, detalle = clasificar(con, ige, estado)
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


def auditar_filtrado(con: sqlite3.Connection, distrito: str) -> dict[str, Any]:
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

    con = sqlite3.connect(resolve_db_path(args.db))
    try:
        if args.distrito:
            rep = auditar_filtrado(con, args.distrito.upper())
        else:
            rep = auditar(con)
    finally:
        con.close()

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
    for e in rep["errores"]:
        log.info("  ERROR   %s  %s: %s", e["ige"], e["estado"], e["detalle"])
    for r in rep["revisar"]:
        log.info("  REVISAR %s  %s: sin designado", r["ige"], r["estado"])
    registrar_alertas(rep, args.distrito or "TODOS")
    return 0 if not rep["errores"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

# ruff: noqa: T201  -- script CLI: progreso por consola intencional
"""Reproceso masivo de postulantes + ganador por etapas de <=120s.

Recorre las ofertas que expone la API (descdistrito=MERLO, orden ige asc),
reprocesa postulantes y sincroniza el ganador en ofertas.
Mantiene cursor en /tmp/apd_reproceso_cursor.json para reanudar.
"""

import json
import os
import sqlite3
import time

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.scrapers.apd_scraper import APDScraper

ETAPAS = 10
TOPE_SEGUNDOS = 120
CURSOR_PATH = os.path.join(os.environ.get("TMPDIR", "/tmp"), "apd_reproceso_cursor.json")


def cargar_cursor() -> int:
    try:
        with open(CURSOR_PATH, encoding="utf-8") as f:
            return int(json.load(f).get("start", 0))
    except (FileNotFoundError, json.JSONDecodeError):
        return 0


def guardar_cursor(start: int, ige: int) -> None:
    try:
        with open(CURSOR_PATH, "w", encoding="utf-8") as f:
            json.dump({"start": start, "ultimo_ige": ige}, f)
    except OSError as e:
        print(f"AVISO: no se pudo guardar cursor: {e}")


def main() -> None:
    scraper = APDScraper()
    db = DatabaseConnection("apd.db")
    db.initialize_schema()
    conn = sqlite3.connect("apd.db")

    total_api = 13450  # numFound Merlo
    start = cargar_cursor()
    print(f"Reanudando desde start={start} (total API={total_api})", flush=True)

    for etapa in range(1, ETAPAS + 1):
        if start >= total_api:
            print(f"ETAPA {etapa}: sin ofertas restantes, fin del indice", flush=True)
            break
        t0 = time.time()
        procesadas = ganadores = errores = 0
        ultimo_ige = None
        while time.time() - t0 < TOPE_SEGUNDOS and start < total_api:
            r = scraper._fetch_data(
                {
                    "q": "*:*",
                    "fq": "descdistrito:MERLO",
                    "wt": "json",
                    "rows": 10,
                    "start": start,
                    "sort": "ige asc",
                }
            )
            response = (r or {}).get("response", {})
            docs = response.get("docs", [])
            if not docs:
                start = total_api
                break
            for doc in docs:
                if time.time() - t0 >= TOPE_SEGUNDOS:
                    break
                ige = doc["ige"]
                try:
                    data = scraper.fetch_postulantes(ige)
                    if data:
                        pdocs = data.get("response", {}).get("docs", [])
                        db.save_postulantes(pdocs, ige=ige)
                        if any(str(p.get("designado") or "").strip().upper() == "S" for p in pdocs):
                            ganadores += 1
                    procesadas += 1
                except Exception as e:
                    errores += 1
                    print(f"  ERROR ige={ige}: {e}", flush=True)
                ultimo_ige = ige
                start += 1
        guardar_cursor(start, ultimo_ige or -1)
        restante = total_api - start
        print(
            f"ETAPA {etapa}: {procesadas} ofertas procesadas ({time.time() - t0:.0f}s), "
            f"ganadores sincronizados={ganadores}, errores={errores}, "
            f"ultimo_ige={ultimo_ige}, restante={restante}",
            flush=True,
        )

    conn.close()
    scraper.close()
    print("FIN DEL REPROCESO POR ETAPAS", flush=True)


if __name__ == "__main__":
    main()

"""
Script para actualizar tabla postulantes de ofertas.

Este script consulta a la API de postulantes para cada oferta con ige >= IGE_MINIMO
y guarda/reemplaza los datos en la tabla postulantes.

La PK es (ige, cuil), por lo que si se repite la consulta con el mismo IGE y CUIL,
se pisan los registros (INSERT OR REPLACE).
"""

# ruff: noqa: T201  -- script CLI: el progreso en consola es intencional

import argparse
import random
import sys
import time
from datetime import datetime, timezone
from typing import Any

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.repositories import PostulanteRepository
from apd_scrap.dominio import esta_cerrada
from apd_scrap.scrapers.apd_scraper import APDScraper

# IGE mínimo desde el cual comenzar (puede cambiarse con argumento)
IGE_MINIMO = 4097270

# Pausas anti-baneo: espera aleatoria entre consultas y una pausa larga
# periódica para no saturar el servidor con ritmo constante.
PAUSA_MIN = 0.5  # segundos (mínimo de pausa entre consultas)
PAUSA_MAX = 1.5  # segundos (máximo de pausa entre consultas)
PAUSA_LARGA_MIN = 10  # segundos (mínimo de pausa larga periódica)
PAUSA_LARGA_MAX = 20  # segundos (máximo de pausa larga periódica)
CADA_N_CONSULTAS = 100  # cada cuántas consultas hacer la pausa larga

def actualizar_postulantes(
    ige_minimo: int,
    distrito: str | None = None,
    estado: str | None = None,
    lote: int = 200,
    solo_sin_postulantes: bool = False,
    lista_iges: str | None = None,
    db_path: str | None = None,
) -> dict[str, Any]:
    """
    Actualiza tabla postulantes para ofertas con ige >= IGE_MINIMO
    (opcionalmente filtradas por distrito, estado o lista de IGEs),
    informando avance por lote.

    Args:
        ige_minimo: IGE mínimo desde el cual comenzar
        distrito: si se indica, procesar solo ese distrito (comparación insensible a mayúsculas)
        estado: si se indica, procesar solo ese estado (comparación insensible a mayúsculas)
        lote: tamaño de lote para los resúmenes de avance en pantalla
        solo_sin_postulantes: si es True, procesar solo ofertas sin postulantes en la BD
            y no congeladas (completar pendientes, sin releer las ya actualizadas)
        lista_iges: ruta a archivo con IGEs (uno por línea, ej. generado por
            main.py --detectar-cambios); procesar solo esas ofertas

    Returns:
        dict: Estadísticas de la actualización
    """
    stats: dict[str, Any] = {
        "ofertas_procesadas": 0,
        "postulantes_guardados": 0,
        "errores": 0,
    }
    db: DatabaseConnection | None = None
    scraper: APDScraper | None = None

    try:
        # Obtener ofertas con ige >= IGE_MINIMO
        from apd_scrap.config import resolve_db_path

        db = DatabaseConnection(resolve_db_path(db_path))
        db.initialize_schema()

        conn = db.connect()
        cursor = conn.cursor()

        # SQL estático: los filtros opcionales se resuelven por parámetro.
        # Dos literales completos (sin concatenación dinámica); todos los
        # valores van por placeholder "?".
        query_base = """
            SELECT ige, descdistrito, estado
            FROM ofertas
            WHERE ige >= ?
              AND (? IS NULL OR UPPER(descdistrito) = UPPER(?))
              AND (? IS NULL OR UPPER(estado) = UPPER(?))
            ORDER BY ige
        """
        query_sin_post = """
            SELECT ige, descdistrito, estado
            FROM ofertas
            WHERE ige >= ?
              AND (? IS NULL OR UPPER(descdistrito) = UPPER(?))
              AND (? IS NULL OR UPPER(estado) = UPPER(?))
              AND NOT EXISTS (SELECT 1 FROM postulantes p WHERE p.ige = ofertas.ige)
              AND NOT EXISTS (SELECT 1 FROM postulantes_congelado c WHERE c.ige = ofertas.ige)
            ORDER BY ige
        """
        cursor.execute(
            query_sin_post if solo_sin_postulantes else query_base,
            (ige_minimo, distrito, distrito, estado, estado),
        )

        iges_objetivo: set[int] | None = None
        if lista_iges:
            with open(lista_iges, encoding="utf-8") as f:
                iges_objetivo = {int(linea) for linea in f if linea.strip()}
            print(f"Lista de IGEs a procesar: {len(iges_objetivo)}")

        ofertas = [
            fila for fila in cursor.fetchall() if iges_objetivo is None or fila[0] in iges_objetivo
        ]
        total_ofertas = len(ofertas)

        # NO cerrar la conexión aquí: save_postulantes escribe sobre ella en cada oferta.

        if not ofertas:
            print(f"No hay ofertas con ige >= {ige_minimo}")
            return stats

        print(f"Ofertas a procesar: {total_ofertas} (ige >= {ige_minimo})")
        print()

        scraper = APDScraper()
        repo = PostulanteRepository(db)
        lote_ini = {"ofertas": 0, "postulantes": 0, "errores": 0, "sin": 0}

        for i, (ige, distrito, estado) in enumerate(ofertas, 1):
            # Pausa larga periódica (más la corta de abajo) para no ser baneado
            if i > 1 and (i - 1) % CADA_N_CONSULTAS == 0:
                espera = random.uniform(PAUSA_LARGA_MIN, PAUSA_LARGA_MAX)
                print(f"\n[Pausa larga {espera:.1f}s tras {i - 1} consultas]")
                time.sleep(espera)
            try:
                print(f"[{i}/{total_ofertas}] IGE {ige} ({distrito} - {estado})", end=" ... ")

                # Consultar API de postulantes
                data = scraper.fetch_postulantes(ige)

                if data:
                    docs = data.get("response", {}).get("docs", [])

                    if docs:
                        # Guardar/reemplazar postulantes
                        registros = repo.save_postulantes(docs, ige=ige)
                        stats["ofertas_procesadas"] += 1
                        stats["postulantes_guardados"] += registros
                        lote_ini["ofertas"] += 1
                        lote_ini["postulantes"] += registros
                        print(f"{registros} postulantes")
                        # Oferta cerrada: pasada final hecha, congelar para
                        # no volver a consultarla nunca más.
                        if esta_cerrada(estado):
                            repo.congelar(ige, datetime.now(timezone.utc).isoformat())
                    else:
                        print("sin postulantes")
                        lote_ini["sin"] += 1
                else:
                    print("error en API")
                    stats["errores"] += 1
                    lote_ini["errores"] += 1

            except Exception as e:
                print(f"ERROR: {e}")
                stats["errores"] += 1
                lote_ini["errores"] += 1
                continue
            finally:
                # Pausa aleatoria breve entre consultas
                time.sleep(random.uniform(PAUSA_MIN, PAUSA_MAX))

            # Resumen de avance por lote
            if i % lote == 0 or i == total_ofertas:
                print(
                    f"\n>>> LOTE completado: {i}/{total_ofertas} | "
                    f"con postulantes: {lote_ini['ofertas']} | "
                    f"sin postulantes: {lote_ini['sin']} | "
                    f"errores: {lote_ini['errores']} | "
                    f"registros guardados: {lote_ini['postulantes']}\n"
                )
                lote_ini = {"ofertas": 0, "postulantes": 0, "errores": 0, "sin": 0}

    except KeyboardInterrupt:
        print("\nEjecucion interrumpida por el usuario")
        stats["errores"] += 1
    except Exception as e:  # barrera CLI: se reporta y se propaga por exit code
        print(f"\nERROR: {e}")
        stats["errores"] += 1
    finally:
        if scraper is not None:
            scraper.close()
        if db is not None:
            db.close()

    return stats


def main() -> int:
    """Función principal del script. Devuelve 1 si hubo errores."""
    parser = argparse.ArgumentParser(description="Actualizar tabla postulantes de ofertas")
    parser.add_argument(
        "--ige-minimo",
        type=int,
        default=IGE_MINIMO,
        help=f"IGE minimo desde el cual comenzar (defecto: {IGE_MINIMO})",
    )
    parser.add_argument(
        "--distrito",
        type=str,
        default=None,
        help="Filtrar por distrito (ej: MERLO). Opcional.",
    )
    parser.add_argument(
        "--estado",
        type=str,
        default=None,
        help="Filtrar por estado de la oferta (ej: RENUNCIADA). Opcional.",
    )
    parser.add_argument(
        "--lote",
        type=int,
        default=200,
        help="Tamanio de lote para el resumen de avance (defecto: 200)",
    )
    parser.add_argument(
        "--lista-iges",
        type=str,
        default=None,
        metavar="RUTA",
        help=(
            "Archivo con IGEs (uno por linea) a procesar, ej. generado por "
            "main.py --detectar-cambios"
        ),
    )
    parser.add_argument(
        "--db",
        type=str,
        default=None,
        help="Ruta a la base de datos (defecto: la resuelta por Config, data/apd.db)",
    )
    parser.add_argument(
        "--solo-sin-postulantes",
        action="store_true",
        help=(
            "Procesar solo ofertas sin postulantes en la BD "
            "(completar pendientes, no relee las ya actualizadas)"
        ),
    )

    args = parser.parse_args()

    print("=" * 60)
    print("Actualizando tabla postulantes")
    print("=" * 60)
    print(f"IGE minimo: {args.ige_minimo}")
    if args.distrito:
        print(f"Distrito: {args.distrito}")
    if args.estado:
        print(f"Estado: {args.estado}")
    print(f"Lote de avance: {args.lote}")
    if args.solo_sin_postulantes:
        print("Filtro: solo ofertas sin postulantes")
    print()

    stats = actualizar_postulantes(
        args.ige_minimo,
        distrito=args.distrito,
        estado=args.estado,
        lote=args.lote,
        solo_sin_postulantes=args.solo_sin_postulantes,
        lista_iges=args.lista_iges,
        db_path=args.db,
    )

    print()
    print("=" * 60)
    print("Estadisticas:")
    print(f"  Ofertas procesadas: {stats['ofertas_procesadas']}")
    print(f"  Postulantes guardados: {stats['postulantes_guardados']}")
    print(f"  Errores: {stats['errores']}")
    print("=" * 60)
    return 1 if stats["errores"] else 0


if __name__ == "__main__":
    sys.exit(main())

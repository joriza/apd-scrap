"""Traslados: coordenadas de escuelas y tiempo de traslado estimado.

Port del modelo probado en ActosPublicos (herramientas/coords.py):
- escuelas_coords.json: lat/lng por escuela (clave = código DMxxxx/MSxxxx,
  las últimas 6 letras del campo `escuela` de la API) + domicilio docente
  editable sin tocar código;
- haversine_km: distancia en línea recta;
- traslado_min: modelo calibrable (velocidad nominal + demora base +
  recargo de tráfico urbano; valores del usuario 2026-12-17).

Tolerante a JSON corrupto: respaldo en constantes y aviso, nunca corta el
análisis. Misma escuela = traslado cero (regla del embudo, S1 del feature).
"""

import json
import logging
import math
import os
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Ruta del JSON de coordenadas (raíz del proyecto, versionable y editable).
ARCHIVO_COORDS = "escuelas_coords.json"

# Domicilio de respaldo (dato aportado por el usuario 2026-12-17 en
# ActosPublicos); la FUENTE es el campo 'domicilio' del JSON: si cambia de
# domicilio editando el JSON, el cálculo lo sigue sin tocar código.
DOMICILIO_RESPALDO = (-34.7034304, -58.7184234)

# Supuesto de traslado (calibrable): velocidad media + demora base +
# recargo de tráfico urbano (usuario 2026-12-17: el tiempo real bajo
# tráfico urbano es el doble del nominal).
KM_POR_HORA = 40.0
MIN_BASE = 3.0
RECARGO_TRAFICO = 2.0

# Memo del JSON cargado por proceso (pipeline y herramientas repiten la
# lectura muchas veces por corrida); guardar() actualiza el cache.
_DATOS_CACHE: Optional[dict[str, Any]] = None


def cargar() -> dict[str, Any]:
    """Lee el JSON de coordenadas (crea la estructura si no existe).

    Un JSON corrupto o ilegible no corta el análisis: se usa el domicilio
    de respaldo y escuelas sin coords, con aviso en el log.
    """
    global _DATOS_CACHE
    if _DATOS_CACHE is not None:
        return _DATOS_CACHE
    if os.path.exists(ARCHIVO_COORDS):
        try:
            with open(ARCHIVO_COORDS, encoding="utf-8") as fh:
                datos = json.load(fh)
        except (OSError, ValueError) as e:
            logger.warning(
                "%s no se pudo leer (%s): se usa el domicilio de respaldo y escuelas sin coords",
                ARCHIVO_COORDS,
                e,
            )
            datos = {"escuelas": {}}
    else:
        datos = {
            "domicilio": {
                "lat": DOMICILIO_RESPALDO[0],
                "lng": DOMICILIO_RESPALDO[1],
                "nombre": "Domicilio docente",
            },
            "escuelas": {},
        }
    resultado: dict[str, Any] = datos if isinstance(datos, dict) else {"escuelas": {}}
    _DATOS_CACHE = resultado
    return resultado


def domicilio() -> tuple[float, float]:
    """Domicilio del docente como (lat, lng).

    Fuente: campo 'domicilio' del JSON (editable por el usuario sin tocar
    código); respaldo en la constante si falta o es inválido.
    """
    dom = cargar().get("domicilio") or {}
    try:
        return (float(dom["lat"]), float(dom["lng"]))
    except (KeyError, TypeError, ValueError):
        return DOMICILIO_RESPALDO


def guardar(datos: dict[str, Any]) -> None:
    """Persiste el JSON de coordenadas y sincroniza el cache del proceso."""
    global _DATOS_CACHE
    try:
        with open(ARCHIVO_COORDS, "w", encoding="utf-8") as fh:
            json.dump(datos, fh, ensure_ascii=False, indent=1, sort_keys=True)
    except OSError as e:
        logger.error("No se pudo guardar %s: %s", ARCHIVO_COORDS, e)
        raise
    _DATOS_CACHE = datos


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distancia en línea recta entre dos puntos (km)."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def traslado_min(km: float) -> int:
    """Minutos estimados: nominal por velocidad + demora base, con recargo."""
    return round((km / KM_POR_HORA * 60 + MIN_BASE) * RECARGO_TRAFICO)


def _clave(escuela: str) -> str:
    """Clave de coordenadas de un código de escuela.

    La API trae '0136DM0453' (código + cuil-ish de sede); la clave del
    JSON son las últimas 6 letras (formato ActosPublicos: 'DM0453').
    """
    s = (escuela or "").strip()
    return s[-6:] if len(s) > 6 else s


def distancia_escuela_escuela_km(esc1: str, esc2: str) -> Optional[float]:
    """Distancia haversine entre dos escuelas por clave de coords, o None."""
    escuelas = cargar().get("escuelas") or {}
    c1, c2 = escuelas.get(_clave(esc1)), escuelas.get(_clave(esc2))
    if not c1 or not c2:
        return None
    try:
        return haversine_km(float(c1["lat"]), float(c1["lng"]), float(c2["lat"]), float(c2["lng"]))
    except (KeyError, TypeError, ValueError):
        return None


def traslado_entre(esc1: str, esc2: str) -> Optional[int]:
    """Minutos estimados entre dos escuelas.

    Misma escuela -> 0 (regla de actos públicos: empalme viable si no
    solapa). Escuela sin coordenadas (o coords inválidas) -> None: el
    embudo conserva entonces el proxy de hueco de reloj.
    """
    e1, e2 = _clave(esc1), _clave(esc2)
    if e1 == e2:
        return 0
    km = distancia_escuela_escuela_km(e1, e2)
    if km is None:
        return None
    return traslado_min(km)

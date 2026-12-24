"""Extractor de la oblea de Puntaje Ingreso a la Docencia (ServaDDo).

Fase 2, Etapa 6. Spec S13 de odd/tasks/multi-docente-fase2.md:
- endpoint: servicios.abc.gob.ar/servaddo/puntaje.ingreso.docencia/
  ingreso.servaddo.cfm con parámetros base64 documento (DNI), anio,
  listado ("oficial"), tipo (opcional);
- el servidor exige la cookie anti-caché ``z31tst3mp3l`` (si no, reenvía
  la misma página shell);
- la unidad de datos es la FILA (cargoarea + rama): la misma incumbencia
  puntúa distinto por rama y NO se agregan filas;
- puntaje base = celda "Por Título" (rpi="titulo"); total = primer td SIN
  atributo rpi siguiente al td rpi="bonificante";
- denominación desde la primera columna (no inferir del código, ej. C3Z);
- PRIVACIDAD: el DNI/CUIL es dato personal — nunca se loguea.

Ventana horaria: el endpoint no responde entre 01:00 y 05:00 (devuelve el
shell anti-bot); programar las corridas reales fuera de esa franja.
"""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from urllib.parse import quote

import requests

logger = logging.getLogger("apd_scrap")

URL_BASE = (
    "http://servicios.abc.gob.ar/servaddo/puntaje.ingreso.docencia/"
    "ingreso.servaddo.cfm"
)
COOKIE_ANTI_CACHE = "z31tst3mp3l"


@dataclass
class FilaOblea:
    """Una fila de la oblea: puntaje de una incumbencia en una rama."""

    cargoarea: str
    rama: str
    denominacion: str
    puntaje_base: str | None = None  # "Por Título" (rpi="titulo")
    bonificante: str | None = None  # rpi="bonificante"
    total: str | None = None  # td sin rpi tras bonificante ("Puntaje Total")
    promedio: str | None = None  # rpi="promedio"
    motivo: str | None = None
    fecha: str | None = None


def _b64(valor: str) -> str:
    """Encode base64 tal como lo usa la app (sin padding en la URL)."""
    return base64.b64encode(valor.encode()).decode()


def construir_url(
    documento: str, anio: str, listado: str = "oficial", tipo: str | None = None
) -> str:
    """Construye la URL de la oblea. El documento nunca se loguea."""
    partes = [
        f"documento={quote(_b64(documento))}",
        f"anio={quote(_b64(str(anio)))}",
        f"listado={quote(_b64(listado))}",
    ]
    if tipo:
        partes.append(f"tipo={quote(_b64(tipo))}")
    return f"{URL_BASE}?{'&'.join(partes)}"


class _TablaPuntajesParser(HTMLParser):
    """Acumula celdas (rpi, texto) por fila de tabla."""

    def __init__(self) -> None:
        super().__init__()
        self.filas: list[list[tuple[str | None, str]]] = []
        self._fila_actual: list[tuple[str | None, str]] | None = None
        self._rpi: str | None = None
        self._texto: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._fila_actual = []
        elif tag == "td" and self._fila_actual is not None:
            self._rpi = dict(attrs).get("rpi")
            self._texto = []

    def handle_data(self, data: str) -> None:
        if self._fila_actual is not None:
            self._texto.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "td" and self._fila_actual is not None:
            texto = " ".join("".join(self._texto).split())
            self._fila_actual.append((self._rpi, texto))
            self._rpi = None
            self._texto = []
        elif tag == "tr" and self._fila_actual is not None:
            if self._fila_actual:
                self.filas.append(self._fila_actual)
            self._fila_actual = None


def _rama_de_denominacion(denominacion: str) -> str:
    """Letra de rama entre paréntesis al final de la primera columna.

    Ej.: "ADULTOS y CENS (L)" -> "L". Sin letra -> "".
    """
    if "(" in denominacion and denominacion.rstrip().endswith(")"):
        return denominacion.rstrip()[:-1].rsplit("(", 1)[-1].strip()
    return ""


def _parsear_fila(celdas: list[tuple[str | None, str]]) -> FilaOblea | None:
    """Convierte una fila de celdas (rpi, texto) en FilaOblea.

    total = primer td SIN rpi que aparece después del rpi="bonificante".
    """
    textos_sin_rpi: list[str] = []
    visto_bonificante = False
    total: str | None = None
    por_rpi: dict[str, str] = {}
    denominacion = ""
    motivo = ""
    fecha = ""
    area = ""
    for rpi, texto in celdas:
        if rpi is None:
            if not denominacion and texto:
                denominacion = texto
            elif not area and texto:
                area = texto
            elif visto_bonificante and total is None and texto:
                total = texto
            elif texto and texto not in textos_sin_rpi:
                textos_sin_rpi.append(texto)
        else:
            por_rpi[rpi] = texto
            if rpi == "bonificante":
                visto_bonificante = True

    if not denominacion and not por_rpi:
        return None  # encabezado o fila vacía

    sin_rpi_restantes = textos_sin_rpi
    motivo = sin_rpi_restantes[0] if sin_rpi_restantes else ""
    fecha = sin_rpi_restantes[1] if len(sin_rpi_restantes) > 1 else ""
    # si el parser guardó el área como texto con letras cortas, úsala
    cargoarea = area if area and len(area) <= 8 and any(c.isalpha() for c in area) else ""
    return FilaOblea(
        cargoarea=cargoarea,
        rama=_rama_de_denominacion(denominacion),
        denominacion=denominacion,
        puntaje_base=por_rpi.get("titulo"),
        bonificante=por_rpi.get("bonificante"),
        total=total,
        promedio=por_rpi.get("promedio"),
        motivo=motivo or None,
        fecha=fecha or None,
    )


def parsear_oblea(html: str) -> list[FilaOblea]:
    """Extrae las filas de la oblea desde el HTML.

    Corre en memoria; nunca loguea el contenido con datos personales.
    Devuelve [] si el servidor devolvió el shell anti-bot (ventana
    01:00-05:00 o cookie ausente).
    """
    parser = _TablaPuntajesParser()
    try:
        parser.feed(html)
    except Exception as e:  # noqa: BLE001 - HTML malformado: fallo suave
        logger.warning("Oblea: HTML no parseable: %s", e)
        return []

    filas: list[FilaOblea] = []
    for celdas in parser.filas:
        fila = _parsear_fila(celdas)
        if fila is not None and (fila.puntaje_base or fila.total):
            filas.append(fila)
    if not filas:
        logger.warning(
            "Oblea: 0 filas parseadas (posible shell anti-bot o cookie "
            "ausente; verificar ventana horaria 01:00-05:00)"
        )
    return filas


def fetch_oblea(
    documento: str,
    anio: str,
    listado: str = "oficial",
    tipo: str | None = None,
    session: requests.Session | None = None,
    timeout: float = 60.0,
) -> list[FilaOblea]:
    """Descarga y parsea la oblea. El DNI no se loguea jamás."""
    propia = session is None
    if session is None:
        session = requests.Session()
    try:
        url = construir_url(documento, anio, listado, tipo)
        resp = session.get(
            url,
            cookies={COOKIE_ANTI_CACHE: "1"},
            timeout=timeout,
        )
        resp.raise_for_status()
        filas = parsear_oblea(resp.text)
        logger.info(
            "Oblea obtenida: %d filas (anio=%s, listado=%s)", len(filas), anio, listado
        )
        return filas
    except requests.RequestException as e:
        logger.warning("Oblea no disponible (sin datos del documento en logs): %s", e)
        return []
    finally:
        if propia:
            session.close()


def filas_a_dict(filas: list[FilaOblea]) -> dict[tuple[str, str], dict[str, Any]]:
    """Clave sugerida por la spec: (cargoarea, rama) -> datos de la fila."""
    return {
        (f.cargoarea, f.rama): {
            "denominacion": f.denominacion,
            "puntaje_base": f.puntaje_base,
            "bonificante": f.bonificante,
            "total": f.total,
            "promedio": f.promedio,
            "motivo": f.motivo,
            "fecha": f.fecha,
        }
        for f in filas
    }

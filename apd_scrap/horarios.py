"""Normalización única de `horarios_ocupados` (B2).

Concentra el reconocimiento de días, la conversión de horas a minutos
(`HH:MM`) y el parseo de franjas para todos los formatos aceptados:
bloques lista con `dia`/`horario`, dict v2 con `desde`/`hasta`, dict
legacy con string de rango, dict legacy con lista de rangos por día y
listas de tuplas de minutos.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from apd_scrap.embudo import parse_rango

DIAS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado")

_DIAS_COD = {
    "LUN": "lunes",
    "MAR": "martes",
    "MIE": "miercoles",
    "MIÉ": "miercoles",
    "JUE": "jueves",
    "VIE": "viernes",
    "SAB": "sabado",
    "SÁB": "sabado",
}
_ACENTOS = str.maketrans("áéíóúü", "aeiouu")


@dataclass(frozen=True)
class FranjaHoraria:
    """Una franja de ocupación ya normalizada."""

    dia: str
    dia_etiqueta: str
    inicio: int
    fin: int
    rango_etiqueta: str
    escuela: str | None = None
    materia: str | None = None
    formato: str = "bloques"


def minutos_hhmm(txt: Any) -> int | None:
    """'13:00' / '0940' / '13.00' / '13h00' -> minutos del día; None si ilegible."""
    m = re.fullmatch(r"(\d{1,2})[:.h]?(\d{2})?", str(txt).strip())
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    if h > 23 or mi > 59:
        return None
    return h * 60 + mi


def formatear_hhmm(minutos: int) -> str:
    """Minutos desde medianoche -> 'HH:MM'."""
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _normalizar_dia(valor: Any) -> tuple[str, str]:
    etiqueta = "" if valor is None else str(valor)
    clave = etiqueta.strip().upper()
    if clave in _DIAS_COD:
        return _DIAS_COD[clave], etiqueta
    normal = etiqueta.strip().lower().translate(_ACENTOS)
    return normal, etiqueta


def _rangos_de_texto(texto: str) -> list[tuple[int, int]]:
    return parse_rango(texto) or []


def _etiqueta_rangos(texto: str, rangos: list[tuple[int, int]]) -> list[str]:
    if len(rangos) == 1:
        return [texto]
    return [f"{formatear_hhmm(ini)}-{formatear_hhmm(fin)}" for ini, fin in rangos]


def _agregar_franja_dict(
    item: dict[str, Any],
    dia: str,
    dia_etiqueta: str,
    escuela_actual: str | None,
    salida: list[FranjaHoraria],
) -> None:
    desde = item.get("desde")
    hasta = item.get("hasta")
    rangos: list[tuple[int, int]] = []
    etiquetas: list[str] = []
    if desde and hasta:
        ini = minutos_hhmm(desde)
        fin = minutos_hhmm(hasta)
        if ini is None or fin is None or fin <= ini:
            return
        rangos = [(ini, fin)]
        etiquetas = [f"{desde}-{hasta}"]
    else:
        horario = item.get("horario")
        if not horario:
            return
        texto = str(horario)
        rangos = _rangos_de_texto(texto)
        etiquetas = _etiqueta_rangos(texto, rangos)
    escuela = item.get("escuela") or item.get("escuela_actual") or escuela_actual or ""
    materia = item.get("materia")
    for (ini, fin), etiqueta in zip(rangos, etiquetas):
        salida.append(
            FranjaHoraria(
                dia=dia,
                dia_etiqueta=dia_etiqueta,
                inicio=ini,
                fin=fin,
                rango_etiqueta=etiqueta,
                escuela=str(escuela) if escuela != "" else "",
                materia=str(materia) if materia else None,
                formato="v2",
            )
        )


def _agregar_texto(
    texto: str,
    dia: str,
    dia_etiqueta: str,
    escuela: str | None,
    formato: str,
    salida: list[FranjaHoraria],
) -> None:
    rangos = _rangos_de_texto(texto)
    if not rangos:
        return
    etiquetas = _etiqueta_rangos(texto, rangos)
    for (ini, fin), etiqueta in zip(rangos, etiquetas):
        salida.append(
            FranjaHoraria(
                dia=dia,
                dia_etiqueta=dia_etiqueta,
                inicio=ini,
                fin=fin,
                rango_etiqueta=etiqueta,
                escuela=escuela,
                formato=formato,
            )
        )


def normalizar_horarios_ocupados(
    horarios: Any,
    escuela_actual: str | None = None,
) -> list[FranjaHoraria]:
    """Normaliza `horarios_ocupados` de cualquiera de los formatos aceptados.

    `escuela_actual` es el ancla para formatos sin escuela por franja
    (legacy/tuplas/rangos) y el fallback de bloques/v2 sin escuela.
    """
    if not horarios:
        return []
    salida: list[FranjaHoraria] = []

    if isinstance(horarios, list):
        for bloque in horarios:
            if not isinstance(bloque, dict):
                continue
            dia, dia_etiqueta = _normalizar_dia(bloque.get("dia"))
            if not dia:
                continue
            horario = bloque.get("horario")
            if not horario:
                continue
            texto = str(horario)
            rangos = _rangos_de_texto(texto)
            if not rangos:
                continue
            escuela = bloque.get("escuela") or escuela_actual or ""
            etiquetas = _etiqueta_rangos(texto, rangos)
            for (ini, fin), etiqueta in zip(rangos, etiquetas):
                salida.append(
                    FranjaHoraria(
                        dia=dia,
                        dia_etiqueta=dia_etiqueta,
                        inicio=ini,
                        fin=fin,
                        rango_etiqueta=etiqueta,
                        escuela=str(escuela) if escuela != "" else "",
                        formato="bloques",
                    )
                )
        return salida

    if not isinstance(horarios, dict):
        return []

    for dia_raw, valor in horarios.items():
        if not valor:
            continue
        dia, dia_etiqueta = _normalizar_dia(dia_raw)
        if isinstance(valor, str):
            _agregar_texto(valor, dia, dia_etiqueta, escuela_actual, "legacy_string", salida)
            continue
        if not isinstance(valor, (list, tuple)):
            continue
        for item in valor:
            if isinstance(item, dict):
                _agregar_franja_dict(item, dia, dia_etiqueta, escuela_actual, salida)
            elif isinstance(item, (tuple, list)) and len(item) >= 2:
                try:
                    ini, fin = int(item[0]), int(item[1])
                except (TypeError, ValueError):
                    continue
                salida.append(
                    FranjaHoraria(
                        dia=dia,
                        dia_etiqueta=dia_etiqueta,
                        inicio=ini,
                        fin=fin,
                        rango_etiqueta=f"{formatear_hhmm(ini)}-{formatear_hhmm(fin)}",
                        escuela=escuela_actual,
                        formato="tuplas",
                    )
                )
            elif isinstance(item, str):
                _agregar_texto(item, dia, dia_etiqueta, escuela_actual, "legacy_rangos", salida)
    return salida


normalizar_horarios = normalizar_horarios_ocupados

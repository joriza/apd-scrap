"""Embudo de elegibilidad APD (reglas v2 + parser de horarios v3).

Módulo de producción con la lógica validada en zz-no-utilizados/
simulacion_embudo.py y sincronizada con ActosPublicos (embudo_actos,
docs/RELACION_ACTOSPUBLICOS.md L12). Opera sobre ofertas en memoria
(dict o sqlite3.Row) — no toca la base de datos.

Reglas (v2):
- Filtro previo por asignaturas autorizadas (duro, antes del embudo).
- Solape excluyente SIEMPRE (misma escuela incluida).
- Misma escuela = sin traslado (empalme viable).
- Escuela distinta = gap >= GAP_MIN (30 min) entre cursos.
- Conflicto/traslado solo entre cursos del MISMO día; días distintos
  nunca conflictan.
- Horario invertido/inválido/ilegible -> CAUSA_ILEGIBLE.

Parser v3 de horarios: minutos opcionales en cada lado del rango
(`20 A 20:50`) y hora compacta de 4 dígitos (`0940` = 09:40).
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Optional

from apd_scrap.database.schema import ASIGNATURAS_AUTORIZADAS

GAP_MIN = 30
DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado"]

RANGO = re.compile(
    r"(\d{1,2})(?:\s*[:.h_]\s*(\d{1,2}))?\s*(?:a|A|-|al)\s*"
    r"(\d{1,2})(?:\s*[:.h_]\s*(\d{1,2}))?",
    re.IGNORECASE,
)
RANGO_HORAS = re.compile(r"(\d{1,2})\s*(?:a|A|-|al)\s*(\d{1,2})", re.IGNORECASE)

Franja = tuple[int, int]
Franjas = dict[str, list[Franja]]


def _clave_escuela(escuela: str) -> str:
    """Identidad de escuela para comparar solapes: últimas 6 letras.

    La API trae '0136DM0453' (código + sede); el código de escuela real
    es el sufijo (formato ActosPublicos). Cadenas cortas quedan iguales.
    """
    s = (escuela or "").strip()
    return s[-6:] if len(s) > 6 else s


def parse_rango(txt: Optional[str]) -> Optional[list[Franja]]:
    """Devuelve lista de (inicio_min, fin_min) del día, o None si ilegible."""
    if not txt or not txt.strip():
        return []
    t = txt.replace("Hs", " ").replace("HS", " ").replace("hs", " ")
    # hora compacta de 4 dígitos sin separador (ej. '0940' = 09:40)
    t = re.sub(r"\b(\d{2})(\d{2})\b", r"\1:\2", t)
    franjas: list[Franja] = []
    for parte in re.split(r"[;,/]| y ", t):
        parte = parte.strip()
        if not parte:
            continue
        m = RANGO.search(parte)
        if not m:
            m = RANGO_HORAS.fullmatch(parte)
            if not m:
                return None  # ilegible
            h1, h2 = int(m.group(1)), int(m.group(2))
            m1 = m2 = 0
        else:
            # minutos opcionales en cada lado: '20 A 20:50', '18 A 21.30'
            h1 = int(m.group(1))
            m1 = int(m.group(2)) if m.group(2) else 0
            h2 = int(m.group(3))
            m2 = int(m.group(4)) if m.group(4) else 0
        if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59:
            return None  # hora inválida (ej. 45:00)
        ini, fin = h1 * 60 + m1, h2 * 60 + m2
        if fin <= ini:
            return None  # invertido (ej. 17:10 a 16:10)
        franjas.append((ini, fin))
    return franjas or None


def franjas_de(row: Mapping[str, Any]) -> Optional[Franjas]:
    """Franjas por día de una oferta, o None si alguna es ilegible."""
    dias: Franjas = {}
    for d in DIAS:
        val = row[d]
        if val and str(val).strip():
            p = parse_rango(val)
            if p is None:
                return None
            if p:
                dias[d] = p
    return dias if dias else None


def hueco_mismo_dia(fa: Franjas, fb: Franjas) -> tuple[bool, Optional[int]]:
    """(solapa, mejor_hueco) considerando SOLO días compartidos."""
    solapa_algo = False
    mejor: Optional[int] = None
    for dia in set(fa) & set(fb):
        for a0, a1 in fa[dia]:
            for b0, b1 in fb[dia]:
                if a0 < b1 and b0 < a1:
                    solapa_algo = True
                else:
                    gap = b0 - a1 if b0 >= a1 else a0 - b1
                    if gap >= 0 and (mejor is None or gap < mejor):
                        mejor = gap
    return solapa_algo, mejor


def motivo_de(causas: set[str]) -> str:
    """Un solo Motivo por caída: precedencia solape > traslado > ilegible."""
    if "CAUSA_SOLAPE_MISMA_ESCUELA" in causas:
        return "Solape misma escuela"
    if "CAUSA_SOLAPE_DISTINTA" in causas:
        return "Solape escuela distinta"
    if "CAUSA_TRASLADO_INSUFICIENTE" in causas:
        return "Traslado insuficiente"
    if "CAUSA_TRASLADO_MENOR_30" in causas:
        return "Traslado < 30 min"
    return "Horario ilegible"


def evaluar(
    ofertas: Iterable[Mapping[str, Any]],
    gap_min: int = GAP_MIN,
    autorizadas: set[str] = ASIGNATURAS_AUTORIZADAS,  # type: ignore[assignment]
    traslados: Optional[Any] = None,
    ocupacion_previa: Optional[Sequence[tuple[Optional[str], Franjas]]] = None,
) -> tuple[list[Mapping[str, Any]], list[tuple[Any, str, Franjas]], dict[Any, set[str]]]:
    """Ejecuta el embudo sobre ofertas en memoria (greedy por orden de entrada).

    Args:
        ofertas: ofertas candidatas (dicts o Rows con los campos de la API).
        gap_min: minutos mínimos de hueco entre franjas (proxy de traslado).
        autorizadas: conjunto de materias autorizadas (filtro duro previo).
        traslados: callable opcional (esc_a, esc_b) -> minutos estimados
            (apd_scrap.traslados.traslado_entre); None o None de retorno
            por escuela sin coords -> proxy de hueco de reloj.

        ocupacion_previa: bloqueos iniciales del docente [(escuela, franjas)],
            p. ej. su cargo actual u horarios_ocupados del YAML; compiten
            como si fueran ofertas ya elegidas pero NO aparecen en el informe.

    Returns:
        (autorizadas, elegidos, causas):
        - autorizadas: ofertas que pasaron el filtro previo.
        - elegidos: [(ige, escuela, franjas), ...] en orden de selección.
        - causas: {ige: set de CAUSA_*} para las caídas.
    """
    cand = [r for r in ofertas if (r["areaincumbencia"] or "") in autorizadas]
    elegidos: list[tuple[Any, str, Franjas]] = []
    # Ocupación previa del docente: bloquea solapes/traslados pero nunca
    # sale en el informe (no se agrega a elegidos).
    bloqueos: list[tuple[Optional[str], Franjas]] = list(ocupacion_previa or [])
    causas: dict[Any, set[str]] = {}
    for r in cand:
        fr = franjas_de(r)
        if fr is None:
            causas.setdefault(r["ige"], set()).add("CAUSA_ILEGIBLE")
            continue
        esc = (r["escuela"] or "").strip()
        esc_clave = _clave_escuela(esc)
        por_que: set[str] = set()
        for eesc, efr in bloqueos + [(e[1], e[2]) for e in elegidos]:
            misma = esc_clave == _clave_escuela(eesc or "")
            solapa_algo, mejor = hueco_mismo_dia(fr, efr)
            if solapa_algo:
                por_que.add(
                    "CAUSA_SOLAPE_MISMA_ESCUELA" if misma else "CAUSA_SOLAPE_DISTINTA"
                )
            elif mejor is not None and not misma:
                estimado = traslados(esc, eesc) if traslados is not None else None
                if estimado is None:
                    # Sin coords: proxy de hueco de reloj (comportamiento previo)
                    if mejor < gap_min:
                        por_que.add("CAUSA_TRASLADO_MENOR_30")
                elif mejor < estimado:
                    por_que.add("CAUSA_TRASLADO_INSUFICIENTE")
        if por_que:
            causas[r["ige"]] = por_que
        else:
            elegidos.append((r["ige"], esc, fr))
    return cand, elegidos, causas

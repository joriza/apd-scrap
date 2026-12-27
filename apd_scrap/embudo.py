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

import logging
import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any, Optional

from apd_scrap.docentes import vigente_en
from apd_scrap.dominio import ASIGNATURAS_AUTORIZADAS, clave_escuela

logger = logging.getLogger("apd_scrap")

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
    """Alias de dominio.clave_escuela (compatibilidad con reporte.py y usos internos)."""
    return clave_escuela(escuela)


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
    """Un solo Motivo por caída: precedencia excluida > 12hs > solape > traslado > ilegible."""
    if "CAUSA_ESCUELA_EXCLUIDA" in causas:
        return "Escuela excluida"
    if "CAUSA_PUBLICACION_12HS" in causas:
        return "Publicada < 12 hs"
    if "CAUSA_SOLAPE_MISMA_ESCUELA" in causas:
        return "Incompatibilidad Horaria"
    if "CAUSA_SOLAPE_DISTINTA" in causas:
        return "Incompatibilidad Horaria"
    if "CAUSA_TRASLADO_INSUFICIENTE" in causas:
        return "Traslado insuficiente"
    if "CAUSA_TRASLADO_MENOR_30" in causas:
        return "Traslado < 30 min"
    return "Horario ilegible"


_FORMATOS_FECHA = (
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
)


def _parse_fecha(valor: Any) -> Optional[datetime]:
    """Parsea fechas de la API en los formatos observados; None si no puede."""
    if not valor:
        return None
    t = str(valor).strip()
    for fmt in _FORMATOS_FECHA:
        try:
            return datetime.strptime(t, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(t)
    except ValueError:
        return None


def _campo(row: Any, clave: str) -> Any:
    """Lee un campo de una fila que puede ser dict o sqlite3.Row."""
    if isinstance(row, Mapping):
        return row.get(clave)
    try:
        return row[clave]
    except (IndexError, KeyError):
        return None


def publicada_12hs(row: Any, horas: int = 12) -> bool:
    """Requisito formal de la oferta: publicada >= 12 hs antes de cerrar (S10).

    Es atributo de la oferta, verificable con iniciooferta/finoferta; su
    incumplimiento es un error de carga recurrible por el docente. Si los
    campos no son verificables, NO se descarta (fail-open, debug) hasta
    validar los formatos reales de la API.
    """
    inicio = _parse_fecha(_campo(row, "iniciooferta"))
    fin = _parse_fecha(_campo(row, "finoferta"))
    if inicio is not None:
        inicio = inicio.replace(tzinfo=None)  # mezcla naive/aware rompe la resta
    if fin is not None:
        fin = fin.replace(tzinfo=None)
    if inicio is None or fin is None:
        logger.debug(
            "12 hs: fechas no verificables para ige=%s (%r/%r)",
            _campo(row, "ige"),
            _campo(row, "iniciooferta"),
            _campo(row, "finoferta"),
        )
        return True
    return (fin - inicio).total_seconds() >= horas * 3600


def materias_efectivas(
    materias: Iterable[str],
    modo: str,
    piso: set[str] | tuple[str, ...] = ASIGNATURAS_AUTORIZADAS,
) -> set[str]:
    """Materias efectivas del docente pre-combinación (S10).

    El piso global (ASIGNATURAS_AUTORIZADAS) actúa como piso: el filtro
    del docente se aplica sobre lo que pasa ese piso.
    - modo incluir: la lista es la whitelist de interés.
    - modo excluir: la lista es la blacklist de descarte (vacío = todas).
    """
    piso_set = set(piso)
    lista = {str(m).strip().upper() for m in materias or []}
    if modo == "excluir":
        return piso_set - lista
    return lista & piso_set


def autorizadas_para(
    materias: Iterable[str],
    modo: str,
    piso_oblea: Optional[set[str]] = None,
    log: Optional[logging.Logger] = None,
    docente: Optional[str] = None,
) -> set[str]:
    """Materias autorizadas efectivas de un docente (regla S1).

    - Con oblea (`piso_oblea` no None): el piso es el de la oblea.
    - Sin oblea y modo incluir: piso global ASIGNATURAS_AUTORIZADAS.
    - Sin oblea y modo excluir: sin incumbencias (warning si hay log).
    - incluir sin lista: el piso completo; en el resto, `materias_efectivas`.
    - `docente`: nombre opcional para identificar el warning en corridas
      multi-docente.
    """
    materias_lista = list(materias or [])
    if piso_oblea is not None:
        piso = set(piso_oblea)
    elif modo == "incluir":
        piso = set(ASIGNATURAS_AUTORIZADAS)
    else:
        piso = set()
        if log is not None:
            if docente:
                log.warning(
                    "Docente %s sin oblea cargada y sin whitelist manual: "
                    "sin incumbencias definidas",
                    docente,
                )
            else:
                log.warning(
                    "Docente sin oblea cargada y sin whitelist manual: sin incumbencias definidas"
                )
    if modo == "incluir" and not materias_lista:
        return set(piso)
    return materias_efectivas(materias_lista, modo, piso=piso)


def estados_escuelas(
    items: Optional[Iterable[Any]],
) -> tuple[set[str], set[str], dict[str, str]]:
    """Normaliza la lista de escuelas con estado del docente.

    Acepta strings (estado 'caida' legacy) y objetos
    {codigo, estado: caida|excluida, motivo?}. Devuelve:
    (claves EXCLUIDAS "como si no existieran", claves con estado CAIDA
    (se informan siempre en caídas), mapa clave -> motivo propio).
    """
    excluidas: set[str] = set()
    caida: set[str] = set()
    motivos: dict[str, str] = {}
    for item in items or []:
        if isinstance(item, dict):
            codigo = str(item.get("codigo") or "").strip().upper()
            estado = item.get("estado") or "caida"
            motivo = item.get("motivo")
        else:
            codigo = str(item).strip().upper()
            estado = "caida"
            motivo = None
        clave = _clave_escuela(codigo)
        if estado == "excluida":
            excluidas.add(clave)
        else:
            caida.add(clave)
            if motivo:
                motivos[clave] = str(motivo)
    return excluidas, caida, motivos


def evaluar(
    ofertas: Iterable[Mapping[str, Any]],
    gap_min: int = GAP_MIN,
    autorizadas: set[str] | tuple[str, ...] = ASIGNATURAS_AUTORIZADAS,
    traslados: Optional[Any] = None,
    ocupacion_previa: Optional[Sequence[tuple[Optional[str], Franjas]]] = None,
    horas_publicacion: int = 12,
    escuelas_excluidas: Optional[Collection[Any]] = None,
    rangos: Optional[Sequence[Mapping[str, Any]]] = None,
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
        rangos: ventanas de vigencia del docente (S2/S3). Una oferta cuyo
            `iniciooferta` cae fuera de vigencia se excluye del cand (ni
            elegible ni caída normal ni informe/escalafón). Sin fecha de
            inicio verificable: fail-open (se conserva).

    Returns:
        (autorizadas, elegidos, causas):
        - autorizadas: ofertas que pasaron el filtro previo.
        - elegidos: [(ige, escuela, franjas), ...] en orden de selección.
        - causas: {ige: set de CAUSA_*} para las caídas.
    """
    autorizadas_set = set(autorizadas) if not isinstance(autorizadas, set) else autorizadas
    # Estado ternario por escuela (espejo de distritos {codigo, activo}):
    # 'caida' = se informa SIEMPRE en caídas (string legacy);
    # 'excluida' = es como si no existiera: sale del cand sin rastro.
    excl_silencio, caida_set, _motivos = estados_escuelas(escuelas_excluidas)

    def _vigente_para_docente(row: Any) -> bool:
        if not rangos:
            return True
        inicio = _parse_fecha(_campo(row, "iniciooferta"))
        if inicio is None:
            return True  # fail-open: fecha no verificable no descarta
        return vigente_en(rangos, inicio.date())

    cand = [
        r
        for r in ofertas
        if (r["areaincumbencia"] or "") in autorizadas_set
        and _clave_escuela((r["escuela"] or "").strip()) not in excl_silencio
        and _vigente_para_docente(r)
    ]
    elegidos: list[tuple[Any, str, Franjas]] = []
    # Ocupación previa del docente: bloquea solapes/traslados pero nunca
    # sale en el informe (no se agrega a elegidos).
    bloqueos: list[tuple[Optional[str], Franjas]] = list(ocupacion_previa or [])
    causas: dict[Any, set[str]] = {}
    for idx, r in enumerate(cand):
        # S10 orden: escuela excluida (elección del docente) -> materias
        # (prefiltro) -> 12 hs -> horarios -> solapes. La exclusión corta
        # antes del bloqueo por ocupación: la escuela excluida no compite.
        if _clave_escuela((r["escuela"] or "").strip()) in caida_set:
            causas.setdefault(r["ige"], set()).add("CAUSA_ESCUELA_EXCLUIDA")
            continue
        if not publicada_12hs(r, horas_publicacion):
            causas.setdefault(r["ige"], set()).add("CAUSA_PUBLICACION_12HS")
            continue
        fr = franjas_de(r)
        if fr is None:
            # S10: sin horario corregible -> ELEGIBLE con marca (no compite
            # en solapes; el docente evidencia el error de carga y es
            # viable que la elija). Se marca en una COPIA para no mutar la
            # fila de entrada (dict o sqlite3.Row).
            logger.debug("ige=%s con horario ilegible: elegible con marca", r["ige"])
            fila = dict(r) if isinstance(r, Mapping) else dict(zip(r.keys(), tuple(r)))
            fila["_horario_ilegible"] = True
            cand[idx] = fila
            elegidos.append((fila["ige"], (fila["escuela"] or "").strip(), {}))
            continue
        esc = (r["escuela"] or "").strip()
        esc_clave = _clave_escuela(esc)
        por_que: set[str] = set()
        for eesc, efr in bloqueos + [(e[1], e[2]) for e in elegidos]:
            misma = esc_clave == _clave_escuela(eesc or "")
            solapa_algo, mejor = hueco_mismo_dia(fr, efr)
            if solapa_algo:
                por_que.add("CAUSA_SOLAPE_MISMA_ESCUELA" if misma else "CAUSA_SOLAPE_DISTINTA")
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

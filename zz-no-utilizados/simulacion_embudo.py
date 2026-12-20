"""Simulacion del embudo APD con reglas vigentes (doc RELACION_ACTOSPUBLICOS.md, 2026-12-20).

Reproduce manualmente sobre apd.db:
- fecha_fin elegida x distrito Merlo; ofertas SIMULADAS como Publicadas (se ignora estado).
- filtro de asignaturas autorizadas ANTES del embudo (constante ASIGNATURAS_AUTORIZADAS).
- Reglas de ocupacion: solape excluyente SIEMPRE (misma escuela incluida);
  misma escuela = sin traslado (empalme viable); escuela distinta = gap >= 30 min.
- Se reportan TODAS las causas de caida por oferta, no solo la primera.

Uso: python zz-no-utilizados/simulacion_embudo.py <fecha_fin YYYY-MM-DD>
"""

import re
import sqlite3
import sys

from apd_scrap.database.schema import ASIGNATURAS_AUTORIZADAS

GAP_MIN = 30
DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado"]
RANGO = re.compile(
    r"(\d{1,2})(?:\s*[:.h_]\s*(\d{1,2}))?\s*(?:a|A|-|al)\s*"
    r"(\d{1,2})(?:\s*[:.h_]\s*(\d{1,2}))?",
    re.IGNORECASE,
)
RANGO_Horas = re.compile(r"(\d{1,2})\s*(?:a|A|-|al)\s*(\d{1,2})", re.IGNORECASE)


def parse_rango(txt):
    """Devuelve lista de (inicio_min, fin_min) del dia, o None si ilegible."""
    if not txt or not txt.strip():
        return []
    t = txt.replace("Hs", " ").replace("HS", " ").replace("hs", " ")
    # hora compacta de 4 digitos sin separador (ej. '0940' = 09:40)
    t = re.sub(r"\b(\d{2})(\d{2})\b", r"\1:\2", t)
    franjas = []
    for parte in re.split(r"[;,/]| y ", t):
        parte = parte.strip()
        if not parte:
            continue
        m = RANGO.search(parte)
        if not m:
            m = RANGO_Horas.fullmatch(parte)
            if not m:
                return None  # ilegible
            h1, h2 = int(m.group(1)), int(m.group(2))
            m1, m2 = 0, 0
        else:
            # minutos opcionales en cada lado: '20 A 20:50', '18 A 21.30', '14:50 A 16:50'
            h1 = int(m.group(1))
            m1 = int(m.group(2)) if m.group(2) else 0
            h2 = int(m.group(3))
            m2 = int(m.group(4)) if m.group(4) else 0
        if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59:
            return None  # hora invalida (ej. 45:00)
        ini, fin = h1 * 60 + m1, h2 * 60 + m2
        if fin <= ini:
            return None  # invertido (ej. 17:10 a 16:10)
        franjas.append((ini, fin))
    return franjas or None


def franjas_oferta(row):
    """Franjas por dia o None si alguna ilegible."""
    dias = {}
    for d in DIAS:
        val = row[d]
        if val and val.strip():
            p = parse_rango(val)
            if p is None:
                return None
            if p:
                dias[d] = p
    return dias if dias else None


def solapa(fa, fb, dia):
    return any(a0 < b1 and b0 < a1 for a0, a1 in fa.get(dia, []) for b0, b1 in fb.get(dia, []))


def hueco_mismo_dia(fa, fb):
    """Devuelve (solapa, mejor_hueco) considerando SOLO dias compartidos.
    Dias distintos nunca entran en conflicto ni exigen traslado."""
    solapa_algo = False
    mejor = None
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


def simular(fecha):
    con = sqlite3.connect("apd.db")
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT * FROM ofertas WHERE finoferta LIKE ? AND descdistrito LIKE 'MERLO'",
        (fecha + "%",),
    ).fetchall()
    # simulacion Publicada: se ignoran estados; filtro de autorizadas antes del embudo
    cand = [r for r in rows if (r["areaincumbencia"] or "") in ASIGNATURAS_AUTORIZADAS]
    parsed = []
    for r in sorted(cand, key=lambda x: x["ige"]):
        fr = franjas_oferta(r)
        parsed.append((r, fr))
    ilegibles = {r["ige"] for r, fr in parsed if fr is None}

    elegidos = []  # (ige, escuela, franjas)
    causas = {}  # ige -> set de causas
    for r, fr in parsed:
        if fr is None:
            causas.setdefault(r["ige"], set()).add("CAUSA_ILEGIBLE")
            continue
        ige, esc = r["ige"], (r["escuela"] or "")
        por_que = set()
        for _eig, eesc, efr in elegidos:
            solapa_algo, mejor = hueco_mismo_dia(fr, efr)
            if solapa_algo:
                por_que.add(
                    "CAUSA_SOLAPE_MISMA_ESCUELA" if esc == eesc else "CAUSA_SOLAPE_DISTINTA"
                )
            elif mejor is not None and esc != eesc and mejor < GAP_MIN:
                por_que.add("CAUSA_TRASLADO_MENOR_30")
        if por_que:
            causas[ige] = por_que
        else:
            elegidos.append((ige, esc, fr))
    return rows, parsed, elegidos, causas, ilegibles


def main():
    import logging

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    log = logging.getLogger("simulacion")
    fecha = sys.argv[1] if len(sys.argv) > 1 else "2026-03-27"
    rows, parsed, elegidos, causas, _ilegibles = simular(fecha)
    log.info(
        "Simulacion embudo APD - fecha_fin %s, distrito MERLO, ofertas simuladas Publicadas", fecha
    )
    log.info("Ofertas fecha x distrito: %d", len(rows))
    autorizadas = len(parsed)
    log.info("Autorizadas (filtro previo): %d", autorizadas)
    log.info("Elegibles: %d  Caidas: %d", len(elegidos), autorizadas - len(elegidos))
    log.info("Elegibles (ige, escuela):")
    for ige, esc, _ in elegidos:
        log.info("  %s  %s", ige, esc)
    log.info("Caidas (ige, escuela, causas):")
    for r, _fr in parsed:
        if r["ige"] in causas:
            log.info("  %s  %s  %s", r["ige"], r["escuela"] or "-", sorted(causas[r["ige"]]))
    resumen = {}
    for cs in causas.values():
        for c in cs:
            resumen[c] = resumen.get(c, 0) + 1
    log.info("Resumen causas: %s", resumen)


if __name__ == "__main__":
    main()

"""Genera el Excel de salida de la simulacion del embudo APD.

Replica el formato de las planillas historicas del usuario
(261220-1801-Ofertas-APD.xlsx): resumen del embudo, secciones
ELEGIBLES y CAIDAS (verificacion manual), orden por situacion de
revista (Prov. antes que Supl.) y ige, un Motivo por caida y
resumen final de causas. La logica del embudo se reutiliza de
simulacion_embudo.py (misma corrida scripted).

Uso: PYTHONPATH=. python zz-no-utilizados/simulacion_excel.py <fecha_fin YYYY-MM-DD>
"""

import logging
import sys
from datetime import datetime

import openpyxl
from openpyxl.styles import Font, PatternFill

FILL_HEADER = PatternFill("solid", fgColor="4472C4")  # azul del encabezado historico
FILL_CAIDA = PatternFill("solid", fgColor="FCE4EC")  # rosa claro de las filas de caidas

sys.path.insert(0, "zz-no-utilizados")

from simulacion_embudo import DIAS, simular  # noqa: E402

DIA_ABREV = {
    "lunes": "LU",
    "martes": "MA",
    "miercoles": "MI",
    "jueves": "JU",
    "viernes": "VI",
    "sabado": "SA",
}

ANCHOS = {"A": 8.0, "B": 12.0, "C": 10.0, "D": 14.0, "E": 42.0, "F": 48.0, "G": 28.0}
log = logging.getLogger("simulacion")


def motivo_de(causas: set[str]) -> str:
    """Un solo Motivo por caida, con precedencia: solape > traslado > ilegible."""
    if "CAUSA_SOLAPE_MISMA_ESCUELA" in causas:
        return "Solape misma escuela"
    if "CAUSA_SOLAPE_DISTINTA" in causas:
        return "Solape escuela distinta"
    if "CAUSA_TRASLADO_MENOR_30" in causas:
        return "Traslado < 30 min"
    return "Horario ilegible"


def horario_txt(row) -> str:
    partes = []
    for dia in DIAS:
        val = (row[dia] or "").strip()
        if val:
            partes.append(f"{DIA_ABREV[dia]} {val}")
    return "; ".join(partes)


def fila_oferta(row, motivo: str = "") -> list:
    srev = "Prov." if row["supl_revista"] == "P" else "Supl."
    return [
        srev,
        row["ige"],
        row["areaincumbencia"] or "",
        (row["escuela"] or "")[-6:],
        (row["domiciliodesempeno"] or "").strip(),
        horario_txt(row),
        motivo,
    ]


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    fecha = sys.argv[1] if len(sys.argv) > 1 else "2026-03-27"
    rows, parsed, elegidos, causas, _ilegibles = simular(fecha)

    rows_by_ige = {r["ige"]: r for r, _fr in parsed}
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None  # openpyxl lo tipa Optional; en un libro nuevo siempre existe
    ws.title = f"Simulacion {fecha}"

    negrita = Font(bold=True)

    ws.append(
        [
            f"Simulación embudo APD — fecha_fin {fecha}, distrito Merlo "
            f"(ofertas simuladas Publicadas)"
        ]
    )
    ws.append(
        [
            f"{len(rows)} ofertas de la fecha x distrito → {len(parsed)} autorizadas → "
            f"{len(elegidos)} elegibles, {len(causas)} caídas · "
            f"orden: situación de revista (alfabético), ige"
        ]
    )
    ws.append([])

    ws.append(["ELEGIBLES"])
    ws.cell(row=ws.max_row, column=1).font = negrita
    ws.append(["S.Rev.", "ige", "Materia", "Escuela", "Domicilio", "Horario", ""])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = FILL_HEADER
    for ige, _esc, _fr in sorted(elegidos, key=lambda e: (rows_by_ige[e[0]]["supl_revista"], e[0])):
        ws.append(fila_oferta(rows_by_ige[ige]))
    ws.append([])

    ws.append(["CAÍDAS (verificación manual)"])
    ws.cell(row=ws.max_row, column=1).font = negrita
    ws.append(["S.Rev.", "ige", "Materia", "Escuela", "Domicilio", "Horario", "Motivo"])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = FILL_HEADER
    motivos: dict[str, int] = {}
    for r, _fr in sorted(parsed, key=lambda p: (p[0]["supl_revista"], p[0]["ige"])):
        if r["ige"] not in causas:
            continue
        txt = motivo_de(causas[r["ige"]])
        ws.append(fila_oferta(r, txt))
        for c in ws[ws.max_row]:
            c.fill = FILL_CAIDA
        motivos[txt] = motivos.get(txt, 0) + 1
    ws.append([])

    ws.append(["Motivo", "", "Cantidad"])
    for motivo in sorted(motivos):
        ws.append([motivo, "", motivos[motivo]])

    for col, ancho in ANCHOS.items():
        ws.column_dimensions[col].width = ancho

    nombre = datetime.now().strftime("%y%m%d-%H%M") + "-Ofertas-APD.xlsx"
    wb.save(nombre)
    log.info("Excel generado: %s (%d elegibles, %d caídas)", nombre, len(elegidos), len(causas))


if __name__ == "__main__":
    main()

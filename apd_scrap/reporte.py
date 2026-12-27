"""Generación del informe PDF del embudo (formato validado por el usuario).

Puerto a producción de zz-no-utilizados/simulacion_pdf.py: mismo diseño
(A4 horizontal, fuente TTF embebida, encabezado azul #4472C4, caídas rosa
#FCE4EC, un Motivo por caída con precedencia). Recibe los resultados del
embudo ya calculados (apd_scrap.embudo.evaluar) — no consulta la BD.
"""

import logging
import os
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from fpdf import FPDF

logger = logging.getLogger("apd_scrap")

FUENTES = [
    "C:/Windows/Fonts/aruni.ttf",
    "C:/Windows/Fonts/ARIALUNI.TTF",
    "C:/Windows/Fonts/arial.ttf",
    # runners Linux (GitHub Actions: apt-get install fonts-dejavu-core)
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
AZUL = (68, 114, 196)
ROSA = (252, 228, 236)
ANCHOS = [14, 20, 16, 24, 58, 60, 49]
# Elegibles: columna extra Postul. (S14); Reemplaza conserva los +15mm
ANCHOS_ELEGIDOS = [14, 20, 16, 24, 50, 52, 49, 22]


class _InformePDF(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font("uni", "", 8)
        self.cell(
            0, 10, f"Página {self.page_no()}/{{nb}} — informe generado automáticamente", align="C"
        )


def _fuente_ttf() -> str:
    for f in FUENTES:
        if Path(f).exists():
            return f
    raise FileNotFoundError("No se encontró una fuente TTF para el PDF")


def _fila_oferta(row: Mapping[str, Any], motivo: str = "") -> tuple:
    srev = "Prov." if row["supl_revista"] == "P" else "Supl."
    reemplazo = ""
    if srev == "Supl.":
        # cabecera ya dice "Reemplaza a": solo el nombre, sin prefijo
        # (el ancho de la columna es apretado)
        reemplazo = (row.get("reemp_apeynom") or "").strip()
    if row.get("_horario_ilegible"):
        # S10: sin horario corregible -> elegible con descripcion en lugar
        # del campo horario (error de carga de la oferta, recurrible).
        horario = "SIN HORARIO (error de carga - recurrible)"
    else:
        horario = "; ".join(
            f"{ab} {str(row[dia]).strip()}"
            for dia, ab in [
                ("lunes", "LU"),
                ("martes", "MA"),
                ("miercoles", "MI"),
                ("jueves", "JU"),
                ("viernes", "VI"),
                ("sabado", "SA"),
            ]
            if row[dia] and str(row[dia]).strip()
        )
    return (
        srev,
        row["ige"],
        row["areaincumbencia"] or "",
        (row["escuela"] or "").strip(),  # codigo completo (pedido 2026-12-24)
        (row["domiciliodesempeno"] or "").strip(),
        horario,
        motivo or reemplazo,
    )


def _tabla(
    pdf: FPDF,
    filas: list[tuple],
    headers: list[str],
    fill: bool,
    anchos: list[int] | None = None,
):
    anchos = anchos or ANCHOS
    pdf.set_font("uni", "B", 8)
    pdf.set_fill_color(*AZUL)
    pdf.set_text_color(255, 255, 255)
    for h, a in zip(headers, anchos):
        pdf.cell(a, 6, h, border=1, fill=True)
    pdf.ln()
    pdf.set_text_color(0, 0, 0)
    for fila in filas:
        if fill:
            pdf.set_fill_color(*ROSA)
        pdf.set_font("uni", "", 8)
        for valor, a in zip(fila, anchos):
            pdf.cell(a, 6, str(valor), border=1, fill=fill)
        pdf.ln()


def texto_ejecucion(env: Mapping[str, str] | None = None) -> str:
    """Describe el modo real y el equipo de la ejecución (pie del informe)."""
    from apd_scrap.version import version_texto

    entorno = os.environ if env is None else env
    evento = entorno.get("GITHUB_EVENT_NAME", "")
    if entorno.get("GITHUB_ACTIONS") == "true":
        if evento == "schedule":
            base = "ejecución automática programada (GitHub Actions)"
        else:
            base = "ejecución manual desde GitHub Actions"
    else:
        import socket

        base = f"ejecución manual local — equipo {socket.gethostname()}"
    return f"{base} — {version_texto()}"


def generar_pdf(
    fecha_label: str,
    distrito: str,
    cand: list[Mapping[str, Any]],
    elegidos: list[tuple[Any, str, dict]],
    causas: dict[Any, set[str]],
    ruta: str,
    publicadas: int | None = None,
    info_elegidos: dict[Any, Any] | None = None,
    motivos_escuela: dict[str, str] | None = None,
) -> str:
    """Genera el informe PDF y devuelve la ruta escrita."""
    rows_by_ige = {r["ige"]: r for r in cand}
    wb_orden = sorted(cand, key=lambda r: (r["supl_revista"], r["ige"]))

    pdf = _InformePDF(orientation="L", unit="mm", format="A4")
    fuente = _fuente_ttf()
    pdf.add_font("uni", "", fuente)
    pdf.add_font("uni", "B", fuente)
    pdf.set_title(f"Ofertas APD {fecha_label}")
    pdf.alias_nb_pages()
    pdf.add_page()

    pdf.set_font("uni", "B", 13)
    pdf.cell(
        0,
        8,
        f"Ofertas APD — {fecha_label}, distrito {distrito} (ofertas Publicadas)",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("uni", "", 10)
    resumen = f"{len(cand)} incumbencias → {len(elegidos)} elegibles, "
    if publicadas is not None:
        resumen = f"{publicadas} Publicadas · {resumen}"
    resumen += f"{len(causas)} caídas · orden: situación de revista (alfabético), ige"
    # S14: frescura de los datos de postulantes del informe
    resumen += f" · datos al {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    pdf.cell(0, 7, resumen, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_font("uni", "B", 11)
    pdf.cell(0, 7, "ELEGIBLES", new_x="LMARGIN", new_y="NEXT")
    from apd_scrap.enriquecimiento import texto_postulantes

    filas_eleg = []
    for ige, _e, _f in sorted(elegidos, key=lambda e: (rows_by_ige[e[0]]["supl_revista"], e[0])):
        fila = list(_fila_oferta(rows_by_ige[ige]))
        celda_post = "?"
        if info_elegidos and ige in info_elegidos:
            celda_post = texto_postulantes(info_elegidos[ige])
        fila.append(celda_post)
        filas_eleg.append(tuple(fila))
    _tabla(
        pdf,
        filas_eleg,
        [
            "S.Rev.",
            "ige",
            "Materia",
            "Escuela",
            "Domicilio",
            "Horario",
            "Reemplaza a",
            "Postul.",
        ],
        fill=False,
        anchos=ANCHOS_ELEGIDOS,
    )
    pdf.ln(4)

    pdf.set_font("uni", "B", 11)
    pdf.cell(0, 7, "CAÍDAS (verificación manual)", new_x="LMARGIN", new_y="NEXT")
    filas_caid = []
    motivos: dict[str, int] = {}
    from apd_scrap.embudo import motivo_de

    for r in wb_orden:
        if r["ige"] not in causas:
            continue
        txt = motivo_de(causas[r["ige"]])
        # T8/S8: motivo propio por escuela (estado 'caida' con justificación).
        if motivos_escuela:
            from apd_scrap.dominio import clave_escuela

            motivo_propio = motivos_escuela.get(clave_escuela((r["escuela"] or "").strip()))
            if motivo_propio:
                txt = f"Escuela excluida: {motivo_propio}"
        motivos[txt] = motivos.get(txt, 0) + 1
        filas_caid.append(_fila_oferta(r, txt))
    _tabla(
        pdf,
        filas_caid,
        ["S.Rev.", "ige", "Materia", "Escuela", "Domicilio", "Horario", "Motivo"],
        fill=True,
    )
    pdf.ln(4)

    pdf.set_font("uni", "B", 10)
    pdf.cell(45, 6, "Motivo", border=1)
    pdf.cell(20, 6, "Cantidad", border=1)
    pdf.ln()
    pdf.set_font("uni", "", 10)
    for motivo in sorted(motivos):
        pdf.cell(45, 6, motivo, border=1)
        pdf.cell(20, 6, str(motivos[motivo]), border=1)
        pdf.ln()
    pdf.ln(3)
    pdf.set_font("uni", "", 8)
    pdf.cell(
        0,
        5,
        f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')} — {texto_ejecucion()}",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.output(ruta)
    logger.info(
        "Informe PDF generado: %s (%d elegibles, %d caídas)", ruta, len(elegidos), len(causas)
    )
    return ruta

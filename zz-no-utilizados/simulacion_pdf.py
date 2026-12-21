"""Genera el informe PDF de la simulacion del embudo APD.

Mismo resultado de simular() que simulacion_excel.py; el PDF es el
informe de entrega al docente (backlog: Entrega de informes al
docente). A4 horizontal, fuente TTF embebida (aruni.ttf / DejaVu)
para soportar acentos y eñe.

Uso: PYTHONPATH=. python zz-no-utilizados/simulacion_pdf.py <fecha_fin YYYY-MM-DD>
"""

import logging
import sys
from datetime import datetime
from pathlib import Path

from fpdf import FPDF

sys.path.insert(0, "zz-no-utilizados")

from simulacion_embudo import simular  # noqa: E402
from simulacion_excel import horario_txt, motivo_de  # noqa: E402

FUENTES = [
    "C:/Windows/Fonts/aruni.ttf",
    "C:/Windows/Fonts/ARIALUNI.TTF",
    "C:/Windows/Fonts/arial.ttf",
]
AZUL = (68, 114, 196)
ROSA = (252, 228, 236)
log = logging.getLogger("simulacion")


class InformePDF(FPDF):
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


def _tabla(ws_rows: list[tuple], headers: list[str], pdf: FPDF, fill_rows: bool):
    pdf.set_font("uni", "B", 8)
    pdf.set_fill_color(*AZUL)
    pdf.set_text_color(255, 255, 255)
    anchos = [14, 20, 16, 18, 58, 60, 34]
    for h, a in zip(headers, anchos):
        pdf.cell(a, 6, h, border=1, fill=True)
    pdf.ln()
    pdf.set_text_color(0, 0, 0)
    for fila in ws_rows:
        if fill_rows:
            pdf.set_fill_color(*ROSA)
        pdf.set_font("uni", "", 8)
        for valor, a in zip(fila, anchos):
            pdf.cell(a, 6, str(valor), border=1, fill=fill_rows)
        pdf.ln()


def generar_pdf(fecha: str, ruta: str):
    rows, parsed, elegidos, causas, _ilegibles = simular(fecha)
    rows_by_ige = {r["ige"]: r for r, _fr in parsed}

    pdf = InformePDF(orientation="L", unit="mm", format="A4")
    pdf.add_font("uni", "", _fuente_ttf())
    pdf.add_font("uni", "B", _fuente_ttf())
    pdf.set_title(f"Simulación embudo APD {fecha}")
    pdf.alias_nb_pages()
    pdf.add_page()

    pdf.set_font("uni", "B", 13)
    pdf.cell(
        0,
        8,
        f"Simulación embudo APD — fecha_fin {fecha}, distrito Merlo (ofertas simuladas Publicadas)",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("uni", "", 10)
    pdf.cell(
        0,
        7,
        f"{len(rows)} ofertas de la fecha x distrito → {len(parsed)} autorizadas → "
        f"{len(elegidos)} elegibles, {len(causas)} caídas · "
        f"orden: situación de revista (alfabético), ige",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    pdf.set_font("uni", "B", 11)
    pdf.cell(0, 7, "ELEGIBLES", new_x="LMARGIN", new_y="NEXT")
    filas_eleg = [
        (
            ("Prov." if rows_by_ige[i]["supl_revista"] == "P" else "Supl."),
            i,
            rows_by_ige[i]["areaincumbencia"] or "",
            (rows_by_ige[i]["escuela"] or "")[-6:],
            (rows_by_ige[i]["domiciliodesempeno"] or "").strip(),
            horario_txt(rows_by_ige[i]),
            "",
        )
        for i, _e, _f in sorted(elegidos, key=lambda e: (rows_by_ige[e[0]]["supl_revista"], e[0]))
    ]
    _tabla(
        filas_eleg,
        ["S.Rev.", "ige", "Materia", "Escuela", "Domicilio", "Horario", ""],
        pdf,
        fill_rows=False,
    )
    pdf.ln(4)

    pdf.set_font("uni", "B", 11)
    pdf.cell(0, 7, "CAÍDAS (verificación manual)", new_x="LMARGIN", new_y="NEXT")
    filas_caid = []
    motivos: dict[str, int] = {}
    for r, _fr in sorted(parsed, key=lambda p: (p[0]["supl_revista"], p[0]["ige"])):
        if r["ige"] not in causas:
            continue
        txt = motivo_de(causas[r["ige"]])
        motivos[txt] = motivos.get(txt, 0) + 1
        filas_caid.append(
            (
                "Prov." if r["supl_revista"] == "P" else "Supl.",
                r["ige"],
                r["areaincumbencia"] or "",
                (r["escuela"] or "")[-6:],
                (r["domiciliodesempeno"] or "").strip(),
                horario_txt(r),
                txt,
            )
        )
    _tabla(
        filas_caid,
        ["S.Rev.", "ige", "Materia", "Escuela", "Domicilio", "Horario", "Motivo"],
        pdf,
        fill_rows=True,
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
        f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')} — "
        f"corrida determinista, solo por orden del usuario",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.output(ruta)
    log.info("PDF generado: %s (%d elegibles, %d caídas)", ruta, len(elegidos), len(causas))


def main():
    logging.getLogger("fontTools").setLevel(logging.ERROR)  # silencia el log de subset de la fuente
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        from dotenv import load_dotenv

        load_dotenv()  # raiz del proyecto: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID
    except ImportError:
        pass
    args = sys.argv[1:]
    enviar = "--enviar" in args
    args = [a for a in args if a != "--enviar"]
    fecha = args[0] if args else "2026-03-27"
    rows, parsed, elegidos, causas, _ = simular(fecha)
    nombre = datetime.now().strftime("%y%m%d-%H%M") + "-Ofertas-APD.pdf"
    generar_pdf(fecha, nombre)
    if enviar:
        import os

        from apd_scrap.utils.telegram import construir_caption, send_document

        chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        if not chat_id:
            log.error("TELEGRAM_CHAT_ID ausente: no se envía por Telegram")
            return
        caption = construir_caption(
            fecha, "Merlo", len(parsed), len(elegidos), len(causas), len(parsed)
        )
        send_document(nombre, int(chat_id), caption)


if __name__ == "__main__":
    main()

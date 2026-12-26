"""Generador del informe de configuración al docente (Bloque 2, T1).

Spec S1 de odd/tasks/bloque2-telegram.md (fuente:
docs/BACKLOG_INFORME_CONFIGURACION.md): un ÚNICO generador de mensaje
usado tanto por la CLI --informar-config como por el comando del bot
/config. Privacidad: sin CUIL ni chat_id.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from apd_scrap.docentes import Docente


def _horarios_ocupados_texto(horarios: Any) -> list[str]:
    """Formatea horarios_ocupados en los 3 formatos válidos.

    - legacy dict {lunes: "08:00-12:00"} (sin escuela);
    - lista de bloques [{dia, horario, escuela?}...];
    - dict extendido v2 {lunes: [{desde, hasta, escuela?, materia?}...]}.
    Devuelve líneas 'lunes 08:00-12:00 (esc. X)' ordenadas por día.
    """
    if not horarios:
        return []
    lineas: list[str] = []
    if isinstance(horarios, dict):
        for dia, valor in horarios.items():
            if isinstance(valor, str):
                lineas.append(f"{dia} {valor}")
            elif isinstance(valor, list):
                for bloque in valor:
                    if not isinstance(bloque, dict):
                        continue
                    franja = (
                        f"{bloque.get('desde')}-{bloque.get('hasta')}"
                        if bloque.get("desde") and bloque.get("hasta")
                        else str(bloque.get("horario") or "")
                    )
                    if not franja:
                        continue
                    escuela = bloque.get("escuela") or bloque.get("escuela_actual")
                    materia = bloque.get("materia")
                    extra = f" ({materia})" if materia else ""
                    if escuela:
                        lineas.append(f"{dia} {franja} esc. {escuela}{extra}")
                    else:
                        lineas.append(f"{dia} {franja}{extra}")
    elif isinstance(horarios, list):
        for bloque in horarios:
            if not isinstance(bloque, dict):
                continue
            dia = bloque.get("dia") or ""
            franja = bloque.get("horario") or ""
            escuela = bloque.get("escuela")
            if dia and franja:
                linea = f"{dia} {franja}"
                if escuela:
                    linea += f" esc. {escuela}"
                lineas.append(linea)
    return lineas


def _id_docente(docente: Docente) -> str | None:
    """Id del docente: prefijo numérico del archivo YAML (3-soliz... -> 3)."""
    archivo = docente.archivo or ""
    prefijo = Path(archivo).stem.split("-", 1)[0] if archivo else ""
    return prefijo if prefijo.isdigit() else None


def mensaje_configuracion(
    docente: Docente,
    filas_oblea: list[dict[str, Any]] | None = None,
    anio_oblea: str = "2026",
    traslados_activos: bool = False,
    ahora: datetime | None = None,
) -> str:
    """Mensaje de configuración del docente (privacidad: sin CUIL/chat_id).

    filas_oblea: filas del artefacto JSON de la oblea (si existe) para el
    conteo de asignaturas autorizadas.
    """
    ahora = ahora or datetime.now()
    id_docente = _id_docente(docente)
    encabezado = "Tu configuración en el sistema"
    if id_docente:
        encabezado += f" — docente id {id_docente}"
    lineas: list[str] = [
        f"{encabezado} (generada: {ahora.strftime('%Y-%m-%d %H:%M')})",
        f"• Distritos: {', '.join(d for d in docente.distritos) or '—'}",
    ]
    if filas_oblea:
        asignaturas = sorted({(f.get("cargoarea") or "") for f in filas_oblea} - {""})
        lineas.append(f"• Asignaturas autorizadas (oblea {anio_oblea}): {len(asignaturas)}")
    else:
        lineas.append("• Asignaturas autorizadas (oblea): oblea no cargada")

    if docente.materias_modo == "excluir" and docente.materias:
        lineas.append(f"• Materias excluidas: {', '.join(docente.materias)}")
    elif docente.materias:
        modo = "incluir" if docente.materias_modo == "incluir" else docente.materias_modo
        lineas.append(f"• Materias ({modo}): {', '.join(docente.materias)}")
    else:
        lineas.append("• Materias: todas")

    # Escuelas con estado (ternario, espejo de distritos): 'caida' se
    # informa siempre en caídas; 'excluida' es como si no existiera.
    escuelas = docente.escuelas_excluidas or []
    if escuelas:
        lineas.append("• Escuelas con estado:")
        for e in escuelas:
            detalle = f"{e['codigo']} ({e['estado']}"
            if e.get("motivo"):
                detalle += f" — {e['motivo']}"
            lineas.append(f"    {detalle})")
    else:
        lineas.append("• Escuelas excluidas: —")

    ocupados = _horarios_ocupados_texto(docente.horarios_ocupados)
    if ocupados:
        lineas.append("• Horarios ocupados:")
        lineas.extend(f"    {linea}" for linea in ocupados)
    else:
        lineas.append("• Horarios ocupados: —")

    reglas = ["traslado mínimo entre escuelas: 30 min"]
    if traslados_activos:
        reglas.append("traslados por distancia (haversine): activos")
    else:
        reglas.append("traslados por distancia: desactivados (solo solapes)")
    lineas.append("• Otras reglas: " + "; ".join(reglas))
    lineas.append("")
    lineas.append(
        "¿Algo incorrecto? Los datos de oblea se reclaman en la plataforma; exclusiones y horarios se ajustan con tu referente."
    )
    return "\n".join(lineas)

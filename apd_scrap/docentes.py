"""Loader de docentes/*.yaml (multi-docente).

Un archivo YAML por docente (opción A del análisis docs/ANALISIS_MULTIDOCENTE.md):

    # docentes/izaguirre.yaml
    nombre: "Jorge Izaguirre"
    chat_id: 942975546
    distritos: ["MERLO"]        # 1 a 3; unidad de búsqueda única del docente
    materias: []                # vacío = todas; códigos de incumbencia
    activo: true                # default true
    # campos reservados para fases futuras (aceptados, aún sin efecto):
    horarios_ocupados: {}
    domicilio: {}
    puntajes: {}                # con vigencia por ciclo lectivo

El token del bot es único (.env); los chat_id no son secretos. Un YAML
inválido levanta ValueError (config rota = mejor fallar al arrancar).
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

logger = logging.getLogger(__name__)

MAX_DISTRITOS = 3
CAMPOS_OBLIGATORIOS = ("nombre", "distritos")


@dataclass
class Docente:
    """Perfil de un docente (docentes/*.yaml)."""

    nombre: str
    distritos: list[str]
    chat_id: Optional[int] = None  # None/ausente: usa TELEGRAM_CHAT_ID del entorno (docente único)
    materias: list[str] = field(default_factory=list)
    activo: bool = True
    # horarios_ocupados: dos formatos válidos —
    #   dict legacy {lunes: "08:00-12:00"} (escuela = escuela_actual) o
    #   lista de bloques [{dia: LUN, horario: "08:30-12:30", escuela: MS0005}, ...]
    horarios_ocupados: Any = field(default_factory=dict)
    domicilio: dict[str, Any] = field(default_factory=dict)
    puntajes: dict[str, Any] = field(default_factory=dict)
    escuela_actual: Optional[str] = None
    archivo: Optional[str] = None


def _validar(datos: Any, archivo: str) -> Docente:
    if not isinstance(datos, dict):
        raise ValueError(f"{archivo}: el YAML no es un mapa de propiedades")
    faltantes = [c for c in CAMPOS_OBLIGATORIOS if datos.get(c) in (None, "")]
    if faltantes:
        raise ValueError(f"{archivo}: faltan campos obligatorios: {', '.join(faltantes)}")

    chat_id = datos.get("chat_id")
    if chat_id not in (None, ""):
        if not isinstance(chat_id, int) or isinstance(chat_id, bool):
            # acepta str numérico, rechaza cualquier otra cosa
            if isinstance(chat_id, str):
                try:
                    chat_id = int(chat_id)
                except ValueError:
                    raise ValueError(
                        f"{archivo}: chat_id inválido ({datos['chat_id']!r})"
                    ) from None
            else:
                raise ValueError(f"{archivo}: chat_id inválido ({datos['chat_id']!r})")
    else:
        chat_id = None

    distritos = datos["distritos"]
    if not isinstance(distritos, list) or not (1 <= len(distritos) <= MAX_DISTRITOS):
        raise ValueError(
            f"{archivo}: distritos debe ser una lista de 1 a {MAX_DISTRITOS} distritos"
        )
    if not all(isinstance(d, str) and d.strip() for d in distritos):
        raise ValueError(f"{archivo}: distritos contiene elementos no válidos")

    materias = datos.get("materias") or []
    if not isinstance(materias, list) or not all(isinstance(m, str) for m in materias):
        raise ValueError(f"{archivo}: materias debe ser una lista de códigos")

    horarios_ocupados = datos.get("horarios_ocupados") or {}
    if isinstance(horarios_ocupados, list):
        for bloque in horarios_ocupados:
            if not isinstance(bloque, dict) or not bloque.get("dia") or not bloque.get("horario"):
                raise ValueError(
                    f"{archivo}: bloque de horarios_ocupados requiere 'dia' y 'horario'"
                )

    return Docente(
        nombre=str(datos["nombre"]),
        chat_id=chat_id,
        distritos=[d.strip().upper() for d in distritos],
        materias=list(materias),
        activo=bool(datos.get("activo", True)),
        horarios_ocupados=horarios_ocupados,
        domicilio=datos.get("domicilio") or {},
        puntajes=datos.get("puntajes") or {},
        escuela_actual=(datos.get("escuela_actual") or None),
        archivo=archivo,
    )


def cargar_docentes(directorio: str | Path = "docentes") -> list[Docente]:
    """Carga y valida todos los docentes activos de docentes/*.yaml.

    Sin directorio o sin YAMLs devuelve una lista vacía (modo single-docente
    heredado). Los docentes con activo: false no se incluyen. Orden por
    nombre de archivo para resultados deterministas.
    """
    raiz = Path(directorio)
    if not raiz.is_dir():
        return []

    docentes: list[Docente] = []
    for ruta in sorted(raiz.glob("*.yaml")):
        try:
            datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
            docente = _validar(datos, ruta.name)
        except (ValueError, yaml.YAMLError) as e:
            raise ValueError(f"Error leyendo {ruta}: {e}") from None
        if docente.activo:
            docentes.append(docente)
        else:
            logger.info("Docente inactivo omitido: %s", ruta.name)
    return docentes

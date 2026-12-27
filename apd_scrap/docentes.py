"""Loader de docentes/*.yaml (multi-docente).

Un archivo YAML por docente (opción A del análisis docs/ANALISIS_MULTIDOCENTE.md):

    # docentes/izaguirre.yaml
    nombre: "Jorge Izaguirre"
    chat_id: 942975546
    distritos: ["MERLO"]        # 1 a 3; unidad de búsqueda única del docente
    materias: []                # vacío = todas; códigos de incumbencia
    escuelas_excluidas: []      # códigos (MS0002 o 0071MS0002); solo restringe
    activo: true                # default true
    # campos reservados para fases futuras (aceptados, aún sin efecto):
    horarios_ocupados: {}
    domicilio: {}
    puntajes: {}                # con vigencia por ciclo lectivo

El token del bot es único (.env); los chat_id no son secretos. Un YAML
inválido levanta ValueError (config rota = mejor fallar al arrancar).
"""

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import yaml

logger = logging.getLogger(__name__)

MAX_DISTRITOS = 3
CAMPOS_OBLIGATORIOS = ("nombre", "distritos")
MATERIAS_MODO_VALIDOS = ("incluir", "excluir")
ESTADOS_ESCUELA = ("caida", "excluida")
RANGOS_MODO_VALIDOS = ("incluir", "excluir")
_FECHA_CON_ANIO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FECHA_SIN_ANIO = re.compile(r"^\d{2}-\d{2}$")


@dataclass
class Docente:
    """Perfil de un docente (docentes/*.yaml)."""

    nombre: str
    distritos: list[str]  # solo los activos (unidad de búsqueda)
    chat_id: Optional[int] = (
        None  # None/ausente: usa TELEGRAM_CHAT_ID del entorno (docente único); 0 = pendiente de alta en el bot
    )
    materias: list[str] = field(default_factory=list)
    materias_modo: str = "incluir"  # incluir (whitelist) | excluir (blacklist)
    # Escuelas con estado por elección del docente (no dato de la oblea).
    # Formato normalizado: [{codigo, estado: caida|excluida, motivo?}].
    # String legacy en el YAML = estado 'caida' (se informa en caídas).
    # Solo restringe, nunca amplía; comparación por clave del embudo.
    escuelas_excluidas: list[dict[str, Any]] = field(default_factory=list)
    # Ventanas de vigencia: [{modo: incluir|excluir, desde, hasta}], fechas
    # YYYY-MM-DD (ese ciclo) o MM-DD (recurrente). Vacío = todo el año.
    rangos: list[dict[str, Any]] = field(default_factory=list)
    activo: bool = True
    # horarios_ocupados: tres formatos válidos —
    #   dict legacy {lunes: "08:00-12:00"} (escuela = escuela_actual) o
    #   lista de bloques [{dia: LUN, horario: "08:30-12:30", escuela: MS0005}, ...] o
    #   dict extendido v2 {lunes: [{desde, hasta, escuela, materia}, ...], ...}
    horarios_ocupados: Any = field(default_factory=dict)
    domicilio: dict[str, Any] = field(default_factory=dict)
    puntajes: dict[str, Any] = field(default_factory=dict)
    escuela_actual: Optional[str] = None
    cuil: Optional[str] = None  # id del docente; NUNCA loguear
    distrito_residencia: Optional[str] = (
        None  # distrito de residencia; si coincide con el de la oferta, +5 (T7.2)
    )
    prioridad: int = 0  # 1 = más importante; a mayor número, menor (0 = sin prioridad)
    distritos_declarados: list[dict[str, Any]] = field(default_factory=list)
    archivo: Optional[str] = None

    def vigente_en(self, fecha: date | datetime) -> bool:
        """True si la fecha cae dentro de la vigencia del docente (S2)."""
        return vigente_en(self.rangos, fecha)


def _parse_fecha_rango(valor: Any, archivo: str) -> tuple[str, Any]:
    """Valida una fecha de rango y devuelve (tipo, valor parseado)."""
    if not isinstance(valor, str):
        raise ValueError(f"{archivo}: rangos: fecha con formato inválido ({valor!r})")
    if _FECHA_CON_ANIO.match(valor):
        try:
            return "anio", date.fromisoformat(valor)
        except ValueError:
            raise ValueError(f"{archivo}: rangos: fecha inexistente ({valor!r})") from None
    if _FECHA_SIN_ANIO.match(valor):
        # año bisiesto de referencia: acepta 02-29 recurrente
        try:
            datetime.strptime(f"2024-{valor}", "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"{archivo}: rangos: fecha inexistente ({valor!r})") from None
        return "sin_anio", valor
    raise ValueError(
        f"{archivo}: rangos: fecha con formato inválido ({valor!r}); "
        "usar YYYY-MM-DD o MM-DD"
    )


def _validar_rangos(rangos_crudo: Any, archivo: str) -> list[dict[str, Any]]:
    """Valida el campo opcional `rangos` del docente (S1)."""
    if rangos_crudo is None:
        return []
    if not isinstance(rangos_crudo, list):
        raise ValueError(
            f"{archivo}: rangos debe ser una lista de objetos {{modo, desde, hasta}}"
        )
    normalizados: list[dict[str, Any]] = []
    for item in rangos_crudo:
        if not isinstance(item, dict):
            raise ValueError(
                f"{archivo}: rangos debe ser una lista de objetos {{modo, desde, hasta}}"
            )
        faltantes = [c for c in ("modo", "desde", "hasta") if item.get(c) in (None, "")]
        if faltantes:
            raise ValueError(
                f"{archivo}: rango de rangos requiere {', '.join(faltantes)}"
            )
        modo = item["modo"]
        if modo not in RANGOS_MODO_VALIDOS:
            raise ValueError(
                f"{archivo}: rangos: modo inválido ({modo!r}); valores: incluir | excluir"
            )
        tipo_desde, _ = _parse_fecha_rango(item["desde"], archivo)
        tipo_hasta, _ = _parse_fecha_rango(item["hasta"], archivo)
        if tipo_desde != tipo_hasta:
            raise ValueError(
                f"{archivo}: rangos: desde y hasta deben usar el mismo formato de fecha"
            )
        normalizados.append(
            {"modo": modo, "desde": item["desde"], "hasta": item["hasta"]}
        )
    return normalizados


def _aplica_rango(rango: dict[str, Any], fecha: date) -> bool:
    """True si la fecha cae dentro del rango (ambos extremos inclusive)."""
    desde = str(rango["desde"])
    hasta = str(rango["hasta"])
    if len(desde) == 10:
        d0 = date.fromisoformat(desde)
        d1 = date.fromisoformat(hasta)
        if d0 <= d1:
            return d0 <= fecha <= d1
        # envuelve fin de año (comparación con año): anclado al año de desde
        try:
            fin = date(d0.year + 1, d1.month, d1.day)
        except ValueError:  # 29/02 en año siguiente no bisiesto
            fin = date(d0.year + 1, d1.month, 28)
        return d0 <= fecha <= fin
    md = (fecha.month, fecha.day)
    m0 = (int(desde[:2]), int(desde[3:]))
    m1 = (int(hasta[:2]), int(hasta[3:]))
    if m0 <= m1:
        return m0 <= md <= m1
    # envuelve fin de año (recurrente): ej. 12-16 -> 02-09
    return md >= m0 or md <= m1


def vigente_en(rangos: Any, fecha: date | datetime) -> bool:
    """Semántica de vigencia S2 para una fecha (ambos extremos inclusive).

    - Sin rangos o lista vacía: siempre vigente.
    - Con al menos un `incluir`: ventana activa = unión de los `incluir`.
    - Sin `incluir`: base todo el año.
    - Los `excluir` restan de la ventana; en solape gana `excluir`.
    """
    if not rangos:
        return True
    if isinstance(fecha, datetime):
        fecha = fecha.date()
    incluir = [r for r in rangos if r.get("modo") == "incluir"]
    excluir = [r for r in rangos if r.get("modo") == "excluir"]
    activo = any(_aplica_rango(r, fecha) for r in incluir) if incluir else True
    if activo and any(_aplica_rango(r, fecha) for r in excluir):
        activo = False
    return activo


def slug_docente(nombre: str) -> str:
    """Slug ascii de un nombre de docente (compartido por pipeline y CLI)."""
    normalizado = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", normalizado).strip("-").lower() or "docente"


def ruta_oblea_docente(nombre: str, anio: str, base: str | Path = "docentes/obleas") -> Path:
    """Ruta del artefacto de oblea del docente: {base}/{slug}-{anio}.json."""
    return Path(base) / f"{slug_docente(nombre)}-{anio}.json"


def _validar_distritos(entradas: list[Any], archivo: str) -> list[dict[str, Any]]:
    """Valida distritos v2 (objetos {codigo, activo}) o legacy (strings)."""
    declarados: list[dict[str, Any]] = []
    for entrada in entradas:
        if isinstance(entrada, str):
            if not entrada.strip():
                raise ValueError(f"{archivo}: distritos contiene elementos no válidos")
            declarados.append({"codigo": entrada.strip().upper(), "activo": True})
        elif isinstance(entrada, dict):
            if not entrada.get("codigo"):
                raise ValueError(f"{archivo}: cada distrito requiere 'codigo'")
            if "activo" not in entrada:
                raise ValueError(
                    f"{archivo}: el distrito {entrada['codigo']!r} requiere 'activo' (true/false)"
                )
            declarados.append(
                {
                    "codigo": str(entrada["codigo"]).strip().upper(),
                    "activo": bool(entrada["activo"]),
                }
            )
        else:
            raise ValueError(f"{archivo}: distritos contiene elementos no válidos")
    return declarados


def _validar_horarios_dict(horarios: dict[str, Any], archivo: str) -> None:
    """Valida el formato extendido v2: {dia: [{desde, hasta, ...}, ...]}."""
    for franjas in horarios.values():
        if not isinstance(franjas, list):
            continue  # formato legacy {lunes: "08:00-12:00"}
        for franja in franjas:
            if isinstance(franja, dict) and (not franja.get("desde") or not franja.get("hasta")):
                raise ValueError(
                    f"{archivo}: franja de horarios_ocupados requiere 'desde' y 'hasta'"
                )


def _validar(datos: Any, archivo: str) -> Docente:
    if not isinstance(datos, dict):
        raise ValueError(f"{archivo}: el YAML no es un mapa de propiedades")
    faltantes = [c for c in CAMPOS_OBLIGATORIOS if datos.get(c) in (None, "")]
    if faltantes:
        raise ValueError(f"{archivo}: faltan campos obligatorios: {', '.join(faltantes)}")

    chat_id = datos.get("chat_id")
    if chat_id in (0, "0"):
        # pendiente de alta en el bot: no es error, se trata como ausente
        chat_id = None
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

    distritos_crudo = datos["distritos"]
    if not isinstance(distritos_crudo, list) or not (1 <= len(distritos_crudo) <= MAX_DISTRITOS):
        raise ValueError(
            f"{archivo}: distritos debe ser una lista de 1 a {MAX_DISTRITOS} distritos"
        )

    declarados = _validar_distritos(distritos_crudo, archivo)
    distritos = [d["codigo"] for d in declarados if d["activo"]]
    if not distritos:
        raise ValueError(
            f"{archivo}: sin distritos activos (todos los declarados tienen activo: false)"
        )

    materias = datos.get("materias") or []
    if not isinstance(materias, list) or not all(isinstance(m, str) for m in materias):
        raise ValueError(f"{archivo}: materias debe ser una lista de códigos")

    if "materias_modo" not in datos:
        # Legacy Fase 1: materias vacias = todas (equivale a excluir-vacio);
        # con lista = whitelist de interes (incluir).
        materias_modo = "incluir" if materias else "excluir"
    else:
        materias_modo = datos["materias_modo"]
    if materias_modo not in MATERIAS_MODO_VALIDOS:
        raise ValueError(
            f"{archivo}: materias_modo inválido ({materias_modo!r}); valores: incluir | excluir"
        )
    # Regla del docente sin materias autorizadas (7ª ronda): solo aplica
    # con materias_modo EXPLÍCITO — el legacy sin la clave con materias
    # vacías significa "todas" (retrocompatibilidad Fase 1).
    if "materias_modo" in datos and materias_modo == "incluir" and not materias:
        raise ValueError(
            f"{archivo}: modo 'incluir' sin materias autorizadas: estado de "
            "docente inválido (no hay nada contra lo que comparar). Cargar "
            "sus materias o usar materias_modo: excluir"
        )

    horarios_ocupados = datos.get("horarios_ocupados") or {}
    if isinstance(horarios_ocupados, list):
        for bloque in horarios_ocupados:
            if not isinstance(bloque, dict) or not bloque.get("dia") or not bloque.get("horario"):
                raise ValueError(
                    f"{archivo}: bloque de horarios_ocupados requiere 'dia' y 'horario'"
                )
    elif isinstance(horarios_ocupados, dict):
        _validar_horarios_dict(horarios_ocupados, archivo)

    cuil = datos.get("cuil") or None
    if cuil is not None:
        cuil = str(cuil).strip() or None

    prioridad = datos.get("prioridad") or 0
    if not isinstance(prioridad, int) or isinstance(prioridad, bool):
        raise ValueError(f"{archivo}: prioridad debe ser un entero")

    escuelas_excluidas = datos.get("escuelas_excluidas") or []
    if not isinstance(escuelas_excluidas, list):
        raise ValueError(
            f"{archivo}: escuelas_excluidas debe ser una lista de códigos "
            "(string) u objetos {codigo, estado, motivo}"
        )
    normalizadas: list[dict[str, Any]] = []
    for item in escuelas_excluidas:
        if isinstance(item, str):
            if not item.strip():
                raise ValueError(f"{archivo}: escuelas_excluidas no admite códigos vacíos")
            normalizadas.append({"codigo": item.strip().upper(), "estado": "caida", "motivo": None})
        elif isinstance(item, dict):
            codigo = str(item.get("codigo") or "").strip().upper()
            if not codigo:
                raise ValueError(f"{archivo}: escuela con estado requiere 'codigo'")
            estado = item.get("estado") or "caida"
            if estado not in ESTADOS_ESCUELA:
                raise ValueError(
                    f"{archivo}: estado de escuela inválido ({estado!r}); valores: caida | excluida"
                )
            motivo = item.get("motivo")
            motivo = str(motivo).strip() if motivo else None
            normalizadas.append({"codigo": codigo, "estado": estado, "motivo": motivo})
        else:
            raise ValueError(
                f"{archivo}: escuelas_excluidas acepta strings u objetos {{codigo, estado, motivo}}"
            )
    codigos = [e["codigo"] for e in normalizadas]
    if len(set(codigos)) != len(codigos):
        raise ValueError(f"{archivo}: escuelas_excluidas contiene códigos duplicados")
    escuelas_excluidas = normalizadas
    rangos = _validar_rangos(datos.get("rangos"), archivo)

    return Docente(
        nombre=str(datos["nombre"]),
        chat_id=chat_id,
        distritos=distritos,
        distritos_declarados=declarados,
        materias=list(materias),
        materias_modo=materias_modo,
        escuelas_excluidas=escuelas_excluidas,
        rangos=rangos,
        activo=bool(datos.get("activo", True)),
        horarios_ocupados=horarios_ocupados,
        domicilio=datos.get("domicilio") or {},
        puntajes=datos.get("puntajes") or {},
        escuela_actual=(datos.get("escuela_actual") or None),
        cuil=cuil,
        distrito_residencia=(
            str(datos["distrito_residencia"]).strip().upper()
            if datos.get("distrito_residencia")
            else None
        ),
        prioridad=prioridad,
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
    # Orden de informes: prioridad ascendente (1 = más importante); los
    # docentes sin prioridad (0) van al final, por orden alfabético del
    # archivo (determinista).
    docentes.sort(
        key=lambda d: (
            d.prioridad if d.prioridad > 0 else float("inf"),
            d.archivo or "",
        )
    )
    return docentes

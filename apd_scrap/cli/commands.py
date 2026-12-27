"""
Interfaz de línea de comandos para APD-Scrap.

Este módulo proporciona la funcionalidad de CLI para el scraper,
incluyendo el parser de argumentos y la validación de entrada.
"""

import argparse
from typing import NamedTuple, Optional


class CLIArgs(NamedTuple):
    """
    Tupla nombrada para los argumentos de línea de comandos.

    Attributes:
        distrito: Nombre del distrito a consultar
        export_excel: Si se debe exportar a formato Excel
        export_format: Formato de exportación (ofertas, postulantes, both)
        output_file: Ruta personalizada para archivo de salida
        lectura: Modo lectura stateless (sin persistencia en BD ni JSON)
        enviar: Enviar el informe por Telegram (usa con --lectura)
    """

    distrito: str
    export_excel: bool = False
    export_format: str = "ofertas"
    output_file: Optional[str] = None
    lectura: bool = False
    enviar: bool = False
    docentes: Optional[str] = None
    incremental: bool = False
    detectar_cambios: bool = False
    backup: bool = False
    informar_config: Optional[str] = None
    docente: Optional[str] = None
    escuchar: Optional[str] = None


def create_parser() -> argparse.ArgumentParser:
    """
    Crea el parser de argumentos de línea de comandos para APD-Scrap.

    Esta función configura y devuelve un ArgumentParser que permite
    especificar el distrito desde la línea de comandos. El distrito
    puede especificarse usando --distrito o -d.

    Returns:
        argparse.ArgumentParser: Parser configurado con argumentos
        de APD-Scrap

    Example:
        >>> parser = create_parser()
        >>> args = parser.parse_args(['--distrito', 'merlo'])
        >>> args.distrito
        'merlo'

        >>> # Usando el alias corto
        >>> args = parser.parse_args(['-d', 'moreno'])
        >>> args.distrito
        'moreno'

        >>> # Sin argumentos (usa default)
        >>> args = parser.parse_args([])
        >>> args.distrito
        'merlo'
    """
    parser = argparse.ArgumentParser(
        prog="APD-Scrap",
        description="Scraper de ofertas educativas del sistema APD del gobierno argentino.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Descargar ofertas de Merlo (distrito por defecto)
  python main.py

  # Descargar ofertas de un distrito específico
  python main.py --distrito moreno

  # Usar el alias corto
  python main.py -d moron

  # Ver ayuda
  python main.py --help

Distritos disponibles:
  merlo, moreno, moron, ituzaingo, matanza, etc.

Para más información, visite: https://github.com/joriza/apd-scrap
        """,
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"APD-Scrap {__import__('apd_scrap').__version__}",
        help="Mostrar la versión del proyecto y salir",
    )

    parser.add_argument(
        "--distrito",
        "-d",
        type=str,
        default="merlo",
        metavar="DISTRITO",
        help=(
            "Nombre del distrito para descargar ofertas educativas. "
            "El distrito se convertirá a mayúsculas internamente. "
            "(default: %(default)s)"
        ),
    )

    # Argumentos para exportación a Excel
    parser.add_argument(
        "--export-excel",
        action="store_true",
        help="Exportar datos a formato Excel después de descargar",
    )

    parser.add_argument(
        "--export-format",
        choices=["ofertas", "postulantes", "both"],
        default="ofertas",
        help=(
            "Qué datos exportar a Excel. "
            "ofertas: solo tabla de ofertas, "
            "postulantes: solo tabla de postulantes, "
            "both: ambas tablas en un archivo Excel "
            "(default: %(default)s)"
        ),
    )

    parser.add_argument(
        "--output-file",
        type=str,
        metavar="RUTA",
        help=(
            "Ruta personalizada para archivo Excel de salida. "
            "Si no se especifica, se genera un nombre automático "
            "con timestamp en el directorio actual"
        ),
    )

    # Modo lectura stateless (--lectura) y envío por Telegram (--enviar)
    parser.add_argument(
        "--lectura",
        action="store_true",
        help=(
            "Modo lectura stateless: trae solo ofertas Publicadas de la API, "
            "ejecuta el embudo en memoria y genera el informe PDF; "
            "NO persiste nada en la base de datos ni JSON"
        ),
    )

    parser.add_argument(
        "--enviar",
        action="store_true",
        help=(
            "Enviar el informe por Telegram "
            "(requiere TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID; usa con --lectura o --docentes)"
        ),
    )

    # Ingesta incremental (--incremental): solo ofertas con ige nuevo
    parser.add_argument(
        "--incremental",
        action="store_true",
        help=(
            "Ingesta incremental: trae solo ofertas con ige mayor al máximo "
            "guardado en la base de datos (ejecución regular eficiente)"
        ),
    )

    # Detección de cambios de estado (--detectar-cambios)
    parser.add_argument(
        "--detectar-cambios",
        action="store_true",
        help=(
            "Refresca todas las ofertas del distrito y escribe en "
            "pendientes_cambio_estado.txt los IGE cuyo estado cambió, "
            "para actualizar sus postulantes con actualizar_postulantes.py"
        ),
    )

    # Modo multi-docente (--docentes [DIR])
    parser.add_argument(
        "--docentes",
        nargs="?",
        const="docentes",
        default=None,
        metavar="DIR",
        help=(
            "Modo lectura multi-docente: lee docentes/*.yaml (o el DIR dado), "
            "ingesta una vez por distrito de la unión y envía un informe por "
            "docente a su chat_id. Usar con --lectura --enviar"
        ),
    )

    # Backup SQL comprimido (--backup)
    parser.add_argument(
        "--backup",
        action="store_true",
        help=(
            "Genera un backup SQL comprimido de la base de datos en "
            "backups/ (ignorado por Git) y finaliza"
        ),
    )

    # Informe de configuración al docente (--informar-config [DIR]) (Bloque 2, T2)
    parser.add_argument(
        "--informar-config",
        nargs="?",
        const="docentes",
        default=None,
        metavar="DIR_DOCENTES",
        help=(
            "Envía a cada docente (docentes/*.yaml o el DIR dado) su mensaje "
            "de configuración por Telegram. Con --docente NOMBRE envía solo a "
            "ese docente. Los docentes sin alta en el bot (chat_id ausente o "
            "0) se omiten con warning (no son fallo)"
        ),
    )

    parser.add_argument(
        "--docente",
        type=str,
        default=None,
        metavar="NOMBRE",
        help=(
            "Selecciona un docente por nombre (exacto, sin distinguir "
            "mayúsculas, o slug). Usar con --informar-config para evitar "
            "envíos accidentales a los demás"
        ),
    )

    # Listener long polling de Telegram (--escuchar [DIR]) (Bloque 2, T3)
    parser.add_argument(
        "--escuchar",
        nargs="?",
        const="docentes",
        default=None,
        metavar="DIR_DOCENTES",
        help=(
            "Modo bot: corre en primer plano el listener long polling de "
            "Telegram y responde /config y /help a los docentes con alta "
            "(whitelist por chat_id de docentes/*.yaml o el DIR dado). "
            "Requiere TELEGRAM_BOT_TOKEN"
        ),
    )

    return parser


def parse_args(args: Optional[list[str]] = None) -> CLIArgs:
    """
    Parsea los argumentos de línea de comandos y los valida.

    Esta función crea el parser, parsea los argumentos y valida
    que el distrito no esté vacío.

    Args:
        args: Lista de argumentos a parsear. Si None, usa sys.argv[1:].
            Útil para testing.

    Returns:
        CLIArgs: Tupla nombrada con los argumentos parseados

    Raises:
        ValueError: Si el distrito está vacío después de parsear

    Example:
        >>> # Parsear argumentos reales
        >>> args = parse_args(['--distrito', 'merlo'])
        >>> args.distrito
        'merlo'

        >>> # Parsear sin argumentos
        >>> args = parse_args([])
        >>> args.distrito
        'merlo'

        >>> # Para testing (evita sys.argv)
        >>> args = parse_args(['-d', 'moreno'])
        >>> args.distrito
        'moreno'
    """
    parser = create_parser()
    parsed_args = parser.parse_args(args)

    # Validar que el distrito no esté vacío
    if not parsed_args.distrito or not parsed_args.distrito.strip():
        parser.error("El distrito no puede estar vacío")

    # --enviar solo tiene sentido en los modos con informe
    if parsed_args.enviar and not (parsed_args.lectura or parsed_args.docentes is not None):
        parser.error("--enviar requiere --lectura o --docentes")

    # Validar parámetros de exportación
    if parsed_args.export_excel:
        if parsed_args.export_format not in ["ofertas", "postulantes", "both"]:
            parser.error(
                "Formato de exportación inválido. Debe ser 'ofertas', 'postulantes' o 'both'"
            )

        if parsed_args.output_file and not parsed_args.output_file.lower().endswith(".xlsx"):
            parser.error("El archivo de salida debe tener extensión .xlsx")

    return CLIArgs(
        distrito=parsed_args.distrito.strip(),
        export_excel=parsed_args.export_excel,
        export_format=parsed_args.export_format,
        output_file=parsed_args.output_file,
        lectura=parsed_args.lectura,
        enviar=parsed_args.enviar,
        docentes=parsed_args.docentes,
        incremental=parsed_args.incremental,
        detectar_cambios=parsed_args.detectar_cambios,
        backup=parsed_args.backup,
        informar_config=parsed_args.informar_config,
        docente=parsed_args.docente,
        escuchar=parsed_args.escuchar,
    )

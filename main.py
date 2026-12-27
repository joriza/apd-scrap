"""
APD-Scrap: Scraper de ofertas educativas del sistema APD.

Punto de entrada principal de la aplicación. Orquesta la configuración de
logging, el parseo de argumentos y la ejecución del pipeline de scraping
(`apd_scrap.pipeline.ScrapingPipeline`), mapeando el resultado a códigos
de salida para integración con scripts y CI/CD.
"""

import logging
import sys
from typing import TYPE_CHECKING

from apd_scrap.cli.commands import parse_args
from apd_scrap.config import Config
from apd_scrap.pipeline import ScrapingPipeline
from apd_scrap.utils.logging import setup_logging
from apd_scrap.version import version_texto

if TYPE_CHECKING:
    from apd_scrap.docentes import Docente

logger_informe = logging.getLogger(__name__)


def _cargar_docentes_or_none(dir_docentes: str, logger: logging.Logger) -> "list[Docente] | None":
    """Carga docentes del directorio; error y None si no hay ninguno."""
    from apd_scrap.docentes import cargar_docentes

    docentes = cargar_docentes(dir_docentes)
    if not docentes:
        logger.error("No se encontraron docentes activos en %s: nada para procesar", dir_docentes)
        return None
    return docentes


def _filtrar_docente(
    docentes: "list[Docente]", filtro: str, logger: logging.Logger
) -> "list[Docente] | None":
    """Filtra por --docente NOMBRE (nombre exacto case-insensitive o slug)."""
    from apd_scrap.listener import slug_docente

    buscado = filtro.strip()
    buscado_slug = slug_docente(buscado)
    for docente in docentes:
        if (
            docente.nombre.strip().lower() == buscado.lower()
            or slug_docente(docente.nombre) == buscado_slug
        ):
            return [docente]
    logger.error("Docente %r no encontrado entre los docentes cargados; nada para enviar", filtro)
    return None


def _ejecutar_informe_config(
    dir_docentes: str, filtro: str | None, config: Config, logger: logging.Logger
) -> int:
    """CLI --informar-config (Bloque 2, T2 / S2).

    Envía a cada docente su mensaje de configuración (generador ÚNICO
    mensaje_configuracion) vía Notificador al chat_id del docente. Los
    docentes sin alta en el bot se omiten con warning (no son fallo).
    Privacidad: se loguea el nombre del docente; NUNCA el cuil.
    """
    from apd_scrap.config_informe import mensaje_configuracion
    from apd_scrap.escalafon import cargar_filas_oblea
    from apd_scrap.listener import ruta_oblea_docente
    from apd_scrap.notificador import Notificador

    docentes = _cargar_docentes_or_none(dir_docentes, logger)
    if docentes is None:
        return 1
    if filtro is not None:
        docentes = _filtrar_docente(docentes, filtro, logger)
        if docentes is None:
            return 1

    anio_oblea = str(config.get("oblea_anio", 2026))
    oblea_dir = config.get("oblea_dir", "docentes/obleas")
    traslados_activos = bool(config.get("traslados_activos", False))

    ok = True
    for docente in docentes:
        if docente.chat_id is None or docente.chat_id == 0:
            logger.warning("Docente %s sin alta en el bot; omitido", docente.nombre)
            continue
        filas_oblea = cargar_filas_oblea(
            ruta_oblea_docente(docente.nombre, anio_oblea, base=oblea_dir)
        )
        mensaje = mensaje_configuracion(
            docente,
            filas_oblea,
            anio_oblea=anio_oblea,
            traslados_activos=traslados_activos,
        )
        notificador = Notificador(logger=logger, chat_id=docente.chat_id)
        if notificador.enviar_texto(mensaje):
            logger.info("Configuración enviada a %s", docente.nombre)
        else:
            ok = False
    return 0 if ok else 1


def _ejecutar_listener(dir_docentes: str, config: Config, logger: logging.Logger) -> int:
    """CLI --escuchar (Bloque 2, T3 / S3): listener long polling en primer plano."""
    import os

    from apd_scrap.listener import TelegramListener

    docentes = _cargar_docentes_or_none(dir_docentes, logger)
    if docentes is None:
        return 1
    con_alta = [d for d in docentes if d.chat_id is not None and d.chat_id != 0]
    logger.warning(
        "Listener: %d/%d docentes tienen alta en el bot; los demás no pueden "
        "escribir al bot (sin chat en la whitelist)",
        len(con_alta),
        len(docentes),
    )
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not bot_token:
        logger.error("TELEGRAM_BOT_TOKEN ausente: el listener no puede arrancar")
        return 1
    listener = TelegramListener(
        bot_token=bot_token,
        docentes=docentes,
        oblea_anio=str(config.get("oblea_anio", 2026)),
        oblea_dir=str(config.get("oblea_dir", "docentes/obleas")),
        traslados_activos=bool(config.get("traslados_activos", False)),
        logger=logger,
    )
    listener.registrar_comandos()
    listener.run()
    return 0


def main() -> int:
    """
    Punto de entrada del scraper de APD.

    Flujo de ejecución:
    1. Configurar logging
    2. Parsear argumentos de línea de comandos
    3. Ejecutar el pipeline de scraping
    4. Retornar el código de salida apropiado

    Returns:
        int: 0 si éxito, 1 si error. El código de salida es
            útil para integración con scripts y CI/CD.

    Example:
        >>> # Ejecución normal
        >>> exit_code = main()
        >>> print(f"Estado: {'OK' if exit_code == 0 else 'ERROR'}")

        >>> # Para uso en scripts
        >>> if __name__ == "__main__":
        ...     sys.exit(main())
    """
    config = Config()
    logger = setup_logging(
        name=config.LOG_NAME,
        log_level=config.LOG_LEVEL,
        log_file=config.LOG_FILE,
        max_bytes=config.LOG_MAX_BYTES,
        backup_count=config.LOG_BACKUP_COUNT,
        console_output=config.LOG_CONSOLE_OUTPUT,
    )

    args = parse_args()

    # Informe de configuración y listener (Bloque 2): no requieren distrito
    if args.informar_config is not None:
        return _ejecutar_informe_config(args.informar_config, args.docente, config, logger)

    if args.escuchar is not None:
        return _ejecutar_listener(args.escuchar, config, logger)

    distrito = args.distrito.upper()

    # Backup y salir (no requiere distrito ni scraping)
    if args.backup:
        from apd_scrap.config import DEFAULT_DB_PATH
        from apd_scrap.database.backup import crear_backup

        db_path_backup = (
            config.get("database.path", DEFAULT_DB_PATH)
            if hasattr(config, "get")
            else getattr(config, "DB_PATH", DEFAULT_DB_PATH)
        )
        crear_backup(db_path_backup)
        return 0

    logger.info("APD-Scrap iniciado - %s", version_texto())
    logger.info(f"Distrito seleccionado: {distrito}")

    pipeline = ScrapingPipeline(config=config, logger=logger)

    # Modo multi-docente: docentes/*.yaml -> un informe por docente.
    if args.docentes is not None:
        from apd_scrap.docentes import cargar_docentes

        docentes = cargar_docentes(args.docentes)
        if not docentes:
            logger.warning(
                "No se encontraron docentes activos en %s: nada para procesar", args.docentes
            )
            return 1
        logger.info(
            "Modo multi-docente: %d docentes, distritos %s",
            len(docentes),
            sorted({d for doc in docentes for d in doc.distritos}),
        )
        return pipeline.run_lectura_docentes(docentes, enviar=args.enviar)

    # Modo lectura stateless: solo trae Publicadas, embudo en memoria y PDF.
    if args.lectura:
        return pipeline.run_lectura(distrito, enviar=args.enviar)

    return pipeline.run(
        distrito,
        export_excel=args.export_excel,
        export_format=args.export_format,
        output_file=args.output_file,
        incremental=args.incremental,
        detectar_cambios=args.detectar_cambios,
    )


if __name__ == "__main__":
    """Punto de entrada cuando se ejecuta como script."""
    sys.exit(main())

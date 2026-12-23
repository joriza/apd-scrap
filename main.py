"""
APD-Scrap: Scraper de ofertas educativas del sistema APD.

Punto de entrada principal de la aplicación. Orquesta la configuración de
logging, el parseo de argumentos y la ejecución del pipeline de scraping
(`apd_scrap.pipeline.ScrapingPipeline`), mapeando el resultado a códigos
de salida para integración con scripts y CI/CD.
"""

import sys

from apd_scrap.cli.commands import parse_args
from apd_scrap.config import Config
from apd_scrap.pipeline import ScrapingPipeline
from apd_scrap.utils.logging import setup_logging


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
    distrito = args.distrito.upper()

    # Backup y salir (no requiere distrito ni scraping)
    if args.backup:
        from apd_scrap.database.backup import crear_backup

        crear_backup(config.DB_PATH if hasattr(config, "DB_PATH") else "apd.db")
        return 0

    logger.info("APD-Scrap iniciado - Versión 2.3.0")
    logger.info(f"Distrito seleccionado: {distrito}")

    pipeline = ScrapingPipeline(logger=logger)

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

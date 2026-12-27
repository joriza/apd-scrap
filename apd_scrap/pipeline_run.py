"""Mixin de modo corrida completa (default) con exportacion a Excel.."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import requests

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.repositories import OfertaRepository
from apd_scrap.exceptions import APDScrapError, FetchError
from apd_scrap.exporters.excel_exporter import ExcelExporter
from apd_scrap.pipeline_core import CoreMixin, _NullContext, iges_con_cambio_estado
from apd_scrap.scrapers.apd_scraper import APDScraper
from apd_scrap.utils.retry import RetryError


class RunMixin(CoreMixin):
    """Flujo completo: API -> JSON -> BD -> Excel opcional."""

    def run(
        self,
        distrito: str,
        export_excel: bool = False,
        export_format: str = "ofertas",
        output_file: Optional[str] = None,
        incremental: bool = False,
        detectar_cambios: bool = False,
    ) -> int:
        """
        Ejecuta el flujo completo de scraping para un distrito.

        Args:
            distrito: Nombre del distrito (ya normalizado a mayúsculas)
            incremental: Si es True, trae solo ofertas con ige mayor al
                máximo guardado en la BD (ingesta regular eficiente)
            export_excel: Si se debe exportar a Excel al finalizar
            export_format: Formato de exportación (ofertas, postulantes, both)
            output_file: Ruta personalizada de salida para Excel
            detectar_cambios: Si es True, refresca todas las ofertas del
                distrito, compara estados antes/después y escribe los IGE
                que cambiaron en pendientes_cambio_estado.txt (para luego
                actualizar sus postulantes con --lista-iges)

        Returns:
            int: 0 si éxito, 1 si error
        """
        try:
            with (
                APDScraper(config=self.config)
                if self._scraper is None
                else _NullContext(self._scraper)
            ) as scraper:
                ige_minimo: Optional[int] = None
                if incremental:
                    with DatabaseConnection(self.db_path) as db:
                        ige_minimo = OfertaRepository(db).max_ige()
                    self.logger.info("Modo incremental: trayendo ofertas con ige > %d", ige_minimo)

                # Obtener datos de la API
                api_data = scraper.fetch_all_records(distrito, ige_minimo=ige_minimo)

                if not api_data:
                    if incremental:
                        # Corrida incremental sin ofertas nuevas: resultado
                        # normal, no un fallo (la API devuelve 0 registros
                        # cuando no hay ige mayor al maximo guardado).
                        self.logger.info(
                            "Modo incremental: sin ofertas nuevas para %s (ige > %d)",
                            distrito,
                            ige_minimo,
                        )
                        self.logger.info("APD-Scrap finalizado exitosamente")
                        return 0
                    self.logger.warning(f"No se encontraron registros para el distrito {distrito}.")
                    return 1

                # Guardar en JSON
                json_path = scraper.save_to_json(api_data, distrito)

                if not json_path:
                    self.logger.error("Error al guardar archivo JSON.")
                    return 1

                # Guardar en base de datos y exportar (misma conexión)
                ofertas_docs = api_data.get("response", {}).get("docs", [])

                with DatabaseConnection(self.db_path) as db:
                    db.initialize_schema()
                    db.populate_estados()
                    repo = OfertaRepository(db)

                    previos: dict[int, str] = {}
                    if detectar_cambios:
                        previos = repo.estados_vigentes()

                    registros_guardados = repo.save_ofertas(ofertas_docs, distrito)

                    if registros_guardados > 0:
                        self.logger.info(
                            f"Se guardaron {registros_guardados} ofertas en la base de datos"
                        )
                        self._log_validador(distrito, db.connect())
                    else:
                        self.logger.warning("No se guardaron ofertas en la base de datos")

                    if detectar_cambios:
                        cambiados = iges_con_cambio_estado(previos, ofertas_docs)
                        congeladas, a_revisar = repo.clasificar_cambios_estado(
                            cambiados, datetime.now(timezone.utc).isoformat()
                        )
                        ruta_cambios = self.config.get(
                            "output.pendientes_cambio_estado", "pendientes_cambio_estado.txt"
                        )
                        ruta = Path(ruta_cambios)
                        ruta.parent.mkdir(parents=True, exist_ok=True)
                        ruta.write_text("\n".join(str(i) for i in a_revisar), encoding="utf-8")
                        self.logger.info(
                            "Cambios de estado: %d | congeladas con designado: %d | "
                            "a revisar postulantes: %d (%s)",
                            len(cambiados),
                            len(congeladas),
                            len(a_revisar),
                            ruta_cambios,
                        )

                    if export_excel:
                        return self._export_to_excel(db, export_format, output_file)

        except RetryError as e:
            self.logger.critical(f"La API no respondió tras reintentos: {e}")
            return 1
        except FetchError as e:
            self.logger.critical(f"API de ofertas inválida o inconsistente: {e}")
            return 1
        except requests.exceptions.RequestException as e:
            self.logger.critical(f"Error de red: {e}")
            return 1
        except APDScrapError as e:
            self.logger.critical(f"Error del pipeline de scraping: {e}")
            return 1
        except json.JSONDecodeError as e:
            self.logger.critical(f"Error al decodificar JSON: {e}")
            return 1
        except Exception as e:
            self.logger.critical(f"Error crítico en la ejecución: {e}", exc_info=True)
            return 1

        self.logger.info("APD-Scrap finalizado exitosamente")
        return 0

    def _export_to_excel(
        self, db: DatabaseConnection, export_format: str, output_file: Optional[str]
    ) -> int:
        """Exporta los datos a Excel usando la conexión ya abierta."""
        self.logger.info("Iniciando exportación a Excel...")
        excel_exporter = ExcelExporter(db, config=self.config)
        excel_path = excel_exporter.export_data(export_type=export_format, output_path=output_file)
        self.logger.info(f"Exportación a Excel completada: {excel_path}")
        return 0

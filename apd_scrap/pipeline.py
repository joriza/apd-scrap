"""
Pipeline de scraping de APD-Scrap.

Orquesta el flujo completo: obtención de datos de la API, guardado en
JSON, persistencia en base de datos y exportación opcional a Excel.
`main.py` queda reducido a adapter de CLI y códigos de salida.
"""

import json
import logging
import os
import sqlite3
import time
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from typing import Any, Optional

import requests

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.exceptions import APDScrapError
from apd_scrap.exporters.excel_exporter import ExcelExporter
from apd_scrap.scrapers.apd_scraper import APDScraper
from apd_scrap.utils.retry import RetryError


def iges_con_cambio_estado(
    previos: Mapping[int, str], docs: Iterable[Mapping[str, Any]]
) -> list[int]:
    """
    Devuelve los IGE de ofertas que cambiaron de estado en este refresco.

    Solo cuenta ofertas que ya existían en `previos` (snapshot del estado
    vigente tomado antes de guardar); las nuevas no son un cambio. El
    resultado va ordenado por ige y sin duplicados.
    """
    cambiados: set[int] = set()
    for doc in docs:
        ige = doc.get("ige")
        estado = doc.get("estado")
        if not ige or not estado:
            continue
        anterior = previos.get(int(ige))
        if anterior is not None and anterior != estado:
            cambiados.add(int(ige))
    return sorted(cambiados)


class ScrapingPipeline:
    """
    Caso de uso de scraping: API -> JSON -> base de datos -> Excel opcional.

    Recibe dependencias inyectables (scraper, conexión a base de datos)
    para facilitar pruebas; por defecto las construye desde `Config`.
    """

    def __init__(
        self,
        config: Optional[object] = None,
        logger: Optional[logging.Logger] = None,
        scraper: Optional[APDScraper] = None,
        db_path: str = "apd.db",
    ) -> None:
        """
        Inicializa el pipeline.

        Args:
            config: Configuración (reservado para inyección futura)
            logger: Logger a usar; si None, se usa el logger raíz de APD
            scraper: APDScraper inyectado (tests); si None, se crea uno
            db_path: Ruta de la base de datos
        """
        self.logger = logger or logging.getLogger("apd_scrap")
        self._scraper = scraper
        self.db_path = db_path

    def _log_validador(self, distrito: str) -> None:
        """Loguea el resumen del validador de consistencia tras la ingesta."""
        from apd_scrap.validador import auditar_filtrado

        try:
            con = sqlite3.connect(self.db_path)
            rep = auditar_filtrado(con, distrito)
            con.close()
            self.logger.info(
                "Validador %s: %d verificadas, %d OK, %d errores, %d a revisar, %d no verificables",
                distrito,
                rep["verificadas"],
                rep["ok"],
                len(rep["errores"]),
                len(rep["revisar"]),
                len(rep["no_verificables"]),
            )
            for e in rep["errores"]:
                self.logger.warning(
                    "Validador ERROR  %s  %s: %s", e["ige"], e["estado"], e["detalle"]
                )
            for r in rep["revisar"]:
                self.logger.warning(
                    "Validador REVISAR %s  %s: sin designado", r["ige"], r["estado"]
                )
        except Exception as e:  # noqa: BLE001 - el validador no debe romper la ingesta
            self.logger.warning(f"Validador no pudo ejecutarse: {e}")

    def _avisar_api_caida(self, distrito: str, enviar: bool) -> int:
        """API inactiva tras reintentos: aviso por Telegram si hay credenciales.

        Con enviar=True manda un mensaje de texto indicando que la API no
        respondió (diferenciable de un día sin ofertas) y retorna 0 si el
        envío fue aceptado. Sin enviar (o si el envío falla) retorna 1.
        """
        if not enviar:
            return 1
        from apd_scrap.utils.telegram import send_mensaje

        chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        if not chat_id:
            self.logger.error("TELEGRAM_CHAT_ID ausente: no se envía el aviso de API caída")
            return 1
        fecha = datetime.now().strftime("%Y-%m-%d")
        texto = (
            f"Ofertas APD — {fecha} {distrito}: la API no respondió tras reintentos. "
            "Corrida sin datos: revisar el estado del servicio de origen."
        )
        if not send_mensaje(texto, int(chat_id)):
            self.logger.error("No se pudo enviar el aviso de API caída")
            return 1
        self.logger.info("Modo lectura completado (aviso de API caída): nada fue persistido")
        return 0

    def _reportar_vacio(
        self,
        fecha_label: str,
        distrito: str,
        incumbencias: int,
        publicadas: int,
        ruta: str,
        enviar: bool,
    ) -> int:
        """Sin elegibles ni caídas: mensaje de texto en vez de PDF vacío.

        Con enviar=True manda el copete como mensaje (el copete basta para
        confirmar que la API devolvió datos). Si el envío falla, genera el
        PDF como respaldo. Sin enviar, genera el PDF de siempre.
        """
        from apd_scrap.reporte import generar_pdf

        if not enviar:
            generar_pdf(
                fecha_label,
                distrito,
                [],
                [],
                {},
                ruta,
                publicadas=publicadas,
            )
            self.logger.info("Modo lectura completado (sin elegibles): nada fue persistido")
            return 0
        from apd_scrap.utils.telegram import construir_caption, send_mensaje

        chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        if not chat_id:
            self.logger.error("TELEGRAM_CHAT_ID ausente: no se envía por Telegram")
            return 1
        copete = construir_caption(fecha_label, distrito, incumbencias, 0, 0, publicadas)
        if send_mensaje(copete, int(chat_id)):
            self.logger.info(
                "Modo lectura completado (reporte vacío por mensaje): nada fue persistido"
            )
            return 0
        self.logger.warning("No se pudo enviar el mensaje; respaldo con PDF")
        generar_pdf(
            fecha_label,
            distrito,
            [],
            [],
            {},
            ruta,
            publicadas=publicadas,
        )
        return 0

    def _avisar_sin_ofertas(self, distrito: str, enviar: bool) -> int:
        """Latido de actividad: días sin ofertas activas igual notifican.

        Con enviar=True manda un mensaje de texto por Telegram indicando
        que no hay ofertas Publicadas y retorna 0 si el envío fue aceptado.
        Sin enviar (o si el envío falla) retorna 1 para preservar el
        comportamiento previo en corridas locales.
        """
        if not enviar:
            return 1
        from apd_scrap.utils.telegram import construir_caption, send_mensaje

        chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        if not chat_id:
            self.logger.error("TELEGRAM_CHAT_ID ausente: no se envía el aviso por Telegram")
            return 1
        fecha = datetime.now().strftime("%Y-%m-%d")
        # mismo formato de copete que el PDF/caption; señal de latido al final
        texto = construir_caption(fecha, distrito, 0, 0, 0, 0)
        texto += " — el servicio sigue activo (sin ofertas Publicadas)"
        if not send_mensaje(texto, int(chat_id)):
            self.logger.error("No se pudo enviar el aviso de sin ofertas")
            return 1
        self.logger.info("Modo lectura completado (sin ofertas): nada fue persistido")
        return 0

    def _esperas_corrida(self) -> list[float]:
        """Esperas entre reintentos de corrida completa (segundos).

        Configurable en config.yaml (lectura.reintentos_corrida_min, en
        minutos); por defecto 5, 15 y 30 minutos (límite total ~50 min
        adicionales, para no solapar la corrida siguiente del timer).
        """
        defecto = [5.0, 15.0, 30.0]
        override = os.environ.get("APD_LECTURA_REINTENTOS_MIN")
        if override is not None:
            if override.strip().lower() in ("0", "none", "off"):
                return []
            try:
                return [float(m) * 60 for m in override.split(",") if m.strip()]
            except ValueError:
                self.logger.warning(
                    "APD_LECTURA_REINTENTOS_MIN invalida (%r): uso valores por defecto",
                    override,
                )
        try:
            import yaml

            with open("config.yaml", encoding="utf-8") as fh:
                cfg = yaml.safe_load(fh) or {}
            minutos = cfg.get("lectura", {}).get("reintentos_corrida_min", defecto)
            return [float(m) * 60 for m in minutos]
        except Exception:  # noqa: BLE001 - sin config.yaml: valores por defecto
            return [m * 60 for m in defecto]

    def run_lectura(
        self,
        distrito: str,
        enviar: bool = False,
    ) -> int:
        """
        Modo lectura con reintentos crecientes de la corrida completa.

        Si la API no responde (error de red o agotamiento de los reintentos
        HTTP internos), repite la corrida completa con espera creciente
        (5 -> 15 -> 30 min por defecto). El aviso de Telegram "API no
        respondió" sale solo al agotar TODOS los reintentos de corrida.
        """
        esperas = self._esperas_corrida()
        intentos = len(esperas) + 1
        for intento in range(1, intentos + 1):
            try:
                return self._correr_lectura(distrito, enviar)
            except (requests.exceptions.RequestException, RetryError) as e:
                if intento == intentos:
                    self.logger.critical("La API no respondió tras %d corridas: %s", intentos, e)
                    return self._avisar_api_caida(distrito, enviar)
                espera = esperas[intento - 1]
                self.logger.warning(
                    "API caída (corrida %d/%d): %s. Reintentando en %.0f min...",
                    intento,
                    intentos,
                    e,
                    espera / 60,
                )
                time.sleep(espera)
        return 1  # inalcanzable: el bucle siempre retorna o lanza

    def _correr_lectura(
        self,
        distrito: str,
        enviar: bool = False,
    ) -> int:
        """
        Un intento del modo lectura (stateless): API -> embudo -> PDF -> Telegram.

        Trae solo las ofertas Publicadas del distrito (filtro server-side),
        evalúa el embudo en memoria y genera el informe PDF. NO persiste
        nada: ni base de datos ni JSON. Trazabilidad solo por log.
        Pensado para corridas diarias en GitHub Actions y para uso local
        sin tocar la base de datos.

        Args:
            distrito: Nombre del distrito (ya normalizado a mayúsculas)
            enviar: Si se envía el PDF por Telegram (credenciales del entorno)

        Returns:
            int: 0 si éxito, 1 si error
        """
        from apd_scrap.embudo import evaluar
        from apd_scrap.reporte import generar_pdf

        try:
            with APDScraper() if self._scraper is None else _NullContext(self._scraper) as scraper:
                api_data = scraper.fetch_all_records(distrito, estado="publicada")
                if not api_data or not api_data.get("response", {}).get("docs", []):
                    self.logger.warning(f"No hay ofertas Publicadas para el distrito {distrito}.")
                    return self._avisar_sin_ofertas(distrito, enviar)

                docs = api_data.get("response", {}).get("docs", [])
                cand, elegidos, causas = evaluar(docs)
                self.logger.info(
                    "Modo lectura %s: %d Publicadas, %d autorizadas, %d elegibles, %d caídas",
                    distrito,
                    len(docs),
                    len(cand),
                    len(elegidos),
                    len(causas),
                )

                fecha_label = datetime.now().strftime("%Y-%m-%d")
                ruta = datetime.now().strftime("%y%m%d-%H%M") + "-Ofertas-APD.pdf"

                if not elegidos and not causas:
                    # Reporte vacío: el copete es suficiente (decisión del
                    # usuario 2026-12-21); el PDF sin filas pierde sentido.
                    return self._reportar_vacio(
                        fecha_label, distrito, len(cand), len(docs), ruta, enviar
                    )

                generar_pdf(
                    fecha_label,
                    distrito,
                    cand,
                    elegidos,
                    causas,
                    ruta,
                    publicadas=len(docs),
                )

                if enviar:
                    from apd_scrap.utils.telegram import construir_caption, send_document

                    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
                    if not chat_id:
                        self.logger.error("TELEGRAM_CHAT_ID ausente: no se envía por Telegram")
                        return 1
                    caption = construir_caption(
                        fecha_label,
                        distrito,
                        len(cand),
                        len(elegidos),
                        len(causas),
                        len(docs),
                    )
                    if not send_document(ruta, int(chat_id), caption):
                        return 1

            self.logger.info("Modo lectura completado: nada fue persistido")
            return 0

        except (requests.exceptions.RequestException, RetryError):
            # Se propagan al wrapper de run_lectura para los reintentos
            # crecientes de corrida completa.
            raise
        except APDScrapError as e:
            self.logger.critical(f"Error de scraping: {e}")
            return 1
        except Exception as e:  # noqa: BLE001 - barrera final del CLI
            self.logger.critical(f"Error inesperado en modo lectura: {e}")
            return 1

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
            with APDScraper() if self._scraper is None else _NullContext(self._scraper) as scraper:
                ige_minimo: Optional[int] = None
                if incremental:
                    with DatabaseConnection(self.db_path) as db:
                        fila = db.connect().execute("SELECT MAX(ige) FROM ofertas").fetchone()
                    ige_minimo = fila[0] if fila and fila[0] is not None else 0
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

                    previos: dict[int, str] = {}
                    if detectar_cambios:
                        previos = {
                            int(ige): estado
                            for ige, estado in db.connect()
                            .execute(
                                "SELECT ige, estado FROM estado_historico WHERE visto_hasta IS NULL"
                            )
                            .fetchall()
                        }

                    registros_guardados = db.save_ofertas(ofertas_docs, distrito)

                    if registros_guardados > 0:
                        self.logger.info(
                            f"Se guardaron {registros_guardados} ofertas en la base de datos"
                        )
                        self._log_validador(distrito)
                    else:
                        self.logger.warning("No se guardaron ofertas en la base de datos")

                    if detectar_cambios:
                        cambiados = iges_con_cambio_estado(previos, ofertas_docs)
                        a_revisar: list[int] = []
                        congeladas = 0
                        for ige in cambiados:
                            fila_g = (
                                db.connect()
                                .execute("SELECT cuil_ganador FROM ofertas WHERE ige = ?", (ige,))
                                .fetchone()
                            )
                            ganador = fila_g[0] if fila_g else None
                            if ganador:
                                # Cambió de estado y ya tiene designado: la lista
                                # de postulantes está completa; congelar sin consultar.
                                db.connect().execute(
                                    "INSERT OR IGNORE INTO postulantes_congelado "
                                    "(ige, congelado_en) VALUES (?, ?)",
                                    (ige, datetime.now(timezone.utc).isoformat()),
                                )
                                congeladas += 1
                            else:
                                a_revisar.append(int(ige))
                        ruta_cambios = "pendientes_cambio_estado.txt"
                        with open(ruta_cambios, "w", encoding="utf-8") as f:
                            f.write("\n".join(str(i) for i in a_revisar))
                        self.logger.info(
                            "Cambios de estado: %d | congeladas con designado: %d | "
                            "a revisar postulantes: %d (%s)",
                            len(cambiados),
                            congeladas,
                            len(a_revisar),
                            ruta_cambios,
                        )

                    if export_excel:
                        return self._export_to_excel(db, export_format, output_file)

        except requests.exceptions.RequestException as e:
            self.logger.critical(f"Error de red: {e}")
            return 1
        except RetryError as e:
            self.logger.critical(f"La API no respondió tras reintentos: {e}")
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
        excel_exporter = ExcelExporter(db)
        excel_path = excel_exporter.export_data(export_type=export_format, output_path=output_file)
        self.logger.info(f"Exportación a Excel completada: {excel_path}")
        return 0


class _NullContext:
    """Context manager nulo para scraper inyectado (no se cierra aquí)."""

    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self.value

    def __exit__(self, exc_type, exc_val, exc_tb):
        return None

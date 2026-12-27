"""Mixin de modo lectura (--lectura): corrida completa con reintentos.."""

import time
from datetime import datetime

import requests

from apd_scrap.exceptions import APDScrapError, FetchError, TimeoutCorridaError
from apd_scrap.pipeline_core import CoreMixin, _NullContext
from apd_scrap.scrapers.apd_scraper import APDScraper
from apd_scrap.utils.retry import RetryError


class LecturaMixin(CoreMixin):
    """Modo lectura: API -> embudo -> PDF -> Telegram."""

    def _avisar_api_caida(self, distrito: str, enviar: bool) -> int:
        """API inactiva tras reintentos: aviso por Telegram si hay credenciales.

        Con enviar=True manda un mensaje de texto indicando que la API no
        respondió (diferenciable de un día sin ofertas) y retorna 0 si el
        envío fue aceptado. Sin enviar (o si el envío falla) retorna 1.
        """
        if not enviar:
            return 1
        if not self._notificador().api_caida(distrito):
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
        if not self._notificador().reporte_vacio(fecha_label, distrito, incumbencias, publicadas):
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
        self.logger.info("Modo lectura completado (reporte vacío por mensaje): nada fue persistido")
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
        if not self._notificador().sin_ofertas(distrito):
            return 1
        self.logger.info("Modo lectura completado (sin ofertas): nada fue persistido")
        return 0

    def _avisar_vacio_global(self, distrito: str, enviar: bool) -> int:
        """Vacío amplio corroborado (distrito+área+provincia en cero).

        El scraper ya validó que las facetas de contraste también dieron cero.
        Con enviar=True manda un mensaje distinto de API caída/sin ofertas;
        sin enviar retorna 1 igual que el latido clásico.
        """
        if not enviar:
            return 1
        if not self._notificador().vacio_global(distrito):
            return 1
        self.logger.info("Modo lectura completado (vacío global corroborado): nada fue persistido")
        return 0

    def run_lectura(
        self,
        distrito: str,
        enviar: bool = False,
    ) -> int:
        """
        Modo lectura con reintentos crecientes de la corrida completa.

        Si la API no responde (error de red, FetchError/ApiConsistencyError o
        agotamiento de los reintentos HTTP internos), repite la corrida
        completa con espera creciente (5 -> 15 -> 30 min por defecto). El
        aviso de Telegram "API no respondió" sale solo al agotar TODOS los
        reintentos de corrida.
        """
        esperas = self._esperas_corrida()
        intentos = len(esperas) + 1
        for intento in range(1, intentos + 1):
            try:
                return self._correr_lectura(distrito, enviar)
            except (requests.exceptions.RequestException, RetryError, FetchError) as e:
                if intento == intentos:
                    self.logger.critical(
                        "La API no respondió tras %d corrida%s: %s",
                        intentos,
                        "" if intentos == 1 else "s",
                        e,
                    )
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
        from apd_scrap.traslados import traslado_entre

        guardia = self._guardia_corrida()
        try:
            guardia.verificar()
            with (
                APDScraper(config=self.config)
                if self._scraper is None
                else _NullContext(self._scraper)
            ) as scraper:
                api_data = scraper.fetch_all_records(distrito, estado="publicada")
                guardia.verificar()
                if not api_data or not api_data.get("response", {}).get("docs", []):
                    self.logger.warning(f"No hay ofertas Publicadas para el distrito {distrito}.")
                    return self._avisar_vacio_global(distrito, enviar)

                docs = api_data.get("response", {}).get("docs", [])
                cand, elegidos, causas = evaluar(docs, traslados=traslado_entre)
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

                if enviar and not self._notificador().reporte(
                    fecha_label,
                    distrito,
                    len(cand),
                    len(elegidos),
                    len(causas),
                    len(docs),
                    ruta,
                ):
                    return 1

            self.logger.info("Modo lectura completado: nada fue persistido")
            return 0

        except TimeoutCorridaError:
            # S6: la corrida excedió su tiempo máximo. No reintenta: el
            # reintentos son para API caída, y repetir volvería a exceder.
            max_min = guardia.max_seg / 60
            self.logger.critical("Corrida cortada por guardia de tiempo")
            if enviar:
                self._notificador().timeout_corrida(max_min, distrito)
            return 1
        except (requests.exceptions.RequestException, RetryError, FetchError):
            # Se propagan al wrapper de run_lectura para los reintentos
            # crecientes de corrida completa.
            raise
        except APDScrapError as e:
            self.logger.critical(f"Error de scraping: {e}")
            return 1
        except Exception as e:  # noqa: BLE001 - barrera final del CLI
            self.logger.critical(f"Error inesperado en modo lectura: {e}")
            return 1

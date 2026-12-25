"""
Pipeline de scraping de APD-Scrap.

Orquesta el flujo completo: obtención de datos de la API, guardado en
JSON, persistencia en base de datos y exportación opcional a Excel.
`main.py` queda reducido a adapter de CLI y códigos de salida.
"""

import json
import logging
import re
import sqlite3
import time
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import requests

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.repositories import OfertaRepository
from apd_scrap.exceptions import APDScrapError, TimeoutCorridaError
from apd_scrap.exporters.excel_exporter import ExcelExporter
from apd_scrap.notificador import Notificador
from apd_scrap.scrapers.apd_scraper import APDScraper
from apd_scrap.utils.guardia_corrida import GuardiaCorrida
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
        self._notif: Optional[Notificador] = None

    def _log_validador(self, distrito: str) -> None:
        """Loguea el resumen del validador de consistencia tras la ingesta."""
        from apd_scrap.validador import auditar_filtrado, registrar_alertas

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
            # Alertas persistentes en el log unificado, con prefijo buscable
            registrar_alertas(rep, distrito)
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

    def _notificador(self) -> Notificador:
        """Notificador compartido de esta corrida (credenciales leídas una vez)."""
        if self._notif is None:
            self._notif = Notificador(logger=self.logger)
        return self._notif

    def _guardia_corrida(self) -> GuardiaCorrida:
        """Guardia de tiempo de corrida desde config (S6, Fase 2).

        Default 120 min; 0 = sin límite (no recomendado).
        """
        from apd_scrap.config import Config

        cfg_obj = getattr(self, "config", None)
        if cfg_obj is None:
            cfg_obj = Config()
        cfg = getattr(cfg_obj, "_config", {}) or {}
        max_min = cfg.get("max_duracion_corrida_min", 120)
        try:
            max_min = float(max_min)
        except (TypeError, ValueError):
            self.logger.warning(
                "max_duracion_corrida_min inválido (%r); uso default 120",
                max_min,
            )
            max_min = 120.0
        return GuardiaCorrida(max_min=max_min)

    def _traslados_activos(self) -> bool:
        """Capa haversine ON/OFF por config (6ª ronda: OFF por default)."""
        from apd_scrap.config import Config

        cfg_obj = getattr(self, "config", None) or Config()
        cfg = getattr(cfg_obj, "_config", {}) or {}
        return bool(cfg.get("traslados_activos", False))

    def _esperas_corrida(self) -> list[float]:
        """Esperas entre reintentos de corrida completa (segundos).

        Fuente única: Config (yaml lectura.reintentos_corrida_min + env
        APD_LECTURA_REINTENTOS_MIN); por defecto 5, 15 y 30 minutos
        (límite total ~50 min adicionales, para no solapar la corrida
        siguiente del timer).
        """
        try:
            from apd_scrap.config import Config

            return [m * 60 for m in Config().LECTURA_REINTENTOS_CORRIDA_MIN]
        except Exception:  # noqa: BLE001 - sin config disponible: valores por defecto
            self.logger.warning("Config no disponible: uso esperas de corrida por defecto")
            return [5.0 * 60, 15.0 * 60, 30.0 * 60]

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
        from apd_scrap.traslados import traslado_entre

        guardia = self._guardia_corrida()
        try:
            guardia.verificar()
            with APDScraper() if self._scraper is None else _NullContext(self._scraper) as scraper:
                api_data = scraper.fetch_all_records(distrito, estado="publicada")
                guardia.verificar()
                if not api_data or not api_data.get("response", {}).get("docs", []):
                    self.logger.warning(f"No hay ofertas Publicadas para el distrito {distrito}.")
                    return self._avisar_sin_ofertas(distrito, enviar)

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

    def run_lectura_docentes(
        self,
        docentes: list,
        enviar: bool = False,
    ) -> int:
        """Modo lectura multi-docente (opción --docentes).

        Ingesta UNA vez por distrito de la unión de distritos de los
        docentes activos; luego un embudo/informe/envío por docente
        sobre el conjunto de sus distritos (S3-S5 del feature doc).
        Fallo suave: un docente cuyo envío o embudo falla no corta a los
        demás; el código de retorno es 0 solo si a todos les fue bien.
        Reintentos de corrida completa idénticos a run_lectura.
        """
        if not docentes:
            self.logger.error("No hay docentes activos para procesar")
            return 1
        esperas = self._esperas_corrida()
        intentos = len(esperas) + 1
        for intento in range(1, intentos + 1):
            try:
                return self._correr_docentes(docentes, enviar)
            except (requests.exceptions.RequestException, RetryError) as e:
                if intento == intentos:
                    self.logger.critical("La API no respondió tras %d corridas: %s", intentos, e)
                    return self._avisar_api_caida_docentes(docentes, enviar)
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

    def _notificador_para(self, chat_id: int) -> Notificador:
        """Notificador con el chat de un docente (credenciales del entorno)."""
        return Notificador(logger=self.logger, chat_id=chat_id)

    def _avisar_api_caida_docentes(self, docentes: list, enviar: bool) -> int:
        """API caída en modo docentes: latido a cada docente activo."""
        if not enviar:
            return 1
        ok = True
        for docente in docentes:
            if not self._notificador_para(docente.chat_id).api_caida("+".join(docente.distritos)):
                ok = False
        return 0 if ok else 1

    @staticmethod
    def _slug_docente(nombre: str) -> str:
        """Slug ascii de un nombre de docente para el nombre del PDF."""
        import re
        import unicodedata

        normalizado = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
        return re.sub(r"[^A-Za-z0-9]+", "-", normalizado).strip("-").lower() or "docente"

    @staticmethod
    def _ocupacion_docente(docente) -> list[tuple[Optional[str], dict[str, list[tuple[int, int]]]]]:
        """Ocupación previa del docente para el embudo (horarios_ocupados YAML).

        Tres formatos:
        - bloques [{dia, horario, escuela}]: una entrada de bloqueo POR
          ESCUELA, con las franjas de todos sus días agrupadas (un día
          puede aportar franjas a dos escuelas distintas);
        - dict legacy {lunes: "08:00-12:00"}: una sola entrada con
          `escuela_actual` como ancla (puede ser None);
        - dict extendido v2 {lunes: [{desde, hasta, escuela, materia}, ...],
          ...}: cada franja lleva SU escuela; se agrupa por escuela como el
          formato de bloques.
        """
        from apd_scrap.embudo import parse_rango

        dias_ocupacion = {"lunes", "martes", "miercoles", "jueves", "viernes", "sabado"}
        dias_cod = {
            "LUN": "lunes",
            "MAR": "martes",
            "MIE": "miercoles",
            "MIÉ": "miercoles",
            "JUE": "jueves",
            "VIE": "viernes",
            "SAB": "sabado",
            "SÁB": "sabado",
        }
        ho = docente.horarios_ocupados or {}

        if isinstance(ho, list):
            por_escuela: dict[str, dict[str, list[tuple[int, int]]]] = {}
            for bloque in ho:
                escuela = str(bloque.get("escuela") or docente.escuela_actual or "")
                dia = dias_cod.get(str(bloque.get("dia", "")).strip().upper())
                if dia is None:
                    continue
                p = parse_rango(str(bloque.get("horario")))
                if p:
                    por_escuela.setdefault(escuela, {}).setdefault(dia, []).extend(p)
            return list(por_escuela.items())

        def _minutos_hhmm(txt: Any) -> Optional[int]:
            """'13:00' / '0940' -> minutos del dia; None si ilegible."""
            m = re.fullmatch(r"(\d{1,2})[:.h]?(\d{2})?", str(txt).strip())
            if not m:
                return None
            h, mi = int(m.group(1)), int(m.group(2) or 0)
            if h > 23 or mi > 59:
                return None
            return h * 60 + mi

        if isinstance(ho, dict) and any(
            isinstance(v, list) and v and isinstance(v[0], dict) and "desde" in v[0]
            for v in ho.values()
        ):
            # formato v2: {dia: [{desde, hasta, escuela, materia}, ...]}
            por_escuela2: dict[str, dict[str, list[tuple[int, int]]]] = {}
            for dia, franjas_v2 in ho.items():
                dia_n = dia.strip().lower()
                if dia_n not in dias_ocupacion:
                    continue
                for franja in franjas_v2 or []:
                    ini = _minutos_hhmm(franja.get("desde"))
                    fin = _minutos_hhmm(franja.get("hasta"))
                    if ini is None or fin is None or fin <= ini:
                        continue
                    escuela = str(franja.get("escuela") or docente.escuela_actual or "")
                    por_escuela2.setdefault(escuela, {}).setdefault(dia_n, []).append((ini, fin))
            return list(por_escuela2.items())

        franjas: dict[str, list[tuple[int, int]]] = {}
        for dia, val in ho.items():
            if not val:
                continue
            if isinstance(val, list) and val and isinstance(val[0], (tuple, list)):
                franjas[dia] = [(int(a), int(b)) for a, b in val]
                continue
            p = parse_rango(str(val))
            if p:
                franjas[dia] = p
        if not franjas:
            return []
        return [(docente.escuela_actual, franjas)]

    def _correr_docentes(
        self,
        docentes: list,
        enviar: bool = False,
    ) -> int:
        """Un intento del modo lectura multi-docente (stateless).

        Trae las ofertas Publicadas de la unión de distritos UNA vez por
        distrito y evalúa el embudo por docente sobre sus distritos.
        """
        from apd_scrap.database.schema import ASIGNATURAS_AUTORIZADAS
        from apd_scrap.embudo import estados_escuelas, evaluar, materias_efectivas
        from apd_scrap.enriquecimiento import enriquecer_elegidos
        from apd_scrap.reporte import generar_pdf
        from apd_scrap.traslados import traslado_entre

        guardia = self._guardia_corrida()
        try:
            guardia.verificar()
            with APDScraper() if self._scraper is None else _NullContext(self._scraper) as scraper:
                distritos_union = sorted({d for doc in docentes for d in doc.distritos})
                docs_por_distrito: dict[str, list] = {}
                for distrito in distritos_union:
                    guardia.verificar()
                    api_data = scraper.fetch_all_records(distrito, estado="publicada")
                    docs_por_distrito[distrito] = (
                        api_data.get("response", {}).get("docs", []) if api_data else []
                    )
                guardia.verificar()

                fecha_label = datetime.now().strftime("%Y-%m-%d")
                todo_ok = True
                conteos: list[str] = []  # T8.2: log consolidado por docente

                traslados = traslado_entre if self._traslados_activos() else None
                for docente in docentes:
                    guardia.verificar()
                    etiqueta = "+".join(docente.distritos)
                    if enviar and not docente.chat_id:
                        # Regla del usuario (2026-12-24): envios reales solo
                        # a docentes con chat de Telegram; los sin alta
                        # pendiente se omiten del envio (no es fallo).
                        self.logger.warning(
                            "Docente %s sin chat_id: informe no enviado (alta pendiente en el bot)",
                            docente.nombre,
                        )
                        continue
                    try:
                        docs = [x for d in docente.distritos for x in docs_por_distrito[d]]
                        if not docs:
                            # Latido por docente: sus distritos no trajeron ofertas
                            if enviar and not self._notificador_para(docente.chat_id).sin_ofertas(
                                etiqueta
                            ):
                                todo_ok = False
                            continue

                        # S10: filtro de materias del docente ANTES de combinar.
                        # incluir sin whitelist = piso completo (retrocompat).
                        if docente.materias_modo == "incluir" and not docente.materias:
                            autorizadas_docente = set(ASIGNATURAS_AUTORIZADAS)
                        else:
                            autorizadas_docente = materias_efectivas(
                                docente.materias, docente.materias_modo
                            )
                        cand, elegidos, causas = evaluar(
                            docs,
                            autorizadas=autorizadas_docente,
                            traslados=traslados,
                            ocupacion_previa=self._ocupacion_docente(docente),
                            escuelas_excluidas=getattr(docente, "escuelas_excluidas", None),
                        )
                        if enviar and not cand:
                            # S11: había ofertas pero ninguna de sus materias
                            if not self._notificador_para(docente.chat_id).sin_ofertas_materias(
                                etiqueta, publicadas=len(docs)
                            ):
                                todo_ok = False
                            continue
                        self.logger.info(
                            "Modo lectura %s [%s]: %d Publicadas, %d autorizadas, "
                            "%d elegibles, %d caídas",
                            etiqueta,
                            docente.nombre,
                            len(docs),
                            len(cand),
                            len(elegidos),
                            len(causas),
                        )
                        conteos.append(
                            f"{docente.nombre}: {len(cand)} aut, "
                            f"{len(elegidos)} elig, {len(causas)} caídas"
                        )

                        ruta = (
                            datetime.now().strftime("%y%m%d-%H%M")
                            + f"-{self._slug_docente(docente.nombre)}-Ofertas-APD.pdf"
                        )
                        notif = self._notificador_para(docente.chat_id)

                        if not elegidos and not causas:
                            # Reporte vacío por mensaje; respaldo PDF si falla.
                            if enviar and not notif.reporte_vacio(
                                fecha_label, etiqueta, len(cand), len(docs)
                            ):
                                self.logger.warning(
                                    "No se pudo enviar el mensaje de %s; respaldo con PDF",
                                    docente.nombre,
                                )
                                generar_pdf(
                                    fecha_label, etiqueta, [], [], {}, ruta, publicadas=len(docs)
                                )
                            continue

                        # S14: enriquecer elegibles con postulantes/ganador
                        # T7.2: escalafón con oblea si hay artefacto cargado.
                        # Anio de la oblea: config `oblea_anio` (default 2026,
                        # decisión del usuario 2026-12-26: las postulaciones
                        # vigentes se rigen por la oblea del ciclo en curso;
                        # el artefacto del año que termina queda histórico).
                        indice_oblea = None
                        try:
                            from apd_scrap.config import Config
                            from apd_scrap.escalafon import cargar_filas_oblea, indice_puntajes

                            cfg_obj = getattr(self, "config", None) or Config()
                            anio_oblea = str(
                                (getattr(cfg_obj, "_config", {}) or {}).get("oblea_anio", 2026)
                            )
                            slug_ob = self._slug_docente(docente.nombre)
                            ruta_ob = Path("docentes/obleas") / f"{slug_ob}-{anio_oblea}.json"
                            filas_ob = cargar_filas_oblea(ruta_ob)
                            if filas_ob:
                                indice_oblea = indice_puntajes(filas_ob)
                        except Exception as e:  # noqa: BLE001 - fallo suave
                            self.logger.warning("Oblea no disponible: %s", e)
                        rows_by_ige = {r["ige"]: r for r in cand}
                        try:
                            info_elegidos = enriquecer_elegidos(
                                scraper,
                                elegidos,
                                rows_by_ige,
                                indice_puntajes_oblea=indice_oblea,
                                residencia_docente=docente.distrito_residencia,
                            )
                        except Exception as e:  # noqa: BLE001 - fallo suave
                            self.logger.warning("Enriquecimiento no disponible: %s", e)
                            info_elegidos = None

                        generar_pdf(
                            fecha_label,
                            etiqueta,
                            cand,
                            elegidos,
                            causas,
                            ruta,
                            publicadas=len(docs),
                            info_elegidos=info_elegidos,
                            motivos_escuela=(
                                estados_escuelas(
                                    getattr(docente, "escuelas_excluidas", None)
                                )[2]
                                or None
                            ),
                        )

                        if enviar and not notif.reporte(
                            fecha_label,
                            etiqueta,
                            len(cand),
                            len(elegidos),
                            len(causas),
                            len(docs),
                            ruta,
                        ):
                            todo_ok = False
                    except Exception as e:  # noqa: BLE001 - fallo suave por docente
                        self.logger.error(
                            "Error procesando a %s: %s", docente.nombre, e, exc_info=True
                        )
                        todo_ok = False

            # T8.2: log consolidado de la corrida (evolución día a día)
            self.logger.info(
                "Resumen multi-docente (%d docentes): %s | resultado: %s",
                len(docentes),
                " | ".join(conteos) if conteos else "sin datos",
                "OK" if todo_ok else "CON FALLOS",
            )
            self.logger.info("Modo lectura multi-docente completado: nada fue persistido")
            return 0 if todo_ok else 1

        except TimeoutCorridaError:
            # S6: cortar y notificar a cada docente activo. Sin reintento
            # (el límite es de la corrida, no de la API).
            max_min = guardia.max_seg / 60
            self.logger.critical("Corrida multi-docente cortada por guardia de tiempo")
            if enviar:
                ok = True
                for docente in docentes:
                    if not self._notificador_para(docente.chat_id).timeout_corrida(
                        max_min, "+".join(docente.distritos)
                    ):
                        ok = False
                if not ok:
                    return 1
            return 1
        except (requests.exceptions.RequestException, RetryError):
            # Se propagan al wrapper de run_lectura_docentes para los
            # reintentos crecientes de corrida completa.
            raise
        except APDScrapError as e:
            self.logger.critical(f"Error de scraping: {e}")
            return 1
        except Exception as e:  # noqa: BLE001 - barrera final del CLI
            self.logger.critical(f"Error inesperado en modo lectura multi-docente: {e}")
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
                    repo = OfertaRepository(db)

                    previos: dict[int, str] = {}
                    if detectar_cambios:
                        previos = repo.estados_vigentes()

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
                        congeladas, a_revisar = repo.clasificar_cambios_estado(
                            cambiados, datetime.now(timezone.utc).isoformat()
                        )
                        ruta_cambios = "pendientes_cambio_estado.txt"
                        with open(ruta_cambios, "w", encoding="utf-8") as f:
                            f.write("\n".join(str(i) for i in a_revisar))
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

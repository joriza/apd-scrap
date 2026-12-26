"""Mixin de modo multi-docente (--docentes).."""

import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import requests

from apd_scrap.exceptions import APDScrapError, TimeoutCorridaError
from apd_scrap.notificador import Notificador
from apd_scrap.pipeline_core import CoreMixin, _NullContext
from apd_scrap.scrapers.apd_scraper import APDScraper
from apd_scrap.utils.retry import RetryError


class DocentesMixin(CoreMixin):
    """Modo lectura multi-docente."""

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
        # Resuelto via fachada: los tests parchan apd_scrap.pipeline.Notificador.
        from apd_scrap.pipeline import Notificador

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
        from apd_scrap.config import Config
        from apd_scrap.database.schema import ASIGNATURAS_AUTORIZADAS
        from apd_scrap.embudo import estados_escuelas, evaluar, materias_efectivas
        from apd_scrap.enriquecimiento import enriquecer_elegidos
        from apd_scrap.escalafon import cargar_filas_oblea, materias_de_oblea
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

                # S2/S3: la fecha del informe es la del CONTENIDO (snapshot),
                # no la de emisión. En corrida real ambas coinciden (el
                # timestamp de la API es de hoy); en replay de datos
                # históricos el informe queda fechado por su contenido.
                fechas_docs = [
                    str(d.get("timestamp") or "")[:10]
                    for dd in docs_por_distrito.values()
                    for d in dd
                ]
                fechas_validas = [f for f in fechas_docs if re.fullmatch(r"\d{4}-\d{2}-\d{2}", f)]
                fecha_label = (
                    max(fechas_validas) if fechas_validas else datetime.now().strftime("%Y-%m-%d")
                )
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

                        # S10 + S1: filtro de materias del docente ANTES de
                        # combinar. Las incumbencias reales vienen de la oblea
                        # (aclaración del usuario 2026-12-27: aplica a docentes
                        # sin carga manual ni exclusiones; con whitelist manual
                        # se conserva el piso global por retrocompatibilidad).
                        cfg_obj = getattr(self, "config", None) or Config()
                        anio_oblea = str(
                            (getattr(cfg_obj, "_config", {}) or {}).get("oblea_anio", 2026)
                        )
                        ruta_ob = Path("docentes/obleas") / (
                            f"{self._slug_docente(docente.nombre)}-{anio_oblea}.json"
                        )
                        filas_ob = cargar_filas_oblea(ruta_ob)
                        if filas_ob:
                            piso_docente = materias_de_oblea(filas_ob)
                        elif docente.materias_modo == "incluir" and not docente.materias:
                            # Retrocompatibilidad: incluir sin whitelist = piso
                            # completo (comportamiento previo a S1).
                            piso_docente = set(ASIGNATURAS_AUTORIZADAS)
                        elif docente.materias_modo == "incluir" and docente.materias:
                            piso_docente = set(ASIGNATURAS_AUTORIZADAS)
                        else:
                            # S1: excluir sin lista y sin oblea = sin incumbencias
                            # definidas (regla del usuario 2026-12-27, ids 3 y 4).
                            piso_docente = set()
                            self.logger.warning(
                                "Docente %s sin oblea cargada y sin whitelist manual: "
                                "sin incumbencias definidas",
                                docente.nombre,
                            )
                        if docente.materias_modo == "incluir" and not docente.materias:
                            # incluir sin whitelist = piso completo (retrocompat)
                            autorizadas_docente = set(piso_docente)
                        else:
                            autorizadas_docente = materias_efectivas(
                                docente.materias, docente.materias_modo, piso=piso_docente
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

                        out_dir = Path(cfg_obj.OUTPUT_DIR)
                        out_dir.mkdir(parents=True, exist_ok=True)
                        ruta = str(
                            out_dir
                            / (
                                datetime.now().strftime("%y%m%d-%H%M")
                                + f"-{self._slug_docente(docente.nombre)}-Ofertas-APD.pdf"
                            )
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
                            from apd_scrap.escalafon import indice_puntajes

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
                                estados_escuelas(getattr(docente, "escuelas_excluidas", None))[2]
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

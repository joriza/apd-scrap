"""
Scraper de la API de APD del gobierno argentino.

Este módulo contiene la lógica principal para obtener datos de
la API de ofertas educativas del sistema APD.
"""

import json
from collections.abc import Iterable
from typing import Any, Optional

import requests

from apd_scrap.config import Config
from apd_scrap.exceptions import ApiConsistencyError, FetchError
from apd_scrap.utils.logging import LoggerMixin
from apd_scrap.utils.rate_limiter import create_rate_limiter
from apd_scrap.utils.retry import retry_with_backoff
from apd_scrap.utils.ssl_adapter import CustomHttpAdapter, LegacyHttpAdapter


def json_desde_content(response: "requests.Response") -> dict[str, Any]:
    """Decodifica el JSON desde response.content con tolerancia de charset.

    La API de ABC envía bytes cp1252 con content-type application/json sin
    charset: requests.json() decodifica como UTF-8 con errors='replace' y
    produce U+FFFD en acentos/eñe (diagnóstico 2026-12-20). Aquí se decodifica
    desde el contenido crudo: UTF-8 estricto primero, cp1252 como fallback
    (el contenido real de esta API), sin reemplazos silenciosos.

    Estructura de respuesta esperada (ex APIResponse, clase eliminada):

    {
        "response": {
            "numFound": 12345,
            "start": 0,
            "docs": [
                {"ige": 123, "estado": "Publicada", ...}
            ]
        }
    }

    Raises:
        json.JSONDecodeError: si el contenido no es JSON válido en ningún
            charset probado.
    """
    content = response.content
    for encoding in ("utf-8", "cp1252"):
        try:
            return json.loads(content.decode(encoding))  # type: ignore[no-any-return]
        except UnicodeDecodeError:
            continue
        except json.JSONDecodeError:
            continue
    # último recurso: aparent_encoding con reemplazos; si el contenido no
    # es JSON válido, json.JSONDecodeError se propaga al caller (_fetch_data
    # ya lo captura y convierte en FetchError).
    encoding = getattr(response, "apparent_encoding", None) or "utf-8"
    try:
        return json.loads(content.decode(encoding, errors="replace"))  # type: ignore[no-any-return]
    except json.JSONDecodeError as e:
        raise json.JSONDecodeError(
            f"Contenido no decodificable a JSON (utf-8, cp1252 y {encoding}): {e}",
            e.doc,
            e.pos,
        ) from e


class APDScraper(LoggerMixin):
    """
    Scraper para obtener ofertas educativas del sistema APD.

    Esta clase proporciona una interfaz para interactuar con la API
    del gobierno argentino que contiene ofertas laborales docentes.
    Maneja automáticamente la configuración SSL específica requerida
    por el servidor y proporciona métodos para obtener y guardar datos.

    Attributes:
        config (Config): Configuración del scraper
        session (requests.Session): Sesión HTTP con configuración SSL

    Example:
        >>> # Obtener todos los registros de un distrito
        >>> with APDScraper() as scraper:
        ...     data = scraper.fetch_all_records('MERLO')
        ...     scraper.save_to_json(data, 'MERLO')

        >>> # Obtener solo el conteo
        >>> scraper = APDScraper()
        >>> total = scraper.get_total_records('MORENO')
        >>> print(f"Total: {total}")
    """

    def __init__(
        self,
        config: Optional[Config] = None,
        session: Optional[requests.Session] = None,
    ) -> None:
        """
        Inicializa el scraper con configuración.

        Args:
            config: Configuración personalizada. Si None, usa
                Config() con valores por defecto.
            session: Sesión HTTP a usar. Si None, se crea una sesión
                con configuración SSL personalizada. Inyectable para
                tests (transport fake) y reutilización de conexiones.

        Raises:
            requests.exceptions.RequestException: Si hay error
                al configurar la sesión

        Example:
            >>> # Configuración por defecto
            >>> scraper = APDScraper()

            >>> # Configuración personalizada
            >>> from apd_scrap.config import Config
            >>> config = Config()
            >>> config.API_TIMEOUT = 120
            >>> scraper = APDScraper(config=config)

            >>> # Sesión inyectada (útil en tests)
            >>> import requests
            >>> scraper = APDScraper(session=requests.Session())
        """
        self.config: Config = config or Config()
        self.session: requests.Session = session or self._create_session()
        self.rate_limiter = create_rate_limiter("APD_MAIN")
        # Sesion legacy de postulantes: se crea lazily en la primera llamada
        # y se cierra en close() (H6: antes se creaba una por llamada sin cerrar).
        self._postulantes_session: Optional[requests.Session] = None
        self.rate_limiter_postulantes = create_rate_limiter("APD_POSTULANTES")
        # Sesion legacy de check/offer: creada lazily y cerrada en close().
        self._check_offer_session: Optional[requests.Session] = None

    def _sesion_postulantes(self) -> requests.Session:
        """Sesion legacy cacheada para la API de postulantes."""
        # getattr: instancias creadas sin __init__ (tests) no tienen el attr
        session = getattr(self, "_postulantes_session", None)
        if session is None:
            session = requests.Session()
            session.mount("https://", LegacyHttpAdapter())
            self._postulantes_session = session
        return session

    def _create_session(self) -> requests.Session:
        """
        Crea una sesión HTTP con configuración SSL personalizada.

        La sesión se configura con un adaptador SSL personalizado
        para cumplir con los requisitos del servidor del gobierno
        argentino.

        Returns:
            requests.Session: Sesión HTTP configurada con SSL

        Note:
            Este método es privado y se llama automáticamente en __init__.
        """
        session = requests.Session()
        session.mount(self.config.API_BASE_URL, CustomHttpAdapter())
        self.logger.debug("Sesión HTTP configurada con SSL adapter personalizado")
        return session

    def get_total_records(
        self,
        distrito: str,
        estado: Optional[str] = None,
        ige_minimo: Optional[int] = None,
    ) -> int:
        """
        Obtiene el número total de registros para un distrito.

        Este método hace una solicitud inicial a la API con rows=1
        para obtener el conteo total sin descargar todos los datos.

        Args:
            distrito: Nombre del distrito (no sensible a mayúsculas)
            estado: Filtro server-side por estado (ej. 'publicada')
            ige_minimo: Si se indica, contar solo ofertas con ige > ige_minimo

        Returns:
            int: Número total de registros disponibles.

        Raises:
            FetchError: Si la respuesta no es un JSON válido.
            apd_scrap.utils.retry.RetryError: Si los reintentos de red se agotan.

        Note:
            Los errores (red, decodificación) se propagan como excepción;
            solo el caso genuinamente sin registros retorna 0.

        Example:
            >>> scraper = APDScraper()
            >>> total = scraper.get_total_records('merlo')
            >>> print(f"Hay {total} ofertas en Merlo")
            Hay 6759 ofertas en Merlo
        """
        self.logger.debug(f"Obteniendo conteo total de registros para distrito: {distrito}")
        params = self.config.get_api_query_params(
            distrito, rows=1, estado=estado, ige_minimo=ige_minimo
        )
        data = self._fetch_data(params)
        _resp, total, _docs = self._validar_respuesta_solr(data, rows=1)
        if total == 0 and ige_minimo is None:
            self._verificar_cero_amplio(distrito, estado)
        self.logger.debug(f"Total de registros encontrados: {total}")
        return total

    @staticmethod
    def _validar_respuesta_solr(
        data: Any, *, rows: int = 0, start: int = 0
    ) -> tuple[dict[str, Any], int, list[Any]]:
        """Valida la estructura mínima de una respuesta de ofertas de Solr.

        Si se pidieron filas (`rows > 0`) y `numFound > 0` y el offset cae
        dentro de los resultados (`start < numFound`), la respuesta debe
        traer al menos un documento.
        """
        if not isinstance(data, dict):
            raise FetchError("La respuesta de la API no es un objeto JSON")
        resp = data.get("response")
        if not isinstance(resp, dict):
            raise FetchError("La respuesta de la API no trae 'response'")
        num = resp.get("numFound")
        if not isinstance(num, int) or isinstance(num, bool) or num < 0:
            raise FetchError("La respuesta de la API no trae 'numFound' entero válido")
        docs = resp.get("docs")
        if not isinstance(docs, list):
            raise FetchError("La respuesta de la API no trae 'response.docs' como lista")
        if num > 0 and rows > 0 and start < num and not docs:
            raise FetchError(f"La API informó numFound={num} pero devolvió 0 documentos")
        return resp, num, docs

    @staticmethod
    def _parse_faceta(data: Any, campo: str) -> dict[str, int]:
        """Extrae y valida un mapa de conteos de faceta Solr (json.nl=map)."""
        if not isinstance(data, dict):
            raise FetchError("La respuesta de facetas no es un objeto JSON")
        APDScraper._validar_respuesta_solr(data, rows=0)
        fc = data.get("facet_counts")
        if not isinstance(fc, dict):
            raise FetchError("La respuesta de facetas no trae 'facet_counts'")
        ff = fc.get("facet_fields")
        if not isinstance(ff, dict) or not isinstance(ff.get(campo), dict):
            raise FetchError(f"La respuesta de facetas no trae el campo {campo!r}")
        out: dict[str, int] = {}
        for k, v in ff[campo].items():
            try:
                n = int(v)
            except (TypeError, ValueError) as e:
                raise FetchError(f"Conteo de faceta inválido para {k!r}: {v!r}") from e
            if n > 0:
                out[str(k).upper()] = n
        return out

    def _fetch_faceta(self, campo: str, fq: Optional[str] = None) -> dict[str, int]:
        """Consulta liviana rows=0 con una faceta; no se auto-valida contra facetas."""
        params: dict[str, Any] = {
            "q": "*:*",
            "rows": 0,
            "facet": "true",
            "facet.field": campo,
            "facet.limit": -1,
            "facet.mincount": 1,
            "json.nl": "map",
            "wt": "json",
        }
        if fq:
            params["fq"] = fq
        return self._parse_faceta(self._fetch_data(params), campo)

    def _verificar_cero_amplio(self, distrito: str, estado: Optional[str] = None) -> None:
        """Corrobora un cero amplio con facetas de distrito/área/provincia.

        Solo acepta el cero si las tres vistas son JSON válido y dan cero;
        cualquier contradicción o respuesta inválida es falla de API.
        """
        dist = distrito.upper()
        est = estado.lower() if estado else None
        fq_estado = f"estado:{est}" if est else None
        por_distrito = self._fetch_faceta("descdistrito", fq=fq_estado)
        fq_area = f"descdistrito:{dist}"
        if est:
            fq_area = f"{fq_area} AND estado:{est}"
        por_area = self._fetch_faceta("descripcionarea", fq=fq_area)
        contradicciones: list[str] = []
        if por_distrito.get(dist, 0) > 0:
            contradicciones.append(
                f"faceta descdistrito informa {por_distrito[dist]} ofertas para {dist}"
            )
        total_provincia = sum(por_distrito.values())
        if total_provincia > 0:
            contradicciones.append(
                f"faceta provincial (mismo filtro) informa {total_provincia} ofertas"
            )
        total_area = sum(por_area.values())
        if total_area > 0:
            contradicciones.append(f"faceta descripcionarea de {dist} informa {total_area} ofertas")
        if contradicciones:
            detalle = "; ".join(contradicciones)
            raise ApiConsistencyError(
                f"La API devolvió 0 ofertas para {dist} pero la corroboración "
                f"la contradice: {detalle}"
            )

    def fetch_faceta_distritos(self, estado: Optional[str] = None) -> dict[str, int]:
        """Conteo de ofertas por distrito vía faceta Solr (Fase 2, S4).

        Una llamada liviana (rows=0) sin leer registros: la cantidad
        exacta por distrito antes de paginar define las páginas y permite
        detectar el techo de paginación con certeza.

        Args:
            estado: Filtro server-side opcional (ej. 'publicada').

        Returns:
            Dict con códigos de distrito normalizados a MAYÚSCULAS y su
            cantidad de ofertas. Los distritos con 0 ofertas se omiten.
        """
        params: dict[str, Any] = {
            "q": "*:*",
            "rows": 0,
            "facet": "true",
            "facet.field": "descdistrito",
            "facet.limit": -1,
            "facet.mincount": 1,
            "json.nl": "map",
            "wt": "json",
        }
        if estado:
            params["fq"] = f"estado:{estado.lower()}"
        data = self._fetch_data(params)
        campos = self._parse_faceta(data, "descdistrito")
        conteos = {str(k).upper(): int(v) for k, v in campos.items() if int(v) > 0}
        self.logger.debug("Faceta por distrito (%s): %d distritos", estado, len(conteos))
        return conteos

    def fetch_bloque(
        self,
        distrito: str,
        start: int,
        rows: int,
        estado: Optional[str] = None,
    ) -> tuple[int, list[dict[str, Any]]]:
        """Lee un bloque paginado de ofertas (Fase 2, ingesta en bloques).

        Args:
            distrito: Distrito ya normalizado a mayúsculas.
            start: Offset Solr del primer registro del bloque.
            rows: Cantidad de registros a pedir.
            estado: Filtro server-side opcional.

        Returns:
            (numFound del distrito/filtro, docs del bloque).
        """
        params = self.config.get_api_query_params(distrito, rows=rows, estado=estado)
        params["start"] = start
        data = self._fetch_data(params)
        resp, num, docs = self._validar_respuesta_solr(data, rows=rows, start=start)
        return num, docs

    @staticmethod
    def _enc_idop(iddetalles: Iterable[int]) -> str:
        """Codifica ids para check/offer: base64 con =→-, /→_, +→. (S9).

        Formato observado en la app (servado.apd.js, función enc).
        """
        import base64

        crudo = "|".join(str(int(i)) for i in iddetalles)
        return (
            base64.b64encode(crudo.encode())
            .decode()
            .replace("=", "-")
            .replace("/", "_")
            .replace("+", ".")
        )

    def _sesion_check_offer(self) -> requests.Session:
        """Sesión dedicada para check/offer (cacheada).

        El endpoint de check/offer exige ciphers legacy (SECLEVEL=1):
        verificado 2026-12-24, falla con el adaptador de las ofertas y
        funciona con LegacyHttpAdapter (mismo patrón que postulantes).
        """
        session = getattr(self, "_check_offer_session", None)
        if session is None:
            from apd_scrap.utils.ssl_adapter import LegacyHttpAdapter

            session = requests.Session()
            session.mount("https://", LegacyHttpAdapter())
            self._check_offer_session = session
        return session

    @retry_with_backoff(
        max_retries=3,
        initial_delay=2.0,
        max_delay=30.0,
        exceptions=(
            requests.Timeout,
            requests.ConnectionError,
            requests.exceptions.RequestException,
        ),
    )
    def _fetch_check_offer_lote(self, url: str, params: dict[str, Any]) -> Any:
        """Una llamada a check/offer con rate limit y reintentos."""
        self.rate_limiter.wait_if_needed()
        response = self._sesion_check_offer().get(
            url, params=params, timeout=self.config.API_TIMEOUT
        )
        response.raise_for_status()
        return json_desde_content(response)

    def fetch_check_offer(self, iddetalles: Iterable[int]) -> list[dict[str, Any]]:
        """Estado y ganador de un lote de ofertas vía check/offer (S9).

        Una llamada liviana por lote de CHECK_OFFER_LOTE ids: devuelve por
        oferta estado, iddetalle, idoferta, postulacion_idganador,
        nombreganador, cuilganador y puntajeganador cuando hay ganador.
        Reemplaza la re-lectura completa para frescura de estados.
        """
        from apd_scrap.stateful import CHECK_OFFER_LOTE

        ids = [int(i) for i in iddetalles]
        url = self.config.API_BASE_URL.rsplit("/", 1)[0] + "/check/offer/"
        resultado: list[dict[str, Any]] = []
        for i in range(0, len(ids), CHECK_OFFER_LOTE):
            lote = ids[i : i + CHECK_OFFER_LOTE]
            data = self._fetch_check_offer_lote(url, {"idop": self._enc_idop(lote)})
            if isinstance(data, list):
                if lote and data and all(self._check_offer_vacio(x) for x in data):
                    raise ApiConsistencyError(
                        "check/offer devolvió entradas vacías para ids solicitados"
                    )
                resultado.extend(data)
            else:
                self.logger.warning("check/offer devolvió una respuesta inesperada para un lote")
        return resultado

    @staticmethod
    def _check_offer_vacio(item: Any) -> bool:
        if not isinstance(item, dict):
            return False
        return (
            not str(item.get("iddetalle") or "").strip()
            and not str(item.get("estado") or "").strip()
        )

    def fetch_all_records(
        self,
        distrito: str,
        estado: Optional[str] = None,
        ige_minimo: Optional[int] = None,
    ) -> Optional[dict[str, Any]]:
        """
        Obtiene todos los registros de un distrito.

        Este método primero obtiene el conteo total y
        luego descarga todos los datos en una sola solicitud.

        Args:
            distrito: Nombre del distrito a consultar
            estado: Filtro server-side por estado (ej. 'publicada')
            ige_minimo: Si se indica, traer solo ofertas con ige > ige_minimo
                (ingesta incremental: no relee el histórico)

        Returns:
            Optional[Dict[str, Any]]: Datos completos de la API. Retorna
                None solo cuando la consulta es genuinamente vacía (0
                registros para el distrito/filtros dados). Los errores
                (red, JSON inválido) se propagan como excepción: FetchError
                o apd_scrap.utils.retry.RetryError, nunca None. La
                estructura del diccionario sigue el formato de respuesta de la API
                (documentado en json_desde_content).

        Example:
            >>> scraper = APDScraper()
            >>> data = scraper.fetch_all_records('MERLO')
            >>> if data:
            ...     num_docs = len(data.get('response', {}).get('docs', []))
            ...     print(f"Descargados {num_docs} documentos")
            Descargados 6759 documentos
        """
        # Primero obtener el total
        total = self.get_total_records(distrito, estado=estado, ige_minimo=ige_minimo)

        if total == 0:
            self.logger.warning(f"No se encontraron registros para el distrito {distrito}.")
            return None

        self.logger.debug(
            f"Distrito {distrito}: se encontraron {total} registros. Obteniendo todos..."
        )

        # Obtener todos los registros
        params = self.config.get_api_query_params(
            distrito, rows=total, estado=estado, ige_minimo=ige_minimo
        )
        data = self._fetch_data(params)
        _resp, num, docs = self._validar_respuesta_solr(data, rows=total)
        if num == 0:
            raise ApiConsistencyError(
                f"El conteo inicial para {distrito} fue {total} pero la consulta "
                "masiva devolvió numFound=0"
            )

        if data:
            num_docs = len(docs)
            self.logger.debug(f"Se obtuvieron {num_docs} documentos de {total} esperados")

        return data  # type: ignore[no-any-return]

    @retry_with_backoff(
        max_retries=3,
        initial_delay=2.0,
        max_delay=30.0,
        exceptions=(
            requests.Timeout,
            requests.ConnectionError,
            requests.exceptions.RequestException,
        ),
    )
    def _fetch_data(
        self, params: dict[str, Any], url_override: Optional[str] = None
    ) -> dict[str, Any]:
        """
        Realiza la solicitud a la API con reintentos automáticos.

        Este método privado maneja la solicitud HTTP, validación de
        respuestas y fallback para problemas de codificación. Implementa
        reintentos automáticos con backoff exponencial para fallos temporales.

        Args:
            params: Parámetros de consulta para la API
            url_override: URL alternativa para la solicitud (opcional)

        Returns:
            Dict[str, Any]: Datos JSON decodificados. Aplica fallback de
                decodificación si response.json() falla.

        Raises:
            FetchError: Si la respuesta no es un JSON válido tras el fallback.
            apd_scrap.utils.retry.RetryError: Si los reintentos de red se agotan.

        Note:
            - Usa response.json() como método principal de decodificación
            - Aplica fallback decodificando response.content con apparent_encoding
            - Los fallos de red (RequestException) se propagan al decorador de
              reintentos, no se silencian
            - Reintenta automáticamente con backoff exponencial
            - Máximo 3 reintentos con delays de 2s, 4s, 8s
            - Aplica rate limiting automáticamente
        """
        # Aplicar rate limiting antes de hacer la petición
        self.rate_limiter.wait_if_needed()

        url = url_override or self.config.API_BASE_URL
        try:
            response = self.session.get(url, params=params, timeout=self.config.API_TIMEOUT)
            response.raise_for_status()
            status = getattr(response, "status_code", None)
            if isinstance(status, int) and status != 200:
                raise FetchError(f"La API respondió HTTP {status}")

            if not getattr(response, "content", b""):
                self.logger.error("La API devolvió una respuesta vacía (0 bytes)")
                raise FetchError("La API devolvió una respuesta vacía (0 bytes)")

            try:
                # Decodificación desde content con tolerancia de charset:
                # la API manda cp1252 sin charset y response.json() produce
                # U+FFFD (ver json_desde_content). NUNCA usar response.json().
                data = json_desde_content(response)
                self.logger.debug("Respuesta JSON decodificada correctamente")
                return data
            except json.JSONDecodeError as e:
                self.logger.error(f"Contenido no decodificable a JSON: {e}")
                raise FetchError(f"La respuesta de la API no es un JSON válido: {e}") from e

        except json.JSONDecodeError as e:
            self.logger.error(
                f"Error de decodificación: La respuesta no es un JSON válido. Error: {e}"
            )
            raise FetchError(f"La respuesta de la API no es un JSON válido: {e}") from e

    def save_to_json(self, data: dict[str, Any], distrito: str) -> Optional[str]:
        """
        Guarda los datos en un archivo JSON.

        Este método guarda los datos de la API en un archivo JSON
        con formato legible (indent=4, ensure_ascii=False) y
        encoding UTF-8.

        Args:
            data: Datos a guardar. Se espera que siga el formato
                de la API (documentado en json_desde_content).
            distrito: Nombre del distrito para generar el nombre
                del archivo

        Returns:
            Optional[str]: Ruta del archivo guardado o None si hay error.
                El nombre del archivo sigue el formato:
                "output_{distrito.lower()}.json"

        Raises:
            IOError: Si hay error al escribir el archivo

        Example:
            >>> scraper = APDScraper()
            >>> data = {'response': {'docs': [{'ige': 1}]}}
            >>> path = scraper.save_to_json(data, 'MERLO')
            >>> print(f"Guardado en: {path}")
            Guardado en: output_merlo.json
        """
        if not data:
            self.logger.warning("No hay datos para guardar en archivo JSON")
            return None

        filename = self.config.get_output_filename(distrito)

        try:
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)

            num_docs = len(data.get("response", {}).get("docs", []))
            self.logger.info(f"Archivos JSON: {num_docs} registros guardados en '{filename}'.")

            return filename
        except OSError as e:
            self.logger.error(f"Error al guardar archivo JSON: {e}")
            raise

    def close(self) -> None:
        """
        Cierra la sesión HTTP.

        Este método debe llamarse cuando ya no se necesite el scraper
        para liberar recursos. Si se usa el context manager,
        este método se llama automáticamente.

        Example:
            >>> scraper = APDScraper()
            >>> # Usar scraper
            >>> scraper.close()

            >>> # Mejor: usar context manager
            >>> with APDScraper() as scraper:
            ...     # Usar scraper
            ...     pass  # close() se llama automáticamente
        """
        if self.session:
            self.session.close()
            self.logger.debug("Sesión HTTP cerrada")
        postulantes = getattr(self, "_postulantes_session", None)
        if postulantes:
            postulantes.close()
            self._postulantes_session = None
            self.logger.debug("Sesión HTTP de postulantes cerrada")
        check_offer = getattr(self, "_check_offer_session", None)
        if check_offer:
            check_offer.close()
            self._check_offer_session = None
            self.logger.debug("Sesión HTTP de check/offer cerrada")

    def __enter__(self) -> "APDScraper":
        """
        Context manager entry - inicializa scraper.

        Returns:
            APDScraper: La instancia misma para usar en with block

        Example:
            >>> with APDScraper() as scraper:
            ...     data = scraper.fetch_all_records('MERLO')
        """
        return self

    def __exit__(
        self, exc_type: Optional[type], exc_val: Optional[BaseException], exc_tb: Optional[Any]
    ) -> None:
        """
        Context manager exit - cierra sesión.

        Args:
            exc_type: Tipo de excepción si ocurrió
            exc_val: Valor de excepción si ocurrió
            exc_tb: Traceback de excepción si ocurrió

        Note:
            Las excepciones no se suprimen, se propagan normalmente.
        """
        self.close()

    def fetch_postulantes(
        self,
        ige: int,
        designado: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """
        Obtiene todos los postulantes de una oferta específica.

        Este método consulta la API de postulantes utilizando el IGE
        de la oferta como filtro. Opcionalmente puede filtrar por
        estado de designación.

        Args:
            ige: Identificador único de la oferta (idoferta)
            designado: Filtro opcional de designación ('S' para designado, None para todos)

        Returns:
            dict: Respuesta de la API con los postulantes, o None si hay error

        Contrato fail-soft: ante un error de red (requests.RequestException)
        o contenido no JSON (json.JSONDecodeError, KeyError), loguea el error
        y devuelve None; no eleva la excepción. A diferencia de
        fetch_all_records, que propaga FetchError/RetryError.

        Example:
            >>> scraper = APDScraper()
            >>> data = scraper.fetch_postulantes(4067362)
            >>> postulantes = data['response']['docs']
            >>>
            >>> # Solo postulantes designados
            >>> data = scraper.fetch_postulantes(4067362, designado='S')
            >>> postulantes = data['response']['docs']
        """
        try:
            # Sesion legacy cacheada (se crea en la primera llamada y se
            # cierra en close()); rate limiting igual que las ofertas.
            session = self._sesion_postulantes()

            params: dict[str, Any] = {
                "q": "*:*",
                "fq": f"idoferta:{ige}",
                "json.nl": "map",
                "sort": "orden asc",
            }

            # Agregar filtro de designado si se especifica (combinado con idoferta)
            if designado is not None:
                params["fq"] = f"{params['fq']} AND designado:{designado}"

            limiter = getattr(self, "rate_limiter_postulantes", None)
            if limiter:
                limiter.wait_if_needed()
            response = session.get(
                self.config.POSTULANTES_API_URL,
                params=params,
                timeout=self.config.API_TIMEOUT,
            )
            response.raise_for_status()

            # La API envía cp1252 sin charset: NUNCA response.json() (produce
            # U+FFFD). Mismo tratamiento que las ofertas: json_desde_content.
            data = json_desde_content(response)

            # Paginación: sin 'rows' el server trae solo los primeros 10 docs
            # (default Solr), pero numFound puede ser mayor (verificado
            # 2026-12-22 con IGE 3835904: numFound 25, 10 docs). Si faltan,
            # re-pedir con rows=numFound.
            resp = data.get("response", {})
            total = resp.get("numFound", 0)
            docs = resp.get("docs", [])
            if docs and total and len(docs) < total:
                params["rows"] = total
                if limiter:
                    limiter.wait_if_needed()
                response2 = session.get(
                    self.config.POSTULANTES_API_URL,
                    params=params,
                    timeout=self.config.API_TIMEOUT,
                )
                response2.raise_for_status()
                data = json_desde_content(response2)

            return data

        except (requests.RequestException, KeyError, json.JSONDecodeError) as e:
            self.logger.error(f"Error al obtener postulantes para IGE {ige}: {e}")
            return None

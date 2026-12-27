"""Notificador de Telegram: envío del informe PDF al docente.

Canal de entrega acordado en el backlog (Entrega de informes al
docente). El token se toma del entorno (TELEGRAM_BOT_TOKEN, cargado
desde .env por la config del proyecto) o se pasa por parámetro; el
envío es sendDocument con el PDF adjunto y un caption resumido.

El envío nunca rompe la corrida: devuelve True/False y loguea.
"""

import logging
import os
from pathlib import Path
from typing import Any, Optional, Union

import requests

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendDocument"
TELEGRAM_MENSAJE_API = "https://api.telegram.org/bot{token}/sendMessage"
TELEGRAM_BASE = "https://api.telegram.org/bot{token}/{method}"
DEFAULT_TIMEOUT = 60


class TelegramClient:
    """Cliente HTTP mínimo y centralizado para la API de Telegram.

    El token se resuelve desde el parámetro, el valor inyectado o la variable
    de entorno TELEGRAM_BOT_TOKEN (nunca desde config.yaml). La sesión HTTP y
    el timeout son inyectables para tests y reutilización entre llamadas.
    """

    def __init__(
        self,
        token: Optional[str] = None,
        timeout: int = DEFAULT_TIMEOUT,
        session: Optional[Any] = None,
    ) -> None:
        self.token = token
        self.timeout = timeout
        self.session = session if session is not None else requests

    def _resolve_token(self, token: Optional[str]) -> str:
        valor = token if token is not None else self.token
        if valor is None:
            valor = os.environ.get("TELEGRAM_BOT_TOKEN")
        if not valor:
            raise ValueError("TELEGRAM_BOT_TOKEN ausente")
        return valor

    def _request(self, method: str, token: Optional[str], timeout: Optional[int], **kwargs: Any) -> dict[str, Any]:
        tok = self._resolve_token(token)
        url = TELEGRAM_BASE.format(token=tok, method=method)
        resp = self.session.post(url, timeout=timeout or self.timeout, **kwargs)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError(f"Respuesta inválida de Telegram en {method}")
        return data

    def post(
        self,
        method: str,
        *,
        token: Optional[str] = None,
        timeout: Optional[int] = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Envía un POST a un método de Telegram y devuelve el JSON validado."""
        return self._request(method, token, timeout, **kwargs)

    def get(
        self,
        method: str,
        *,
        token: Optional[str] = None,
        timeout: Optional[int] = None,
        params: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Envía un GET a un método de Telegram y devuelve el JSON validado."""
        tok = self._resolve_token(token)
        url = TELEGRAM_BASE.format(token=tok, method=method)
        resp = self.session.get(url, params=params, timeout=timeout or self.timeout)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError(f"Respuesta inválida de Telegram en {method}")
        return data


def construir_caption(
    fecha_fin: str,
    distrito: str,
    incumbencias: int,
    elegibles: int,
    caidas: int,
    publicadas: int,
    docente: Optional[str] = None,
) -> str:
    """Copete del informe, vista rápida compacta (formato validado por el
    usuario 2026-12-21; total Publicadas agregado para confirmar que la
    API devolvió datos aunque los filtros den resultado vacío). La
    versión del código va al final para trazabilidad de reportes.

    Con `docente`, el nombre se incluye entre corchetes para el modo
    multi-docente (un informe por docente sobre sus distritos)."""
    from apd_scrap.version import version_texto

    para = f" [{docente}]" if docente else ""
    return (
        f"Ofertas APD — {fecha_fin} {distrito}{para}: "
        f"{publicadas} Publicadas → "
        f"{incumbencias} incumbencias, {elegibles} elegibles, {caidas} caídas"
        f" · {version_texto()}"
    )


def send_mensaje(
    texto: str,
    chat_id: int,
    token: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
    session: Optional[Any] = None,
) -> bool:
    """Envía un mensaje de texto por Telegram. Devuelve True si lo aceptó.

    Usado como latido de actividad: días sin ofertas activas igual deben
    notificar para que el usuario sepa que el servicio sigue vivo.

    Args:
        texto: contenido del mensaje.
        chat_id: chat del destinatario.
        token: token del bot; si falta, se toma de TELEGRAM_BOT_TOKEN.

    Returns:
        True si el envío fue aceptado; False en cualquier fallo.
        Nunca lanza excepciones: el envío es un extra de la corrida.
    """
    client = TelegramClient(token=token, timeout=timeout, session=session)
    try:
        data = client.post(
            "sendMessage",
            data={"chat_id": chat_id, "text": texto},
        )
        if data.get("ok"):
            logger.info("Telegram: mensaje enviado a chat_id %s", chat_id)
            return True
        logger.error("Telegram rechazó el envío: %s", data.get("description"))
        return False
    except (requests.RequestException, ValueError, OSError) as e:
        if str(e) == "TELEGRAM_BOT_TOKEN ausente":
            logger.error("TELEGRAM_BOT_TOKEN ausente: no se puede enviar por Telegram")
        else:
            logger.error("Fallo de red/JSON al enviar por Telegram: %s", e)
        return False


def send_document(
    pdf_path: Union[str, Path],
    chat_id: int,
    caption: str,
    token: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
    session: Optional[Any] = None,
) -> bool:
    """Envía el PDF por Telegram. Devuelve True si Telegram lo aceptó.

    Args:
        pdf_path: ruta del informe PDF a adjuntar.
        chat_id: chat del destinatario (docente).
        caption: texto breve que acompaña al documento.
        token: token del bot; si falta, se toma de TELEGRAM_BOT_TOKEN.

    Returns:
        True si el envío fue aceptado; False en cualquier fallo
        (archivo inexistente, token ausente, red o rechazo de la API).
        Nunca lanza excepciones: el envío es un extra de la corrida.
    """
    ruta = Path(pdf_path)
    if not ruta.is_file():
        logger.error("PDF inexistente, no se envía: %s", ruta)
        return False
    client = TelegramClient(token=token, timeout=timeout, session=session)
    try:
        with ruta.open("rb") as f:
            data = client.post(
                "sendDocument",
                data={"chat_id": chat_id, "caption": caption},
                files={"document": (ruta.name, f)},
            )
        if data.get("ok"):
            logger.info("Telegram: %s enviado a chat_id %s", ruta.name, chat_id)
            return True
        logger.error("Telegram rechazó el envío: %s", data.get("description"))
        return False
    except (requests.RequestException, ValueError, OSError) as e:
        if str(e) == "TELEGRAM_BOT_TOKEN ausente":
            logger.error("TELEGRAM_BOT_TOKEN ausente: no se puede enviar por Telegram")
        else:
            logger.error("Fallo de red/JSON al enviar por Telegram: %s", e)
        return False

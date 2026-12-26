"""Tests del listener long polling de Telegram (Bloque 2, T3 / S3).

Mockean las llamadas HTTP de getUpdates/sendMessage: ninguna llamada de
red real. Privacidad: el cuil del docente nunca aparece en logs.
"""

import logging
import threading
import time
from typing import Any
from unittest.mock import patch

from apd_scrap.docentes import Docente
from apd_scrap.listener import TelegramListener


def _docente(nombre: str, chat_id: Any) -> Docente:
    """Docente mínimo con cuil (para verificar privacidad en logs)."""
    return Docente(
        nombre=nombre,
        chat_id=chat_id,
        distritos=["MERLO"],
        materias=["MAT"],
        materias_modo="incluir",
        cuil="20-12345678-9",
    )


def _update(
    update_id: int,
    chat_id: int | None = None,
    texto: str | None = None,
    first_name: str | None = None,
    username: str | None = None,
) -> dict[str, Any]:
    """Update de Telegram en el formato de getUpdates."""
    update: dict[str, Any] = {"update_id": update_id}
    if chat_id is not None:
        mensaje: dict[str, Any] = {"chat": {"id": chat_id}}
        if texto is not None:
            mensaje["text"] = texto
        if first_name is not None:
            mensaje["from"] = {"first_name": first_name}
        if username is not None:
            mensaje["from"]["username"] = username
        update["message"] = mensaje
    return update


class _RespuestaFake:
    """Respuesta mínima de requests (attributes .json() y .raise_for_status())."""

    def __init__(self, datos: dict[str, Any]) -> None:
        self._datos = datos

    def json(self) -> dict[str, Any]:
        return self._datos

    def raise_for_status(self) -> None:
        pass


def _listener(docentes: list[Docente], **kwargs: Any) -> TelegramListener:
    kwargs.setdefault("logger", logging.getLogger("test.listener"))
    return TelegramListener("TOKEN-FAKE", docentes, **kwargs)


def _correr_un_ciclo(listener: TelegramListener, updates: list[dict[str, Any]]) -> None:
    """Corre run() con: 1 respuesta con updates, luego stop() limpio."""
    llamadas: list[dict[str, Any]] = []

    def fake_get(url: str, params: Any = None, timeout: Any = None) -> _RespuestaFake:
        llamadas.append({"params": params, "timeout": timeout})
        if len(llamadas) == 1:
            return _RespuestaFake({"ok": True, "result": updates})
        listener.stop()
        return _RespuestaFake({"ok": True, "result": []})

    with patch("apd_scrap.listener.requests.get", side_effect=fake_get):
        listener.run()
    assert len(llamadas) == 2  # consumió el lote y salió limpio
    listener._llamadas_get = llamadas  # para inspección del test


class TestComandoConfiguracion:
    def test_chat_conocido_responde_su_configuracion(self, caplog):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with (
            caplog.at_level(logging.INFO),
            patch("apd_scrap.listener.requests.post", side_effect=fake_post),
        ):
            _correr_un_ciclo(
                listener,
                [_update(10, 111, "/config", first_name="Ana")],
            )

        assert len(enviados) == 1
        chat_id, texto = enviados[0]
        assert chat_id == 111
        assert "configuración" in texto.lower()
        assert "distritos" in texto.lower()
        # Privacidad: ni chat_id ni cuil en el mensaje
        assert "111" not in texto
        assert "20-12345678-9" not in texto
        # Privacidad: cuil nunca en los logs
        assert "20-12345678-9" not in caplog.text

    def test_comando_con_suffix_botusername_responde(self):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with patch("apd_scrap.listener.requests.post", side_effect=fake_post):
            _correr_un_ciclo(
                listener,
                [_update(10, 111, "/config@mi_bot_apd")],
            )

        assert len(enviados) == 1
        assert enviados[0][0] == 111

    def test_responde_solo_configuracion_de_ese_docente(self):
        """Dos docentes: cada chat recibe solo SU mensaje (sin fugas cruzadas)."""
        docentes = [_docente("Ana García", 111), _docente("Bruno Díaz", 222)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with patch("apd_scrap.listener.requests.post", side_effect=fake_post):
            _correr_un_ciclo(
                listener,
                [
                    _update(10, 111, "/config"),
                    _update(11, 222, "/config"),
                ],
            )

        assert {c for c, _ in enviados} == {111, 222}
        assert len(enviados) == 2


class TestChatsDesconocidosYTextoLibre:
    def test_chat_desconocido_no_responde_y_loguea_identificacion(self, caplog):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with (
            caplog.at_level(logging.INFO),
            patch("apd_scrap.listener.requests.post", side_effect=fake_post),
        ):
            _correr_un_ciclo(
                listener,
                [
                    _update(
                        10,
                        999,
                        "/config",
                        first_name="Marta",
                        username="marta_x",
                    )
                ],
            )

        assert enviados == []
        assert "999" in caplog.text
        assert "Marta" in caplog.text
        assert "marta_x" in caplog.text

    def test_texto_libre_de_chat_conocido_se_ignora_sin_respuesta(self, caplog):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with patch("apd_scrap.listener.requests.post", side_effect=fake_post):
            _correr_un_ciclo(listener, [_update(10, 111, "hola, cómo estás?")])

        assert enviados == []

    def test_comando_desconocido_se_ignora(self):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with patch("apd_scrap.listener.requests.post", side_effect=fake_post):
            _correr_un_ciclo(listener, [_update(10, 111, "/start")])

        assert enviados == []


class TestOffsetYRobustez:
    def test_offset_avanza_tras_update_ignorado(self):
        """El offset avanza también ante updates ignorados (texto libre)."""
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)

        with patch("apd_scrap.listener.requests.post"):
            _correr_un_ciclo(listener, [_update(41, 111, "texto libre")])

        assert listener._offset == 42
        assert listener._llamadas_get[0]["params"]["offset"] == 0  # primera tanda
        assert listener._llamadas_get[1]["params"]["offset"] == 42  # siguiente

    def test_offset_avanza_con_varios_updates(self):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        with patch("apd_scrap.listener.requests.post"):
            _correr_un_ciclo(
                listener,
                [_update(7, 111, "/config"), _update(8, 111, "ruido")],
            )
        assert listener._offset == 9

    def test_error_de_red_hace_backoff_y_sigue(self, caplog):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        llamadas: list[int] = []

        def fake_get(url: str, params: Any = None, timeout: Any = None) -> _RespuestaFake:
            llamadas.append(1)
            if len(llamadas) == 1:
                raise ConnectionError("red caída")
            listener.stop()
            return _RespuestaFake({"ok": True, "result": []})

        with (
            caplog.at_level(logging.ERROR),
            patch("apd_scrap.listener.requests.get", side_effect=fake_get),
        ):
            listener.run()

        assert len(llamadas) == 2  # tras el error, reintentó
        assert any("error" in r.message.lower() for r in caplog.records)

    def test_backoff_crece_hasta_tope(self):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        esperas: list[float] = []

        def fake_wait(segundos: float) -> bool:
            esperas.append(segundos)
            return False

        with (
            patch.object(listener._stop, "wait", side_effect=fake_wait),
            patch("apd_scrap.listener.requests.get", side_effect=ConnectionError("x")),
        ):
            for _ in range(8):
                if listener._stop.is_set():
                    break
                listener._ciclo()
        # crece: 5, 10, 20, 40, 60, 60, ... tope 60
        assert esperas[:5] == [5.0, 10.0, 20.0, 40.0, 60.0]
        assert max(esperas) == 60.0

    def test_stop_corta_el_loop(self):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)

        liberado = threading.Event()

        def fake_get(url: str, params: Any = None, timeout: Any = None) -> _RespuestaFake:
            liberado.set()
            while not listener._stop.is_set():
                time.sleep(0.01)
            return _RespuestaFake({"ok": True, "result": []})

        with patch("apd_scrap.listener.requests.get", side_effect=fake_get):
            hilo = threading.Thread(target=listener.run, daemon=True)
            hilo.start()
            assert liberado.wait(timeout=2.0)
            listener.stop()
            hilo.join(timeout=2.0)
        assert not hilo.is_alive()

    def test_long_polling_timeout_configurado(self):
        """getUpdates usa long polling (timeout=25) con timeout HTTP mayor."""
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        with patch("apd_scrap.listener.requests.post"):
            _correr_un_ciclo(listener, [])
        params = listener._llamadas_get[0]["params"]
        assert params["timeout"] == 25
        assert listener._llamadas_get[0]["timeout"] > 25


class TestWhitelist:
    def test_docentes_sin_chat_no_entran_a_la_whitelist(self):
        docentes = [_docente("Con Alta", 111), _docente("Sin Alta", None)]
        listener = _listener(docentes)
        assert 111 in listener._docentes_por_chat
        assert None not in listener._docentes_por_chat
        assert len(listener._docentes_por_chat) == 1


class TestChatIdDuplicado:
    def test_chat_id_compartido_atiende_al_primer_docente_y_avisa(self, caplog):
        """Dos docentes con el mismo chat_id: gana el primero y se loguea WARNING.

        Caso real (2026-12-27): docentes 1/3/4 comparten chat_id provisorio;
        sin la regla el dict dejaba al último (Yanina) y el chat de Jorge
        recibía la configuración de otra docente.
        """
        primero = Docente(
            nombre="Jorge Izaguirre",
            chat_id=111,
            distritos=["MERLO"],
            materias=["MAT"],
            materias_modo="incluir",
        )
        segunda = Docente(
            nombre="Yanina Duran",
            chat_id=111,
            distritos=["MORENO"],
            materias=["MAT"],
            materias_modo="incluir",
        )
        listener = _listener([primero, segunda])
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with (
            caplog.at_level(logging.WARNING),
            patch("apd_scrap.listener.requests.post", side_effect=fake_post),
        ):
            _correr_un_ciclo(listener, [_update(10, 111, "/config")])

        assert len(enviados) == 1
        texto = enviados[0][1]
        assert "MERLO" in texto
        assert "MORENO" not in texto
        assert "Yanina Duran" in caplog.text
        assert "chat_id duplicado" in caplog.text.lower()


class TestMenuHelp:
    def test_help_responde_menu_con_comandos(self, caplog):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with caplog.at_level(logging.INFO), patch(
            "apd_scrap.listener.requests.post", side_effect=fake_post
        ):
            _correr_un_ciclo(listener, [_update(10, 111, "/help")])

        assert len(enviados) == 1
        chat_id, texto = enviados[0]
        assert chat_id == 111
        assert "/config" in texto
        assert "/help" in texto

    def test_help_ignora_chat_desconocido(self, caplog):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with caplog.at_level(logging.INFO), patch(
            "apd_scrap.listener.requests.post", side_effect=fake_post
        ):
            _correr_un_ciclo(listener, [_update(10, 999, "/help", first_name="Marta")])

        assert enviados == []
        assert "999" in caplog.text

    def test_comando_viejo_configuracion_se_ignora(self):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        enviados: list[tuple[int, str]] = []

        def fake_post(
            url: str, json: Any = None, data: Any = None, timeout: Any = None
        ) -> _RespuestaFake:
            payload = json if json is not None else data
            enviados.append((payload["chat_id"], payload["text"]))
            return _RespuestaFake({"ok": True, "result": {}})

        with patch("apd_scrap.listener.requests.post", side_effect=fake_post):
            _correr_un_ciclo(listener, [_update(10, 111, "/configuracion")])

        assert enviados == []

    def test_registrar_comandos_envia_setmycommands(self):
        docentes = [_docente("Ana García", 111)]
        listener = _listener(docentes)
        llamadas: list[dict[str, Any]] = []

        def fake_post(url: str, json: Any = None, timeout: Any = None) -> _RespuestaFake:
            llamadas.append({"url": url, "json": json})
            return _RespuestaFake({"ok": True, "result": True})

        with patch("apd_scrap.listener.requests.post", side_effect=fake_post):
            listener.registrar_comandos()

        assert len(llamadas) == 1
        assert llamadas[0]["url"].endswith("/setMyCommands")
        cmds = [c["command"] for c in llamadas[0]["json"]["commands"]]
        assert cmds == ["config", "help"]

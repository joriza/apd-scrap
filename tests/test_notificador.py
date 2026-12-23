"""Tests del Notificador: logica de notificaciones Telegram centralizada (H3).

Una sola lectura de credenciales, mensajes y retornos consistentes para
los cuatro avisos que antes estaban duplicados en el pipeline.
"""

import logging

import pytest

from apd_scrap.notificador import Notificador


@pytest.fixture
def sin_env(monkeypatch):
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)


@pytest.fixture
def con_env(monkeypatch):
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "12345")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "tok")


class TestCredenciales:
    def test_sin_chat_id_no_esta_disponible(self, sin_env):
        n = Notificador(logger=logging.getLogger("test"))
        assert not n.disponible()

    def test_con_chat_id_esta_disponible(self, con_env):
        n = Notificador(logger=logging.getLogger("test"))
        assert n.disponible()

    def test_chat_id_inyectable_sin_entorno(self, sin_env):
        n = Notificador(logger=logging.getLogger("test"), chat_id=999)
        assert n.disponible()
        assert n.chat_id == 999


class TestAvisos:
    def _mock_send(self, monkeypatch, retorno=True, captura=None):
        llamadas = captura if captura is not None else []
        monkeypatch.setattr(
            "apd_scrap.utils.telegram.send_mensaje", lambda texto, chat: llamadas.append((texto, chat)) or retorno
        )
        return llamadas

    def test_api_caida_envia_texto_con_distrito(self, con_env, monkeypatch):
        llamadas = self._mock_send(monkeypatch)
        n = Notificador(logger=logging.getLogger("test"))
        assert n.api_caida("MERLO") is True
        texto, chat = llamadas[0]
        assert "MERLO" in texto
        assert "no respondió" in texto
        assert chat == 12345

    def test_api_caida_sin_credenciales_falla(self, sin_env, monkeypatch):
        llamadas = self._mock_send(monkeypatch)
        n = Notificador(logger=logging.getLogger("test"))
        assert n.api_caida("MERLO") is False
        assert llamadas == []

    def test_sin_ofertas_agrega_latido(self, con_env, monkeypatch):
        llamadas = self._mock_send(monkeypatch)
        n = Notificador(logger=logging.getLogger("test"))
        assert n.sin_ofertas("MERLO") is True
        assert "sigue activo" in llamadas[0][0]

    def test_reporte_vacio_envia_copete(self, con_env, monkeypatch):
        llamadas = self._mock_send(monkeypatch)
        n = Notificador(logger=logging.getLogger("test"))
        assert n.reporte_vacio("2026-12-23", "MERLO", 3, 10) is True
        texto, _ = llamadas[0]
        assert "MERLO" in texto and "10" in texto

    def test_envio_fallido_retorna_false(self, con_env, monkeypatch):
        self._mock_send(monkeypatch, retorno=False)
        n = Notificador(logger=logging.getLogger("test"))
        assert n.sin_ofertas("MERLO") is False


class TestReporteConDocumento:
    def test_reporte_envia_documento_con_caption(self, con_env, monkeypatch):
        enviados = []
        monkeypatch.setattr(
            "apd_scrap.utils.telegram.send_document",
            lambda ruta, chat, caption: enviados.append((ruta, chat, caption)) or True,
        )
        n = Notificador(logger=logging.getLogger("test"))
        ok = n.reporte(
            "2026-12-23", "MERLO", 3, 1, 2, 10, "reporte.pdf"
        )
        assert ok is True
        ruta, chat, caption = enviados[0]
        assert ruta == "reporte.pdf"
        assert chat == 12345
        assert "MERLO" in caption

    def test_reporte_falla_sin_credenciales(self, sin_env, monkeypatch):
        enviados = []
        monkeypatch.setattr(
            "apd_scrap.utils.telegram.send_document",
            lambda ruta, chat, caption: enviados.append(ruta) or True,
        )
        n = Notificador(logger=logging.getLogger("test"))
        assert n.reporte("2026-12-23", "MERLO", 3, 1, 2, 10, "r.pdf") is False
        assert enviados == []

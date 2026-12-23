"""Tests para el notificador de Telegram (apd_scrap.utils.telegram)."""

from unittest.mock import Mock, patch

import pytest

from apd_scrap.utils.telegram import construir_caption, send_document, send_mensaje


@pytest.fixture
def pdf_tmp(tmp_path):
    p = tmp_path / "informe.pdf"
    p.write_bytes(b"%PDF-1.4 simulado")
    return p


class TestSendMensaje:
    def test_envio_exitoso(self):
        resp = Mock(ok=True, status_code=200, json=lambda: {"ok": True, "result": {}})
        with patch("apd_scrap.utils.telegram.requests.post", return_value=resp) as mock_post:
            ok = send_mensaje("sin ofertas hoy", 942975546, token="tok")
        assert ok is True
        assert mock_post.call_count == 1
        kwargs = mock_post.call_args.kwargs
        assert kwargs["data"] == {"chat_id": 942975546, "text": "sin ofertas hoy"}

    def test_fallo_api_devuelve_false_sin_explotar(self):
        resp = Mock(
            ok=True, status_code=200, json=lambda: {"ok": False, "description": "chat not found"}
        )
        with patch("apd_scrap.utils.telegram.requests.post", return_value=resp):
            assert send_mensaje("hola", 1, token="tok") is False

    def test_excepcion_de_red_devuelve_false(self):
        with patch(
            "apd_scrap.utils.telegram.requests.post", side_effect=ConnectionError("sin red")
        ):
            assert send_mensaje("hola", 1, token="tok") is False

    def test_sin_token_devuelve_false(self, monkeypatch):
        monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
        assert send_mensaje("hola", 1) is False


class TestSendDocument:
    def test_envio_exitoso(self, pdf_tmp):
        resp = Mock(ok=True, status_code=200, json=lambda: {"ok": True, "result": {}})
        with patch("apd_scrap.utils.telegram.requests.post", return_value=resp) as mock_post:
            ok = send_document(pdf_tmp, 942975546, "caption de prueba", token="tok")
        assert ok is True
        assert mock_post.call_count == 1
        kwargs = mock_post.call_args.kwargs
        assert kwargs["data"]["chat_id"] == 942975546
        assert kwargs["data"]["caption"] == "caption de prueba"
        assert kwargs["files"]["document"][0] == pdf_tmp.name

    def test_fallo_api_devuelve_false_sin_explotar(self, pdf_tmp):
        resp = Mock(
            ok=True, status_code=200, json=lambda: {"ok": False, "description": "chat not found"}
        )
        with patch("apd_scrap.utils.telegram.requests.post", return_value=resp):
            assert send_document(pdf_tmp, 1, "cap", token="tok") is False

    def test_excepcion_de_red_devuelve_false(self, pdf_tmp):
        with patch(
            "apd_scrap.utils.telegram.requests.post", side_effect=ConnectionError("sin red")
        ):
            assert send_document(pdf_tmp, 1, "cap", token="tok") is False

    def test_archivo_inexistente_devuelve_false(self, tmp_path):
        assert send_document(tmp_path / "no.pdf", 1, "cap", token="tok") is False

    def test_sin_token_devuelve_false(self, pdf_tmp, monkeypatch):
        monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
        assert send_document(pdf_tmp, 1, "cap", token=None) is False

    def test_token_tomado_del_entorno_si_no_se_pasa(self, pdf_tmp, monkeypatch):
        monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "tok-entorno")
        resp = Mock(ok=True, status_code=200, json=lambda: {"ok": True, "result": {}})
        with patch("apd_scrap.utils.telegram.requests.post", return_value=resp) as mock_post:
            assert send_document(pdf_tmp, 942975546, "cap") is True
        assert "tok-entorno" in mock_post.call_args.args[0]


class TestConstruirCaption:
    def test_formato_del_copete_validado(self):
        from apd_scrap.version import version_texto

        cap = construir_caption("2026-03-18", "Merlo", 20, 3, 17, 45)
        assert cap == (
            "Ofertas APD — 2026-03-18 Merlo: 45 Publicadas → "
            "20 incumbencias, 3 elegibles, 17 caídas"
            f" · {version_texto()}"
        )

"""Tests para la decodificación JSON tolerante a charset de la API.

La API de ABC envía bytes cp1252 con content-type application/json sin
charset; requests.json() decodifica como UTF-8 con errors='replace' y
produce U+FFFD (diagnóstico 2026-12-20). json_desde_content decodifica
desde response.content: UTF-8 estricto primero, cp1252 como fallback.
"""

import json
from unittest.mock import Mock

from apd_scrap.scrapers.apd_scraper import json_desde_content


class TestJsonDesdeContent:
    def test_bytes_cp1252_sin_perdida(self):
        resp = Mock()
        resp.content = json.dumps({"domicilio": "GARCÍA VELLOSO"}, ensure_ascii=False).encode(
            "cp1252"
        )
        resp.apparent_encoding = None
        data = json_desde_content(resp)
        assert data["domicilio"] == "GARCÍA VELLOSO"
        assert "\ufffd" not in data["domicilio"]

    def test_bytes_utf8_validos(self):
        resp = Mock()
        resp.content = json.dumps({"domicilio": "MUÑIZ"}, ensure_ascii=False).encode("utf-8")
        resp.apparent_encoding = None
        assert json_desde_content(resp)["domicilio"] == "MUÑIZ"

    def test_json_invalido_en_ambos_levanta(self):
        resp = Mock()
        resp.content = b"no es json"
        resp.apparent_encoding = None
        try:
            json_desde_content(resp)
        except Exception as e:
            assert "JSON" in str(type(e).__name__) or "json" in str(e).lower()
        else:
            raise AssertionError("debía fallar con JSON inválido")

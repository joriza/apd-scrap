"""Tests de la etapa E6 (S6: H11, H12, H18) de la auditoría de diseño 2026-12-27."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from apd_scrap.exceptions import FetchError
from apd_scrap.scrapers.apd_scraper import APDScraper

ROOT = Path(__file__).resolve().parent.parent


def _cargar_script(nombre: str):
    ruta = ROOT / "scripts" / f"{nombre}.py"
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _retry_params(func) -> dict:
    """Extrae los parámetros capturados por el wrapper de retry_with_backoff."""
    code = func.__code__
    celdas = func.__closure__ or ()
    return {
        nombre: celda.cell_contents
        for nombre, celda in zip(code.co_freevars, celdas, strict=False)
        if nombre != "func"
    }


# --- H11: RetryConfig.API_HTTP en el scraper ---


def test_scraper_reintentos_usan_retry_config_api_http(monkeypatch):
    from apd_scrap.utils.retry import RetryConfig

    personalizada = {
        "max_retries": 5,
        "initial_delay": 0.125,
        "max_delay": 7.0,
        "backoff_factor": 3.0,
        "jitter": False,
    }
    monkeypatch.setattr(RetryConfig, "API_HTTP", personalizada)

    ruta = ROOT / "apd_scrap" / "scrapers" / "apd_scraper.py"
    spec = importlib.util.spec_from_file_location("apd_scraper_fresh_e6", ruta)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)

    for nombre in ("_fetch_data", "_fetch_check_offer_lote"):
        params = _retry_params(getattr(modulo.APDScraper, nombre))
        for clave, valor in personalizada.items():
            assert params[clave] == valor, f"{nombre}: {clave} no usa API_HTTP"
        assert params["exceptions"] == (
            requests.Timeout,
            requests.ConnectionError,
            requests.exceptions.RequestException,
        )


def test_fetch_data_json_invalido_es_fetch_error():
    resp = Mock(spec=requests.Response)
    resp.raise_for_status = Mock()
    resp.status_code = 200
    resp.content = b"esto no es json"
    resp.apparent_encoding = "utf-8"
    session = Mock()
    session.get.return_value = resp
    scraper = APDScraper(session=session)

    with pytest.raises(FetchError, match="no es un JSON válido"):
        scraper._fetch_data({})


# --- H12: pacing inyectable y sin sleep duplicado ---


def test_rate_limiter_acepta_reloj_y_sleep_inyectables(monkeypatch):
    from apd_scrap.utils.rate_limiter import RateLimiter

    reloj = {"t": 100.0}
    dormidas: list[float] = []

    def fake_sleep(segundos: float) -> None:
        dormidas.append(segundos)
        reloj["t"] += segundos

    def prohibido_real(_s: float) -> None:
        raise AssertionError("no debe usar time.sleep real")

    monkeypatch.setattr("apd_scrap.utils.rate_limiter.time.sleep", prohibido_real)

    limiter = RateLimiter(
        max_requests=10,
        period=1.0,
        min_interval=0.25,
        clock=lambda: reloj["t"],
        sleep=fake_sleep,
    )

    assert limiter.wait_if_needed() == 0.0
    espera = limiter.wait_if_needed()
    assert espera == 0.25
    assert dormidas == [0.25]
    assert reloj["t"] == 100.25


def test_scraper_inyecta_limiters_y_reloj(monkeypatch):
    from apd_scrap.utils.rate_limiter import RateLimiter

    reloj = {"t": 50.0}
    dormidas: list[float] = []

    def fake_sleep(segundos: float) -> None:
        dormidas.append(segundos)
        reloj["t"] += segundos

    monkeypatch.setattr(
        "time.sleep", lambda _s: (_ for _ in ()).throw(AssertionError("sleep real"))
    )
    monkeypatch.setattr(
        "apd_scrap.utils.rate_limiter.time.sleep",
        lambda _s: (_ for _ in ()).throw(AssertionError("sleep real")),
    )

    scraper = APDScraper(clock=lambda: reloj["t"], sleep=fake_sleep)
    try:
        assert isinstance(scraper.rate_limiter, RateLimiter)
        scraper.rate_limiter.wait_if_needed()
        assert scraper.rate_limiter.wait_if_needed() == 0.15
        assert dormidas and dormidas[0] == pytest.approx(0.15)
    finally:
        scraper.close()


def test_scraper_acepta_limiters_inyectados():
    limiter = Mock()
    limiter_postulantes = Mock()
    scraper = APDScraper(rate_limiter=limiter, rate_limiter_postulantes=limiter_postulantes)
    try:
        assert limiter.wait_if_needed.call_count == 0
        session = Mock()
        resp = Mock(spec=requests.Response)
        resp.status_code = 200
        resp.raise_for_status = Mock()
        resp.content = b'{"response":{"numFound":0,"docs":[]}}'
        session.get.return_value = resp
        scraper.session = session
        scraper._fetch_data({})
        assert limiter.wait_if_needed.call_count == 1
    finally:
        scraper.close()


def test_script_postulantes_no_duplica_sleep_del_limiter(tmp_path, monkeypatch):
    from apd_scrap.database.connection import DatabaseConnection

    db_path = tmp_path / "data" / "apd.db"
    with DatabaseConnection(str(db_path)) as db:
        db.initialize_schema()
        db.save_ofertas(
            [{"ige": 100 + i, "estado": "PUBLICADA", "descdistrito": "MERLO"} for i in range(3)],
            distrito="MERLO",
        )

    modulo = _cargar_script("actualizar_postulantes")
    dormidas: list[float] = []

    class _ScraperFake:
        def fetch_postulantes(self, ige):
            return {"response": {"docs": []}}

        def close(self):
            pass

    monkeypatch.setattr(modulo, "APDScraper", _ScraperFake)
    monkeypatch.setattr(modulo.time, "sleep", lambda s: dormidas.append(s))

    stats = modulo.actualizar_postulantes(1, db_path=str(db_path))

    assert stats["errores"] == 0
    assert dormidas == []


def test_script_postulantes_conserva_pausa_larga_periodica(tmp_path, monkeypatch):
    from apd_scrap.database.connection import DatabaseConnection

    db_path = tmp_path / "data" / "apd.db"
    with DatabaseConnection(str(db_path)) as db:
        db.initialize_schema()
        db.save_ofertas(
            [{"ige": 1000 + i, "estado": "PUBLICADA", "descdistrito": "MERLO"} for i in range(101)],
            distrito="MERLO",
        )

    modulo = _cargar_script("actualizar_postulantes")
    dormidas: list[float] = []

    class _ScraperFake:
        def fetch_postulantes(self, ige):
            return {"response": {"docs": []}}

        def close(self):
            pass

    monkeypatch.setattr(modulo, "APDScraper", _ScraperFake)
    monkeypatch.setattr(modulo.time, "sleep", lambda s: dormidas.append(s))
    monkeypatch.setattr(modulo.random, "uniform", lambda a, b: float(a))

    stats = modulo.actualizar_postulantes(1, db_path=str(db_path))

    assert stats["errores"] == 0
    assert len(dormidas) == 1
    assert dormidas[0] == modulo.PAUSA_LARGA_MIN


# --- H18: faceta de distritos delega y error JSON único ---


def test_fetch_faceta_distritos_delega_en_fetch_faceta(monkeypatch):
    scrapers = []
    llamadas_directas: list[dict] = []
    llamadas_delegadas: list[dict] = []

    respuesta = {
        "response": {"numFound": 0, "docs": []},
        "facet_counts": {"facet_fields": {"descdistrito": {"merlo": 123, "moreno": 0}}},
    }

    s = APDScraper.__new__(APDScraper)
    llamadas_directas.clear()

    def fake_fetch_data(params):
        llamadas_directas.append(dict(params))
        return respuesta

    monkeypatch.setattr(s, "_fetch_data", fake_fetch_data)
    conteos = s.fetch_faceta_distritos("publicada")

    s2 = APDScraper.__new__(APDScraper)
    monkeypatch.setattr(
        s2, "_fetch_data", lambda params: llamadas_delegadas.append(dict(params)) or respuesta
    )
    conteos2 = s2._fetch_faceta("descdistrito", fq="estado:publicada")
    scrapers.extend([s, s2])

    assert conteos == {"MERLO": 123}
    assert conteos == conteos2
    assert llamadas_directas == llamadas_delegadas
    assert llamadas_directas[0]["facet.field"] == "descdistrito"
    assert llamadas_directas[0]["fq"] == "estado:publicada"


def test_fetch_faceta_distritos_sin_estado_no_envia_fq(monkeypatch):
    s = APDScraper.__new__(APDScraper)
    capturados: dict = {}
    respuesta = {
        "response": {"numFound": 0, "docs": []},
        "facet_counts": {"facet_fields": {"descdistrito": {"merlo": 2}}},
    }
    monkeypatch.setattr(s, "_fetch_data", lambda params: capturados.update(params) or respuesta)

    assert s.fetch_faceta_distritos() == {"MERLO": 2}
    assert "fq" not in capturados

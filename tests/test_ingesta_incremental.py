"""Modo incremental de ofertas: traer solo ofertas con ige nuevo."""

from apd_scrap.config import Config


def test_params_incrementales_con_rango_de_ige():
    """Con ige_minimo, el fq agrega el rango server-side ige:[min TO *]."""
    config = Config()
    params = config.get_api_query_params("merlo", rows=100, ige_minimo=4455363)
    assert params["fq"] == "descdistrito:MERLO AND ige:[4455364 TO *]"


def test_params_incrementales_con_estado():
    """ige_minimo se combina con el filtro de estado."""
    config = Config()
    params = config.get_api_query_params("merlo", rows=100, estado="publicada", ige_minimo=100)
    assert params["fq"] == "descdistrito:MERLO AND estado:publicada AND ige:[101 TO *]"


def test_params_sin_ige_minimo_no_cambian():
    """Sin ige_minimo, el fq queda como siempre (compatibilidad)."""
    config = Config()
    params = config.get_api_query_params("merlo", rows=100)
    assert params["fq"] == "descdistrito:MERLO"

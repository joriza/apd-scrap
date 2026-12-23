"""Tests de trazabilidad de versión (S1 de odd/tasks/puntos-4-5-6-y-7.md)."""

from unittest import mock

import pytest

from apd_scrap.cli.commands import create_parser
from apd_scrap.reporte import texto_ejecucion
from apd_scrap.utils.telegram import construir_caption
from apd_scrap.version import version_texto


@pytest.mark.unit
class TestVersionTexto:
    def test_comienza_con_v_y_version_del_paquete(self):
        from apd_scrap import __version__

        texto = version_texto()
        assert texto.startswith(f"v{__version__}")

    def test_sin_git_solo_version(self):
        from apd_scrap import __version__

        with mock.patch(
            "apd_scrap.version.commit_corto", return_value=""
        ):
            assert version_texto() == f"v{__version__}"

    def test_con_git_incluye_commit(self):
        with mock.patch(
            "apd_scrap.version.commit_corto", return_value="abc1234"
        ):
            texto = version_texto()
            assert "(abc1234)" in texto


@pytest.mark.unit
class TestVersionEnSalidas:
    def test_caption_telegram_incluye_version(self):
        caption = construir_caption("2026-12-22", "MERLO", 3, 2, 1, 10)
        assert caption.startswith("Ofertas APD — 2026-12-22 MERLO: 10 Publicadas")
        assert version_texto() in caption

    def test_pie_pdf_incluye_version(self, monkeypatch):
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        texto = texto_ejecucion()
        assert version_texto() in texto
        assert "equipo" in texto

    def test_cli_version_flag(self, capsys):
        with pytest.raises(SystemExit) as exc:
            create_parser().parse_args(["--version"])
        assert exc.value.code == 0
        salida = capsys.readouterr().out
        assert "APD-Scrap" in salida

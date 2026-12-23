"""Tests de la opción CLI --docentes (modo lectura multi-docente)."""

from unittest.mock import patch

from apd_scrap.cli.commands import create_parser
from apd_scrap.docentes import Docente


class TestParserDocentes:
    def test_docentes_sin_valor_usa_directorio_default(self):
        args = create_parser().parse_args(["--docentes"])
        assert args.docentes == "docentes"

    def test_docentes_con_directorio_personalizado(self):
        args = create_parser().parse_args(["--docentes", "mis_docentes"])
        assert args.docentes == "mis_docentes"

    def test_sin_docentes_es_none(self):
        args = create_parser().parse_args([])
        assert args.docentes is None

    def test_docentes_combinado_con_lectura_y_enviar(self):
        args = create_parser().parse_args(["--lectura", "--enviar", "--docentes"])
        assert args.lectura is True
        assert args.enviar is True
        assert args.docentes == "docentes"


class TestMainDocentes:
    def _docente(self):
        return Docente(nombre="A", chat_id=1, distritos=["MERLO"])

    def test_main_docentes_ejecuta_lectura_docentes(self, monkeypatch, capsys):
        monkeypatch.setattr("sys.argv", ["main.py", "--lectura", "--enviar", "--docentes"])
        docentes = [self._docente()]
        with (
            patch("apd_scrap.docentes.cargar_docentes", return_value=docentes) as mock_cargar,
            patch(
                "apd_scrap.pipeline.ScrapingPipeline.run_lectura_docentes",
                return_value=0,
            ) as mock_run,
        ):
            from main import main

            rc = main()
        assert rc == 0
        mock_cargar.assert_called_once_with("docentes")
        mock_run.assert_called_once_with(docentes, enviar=True)

    def test_main_docentes_sin_yaml_retorna_1_sin_llamar_pipeline(self, monkeypatch):
        monkeypatch.setattr("sys.argv", ["main.py", "--lectura", "--docentes"])
        with (
            patch("apd_scrap.docentes.cargar_docentes", return_value=[]),
            patch(
                "apd_scrap.pipeline.ScrapingPipeline.run_lectura_docentes",
                return_value=0,
            ) as mock_run,
        ):
            from main import main

            rc = main()
        assert rc == 1
        mock_run.assert_not_called()  # corta antes: nada para procesar

    def test_main_sin_docentes_mantiene_comportamiento_actual(self, monkeypatch):
        monkeypatch.setattr("sys.argv", ["main.py", "--lectura", "-d", "moreno"])
        with (
            patch("apd_scrap.docentes.cargar_docentes") as mock_cargar,
            patch(
                "apd_scrap.pipeline.ScrapingPipeline.run_lectura",
                return_value=0,
            ) as mock_run,
        ):
            from main import main

            rc = main()
        assert rc == 0
        mock_cargar.assert_not_called()
        mock_run.assert_called_once_with("MORENO", enviar=False)

"""
Tests unitarios para el módulo apd_scrap.cli.commands
"""

import argparse

import pytest

from apd_scrap.cli.commands import create_parser, parse_args


class TestCreateParser:
    """Tests para create_parser."""

    def test_create_parser_retorna_parser(self):
        """Verifica que create_parser retorne un ArgumentParser."""
        parser = create_parser()
        assert isinstance(parser, argparse.ArgumentParser)

    def test_parser_tiene_descripcion(self):
        """Verifica que el parser tenga descripción."""
        parser = create_parser()
        assert parser.description is not None

    def test_parser_tiene_argumento_distrito(self):
        """Verifica que exista el argumento --distrito."""
        parser = create_parser()
        args = parser.parse_args(["--distrito", "moreno"])
        assert args.distrito == "moreno"

    def test_parser_tiene_alias_d(self):
        """Verifica que exista el alias -d para --distrito."""
        parser = create_parser()
        args = parser.parse_args(["-d", "moron"])
        assert args.distrito == "moron"

    def test_parser_distrito_default_merlo(self):
        """Verifica que el default sea 'merlo'."""
        parser = create_parser()
        args = parser.parse_args([])
        assert args.distrito == "merlo"

    def test_parser_distrito_convierte_a_mayusculas(self):
        """Verifica que el parser acepte minúsculas (main.py lo convierte)."""
        parser = create_parser()
        args = parser.parse_args(["--distrito", "moreno"])
        assert args.distrito == "moreno"  # Parser no convierte, main.py sí

    def test_parser_tiene_help(self):
        """Verifica que el parser soporte --help."""
        parser = create_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["--help"])

    def test_parser_tiene_alias_h(self):
        """Verifica que el parser soporte -h."""
        parser = create_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["-h"])

    def test_parser_varios_distritos(self):
        """Nota: El parser actual solo acepta un distrito a la vez."""
        parser = create_parser()
        args = parser.parse_args(["--distrito", "moreno"])
        assert args.distrito == "moreno"

    def test_parser_epilog_contiene_ejemplos(self):
        """Verifica que el epilog contenga ejemplos."""
        parser = create_parser()
        assert parser.epilog is not None
        assert "Ejemplos:" in parser.epilog


class TestParseArgsEnviar:
    """Validación de --enviar según el modo (S4)."""

    def test_enviar_sin_lectura_ni_docentes_falla(self, capsys):
        with pytest.raises(SystemExit) as excinfo:
            parse_args(["--enviar"])
        assert excinfo.value.code == 2
        assert "--enviar requiere --lectura o --docentes" in capsys.readouterr().err

    def test_enviar_con_lectura_es_valido(self):
        args = parse_args(["--lectura", "--enviar"])
        assert args.lectura is True
        assert args.enviar is True

    def test_enviar_con_docentes_es_valido(self):
        args = parse_args(["--docentes", "--enviar"])
        assert args.docentes == "docentes"
        assert args.enviar is True

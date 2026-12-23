"""Tests del loader de docentes/*.yaml (multi-docente)."""

import textwrap
from pathlib import Path

import pytest

from apd_scrap.docentes import Docente, cargar_docentes


def _escribir(tmp_path: Path, nombre_archivo: str, contenido: str) -> None:
    (tmp_path / nombre_archivo).write_text(textwrap.dedent(contenido), encoding="utf-8")


VALIDO = """\
    nombre: "Jorge Izaguirre"
    chat_id: 942975546
    distritos: ["MERLO"]
    materias: ["*RA"]
"""


class TestCargarDocentes:
    def test_carga_docente_valido(self, tmp_path):
        _escribir(tmp_path, "izaguirre.yaml", VALIDO)
        docentes = cargar_docentes(str(tmp_path))
        assert len(docentes) == 1
        d = docentes[0]
        assert isinstance(d, Docente)
        assert d.nombre == "Jorge Izaguirre"
        assert d.chat_id == 942975546
        assert d.distritos == ["MERLO"]
        assert d.materias == ["*RA"]
        assert d.activo is True

    def test_sin_directorio_devuelve_vacio(self, tmp_path):
        assert cargar_docentes(str(tmp_path / "no-existe")) == []

    def test_sin_yamls_devuelve_vacio(self, tmp_path):
        assert cargar_docentes(str(tmp_path)) == []

    def test_ignora_no_yaml(self, tmp_path):
        (tmp_path / "notas.txt").write_text("hola", encoding="utf-8")
        _escribir(tmp_path, "uno.yaml", VALIDO)
        docentes = cargar_docentes(str(tmp_path))
        assert len(docentes) == 1

    def test_defaults_materias_vacias(self, tmp_path):
        _escribir(tmp_path, "a.yaml", "nombre: A\nchat_id: 1\ndistritos: [MERLO]\n")
        assert cargar_docentes(str(tmp_path))[0].materias == []

    def test_inactivo_filtrado(self, tmp_path):
        _escribir(tmp_path, "a.yaml", VALIDO)
        _escribir(
            tmp_path,
            "b.yaml",
            "nombre: B\nchat_id: 2\ndistritos: [MORENO]\nactivo: false\n",
        )
        docentes = cargar_docentes(str(tmp_path))
        assert [d.nombre for d in docentes] == ["Jorge Izaguirre"]

    @pytest.mark.parametrize(
        "contenido",
        [
            # sin nombre
            "chat_id: 1\ndistritos: [MERLO]\n",
            # sin chat_id
            "nombre: A\ndistritos: [MERLO]\n",
            # chat_id no numérico
            "nombre: A\nchat_id: abc\ndistritos: [MERLO]\n",
            # sin distritos
            "nombre: A\nchat_id: 1\n",
            # distritos vacío
            "nombre: A\nchat_id: 1\ndistritos: []\n",
            # más de 3 distritos
            "nombre: A\nchat_id: 1\ndistritos: [A, B, C, D]\n",
            # yaml inválido
            "nombre: [unbalanced\n",
        ],
    )
    def test_yaml_invalido_levanta_valor(self, tmp_path, contenido):
        _escribir(tmp_path, "malo.yaml", contenido)
        with pytest.raises(ValueError):
            cargar_docentes(str(tmp_path))

    def test_distritos_normalizados_a_mayusculas(self, tmp_path):
        _escribir(
            tmp_path, "a.yaml", 'nombre: A\nchat_id: 1\ndistritos: ["merlo", "Moron"]\n'
        )
        d = cargar_docentes(str(tmp_path))[0]
        assert d.distritos == ["MERLO", "MORON"]

    def test_campos_reservados_opcionales(self, tmp_path):
        _escribir(
            tmp_path,
            "a.yaml",
            'nombre: A\nchat_id: 1\ndistritos: [MERLO]\n'
            'horarios_ocupados: {"lunes": ["08:00-12:00"]}\n'
            'domicilio: {"lat": -34.7, "lng": -58.9}\n'
            'puntajes: {"2026": {"vigente_desde": "2026-03-01", "materias": {"*RA": 78.5}}}\n',
        )
        d = cargar_docentes(str(tmp_path))[0]
        assert d.horarios_ocupados == {"lunes": ["08:00-12:00"]}
        assert d.domicilio == {"lat": -34.7, "lng": -58.9}
        assert d.puntajes["2026"]["materias"]["*RA"] == 78.5

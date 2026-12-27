"""Matriz de normalización única de horarios_ocupados (B2, S1/S4)."""

from __future__ import annotations

from apd_scrap.horarios import normalizar_horarios_ocupados


class TestNormalizacionFormatos:
    def test_bloques_lista_con_dia_codigo(self):
        entradas = normalizar_horarios_ocupados(
            [{"dia": "LUN", "horario": "08:30-12:30", "escuela": "MS0005"}]
        )
        assert len(entradas) == 1
        e = entradas[0]
        assert e.dia == "lunes"
        assert e.dia_etiqueta == "LUN"
        assert (e.inicio, e.fin) == (510, 750)
        assert e.rango_etiqueta == "08:30-12:30"
        assert e.escuela == "MS0005"

    def test_bloques_usa_escuela_actual_si_falta_escuela(self):
        entradas = normalizar_horarios_ocupados(
            [{"dia": "MAR", "horario": "09:30-12:30"}],
            escuela_actual="0136DM0001",
        )
        assert entradas[0].escuela == "0136DM0001"

    def test_dict_v2_con_escuela_y_materia(self):
        entradas = normalizar_horarios_ocupados(
            {
                "lunes": [
                    {
                        "desde": "13:00",
                        "hasta": "17:10",
                        "escuela": "0073MT0002",
                        "materia": "IAE",
                    }
                ]
            }
        )
        assert len(entradas) == 1
        e = entradas[0]
        assert e.dia == "lunes"
        assert e.dia_etiqueta == "lunes"
        assert (e.inicio, e.fin) == (780, 1030)
        assert e.rango_etiqueta == "13:00-17:10"
        assert e.escuela == "0073MT0002"
        assert e.materia == "IAE"

    def test_dict_v2_acepta_hora_compacta(self):
        entradas = normalizar_horarios_ocupados({"lunes": [{"desde": "0940", "hasta": "1200"}]})
        assert [(e.inicio, e.fin) for e in entradas] == [(580, 720)]

    def test_dict_legacy_string_de_rango(self):
        entradas = normalizar_horarios_ocupados(
            {"lunes": "08:00-12:00"}, escuela_actual="0136DM0001"
        )
        assert len(entradas) == 1
        e = entradas[0]
        assert e.dia == "lunes"
        assert (e.inicio, e.fin) == (480, 720)
        assert e.rango_etiqueta == "08:00-12:00"
        assert e.escuela == "0136DM0001"

    def test_dict_legacy_lista_de_rangos_por_dia(self):
        entradas = normalizar_horarios_ocupados(
            {"lunes": ["08:00-12:00", "13:00-15:30"]},
            escuela_actual="0136DM0001",
        )
        assert [(e.dia, e.inicio, e.fin) for e in entradas] == [
            ("lunes", 480, 720),
            ("lunes", 780, 930),
        ]
        assert [e.rango_etiqueta for e in entradas] == ["08:00-12:00", "13:00-15:30"]
        assert all(e.escuela == "0136DM0001" for e in entradas)

    def test_dict_legacy_tuplas_de_minutos(self):
        entradas = normalizar_horarios_ocupados({"martes": [(480, 720)]})
        assert len(entradas) == 1
        e = entradas[0]
        assert e.dia == "martes"
        assert (e.inicio, e.fin) == (480, 720)
        assert e.rango_etiqueta == "08:00-12:00"

    def test_vacio_devuelve_lista_vacia(self):
        assert normalizar_horarios_ocupados({}) == []
        assert normalizar_horarios_ocupados(None) == []

    def test_descarta_rangos_ilegibles_sin_explotar(self):
        entradas = normalizar_horarios_ocupados({"lunes": ["no-es-hora", "08:00-09:00"]})
        assert [(e.inicio, e.fin) for e in entradas] == [(480, 540)]

"""Tests del generador de informe de configuración (Bloque 2, T1).

Spec S1: contenido por docente, privacidad sin CUIL/chat_id, los 3
formatos de horarios ocupados, modo excluir vs incluir.
"""

from __future__ import annotations

from datetime import datetime

from apd_scrap.config_informe import _horarios_ocupados_texto, mensaje_configuracion
from apd_scrap.docentes import Docente


def _docente(**overrides: object) -> Docente:
    d = Docente(
        nombre="Jorge",
        distritos=["MERLO"],
        chat_id=123,
        materias=[],
        materias_modo="incluir",
        horarios_ocupados={},
        cuil="20217355827",  # NUNCA debe salir en el mensaje
    )
    for clave, valor in overrides.items():
        setattr(d, clave, valor)
    return d


OBLEA = [
    {"cargoarea": "IAF", "rama": "E", "total": "31.90"},
    {"cargoarea": "IAF", "rama": "T", "total": "30.34"},
    {"cargoarea": "NTI", "rama": "E", "total": "39.85"},
]


class TestMensaje:
    def test_campos_basicos(self):
        msg = mensaje_configuracion(_docente(), ahora=datetime(2026, 12, 26, 15, 30))
        assert "generada: 2026-12-26 15:30" in msg
        assert "• Distritos: MERLO" in msg
        assert "• Materias: todas" in msg
        assert "• Escuelas excluidas: —" in msg
        assert "• Horarios ocupados: —" in msg
        assert "≥ 12 hs" not in msg
        assert "30 min" in msg

    def test_incluye_id_del_docente_del_archivo(self):
        msg = mensaje_configuracion(
            _docente(archivo="3-soliz_patricia.yaml"), ahora=datetime(2026, 12, 26, 15, 30)
        )
        assert "docente id 3" in msg

    def test_sin_archivo_no_inventa_id(self):
        msg = mensaje_configuracion(_docente())
        assert "docente id" not in msg

    def test_privacidad_sin_cuil_ni_chat_id(self):
        msg = mensaje_configuracion(_docente(), OBLEA, anio_oblea="2026")
        assert "20217355827" not in msg
        assert "123" not in msg

    def test_conteo_asignaturas_oblea_distintas(self):
        # 3 filas pero IAF se repite: 2 asignaturas distintas
        msg = mensaje_configuracion(_docente(), OBLEA, anio_oblea="2026")
        assert "Asignaturas autorizadas (oblea 2026): 2" in msg

    def test_sin_oblea(self):
        msg = mensaje_configuracion(_docente())
        assert "oblea no cargada" in msg

    def test_modo_excluir_lista_materias(self):
        msg = mensaje_configuracion(_docente(materias_modo="excluir", materias=["FQA", "MCS"]))
        assert "Materias excluidas: FQA, MCS" in msg

    def test_modo_incluir_lista_materias(self):
        msg = mensaje_configuracion(_docente(materias=["IAF"]))
        assert "Materias (incluir): IAF" in msg


class TestHorarios:
    def test_formato_legacy_dict(self):
        lineas = _horarios_ocupados_texto({"lunes": "08:00-12:00"})
        assert lineas == ["lunes 08:00-12:00"]

    def test_formato_legacy_dict_lista_de_rangos(self):
        lineas = _horarios_ocupados_texto({"lunes": ["08:00-12:00", "13:00-15:30"]})
        assert lineas == ["lunes 08:00-12:00", "lunes 13:00-15:30"]

    def test_formato_bloques_lista(self):
        lineas = _horarios_ocupados_texto(
            [{"dia": "LUN", "horario": "08:30-12:30", "escuela": "MS0005"}]
        )
        assert lineas == ["LUN 08:30-12:30 esc. MS0005"]

    def test_formato_v2_dict_extendido(self):
        lineas = _horarios_ocupados_texto(
            {
                "lunes": [
                    {"desde": "13:00", "hasta": "17:10", "escuela": "0073MT0002", "materia": "IAE"}
                ]
            }
        )
        assert lineas == ["lunes 13:00-17:10 esc. 0073MT0002 (IAE)"]

    def test_vacio(self):
        assert _horarios_ocupados_texto({}) == []
        assert _horarios_ocupados_texto(None) == []

    def test_horarios_en_el_mensaje(self):
        msg = mensaje_configuracion(
            _docente(horarios_ocupados={"lunes": [{"desde": "13:00", "hasta": "17:10"}]})
        )
        assert "Horarios ocupados:" in msg
        assert "lunes 13:00-17:10" in msg

    def test_traslados_activos_regla(self):
        msg = mensaje_configuracion(_docente(), traslados_activos=True)
        assert "haversine" in msg and "activos" in msg

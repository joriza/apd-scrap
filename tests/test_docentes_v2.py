"""Etapa 3 Fase 2: loader v2 de docentes (specs S1-S3 del ODD).

Formato v2: distritos como objetos {codigo, activo}, materias_modo
incluir|excluir, prioridad, cuil opcional, horarios_ocupados extendidos
(franja + escuela + materia por dia).
"""

import textwrap

import pytest

from apd_scrap.docentes import cargar_docentes


def _escribir(tmp_path, nombre, contenido):
    ruta = tmp_path / nombre
    ruta.write_text(textwrap.dedent(contenido), encoding="utf-8")
    return ruta


# ---------------------------------------------------------------- distritos v2


def test_distritos_objetos_solo_activos(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos:
          - codigo: MERLO
            activo: true
          - codigo: ITUZAINGO
            activo: false
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.distritos == ["MERLO"]
    assert docente.distritos_declarados == [
        {"codigo": "MERLO", "activo": True},
        {"codigo": "ITUZAINGO", "activo": False},
    ]


def test_distritos_strings_legacy_sigue_valido(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos: ["MERLO"]
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.distritos == ["MERLO"]
    assert docente.distritos_declarados == [{"codigo": "MERLO", "activo": True}]


def test_distritos_todos_inactivos_es_invalido(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos:
          - codigo: MERLO
            activo: false
        """,
    )
    with pytest.raises(ValueError, match="sin distritos activos"):
        cargar_docentes(tmp_path)


def test_distritos_objeto_incompleto_es_invalido(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos:
          - codigo: MERLO
        """,
    )
    with pytest.raises(ValueError, match="activo"):
        cargar_docentes(tmp_path)


# ---------------------------------------------------------------- materias_modo


def test_materias_modo_excluir_vacio_todas(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos: ["MERLO"]
        materias: []
        materias_modo: excluir
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.materias_modo == "excluir"
    assert docente.materias == []


def test_materias_modo_incluir_vacio_es_invalido(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos: ["MERLO"]
        materias: []
        materias_modo: incluir
        """,
    )
    with pytest.raises(ValueError, match="materia"):
        cargar_docentes(tmp_path)


def test_materias_modo_invalido(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos: ["MERLO"]
        materias: ["APE"]
        materias_modo: prohibir
        """,
    )
    with pytest.raises(ValueError, match="materias_modo"):
        cargar_docentes(tmp_path)


def test_materias_modo_default_incluir(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos: ["MERLO"]
        materias: ["APE"]
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.materias_modo == "incluir"


# ---------------------------------------------------------------- identidad


def test_prioridad_orden_de_informes(tmp_path):
    _escribir(tmp_path, "b.yaml", 'nombre: "B"\nchat_id: 2\ndistritos: ["MERLO"]\nprioridad: 2\n')
    _escribir(tmp_path, "a.yaml", 'nombre: "A"\nchat_id: 1\ndistritos: ["MERLO"]\nprioridad: 1\n')
    _escribir(tmp_path, "c.yaml", 'nombre: "C"\nchat_id: 3\ndistritos: ["MERLO"]\n')
    docentes = cargar_docentes(tmp_path)
    assert [d.nombre for d in docentes] == ["A", "B", "C"]  # sin prioridad: al final


def test_cuil_opcional(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        cuil: "20217355827"
        distritos: ["MERLO"]
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.cuil == "20217355827"


def test_chat_id_cero_es_pendiente_no_error(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 0
        distritos: ["MERLO"]
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.chat_id is None


# ---------------------------------------------------------------- horarios v2


def test_horarios_ocupados_extendidos(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos: ["MERLO"]
        horarios_ocupados:
          lunes:
            - desde: "13:00"
              hasta: "17:10"
              escuela: "0073MT0002"
              materia: IAE
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    bloque = docente.horarios_ocupados["lunes"][0]
    assert bloque["desde"] == "13:00"
    assert bloque["hasta"] == "17:10"
    assert bloque["escuela"] == "0073MT0002"


def test_horarios_ocupados_legacy_lista_rangos_end_to_end(tmp_path):
    from apd_scrap.config_informe import _horarios_ocupados_texto
    from apd_scrap.pipeline import ScrapingPipeline

    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos: ["MERLO"]
        escuela_actual: "0136DM0001"
        horarios_ocupados:
          lunes:
            - "08:00-12:00"
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.horarios_ocupados == {"lunes": ["08:00-12:00"]}
    assert ScrapingPipeline._ocupacion_docente(docente) == [("0136DM0001", {"lunes": [(480, 720)]})]
    assert _horarios_ocupados_texto(docente.horarios_ocupados) == ["lunes 08:00-12:00"]


def test_horarios_ocupados_extendido_sin_desde_es_invalido(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        chat_id: 1
        distritos: ["MERLO"]
        horarios_ocupados:
          lunes:
            - hasta: "17:10"
        """,
    )
    with pytest.raises(ValueError, match="desde"):
        cargar_docentes(tmp_path)


# ---------------------------------------------------------------- archivos reales


def test_yaml_reales_de_docentes_cargan():
    """Los YAML reales del repo (docentes/1-izaguirre_jorge.yaml, 2-elias.yaml) cargan con v2."""
    docentes = cargar_docentes("docentes")
    por_slug = {d.archivo: d for d in docentes}
    assert por_slug["1-izaguirre_jorge.yaml"].cuil == "20217355827"
    assert por_slug["2-miranda_elias.yaml"].cuil == "20924061902"
    # chat_id de pruebas (cuenta de otra persona); el docente real pasara el suyo
    assert por_slug["2-miranda_elias.yaml"].chat_id == 1239394691
    assert por_slug["2-miranda_elias.yaml"].horarios_ocupados["lunes"][0]["materia"] == "IAE"
    # izaguirre.yaml fue fusionado en 1.yaml (E5) y eliminado
    assert "izaguirre.yaml" not in por_slug


# --- escuelas_excluidas (T1, S2) ---


def test_escuelas_excluidas_default_vacia(tmp_path):
    _escribir(tmp_path, "a.yaml", "nombre: A\ndistritos: [MERLO]\n")
    [docente] = cargar_docentes(tmp_path)
    assert docente.escuelas_excluidas == []


def test_escuelas_excluidas_se_cargan_y_normalizan(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        'nombre: A\ndistritos: [MERLO]\nescuelas_excluidas: ["ms0002", "0071DM0457"]\n',
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.escuelas_excluidas == [
        {"codigo": "MS0002", "estado": "caida", "motivo": None},
        {"codigo": "0071DM0457", "estado": "caida", "motivo": None},
    ]


def test_escuelas_excluidas_duplicado_es_invalido(tmp_path):
    _escribir(
        tmp_path, "a.yaml", "nombre: A\ndistritos: [MERLO]\nescuelas_excluidas: [MS0002, ms0002]\n"
    )
    with pytest.raises(ValueError, match="duplicad"):
        cargar_docentes(tmp_path)


def test_escuelas_excluidas_elemento_vacio_es_invalido(tmp_path):
    _escribir(tmp_path, "a.yaml", 'nombre: A\ndistritos: [MERLO]\nescuelas_excluidas: ["  "]\n')
    with pytest.raises(ValueError, match="escuelas_excluidas"):
        cargar_docentes(tmp_path)


# --- escuelas_excluidas ternario (T6, S8) ---


def test_escuelas_mixtas_se_normalizan_a_estado_caida(tmp_path):
    """String legacy = estado 'caida'; dict completo se respeta."""
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: A
        distritos: [MERLO]
        escuelas_excluidas:
          - MS0002
          - codigo: MS0071
            estado: excluida
          - codigo: 0073MT0005
            motivo: "malas referencias"
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.escuelas_excluidas == [
        {"codigo": "MS0002", "estado": "caida", "motivo": None},
        {"codigo": "MS0071", "estado": "excluida", "motivo": None},
        {"codigo": "0073MT0005", "estado": "caida", "motivo": "malas referencias"},
    ]


def test_escuelas_estado_invalido(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        "nombre: A\ndistritos: [MERLO]\n"
        "escuelas_excluidas: [{codigo: MS0002, estado: observada}]\n",
    )
    with pytest.raises(ValueError, match="estado"):
        cargar_docentes(tmp_path)


def test_escuelas_dict_sin_codigo_es_invalido(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        "nombre: A\ndistritos: [MERLO]\nescuelas_excluidas: [{estado: caida}]\n",
    )
    with pytest.raises(ValueError, match="codigo"):
        cargar_docentes(tmp_path)


def test_escuelas_duplicado_entre_string_y_dict(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        "nombre: A\ndistritos: [MERLO]\n"
        "escuelas_excluidas: [MS0002, {codigo: ms0002, estado: excluida}]\n",
    )
    with pytest.raises(ValueError, match="duplicad"):
        cargar_docentes(tmp_path)

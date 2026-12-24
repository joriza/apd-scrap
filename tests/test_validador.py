"""Tests para el validador de consistencia oferta↔designados (apd_scrap.validador).

Reglas definidas por el usuario (2026-12-21):
- DESIGNADA / RENUNCIADA: exactamente 1 designado (0 = REVISAR por posible
  asignación externa; >=2 = ERROR).
- Publicada / Desierta / Finalizada: 0 designados (>0 = ERROR).
- Verificabilidad en dos niveles: ige < UMBRAL_IGE_VERIFICABLE -> fuera de
  ventana API; ige >= umbral sin datos de postulantes -> hueco individual.
"""

import sqlite3

from apd_scrap.validador import auditar, clasificar

UMBRAL = 3794000


def crear_bd(tmp_path, ofertas, postulantes):
    con = sqlite3.connect(str(tmp_path / "test.db"))
    con.execute("CREATE TABLE ofertas (ige INTEGER PRIMARY KEY, estado TEXT, descdistrito TEXT)")
    con.execute(
        "CREATE TABLE postulantes (id INTEGER PRIMARY KEY, ige INTEGER, cuil TEXT, designado TEXT)"
    )
    for fila in ofertas:  # executes por fila: queries parametrizadas explicitas
        con.execute("INSERT INTO ofertas VALUES (?,?,?)", fila)
    for fila in postulantes:
        con.execute("INSERT INTO postulantes (ige, cuil, designado) VALUES (?,?,?)", fila)
    con.commit()
    return con


class TestClasificar:
    def test_designada_con_un_designado_es_ok(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(9000001, "DESIGNADA", "MERLO")],
            [(9000001, "20345678", "S"), (9000001, "20345679", "N")],
        )
        assert clasificar(con, 9000001, "DESIGNADA") == ("OK", "1 designado")

    def test_designada_con_dos_designados_es_error(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(9000002, "DESIGNADA", "MERLO")],
            [(9000002, "20345678", "S"), (9000002, "20345679", "S")],
        )
        assert clasificar(con, 9000002, "DESIGNADA")[0] == "ERROR"

    def test_designada_sin_designado_es_revisar(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(9000003, "DESIGNADA", "MERLO")],
            [(9000003, "20345678", "N")],
        )
        assert clasificar(con, 9000003, "DESIGNADA") == ("REVISAR", "sin designado")

    def test_publicada_con_designado_es_error(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(9000004, "Publicada", "MERLO")],
            [(9000004, "20345678", "S")],
        )
        assert clasificar(con, 9000004, "Publicada")[0] == "ERROR"

    def test_publicada_sin_designado_es_ok(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(9000005, "Publicada", "MERLO")],
            [(9000005, "20345678", "N")],
        )
        assert clasificar(con, 9000005, "Publicada") == ("OK", "sin designados")

    def test_desierta_con_designado_es_error(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(9000006, "Desierta", "MERLO")],
            [(9000006, "20345678", "S")],
        )
        assert clasificar(con, 9000006, "Desierta")[0] == "ERROR"

    def test_renunciada_con_un_designado_es_ok(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(9000007, "RENUNCIADA", "MERLO")],
            [(9000007, "20345678", "S")],
        )
        assert clasificar(con, 9000007, "RENUNCIADA") == ("OK", "1 designado")

    def test_ige_bajo_umbral_no_es_verificable(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(3793999, "DESIGNADA", "MERLO")],
            [(3793999, "20345678", "N")],
        )
        assert clasificar(con, 3793999, "DESIGNADA")[0] == "NO_VERIFICABLE"
        assert clasificar(con, 3793999, "DESIGNADA")[1] == "fuera de ventana API"

    def test_ige_sobre_umbral_sin_postulantes_es_hueco(self, tmp_path):
        con = crear_bd(tmp_path, [(9000009, "DESIGNADA", "MERLO")], [])
        assert clasificar(con, 9000009, "DESIGNADA") == (
            "NO_VERIFICABLE",
            "sin datos de postulantes",
        )

    def test_anulada_puede_tener_designado(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [(9000010, "Anulada", "MERLO")],
            [(9000010, "20345678", "S")],
        )
        assert clasificar(con, 9000010, "Anulada") == ("OK", "sin regla (anulada)")


class TestAuditar:
    def test_auditar_agrupa_y_cuenta(self, tmp_path):
        con = crear_bd(
            tmp_path,
            [
                (9000001, "DESIGNADA", "MERLO"),
                (9000002, "DESIGNADA", "MERLO"),
                (9000004, "Publicada", "MERLO"),
                (3793999, "DESIGNADA", "MERLO"),
                (9000009, "DESIGNADA", "MERLO"),
            ],
            [
                (9000001, "20345678", "N"),
                (9000002, "20345678", "S"),
                (9000002, "20345679", "S"),
                (9000004, "20345678", "S"),
            ],
        )
        rep = auditar(con)
        assert rep["errores"] == [
            {"ige": 9000002, "estado": "DESIGNADA", "detalle": "2 designados"},
            {"ige": 9000004, "estado": "Publicada", "detalle": "1 designado"},
        ]
        assert rep["revisar"] == [{"ige": 9000001, "estado": "DESIGNADA"}]
        assert rep["no_verificables"] == [
            {"ige": 3793999, "motivo": "fuera de ventana API"},
            {"ige": 9000009, "motivo": "sin datos de postulantes"},
        ]
        assert rep["verificadas"] == 3


class TestRegistrarAlertas:
    def test_registra_errores_y_resumen_en_el_log_unificado(self, caplog):
        import logging

        from apd_scrap.validador import registrar_alertas

        rep = {
            "verificadas": 3,
            "ok": 1,
            "errores": [{"ige": 9000002, "estado": "DESIGNADA", "detalle": "2 designados"}],
            "revisar": [{"ige": 9000001, "estado": "DESIGNADA"}],
            "no_verificables": [{"ige": 3793999, "motivo": "fuera de ventana API"}],
        }
        with caplog.at_level(logging.INFO, logger="apd_scrap.validador"):
            registrar_alertas(rep, "MERLO")
        texto = caplog.text
        assert "ALERTA-VALIDADOR" in texto
        assert "[MERLO]" in texto
        assert "ERROR" in texto and "9000002" in texto
        assert "REVISAR" in texto and "9000001" in texto

    def test_recorta_listado_revisar_con_conteo(self, caplog):
        import logging

        from apd_scrap.validador import MAX_REVISAR_DETALLE, registrar_alertas

        rep = {
            "verificadas": 100,
            "ok": 10,
            "errores": [],
            "revisar": [
                {"ige": 9000000 + i, "estado": "DESIGNADA"} for i in range(MAX_REVISAR_DETALLE + 5)
            ],
            "no_verificables": [],
        }
        with caplog.at_level(logging.INFO, logger="apd_scrap.validador"):
            registrar_alertas(rep, "ITUZAINGO")
        texto = caplog.text
        assert "9000000" in texto  # primera listada
        assert f"{9000000 + MAX_REVISAR_DETALLE + 4}" not in texto  # última omitida del detalle
        assert "REVISAR más" in texto  # conteo del recorte

    def test_sin_hallazgos_solo_resumen(self, caplog):
        import logging

        from apd_scrap.validador import registrar_alertas

        rep = {"verificadas": 5, "ok": 5, "errores": [], "revisar": [], "no_verificables": []}
        with caplog.at_level(logging.INFO, logger="apd_scrap.validador"):
            registrar_alertas(rep, "MORENO")
        assert "ALERTA-VALIDADOR" in caplog.text
        assert "[MORENO]" in caplog.text
        assert " ERROR " not in caplog.text

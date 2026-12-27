"""
Script de prueba para el sistema de configuración externa.

Este script verifica que la configuración externa funcione correctamente
con YAML, variables de entorno y valores por defecto.
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Agregar el directorio raíz al path
sys.path.insert(0, str(Path(__file__).parent))

from apd_scrap.config import Config, ConfigError
from apd_scrap.exceptions import APDScrapError


def test_default_config():
    """Prueba la configuración por defecto."""
    print("=" * 60)
    print("TEST 1: Configuración por Defecto")
    print("=" * 60)

    config = Config(config_path=None)

    print(f"[OK] API URL: {config.API_BASE_URL}")
    print(f"[OK] API Timeout: {config.API_TIMEOUT}")
    print(f"[OK] DB Path: {config.DB_PATH}")
    print(f"[OK] Log Level: {config.get('logging.level')}")
    print(f"[OK] Environment: {config.ENVIRONMENT}")

    assert config.API_TIMEOUT == 60
    assert config.DB_PATH == "data/apd.db"
    assert config.ENVIRONMENT == "development"


def test_yaml_config():
    """Prueba la configuración desde YAML."""
    print("\n" + "=" * 60)
    print("TEST 2: Configuración desde YAML")
    print("=" * 60)

    # Crear archivo YAML temporal
    yaml_content = """
api:
  base_url: "https://example.com/api"
  timeout: 120

database:
  path: "test.db"

logging:
  level: "DEBUG"
  console_output: false

environment: "testing"
"""

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(yaml_content)
        yaml_path = f.name

    try:
        config = Config(config_path=yaml_path)

        print(f"[OK] API URL (desde YAML): {config.API_BASE_URL}")
        print(f"[OK] API Timeout (desde YAML): {config.API_TIMEOUT}")
        print(f"[OK] DB Path (desde YAML): {config.DB_PATH}")
        print(f"[OK] Log Level (desde YAML): {config.get('logging.level')}")
        print(f"[OK] Environment (desde YAML): {config.ENVIRONMENT}")

        assert config.API_BASE_URL == "https://example.com/api"
        assert config.API_TIMEOUT == 120
        assert config.DB_PATH == "test.db"
        assert config.ENVIRONMENT == "testing"
    finally:
        os.unlink(yaml_path)


def test_env_override():
    """Prueba la sobrescritura con variables de entorno."""
    print("\n" + "=" * 60)
    print("TEST 3: Sobrescritura con Variables de Entorno")
    print("=" * 60)

    # Crear archivo .env temporal
    env_content = """
APD_API_TIMEOUT=30
APD_DB_PATH=custom.db
APD_LOG_LEVEL=ERROR
APD_ENVIRONMENT=production
"""

    with tempfile.NamedTemporaryFile(mode="w", suffix=".env", delete=False) as f:
        f.write(env_content)
        env_path = f.name

    try:
        config = Config(env_path=env_path)

        print(f"[OK] API Timeout (desde ENV): {config.API_TIMEOUT}")
        print(f"[OK] DB Path (desde ENV): {config.DB_PATH}")
        print(f"[OK] Log Level (desde ENV): {config.get('logging.level')}")
        print(f"[OK] Environment (desde ENV): {config.ENVIRONMENT}")

        assert config.API_TIMEOUT == 30
        assert config.DB_PATH == "custom.db"
        assert config.ENVIRONMENT == "production"
    finally:
        os.unlink(env_path)


def test_get_method():
    """Prueba el método get con notación de puntos."""
    print("\n" + "=" * 60)
    print("TEST 4: Método get() con Notación de Puntos")
    print("=" * 60)

    # Limpiar variables de entorno para este test
    for key in list(os.environ.keys()):
        if key.startswith("APD_"):
            del os.environ[key]

    config = Config()

    assert config.get("api.timeout") == 60
    print(f"[OK] config.get('api.timeout'): {config.get('api.timeout')}")

    assert config.get("database.path") == "data/apd.db"
    print(f"[OK] config.get('database.path'): {config.get('database.path')}")

    assert config.get("logging.console_output") == True
    print(f"[OK] config.get('logging.console_output'): {config.get('logging.console_output')}")

    assert config.get("nonexistent.key", "default") == "default"
    print(
        f"[OK] config.get('nonexistent.key', 'default'): {config.get('nonexistent.key', 'default')}"
    )


def test_validation():
    """Prueba la validación de configuración."""
    print("\n" + "=" * 60)
    print("TEST 5: Validación de Configuración")
    print("=" * 60)

    # Configuración válida
    config = Config()
    try:
        is_valid = config.validate()
        print(f"[OK] Configuración válida: {is_valid}")
    except ConfigError as e:
        print(f"[ERROR] Error inesperado: {e}")
        assert False, f"Error inesperado: {e}"

    # Configuración inválida (timeout negativo)
    yaml_invalid = """
api:
  timeout: -10
"""

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(yaml_invalid)
        yaml_path = f.name

    try:
        config_invalid = Config(config_path=yaml_path)
        try:
            config_invalid.validate()
            print("[ERROR] Debería haber fallado la validación")
            assert False, "Debería haber fallado la validación"
        except ConfigError as e:
            print(f"[OK] Validación detectó error: {e}")
    finally:
        os.unlink(yaml_path)


def test_priority():
    """Prueba la prioridad: ENV > YAML > Default."""
    print("\n" + "=" * 60)
    print("TEST 6: Prioridad de Configuración")
    print("=" * 60)

    # Limpiar variables de entorno primero
    for key in list(os.environ.keys()):
        if key.startswith("APD_"):
            del os.environ[key]

    # YAML: timeout = 90
    yaml_content = """
api:
  timeout: 90
"""

    # ENV: timeout = 45 (debería ganar)
    env_content = "APD_API_TIMEOUT=45"

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(yaml_content)
        yaml_path = f.name

    with tempfile.NamedTemporaryFile(mode="w", suffix=".env", delete=False) as f:
        f.write(env_content)
        env_path = f.name

    try:
        config = Config(config_path=yaml_path, env_path=env_path)

        # ENV debería tener prioridad sobre YAML
        assert config.API_TIMEOUT == 45
        print(f"[OK] ENV (45) tiene prioridad sobre YAML (90): {config.API_TIMEOUT}")
    finally:
        os.unlink(yaml_path)
        os.unlink(env_path)


def test_backward_compatibility():
    """Prueba compatibilidad con código existente."""
    print("\n" + "=" * 60)
    print("TEST 7: Compatibilidad con Código Existente")
    print("=" * 60)

    config = Config()

    # Estos atributos deben existir para compatibilidad
    assert hasattr(config, "API_BASE_URL")
    assert hasattr(config, "API_TIMEOUT")
    assert hasattr(config, "DB_PATH")
    assert hasattr(config, "LOG_NAME")
    assert hasattr(config, "LOG_LEVEL")
    assert hasattr(config, "LOG_FILE")
    assert hasattr(config, "LOG_MAX_BYTES")
    assert hasattr(config, "LOG_BACKUP_COUNT")
    assert hasattr(config, "LOG_CONSOLE_OUTPUT")
    assert hasattr(config, "OUTPUT_DIR")
    assert hasattr(config, "CIPHERS")

    print("[OK] Todos los atributos de compatibilidad existen")

    # Probar métodos existentes
    params = config.get_api_query_params("merlo", rows=10)
    assert params["rows"] == 10
    assert params["fq"] == "descdistrito:MERLO"
    print(f"[OK] get_api_query_params() funciona: {params}")

    filename = config.get_output_filename("merlo")
    assert filename == "output_merlo.json"
    print(f"[OK] get_output_filename() funciona: {filename}")


def run_all_tests():
    """Ejecuta todas las pruebas."""
    print("\n" + "[TEST] " * 15)
    print("APD-Scrap: Suite de Pruebas - Configuración Externa")
    print("[TEST] " * 15 + "\n")

    tests = [
        test_default_config,
        test_yaml_config,
        test_env_override,
        test_get_method,
        test_validation,
        test_priority,
        test_backward_compatibility,
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"\n[ERROR] Test falló con excepción: {e}")
            import traceback

            traceback.print_exc()
            results.append(False)

    # Resumen
    print("\n" + "=" * 60)
    print("RESUMEN")
    print("=" * 60)
    passed = sum(results)
    total = len(results)

    print(f"[OK] Pasados: {passed}/{total}")
    print(f"[ERROR] Fallidos: {total - passed}/{total}")

    if passed == total:
        print("\n[EXITO] Todas las pruebas pasaron exitosamente!")
        return 0
    else:
        print("\n[ERROR] Algunas pruebas fallaron")
        return 1


if __name__ == "__main__":
    sys.exit(run_all_tests())


class TestConfigExtra:
    """Tests adicionales para mejorar cobertura."""

    def test_config_error_exception(self):
        """Prueba ConfigError exception."""
        error = ConfigError("Test error message")
        assert str(error) == "Test error message"
        assert isinstance(error, Exception)

    def test_validate_negative_timeout(self):
        """Prueba validación de timeout negativo."""
        yaml_content = """
api:
  timeout: -10
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            yaml_path = f.name

        try:
            # Limpiar variables de entorno para este test
            for key in list(os.environ.keys()):
                if key.startswith("APD_"):
                    del os.environ[key]

            config = Config(config_path=yaml_path)
            # Verificar que el timeout se cargó correctamente del YAML
            assert config._config["api"]["timeout"] == -10
            with pytest.raises(ConfigError):
                config.validate()
        finally:
            os.unlink(yaml_path)

    def test_validate_zero_timeout(self):
        """Prueba validación de timeout cero."""
        yaml_content = """
api:
  timeout: 0
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            yaml_path = f.name

        try:
            config = Config(config_path=yaml_path)
            with pytest.raises(ConfigError):
                config.validate()
        finally:
            os.unlink(yaml_path)

    def test_validate_negative_max_retries(self):
        """Prueba validación de max_retries negativo."""
        yaml_content = """
api:
  max_retries: -5
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            yaml_path = f.name

        try:
            config = Config(config_path=yaml_path)
            with pytest.raises(ConfigError):
                config.validate()
        finally:
            os.unlink(yaml_path)

    def test_validate_negative_batch_size(self):
        """Prueba validación de batch_size negativo."""
        yaml_content = """
database:
  batch_size: -100
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            yaml_path = f.name

        try:
            config = Config(config_path=yaml_path)
            with pytest.raises(ConfigError):
                config.validate()
        finally:
            os.unlink(yaml_path)

    def test_validate_invalid_log_level(self):
        """Prueba validación de log level inválido."""
        yaml_content = """
logging:
  level: "INVALID_LEVEL"
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            yaml_path = f.name

        try:
            config = Config(config_path=yaml_path)
            with pytest.raises(ConfigError):
                config.validate()
        finally:
            os.unlink(yaml_path)

    def test_postulantes_url_config(self):
        """Prueba configuración de URL de postulantes."""
        config = Config()
        assert hasattr(config, "POSTULANTES_API_URL")
        assert config.POSTULANTES_API_URL is not None
        assert "postulante" in config.POSTULANTES_API_URL

    def test_yaml_available_flags(self):
        """Prueba flags de disponibilidad de librerías."""
        from apd_scrap import config

        assert hasattr(config, "YAML_AVAILABLE")
        assert hasattr(config, "DOTENV_AVAILABLE")

    def test_without_yaml_file(self):
        """Prueba carga sin archivo YAML."""
        config = Config(config_path="/nonexistent/path/config.yaml")
        assert config.API_TIMEOUT == 60  # Default value
        assert config.DB_PATH == "data/apd.db"  # Default value

    def test_yaml_malformed(self):
        """Prueba manejo de YAML malformado."""
        yaml_content = """
api:
  timeout: [invalid
  syntax:
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            yaml_path = f.name

        try:
            # Debería lanzar ConfigError cuando YAML está malformado
            with pytest.raises(ConfigError):
                Config(config_path=yaml_path)
        finally:
            os.unlink(yaml_path)


class TestReintentosCorridaConfig:
    """lectura.reintentos_corrida_min se carga unicamente via Config (H5).

    Fuente unica: yaml (lectura.reintentos_corrida_min) + env
    (APD_LECTURA_REINTENTOS_MIN). El pipeline la consume del atributo
    expuesto, sin leer config.yaml por su cuenta.
    """

    def test_default_sin_yaml_ni_env(self, monkeypatch, tmp_path):
        monkeypatch.delenv("APD_LECTURA_REINTENTOS_MIN", raising=False)
        monkeypatch.chdir(tmp_path)
        config = Config(config_path=str(tmp_path / "inexistente.yaml"))
        assert config.LECTURA_REINTENTOS_CORRIDA_MIN == [5.0, 15.0, 30.0]

    def test_yaml_sobrescribe_default(self, monkeypatch, tmp_path):
        monkeypatch.delenv("APD_LECTURA_REINTENTOS_MIN", raising=False)
        yaml_path = tmp_path / "config.yaml"
        yaml_path.write_text("lectura:\n  reintentos_corrida_min: [1, 2]\n", encoding="utf-8")
        config = Config(config_path=str(yaml_path))
        assert config.LECTURA_REINTENTOS_CORRIDA_MIN == [1.0, 2.0]

    def test_env_off_desactiva(self, monkeypatch, tmp_path):
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "0")
        config = Config(config_path=str(tmp_path / "inexistente.yaml"))
        assert config.LECTURA_REINTENTOS_CORRIDA_MIN == []

    def test_env_lista_de_minutos(self, monkeypatch, tmp_path):
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "2,10")
        config = Config(config_path=str(tmp_path / "inexistente.yaml"))
        assert config.LECTURA_REINTENTOS_CORRIDA_MIN == [2.0, 10.0]

    def test_env_invalida_cae_al_default(self, monkeypatch, tmp_path):
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "abc,xyz")
        config = Config(config_path=str(tmp_path / "inexistente.yaml"))
        assert config.LECTURA_REINTENTOS_CORRIDA_MIN == [5.0, 15.0, 30.0]

    def test_env_tiene_prioridad_sobre_yaml(self, monkeypatch, tmp_path):
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "1")
        yaml_path = tmp_path / "config.yaml"
        yaml_path.write_text("lectura:\n  reintentos_corrida_min: [7, 8]\n", encoding="utf-8")
        config = Config(config_path=str(yaml_path))
        assert config.LECTURA_REINTENTOS_CORRIDA_MIN == [1.0]


class TestConfigEsquemaB6:
    """Esquema único de las 4 claves flat de operación (B6)."""

    def test_defaults_presentes_via_get(self, monkeypatch, tmp_path):
        monkeypatch.delenv("APD_LECTURA_REINTENTOS_MIN", raising=False)
        config = Config(config_path=str(tmp_path / "no.yaml"))
        assert config.get("persistencia_distritos") == ["MERLO"]
        assert config.get("traslados_activos") is False
        assert config.get("max_duracion_corrida_min") == 120
        assert config.get("oblea_anio") == 2026

    def test_validate_pasa_con_defaults(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        config = Config(config_path=str(tmp_path / "no.yaml"))
        assert config.validate() is True

    @pytest.mark.parametrize(
        "yaml_content",
        [
            "oblea_anio: abc\n",
            "traslados_activos: 'false'\n",
            "max_duracion_corrida_min: -1\n",
            "max_duracion_corrida_min: abc\n",
            "persistencia_distritos: MERLO\n",
            "persistencia_distritos: [MERLO, null]\n",
        ],
    )
    def test_casos_invalidos(self, monkeypatch, tmp_path, yaml_content):
        monkeypatch.chdir(tmp_path)
        yaml_path = tmp_path / "config.yaml"
        yaml_path.write_text(yaml_content, encoding="utf-8")
        config = Config(config_path=str(yaml_path))
        with pytest.raises(ConfigError):
            config.validate()

    def test_oblea_anio_string_convertible_es_valido(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        yaml_path = tmp_path / "config.yaml"
        yaml_path.write_text('oblea_anio: "2025"\n', encoding="utf-8")
        config = Config(config_path=str(yaml_path))
        assert config.validate() is True

    def test_max_duracion_cero_es_valido(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        yaml_path = tmp_path / "config.yaml"
        yaml_path.write_text("max_duracion_corrida_min: 0\n", encoding="utf-8")
        config = Config(config_path=str(yaml_path))
        assert config.validate() is True

    def test_persistencia_distritos_lista_vacia_es_valida(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        yaml_path = tmp_path / "config.yaml"
        yaml_path.write_text("persistencia_distritos: []\n", encoding="utf-8")
        config = Config(config_path=str(yaml_path))
        assert config.validate() is True

    def test_config_error_es_subclase_de_domain_error(self):
        assert issubclass(ConfigError, APDScrapError)

    def test_config_error_importable_desde_config(self):
        from apd_scrap.config import ConfigError as ConfigErrorDesdeConfig
        from apd_scrap.exceptions import ConfigError as ConfigErrorDesdeExceptions

        assert ConfigErrorDesdeConfig is ConfigErrorDesdeExceptions

    def test_yaml_sobrescribe_las_4_claves(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        yaml_path = tmp_path / "config.yaml"
        yaml_path.write_text(
            "persistencia_distritos: [LA PLATA, QUILMES]\n"
            "traslados_activos: true\n"
            "max_duracion_corrida_min: 30\n"
            "oblea_anio: 2024\n",
            encoding="utf-8",
        )
        config = Config(config_path=str(yaml_path))
        assert config.get("persistencia_distritos") == ["LA PLATA", "QUILMES"]
        assert config.get("traslados_activos") is True
        assert config.get("max_duracion_corrida_min") == 30
        assert config.get("oblea_anio") == 2024
        assert config.validate() is True


class TestNoContaminacionDefaults:
    """Regresion: DEFAULT_CONFIG no se contamina entre instancias.

    .copy() superficial compartia los dicts anidados: un override de env
    en una instancia mutaba la clase y contaminaba a las siguientes.
    """

    def test_overrides_no_cruzan_instancias(self, monkeypatch, tmp_path):
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "2,10")
        primera = Config(config_path=str(tmp_path / "no.yaml"))
        assert primera.LECTURA_REINTENTOS_CORRIDA_MIN == [2.0, 10.0]

        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "abc,xyz")
        segunda = Config(config_path=str(tmp_path / "no.yaml"))
        assert segunda.LECTURA_REINTENTOS_CORRIDA_MIN == [5.0, 15.0, 30.0]
        assert Config.DEFAULT_CONFIG["lectura"]["reintentos_corrida_min"] == [5.0, 15.0, 30.0]

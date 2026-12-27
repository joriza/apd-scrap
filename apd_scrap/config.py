"""
Configuración centralizada de APD-Scrap.

Este módulo proporciona un sistema de configuración flexible que soporta:
- Valores por defecto hardcoded
- Archivos YAML
- Variables de entorno
- Configuración por entorno (development, staging, production)

Prioridad de configuración (mayor a menor):
1. Variables de entorno (.env)
2. Archivo YAML (config.yaml)
3. Valores por defecto
"""

import copy
import logging
import os
from pathlib import Path
from typing import Any, Optional, cast

from apd_scrap.exceptions import ConfigError

try:
    import yaml

    YAML_AVAILABLE = True
except ImportError:  # pragma: no cover - degradación controlada
    yaml = None
    YAML_AVAILABLE = False

try:
    from dotenv import load_dotenv as _load_dotenv

    DOTENV_AVAILABLE = True
except ImportError:  # pragma: no cover - degradación controlada
    _load_dotenv = cast("Any", None)
    DOTENV_AVAILABLE = False


DEFAULT_DB_PATH = "data/apd.db"


class Config:
    """
    Gestiona la configuración del sistema.

    Prioridad de carga:
    1. Variables de entorno (.env)
    2. Archivo YAML (config.yaml)
    3. Valores por defecto
    """

    # Valores por defecto
    DEFAULT_CONFIG = {
        # API Configuration
        "api": {
            "base_url": "https://servicios3.abc.gob.ar/valoracion.docente/api/apd.oferta.encabezado/select",
            "postulantes_url": "https://servicios3.abc.gob.ar/valoracion.docente/api/apd.oferta.postulante/select",
            "timeout": 60,
        },
        # Database Configuration
        "database": {
            "path": DEFAULT_DB_PATH,
            "batch_size": 1000,
        },
        # Logging Configuration
        "logging": {
            "name": "apd_scrap",
            "level": "INFO",
            "file": "apd_scrap.log",
            "max_bytes": 5 * 1024 * 1024,
            "backup_count": 3,
            "console_output": True,
        },
        # Output Configuration
        "output": {
            "directory": ".",
            "format": "json",
            "pretty_print": True,
            "pendientes_cambio_estado": "pendientes_cambio_estado.txt",
        },
        # SSL Configuration
        "ssl": {
            "ciphers": (
                "ECDH+AESGCM:DH+AESGCM:ECDH+AES256:DH+AES256:ECDH+AES128:DH+AES:"
                "ECDH+HIGH:DH+HIGH:ECDH+3DES:DH+3DES:RSA+AESGCM:RSA+AES:RSA+HIGH:"
                "RSA+3DES:!aNULL:!eNULL:!MD5"
            )
        },
        # Environment
        "environment": "development",
        # Modo lectura: reintentos de corrida completa (esperas en minutos)
        "lectura": {
            "reintentos_corrida_min": [5.0, 15.0, 30.0],
        },
        # Claves flat de operación (esquema único)
        "persistencia_distritos": ["MERLO"],
        "traslados_activos": False,
        "envios_suspendidos": False,
        "max_duracion_corrida_min": 120,
        "oblea_anio": 2026,
        "oblea_dir": "docentes/obleas",
    }

    def __init__(self, config_path: Optional[str] = None, env_path: Optional[str] = None):
        """
        Inicializa la configuración.

        Args:
            config_path: Ruta al archivo YAML de configuración (opcional)
            env_path: Ruta al archivo .env (opcional)
        """
        self._config: dict[str, Any] = copy.deepcopy(self.DEFAULT_CONFIG)
        self._load_config(config_path, env_path)

        # Exponer configuración como atributos para compatibilidad
        self._expose_attributes()

    def _load_config(self, config_path: Optional[str], env_path: Optional[str]) -> None:
        """
        Carga configuración desde YAML y variables de entorno.

        Args:
            config_path: Ruta al archivo YAML
            env_path: Ruta al archivo .env
        """
        # Cargar variables de entorno
        self._load_env(env_path)

        # Cargar configuración YAML
        if config_path is None:
            config_path = "config.yaml"

        if Path(config_path).exists():
            self._load_yaml(config_path)

        # Sobrescribir con variables de entorno (mayor prioridad)
        self._override_with_env()

    def _load_env(self, env_path: Optional[str]) -> None:
        """
        Carga variables de entorno desde archivo .env.

        Args:
            env_path: Ruta al archivo .env
        """
        if env_path is None:
            env_path = ".env"

        if DOTENV_AVAILABLE and _load_dotenv is not None and Path(env_path).exists():
            _load_dotenv(env_path)

    def _load_yaml(self, config_path: str) -> None:
        """
        Carga configuración desde archivo YAML.

        Args:
            config_path: Ruta al archivo YAML

        Raises:
            ConfigError: Si el YAML es inválido
        """
        try:
            if not YAML_AVAILABLE or yaml is None:
                raise ConfigError(
                    "pyyaml no está instalado: no se puede leer configuración YAML. "
                    "Instale las dependencias con: pip install -r requirements-prod.txt"
                )
            with open(config_path, encoding="utf-8") as f:
                yaml_config = yaml.safe_load(f)

            if yaml_config:
                self._deep_merge(self._config, yaml_config)
                # Reexponer atributos después de cargar YAML
                self._expose_attributes()

        except Exception as e:
            raise ConfigError(f"Error al cargar configuración desde {config_path}: {e}") from e

    def _override_with_env(self) -> None:
        """Sobrescribe configuración con variables de entorno."""

        # Variables vacías (ej. APD_API_TIMEOUT='' por interpolación de shell
        # o placeholder de .env) se tratan como no definidas, como en el
        # comportamiento base, para no crashear int('') al arrancar.
        def env(nombre: str) -> Optional[str]:
            valor = os.getenv(nombre)
            if valor is None or valor.strip() == "":
                return None
            return valor

        # API Configuration
        if (url := env("APD_API_URL")) is not None:
            self._config["api"]["base_url"] = url
        if (post_url := env("APD_POSTULANTES_API_URL")) is not None:
            self._config["api"]["postulantes_url"] = post_url
        if (timeout := env("APD_API_TIMEOUT")) is not None:
            self._config["api"]["timeout"] = int(timeout)

        # Forzar reexposición de atributos después de cambios
        self._expose_attributes()

        # Database Configuration
        if os.getenv("APD_DB_PATH"):
            self._config["database"]["path"] = os.getenv("APD_DB_PATH")

        # Logging Configuration
        if os.getenv("APD_LOG_NAME"):
            self._config["logging"]["name"] = os.getenv("APD_LOG_NAME")
        if (log_level := env("APD_LOG_LEVEL")) is not None:
            self._config["logging"]["level"] = log_level
        if (log_file := env("APD_LOG_FILE")) is not None:
            self._config["logging"]["file"] = log_file
        if (max_bytes := env("APD_LOG_MAX_BYTES")) is not None:
            self._config["logging"]["max_bytes"] = int(max_bytes)
        if (backup_count := env("APD_LOG_BACKUP_COUNT")) is not None:
            self._config["logging"]["backup_count"] = int(backup_count)
        if (console_output := env("APD_LOG_CONSOLE_OUTPUT")) is not None:
            self._config["logging"]["console_output"] = console_output.lower() in (
                "true",
                "1",
                "yes",
            )

        # Output Configuration
        if os.getenv("APD_OUTPUT_DIR"):
            self._config["output"]["directory"] = os.getenv("APD_OUTPUT_DIR")

        # Ruta base de artefactos de oblea
        if (oblea_dir := env("APD_OBLEA_DIR")) is not None:
            self._config["oblea_dir"] = oblea_dir

        # Environment
        if os.getenv("APD_ENVIRONMENT"):
            self._config["environment"] = os.getenv("APD_ENVIRONMENT")

        # Modo lectura: reintentos de corrida completa
        # "0"/"none"/"off" desactiva; lista separada por comas en minutos;
        # valor invalido cae al default (comportamiento previo del pipeline).
        if (reintentos := env("APD_LECTURA_REINTENTOS_MIN")) is not None:
            texto = reintentos.strip().lower()
            if texto in ("0", "none", "off"):
                self._config["lectura"]["reintentos_corrida_min"] = []
            else:
                try:
                    self._config["lectura"]["reintentos_corrida_min"] = [
                        float(m) for m in reintentos.split(",") if m.strip()
                    ]
                except ValueError:
                    logging.getLogger(__name__).warning(
                        "APD_LECTURA_REINTENTOS_MIN invalida (%r): uso valores por defecto",
                        reintentos,
                    )

        # Reexponer atributos al final: siempre reflejan las variables de entorno
        self._expose_attributes()

    def _deep_merge(self, base: dict, override: dict) -> None:
        """
        Fusiona recursivamente dos diccionarios.

        Args:
            base: Diccionario base (se modifica)
            override: Diccionario con valores que sobrescriben
        """
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value

    def _expose_attributes(self) -> None:
        """Expone configuración como atributos para compatibilidad con código existente."""
        # API Configuration
        self.API_BASE_URL = self._config["api"]["base_url"]
        self.POSTULANTES_API_URL = self._config["api"]["postulantes_url"]
        self.API_TIMEOUT = self._config["api"]["timeout"]

        # Database Configuration
        self.DB_PATH = self._config["database"]["path"]

        # Logging Configuration

        self.LOG_NAME = self._config["logging"]["name"]
        self.LOG_LEVEL = getattr(logging, self._config["logging"]["level"].upper(), logging.INFO)
        self.LOG_FILE = self._config["logging"]["file"]
        self.LOG_MAX_BYTES = self._config["logging"]["max_bytes"]
        self.LOG_BACKUP_COUNT = self._config["logging"]["backup_count"]
        self.LOG_CONSOLE_OUTPUT = self._config["logging"]["console_output"]

        # Output Configuration
        self.OUTPUT_DIR = self._config["output"]["directory"]

        # Ruta base de artefactos de oblea
        self.OBLEA_DIR = self._config["oblea_dir"]

        # SSL Configuration
        self.CIPHERS = self._config["ssl"]["ciphers"]

        # Environment
        self.ENVIRONMENT = self._config["environment"]

        # Modo lectura
        self.LECTURA_REINTENTOS_CORRIDA_MIN = [
            float(m) for m in self._config["lectura"]["reintentos_corrida_min"]
        ]

    def get(self, key: str, default: Any = None) -> Any:
        """
        Obtiene un valor de configuración usando notación de puntos.

        Args:
            key: Clave con notación de puntos (ej: 'api.base_url')
            default: Valor por defecto si no existe

        Returns:
            Valor de configuración

        Example:
            >>> config = Config()
            >>> config.get('api.timeout')
            60
        """
        keys = key.split(".")
        value = self._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def get_api_query_params(
        self,
        distrito: str,
        rows: int = 0,
        estado: Optional[str] = None,
        ige_minimo: Optional[int] = None,
    ) -> dict[str, Any]:
        """
        Genera los parámetros de consulta para la API.

        Args:
            distrito: Nombre del distrito a consultar
            rows: Número de filas a obtener (0 = todas)
            estado: Filtro server-side por estado (ej. 'publicada').
                La API indexa el estado en minúsculas (verificado 2026-12-20:
                fq='descdistrito:MERLO AND estado:publicada' -> 6 resultados).
            ige_minimo: Si se indica, traer solo ofertas con ige > ige_minimo
                (rango server-side, para ingesta incremental).

        Returns:
            Diccionario con parámetros de consulta
        """
        fq = f"descdistrito:{distrito.upper()}"
        if estado:
            fq = f"{fq} AND estado:{estado.lower()}"
        if ige_minimo is not None:
            fq = f"{fq} AND ige:[{ige_minimo + 1} TO *]"
        params: dict[str, Any] = {
            "q": "*:*",
            "fq": fq,
            "wt": "json",
        }

        if rows > 0:
            params["rows"] = rows

        return params

    def get_output_filename(self, distrito: str) -> str:
        """
        Genera el nombre del archivo de salida.

        Args:
            distrito: Nombre del distrito

        Returns:
            Nombre del archivo JSON de salida
        """
        return f"output_{distrito.lower()}.json"

    def validate(self) -> bool:
        """
        Valida la configuración actual.

        Returns:
            True si la configuración es válida

        Raises:
            ConfigError: Si hay errores de configuración
        """
        errors = []

        # Validar API timeout
        if self.API_TIMEOUT <= 0:
            errors.append("API_TIMEOUT debe ser positivo")

        # Validar API max_retries (si esta definida)
        if self.get("api.max_retries") is not None and self.get("api.max_retries") < 0:
            errors.append("api.max_retries debe ser no negativo")

        # Validar database batch_size (si esta definida)
        if self.get("database.batch_size") is not None and self.get("database.batch_size") <= 0:
            errors.append("database.batch_size debe ser positivo")

        # Validar logging max_bytes
        if self.LOG_MAX_BYTES <= 0:
            errors.append("LOG_MAX_BYTES debe ser positivo")

        # Validar logging backup_count
        if self.LOG_BACKUP_COUNT < 0:
            errors.append("LOG_BACKUP_COUNT debe ser no negativo")

        # Validar logging level
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if self.get("logging.level", "").upper() not in valid_levels:
            errors.append(f"LOG_LEVEL debe ser uno de: {', '.join(valid_levels)}")

        # Validar oblea_anio: entero o string convertible a entero
        oblea_anio = self.get("oblea_anio")
        if isinstance(oblea_anio, bool):
            errors.append("oblea_anio debe ser entero o string convertible a entero")
        elif isinstance(oblea_anio, int):
            pass
        elif isinstance(oblea_anio, str):
            try:
                int(oblea_anio)
            except ValueError:
                errors.append("oblea_anio debe ser entero o string convertible a entero")
        else:
            errors.append("oblea_anio debe ser entero o string convertible a entero")

        # Validar traslados_activos: booleano estricto
        if not isinstance(self.get("traslados_activos"), bool):
            errors.append("traslados_activos debe ser booleano")

        # Validar envios_suspendidos: booleano estricto
        if not isinstance(self.get("envios_suspendidos"), bool):
            errors.append("envios_suspendidos debe ser booleano")

        # Validar max_duracion_corrida_min: numérico >= 0 (0 = sin límite)
        max_duracion = self.get("max_duracion_corrida_min")
        if (
            isinstance(max_duracion, bool)
            or not isinstance(max_duracion, (int, float))
            or max_duracion < 0
        ):
            errors.append("max_duracion_corrida_min debe ser numérico mayor o igual a 0")

        # Validar persistencia_distritos: lista vacía o de elementos convertibles a string
        distritos = self.get("persistencia_distritos")
        if not isinstance(distritos, list):
            errors.append("persistencia_distritos debe ser una lista")
        else:
            for elemento in distritos:
                if elemento is None:
                    errors.append(
                        "persistencia_distritos debe contener elementos convertibles a string"
                    )
                    break
                try:
                    str(elemento)
                except Exception:
                    errors.append(
                        "persistencia_distritos debe contener elementos convertibles a string"
                    )
                    break

        if errors:
            raise ConfigError(f"Errores de configuración: {', '.join(errors)}")

        return True

    def __repr__(self) -> str:
        """Representación de la configuración."""
        return f"Config(environment={self.ENVIRONMENT}, api_timeout={self.API_TIMEOUT})"


def resolve_db_path(cli_path: str | None = None) -> str:
    """Resuelve la ruta de la BD: override explícito o `Config` (YAML/ENV/default).

    Único punto de resolución para DatabaseConnection, validador, backup y scripts.
    """
    if cli_path:
        return cli_path
    return str(Config().get("database.path", DEFAULT_DB_PATH))

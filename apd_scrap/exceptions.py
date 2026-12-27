"""
Jerarquía de excepciones del dominio de APD-Scrap.

Permite a los llamadores distinguir la etapa del pipeline donde ocurrió
un fallo, en lugar de interpretar valores centinela (None, 0, False).
"""


class APDScrapError(Exception):
    """Excepción base de todas las errores de APD-Scrap."""


class FetchError(APDScrapError):
    """Fallo al obtener o decodificar datos de la API APD."""


class ApiConsistencyError(FetchError):
    """La API respondió algo válido en apariencia pero inconsistente o sospechoso."""


class SchemaError(APDScrapError):
    """Fallo al inicializar el esquema o poblar catálogos de la base de datos."""


class DatabaseError(APDScrapError):
    """Fallo de SQLite durante una operación de escritura."""


class ExportError(APDScrapError):
    """Fallo durante la exportación a Excel."""


class TimeoutCorridaError(APDScrapError):
    """La corrida superó su tiempo máximo configurado (guardia anti-loop)."""


class ConfigError(APDScrapError):
    """Excepción para errores de configuración."""

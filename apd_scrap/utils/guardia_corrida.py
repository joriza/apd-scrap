"""Guardia anti-loop de corrida: tiempo máximo de ejecución.

Spec S6 de odd/tasks/multi-docente-fase2.md: cada corrida tiene un tiempo
máximo configurado (`max_duracion_corrida_min`); si el proceso entra en un
loop o por cualquier motivo no finaliza, la corrida se corta y se notifica,
en lugar de colgar indefinidamente.
"""

from __future__ import annotations

import logging
import time

from apd_scrap.exceptions import TimeoutCorridaError

logger = logging.getLogger("apd_scrap")


class GuardiaCorrida:
    """Reloj de la corrida: verifica periódicamente el tiempo transcurrido.

    Args:
        max_min: Tiempo máximo de corrida en minutos. 0 = sin límite
            (no recomendado; solo pruebas).
    """

    def __init__(self, max_min: float) -> None:
        self.max_seg: float = max(0.0, float(max_min)) * 60
        self.inicio: float = time.monotonic()

    def verificar(self) -> None:
        """Lanza TimeoutCorridaError si la corrida superó su límite.

        Con límite 0 no hace nada (sin límite configurado).
        """
        if self.max_seg <= 0:
            return
        transcurrido = time.monotonic() - self.inicio
        if transcurrido > self.max_seg:
            logger.error(
                "Guardia de corrida: superó %.0f min (límite %.0f min); cortando",
                transcurrido / 60,
                self.max_seg / 60,
            )
            raise TimeoutCorridaError(
                f"La corrida superó su tiempo máximo de {self.max_seg / 60:.0f} min"
            )

    def restante_segundos(self) -> float:
        """Segundos restantes antes de que la guardia dispare (>= 0)."""
        if self.max_seg <= 0:
            return float("inf")
        return max(0.0, self.max_seg - (time.monotonic() - self.inicio))

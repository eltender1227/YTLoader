"""Perfiles de energía: solo ajustan paralelismo, nunca la verificación."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Perfil:
    nombre: str
    simultaneas: int      # descargas a la vez en la cola
    workers: int          # conexiones por archivo (descarga por rangos)
    pausar_con_bateria_baja: bool = False


PERFILES = {
    "ahorro": Perfil("ahorro", simultaneas=1, workers=2, pausar_con_bateria_baja=True),
    "equilibrado": Perfil("equilibrado", simultaneas=3, workers=4),
    "rendimiento": Perfil("rendimiento", simultaneas=5, workers=8),
}

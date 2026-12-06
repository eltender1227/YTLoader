"""Canal de eventos entre el motor y la interfaz."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class EstadoDescarga(Enum):
    EN_ESPERA = "en espera"
    RESOLVIENDO = "resolviendo"
    DESCARGANDO = "descargando"
    REINTENTANDO = "reintentando"
    PAUSADA = "pausada"
    VERIFICANDO = "verificando"
    UNIENDO = "uniendo"
    ESCANEANDO = "escaneando"
    COMPLETADO = "completado"
    CANCELADO = "cancelado"
    BLOQUEADO = "bloqueado"
    ERROR = "error"


@dataclass
class Evento:
    estado: EstadoDescarga
    url: str
    id_tarea: Optional[int] = None
    titulo: Optional[str] = None
    descargado: Optional[int] = None
    total: Optional[int] = None
    velocidad: Optional[float] = None   # bytes/s
    eta: Optional[float] = None         # segundos
    ruta: Optional[str] = None
    mensaje: Optional[str] = None

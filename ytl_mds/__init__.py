"""ytl-mds: motor de descarga de YTLoader."""
__version__ = "2.0.0"   # 2.0: 8K/4K/2K reales también en MP4, 60/120 fps y conexiones a medida

from .eventos import Evento, EstadoDescarga
from .perfiles import PERFILES, Perfil
from .motor import MotorYTL
from .cola import ColaDescargas

__all__ = ["Evento", "EstadoDescarga", "PERFILES", "Perfil", "MotorYTL", "ColaDescargas"]

"""Proveedores de escaneo intercambiables (Windows Defender, ruta personalizada, ninguno)."""
import glob
import os
import subprocess
from enum import Enum


class ResultadoEscaneo(Enum):
    LIMPIO = "limpio"
    INFECTADO = "infectado"
    OMITIDO = "omitido"
    ERROR = "error"


class ProveedorEscaneo:
    nombre = "ninguno"

    def disponible(self):
        return False

    def escanear(self, ruta):
        return ResultadoEscaneo.OMITIDO, "Escaneo desactivado"


class WindowsDefender(ProveedorEscaneo):
    nombre = "Windows Defender"

    def __init__(self):
        self.ejecutable = self._buscar()

    @staticmethod
    def _buscar():
        base = os.environ.get("ProgramFiles", r"C:\Program Files")
        datos = os.environ.get("ProgramData", r"C:\ProgramData")
        candidatos = [os.path.join(base, "Windows Defender", "MpCmdRun.exe")]
        candidatos += sorted(glob.glob(os.path.join(datos, "Microsoft", "Windows Defender",
                                                    "Platform", "*", "MpCmdRun.exe")), reverse=True)
        return next((c for c in candidatos if os.path.exists(c)), None)

    def disponible(self):
        return os.name == "nt" and self.ejecutable is not None

    def escanear(self, ruta):
        if not self.disponible():
            return ResultadoEscaneo.OMITIDO, "Windows Defender no está disponible"
        try:
            r = subprocess.run([self.ejecutable, "-Scan", "-ScanType", "3", "-File", ruta,
                                "-DisableRemediation"], capture_output=True, text=True,
                               timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ResultadoEscaneo.ERROR, str(exc)
        if r.returncode == 0:
            return ResultadoEscaneo.LIMPIO, "Sin amenazas"
        if r.returncode == 2:
            return ResultadoEscaneo.INFECTADO, "Amenaza detectada"
        return ResultadoEscaneo.ERROR, f"Código de salida {r.returncode}"


class AntivirusPersonalizado(ProveedorEscaneo):
    """Ejecutable elegido por el usuario. {ruta} se reemplaza en los argumentos."""

    def __init__(self, ejecutable, argumentos=("{ruta}",), codigos_infectado=(1,), nombre="Personalizado"):
        self.ejecutable, self.argumentos = ejecutable, list(argumentos)
        self.codigos_infectado, self.nombre = set(codigos_infectado), nombre

    def disponible(self):
        return bool(self.ejecutable) and os.path.isfile(self.ejecutable)

    def escanear(self, ruta):
        if not self.disponible():
            return ResultadoEscaneo.OMITIDO, "Ejecutable no encontrado"
        cmd = [self.ejecutable] + [a.replace("{ruta}", ruta) for a in self.argumentos]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=900,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ResultadoEscaneo.ERROR, str(exc)
        if r.returncode == 0:
            return ResultadoEscaneo.LIMPIO, "Sin amenazas"
        if r.returncode in self.codigos_infectado:
            return ResultadoEscaneo.INFECTADO, "Amenaza detectada"
        return ResultadoEscaneo.ERROR, f"Código de salida {r.returncode}"


def detectar():
    """Proveedores disponibles en este equipo (el usuario elige uno)."""
    encontrados = {"ninguno": ProveedorEscaneo()}
    wd = WindowsDefender()
    if wd.disponible():
        encontrados["defender"] = wd
    return encontrados

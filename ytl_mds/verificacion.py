"""Verificación por capas: tamaño, hash opcional y contenedor."""
import hashlib
import os
import shutil
import subprocess

EXT_AUDIO = {".mp3", ".m4a", ".flac", ".ogg", ".opus", ".wav", ".aac"}


def verificar_tamaño(ruta, esperado=None):
    if not os.path.exists(ruta) or os.path.getsize(ruta) == 0:
        return False, "Archivo ausente o vacío"
    if esperado is not None and os.path.getsize(ruta) != esperado:
        return False, f"Tamaño {os.path.getsize(ruta)} distinto de {esperado}"
    return True, "ok"


def calcular_hash(ruta, algoritmo="sha256"):
    h = hashlib.new(algoritmo)
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def verificar_hash(ruta, esperado, algoritmo="sha256"):
    real = calcular_hash(ruta, algoritmo)
    return real.lower() == esperado.lower(), real


def buscar_ffmpeg(carpeta_local=None):
    if carpeta_local:
        for nombre in ("ffmpeg.exe", "ffmpeg"):
            ruta = os.path.join(carpeta_local, nombre)
            if os.path.exists(ruta):
                return ruta
    return shutil.which("ffmpeg")


def verificar_contenedor(ruta, ffmpeg=None):
    """Comprueba que el archivo se puede abrir. Usa mutagen para audio y ffmpeg para el resto."""
    ext = os.path.splitext(ruta)[1].lower()
    if ext in EXT_AUDIO:
        try:
            import mutagen
            f = mutagen.File(ruta)
            if f is None or not getattr(f, "info", None) or not f.info.length:
                return False, "El audio no se puede leer o no tiene duración"
            return True, "ok"
        except ImportError:
            pass                                         # sin mutagen, se prueba con ffmpeg
        except Exception as exc:
            return False, f"Audio ilegible: {exc}"
    ffmpeg = ffmpeg or buscar_ffmpeg()
    if not ffmpeg:
        return True, "omitida (sin mutagen ni ffmpeg para comprobar)"
    try:
        # Se lee el contenedor entero copiando paquetes (-c copy), sin decodificar: detecta archivos truncados
        # o dañados en segundos. Decodificar un 4K largo tardaba más que el límite y enviaba a cuarentena
        # archivos correctos.
        r = subprocess.run([ffmpeg, "-v", "error", "-i", ruta, "-map", "0", "-c", "copy", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"No se pudo comprobar: {exc}"
    if r.returncode != 0 or r.stderr.strip():
        return False, (r.stderr.strip().splitlines() or ["Error de lectura"])[0]
    return True, "ok"

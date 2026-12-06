"""Bloqueo de contenido para adultos. Activado siempre; no tiene interruptor en la interfaz."""
import os
from urllib.parse import urlparse

_RUTA_LISTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bloqueo_dominios.txt")
# Lista mínima integrada: si el archivo falta (p. ej. un .exe empaquetado sin él), el bloqueo sigue activo
_DOMINIOS_BASE = {"pornhub.com", "xvideos.com", "xnxx.com", "xhamster.com", "redtube.com", "youporn.com"}


def _cargar_dominios():
    try:
        with open(_RUTA_LISTA, encoding="utf-8") as f:
            return _DOMINIOS_BASE | {l.strip().lower() for l in f if l.strip() and not l.startswith("#")}
    except OSError:
        return set(_DOMINIOS_BASE)


def _dominio(url):
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def motivo_bloqueo(url, info=None):
    """Devuelve el motivo por el que se bloquea, o None si se permite."""
    host = _dominio(url)
    for dom in _cargar_dominios():
        if host == dom or host.endswith("." + dom):
            return f"Sitio bloqueado: {dom}"
    if info:
        limite = info.get("age_limit")
        if isinstance(limite, int) and limite >= 18:
            return "Contenido con restricción de edad (18+)"
        categorias = {str(c).lower() for c in (info.get("categories") or [])}
        if categorias & {"adult", "porn", "pornography", "xxx"}:
            return "Categoría de contenido para adultos"
    return None

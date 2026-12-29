# -*- coding: utf-8 -*-
"""
Listas de descargas .ytl, compatibles con el YTLoader de PC: un JSON con nombre, tipo, formato, calidad y enlaces.
Son solo datos de otra persona: se comprueba todo, y cada enlace pasa el mismo filtro que uno pegado a mano.
"""
from __future__ import annotations

import json
import re

from .urls import InvalidURL, UrlInfo, validate_url

VERSION = 1
MAX_BYTES = 2 * 1024 * 1024
MAX_ELEMENTOS = 2000
# nombres de calidad del YTLoader de PC ↔ los de esta app
CALIDADES = {"music": {"max": "Máxima", "320": "320 kbps", "192": "192 kbps", "128": "128 kbps"},
             "video": {"max": "Mejor disponible", "4320": "8K experimental", "2160": "4K experimental", "1440": "2K (1440p)",
                       "1080": "1080p", "720": "720p", "480": "480p", "360": "360p"}}
_RESERVADOS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def nombre_seguro(texto: object, por_defecto: str = "Lista importada") -> str:
    """Nombre válido como carpeta también en Windows."""
    limpio = "".join(c for c in str(texto or "") if c.isprintable() and c not in '<>:"/\\|?*')
    limpio = re.sub(r"\s+", " ", limpio).strip(" .")[:80].strip(" .")
    return por_defecto if not limpio or limpio.split(".")[0].lower() in _RESERVADOS else limpio


def leer(datos: bytes) -> dict:
    """{nombre, tipo, calidad ("" = la de los ajustes), caratula, elementos: [(título, UrlInfo)], omitidos}. ValueError si no sirve."""
    if len(datos) > MAX_BYTES:
        raise ValueError("El archivo es demasiado grande.")
    try:
        crudo = json.loads(datos.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise ValueError("No es una lista de YTLoader (.ytl) o está dañada.") from None
    version = crudo.get("ytl") if isinstance(crudo, dict) else None
    if isinstance(version, bool) or version != VERSION:
        raise ValueError("No es una lista de YTLoader (.ytl).")
    tipo, filas = crudo.get("tipo"), crudo.get("elementos")
    if tipo not in ("music", "video"):
        raise ValueError("La lista no dice si es de música o de video.")
    if not isinstance(filas, list) or not filas:
        raise ValueError("La lista está vacía.")
    if len(filas) > MAX_ELEMENTOS:
        raise ValueError(f"La lista tiene demasiados enlaces (máximo {MAX_ELEMENTOS}).")
    elementos: list[tuple[str, UrlInfo]] = []
    vistos: set[str] = set()
    for fila in filas:
        try:
            info = validate_url(fila.get("enlace") if isinstance(fila, dict) else fila)
        except InvalidURL:
            continue
        if info.url in vistos:
            continue
        vistos.add(info.url)
        titulo = fila.get("titulo") if isinstance(fila, dict) else ""
        titulo = "".join(c for c in str(titulo or "") if c.isprintable())[:120].strip()
        elementos.append((titulo or info.url, info))
    if not elementos:
        raise ValueError("Ningún enlace de la lista es de una página admitida.")
    calidad = next((k for k, v in CALIDADES[tipo].items() if v == crudo.get("calidad")), "")
    return {"nombre": nombre_seguro(crudo.get("nombre")), "tipo": tipo, "calidad": calidad,
            "caratula": crudo.get("caratula") is not False, "elementos": elementos, "omitidos": len(filas) - len(elementos)}


def escribir(nombre: str, tipo: str, calidad: str, caratula: bool, elementos: list[tuple[str, str]]) -> bytes:
    datos = {"ytl": VERSION, "nombre": nombre_seguro(nombre, "Mi lista"), "tipo": tipo, "formato": "mp3" if tipo == "music" else "mp4",
             "calidad": CALIDADES[tipo][calidad], "caratula": caratula,
             "elementos": [{"titulo": t, "enlace": u} for t, u in elementos]}
    return json.dumps(datos, indent=2, ensure_ascii=False).encode("utf-8")

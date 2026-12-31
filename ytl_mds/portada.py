# -*- coding: utf-8 -*-
"""
La carátula cuadrada y en grande que YouTube Music tiene para una canción.
A YouTube Music solo se le envían el ID del video y, si hace falta buscar, el título y el artista.
"""
from __future__ import annotations

import logging
import re
import urllib.request

from . import letras

log = logging.getLogger("ytloader.portada")
_SOLO_CANCIONES = "EgWKAQIIAWoKEAkQBRAKEAMQBA=="          # filtro «Canciones» del buscador
_IMAGEN = re.compile(r"https://[\w.-]+\.googleusercontent\.com/")
_LIMITE = 3_000_000


def _grande(node) -> str:
    """La portada de una ficha, pedida en grande. "" si es la miniatura de un video (no viene de un álbum)."""
    for thumbs in letras._walk(node, "thumbnails"):
        url = str(thumbs[-1].get("url", "")) if thumbs else ""
        if _IMAGEN.match(url) and re.search(r"=w\d+-h\d+", url):
            return re.sub(r"=w\d+-h\d+.*$", "=w1200-h1200-l90-rj", url)
    return ""


def _buscada(title: str, artist: str, fetch) -> str:
    """La de la misma canción buscándola por nombre: solo si coinciden el título y el artista."""
    found = letras._ytm("search", letras._YTM_WEB, fetch, query=f"{artist} {title}", params=_SOLO_CANCIONES)
    quien = letras._norm(artist)
    for row in letras._walk(found, "musicResponsiveListItemRenderer"):
        columnas = [[str(run.get("text", "")) for runs in letras._walk(col, "runs") for run in runs]
                    for col in row.get("flexColumns") or []]
        if len(columnas) < 2 or not columnas[0] or not letras._same("".join(columnas[0]), title):
            continue
        if any(letras._norm(pieza) == quien for pieza in columnas[1]):
            url = _grande(row.get("thumbnail") or {})
            if url:
                return url
    return ""


def direccion(video_id: str, title: str = "", artist: str = "", fetch=None) -> str:
    """Dirección de la portada de álbum de este video, o de su canción. "" si no hay."""
    fetch = fetch or letras._get
    watch = letras._ytm("next", letras._YTM_WEB, fetch, videoId=video_id)
    for wrapper in letras._walk(watch, "playlistPanelVideoWrapperRenderer"):   # video oficial ↔ su canción
        if video_id in letras._walk(wrapper.get("primaryRenderer"), "videoId"):
            url = _grande(wrapper.get("counterpart"))
            if url:
                return url
    for row in letras._walk(watch, "playlistPanelVideoRenderer"):
        if row.get("videoId") == video_id:
            url = _grande(row.get("thumbnail"))
            if url:
                return url
    return _buscada(title, artist, fetch) if title and artist else ""


def bajar(url: str, timeout: float = 15.0) -> bytes:
    if not _IMAGEN.match(url):
        raise ValueError("dirección de imagen no permitida")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(_LIMITE + 1)
    if not 1000 < len(data) <= _LIMITE:
        raise ValueError(f"la imagen pesa {len(data)} bytes")
    return data

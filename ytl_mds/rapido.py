# -*- coding: utf-8 -*-
"""
Lectura rápida de un video de YouTube: solo título, artista y miniatura (una petición pequeña).
La carátula grande y la letra se buscan al descargar, a partir del mismo video.
"""
from __future__ import annotations

import json
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

OEMBED = "https://www.youtube.com/oembed?"
TOPIC = " - Topic"


def _get(url: str, timeout: float) -> bytes:
    with urlopen(Request(url, headers={"User-Agent": "YTLoader"}), timeout=timeout) as reply:
        return reply.read(65536)


def datos(url: str, fetch=_get, timeout: float = 6.0) -> dict | None:
    """{title, name, artist, thumbnail}, o None si no es YouTube o no responde (entonces se lee del modo completo)."""
    host = (urlsplit(url).hostname or "").lower()
    if not (host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")):
        return None
    watch = url.replace("://music.youtube.com/", "://www.youtube.com/")
    try:
        info = json.loads(fetch(OEMBED + urlencode({"format": "json", "url": watch}), timeout))
        title, artist = str(info["title"]).strip(), str(info.get("author_name") or "").strip()
    except Exception:  # noqa: BLE001  (sin red, video privado o sin permiso de incrustar)
        return None
    if not title:
        return None
    nombre = title  # el título tal cual: con él se llamará el archivo
    if artist.endswith(TOPIC):  # canales automáticos de música: el título no trae el artista
        artist = artist[: -len(TOPIC)]
        title = f"{artist} - {title}"
    return {"title": title, "name": nombre, "artist": artist, "thumbnail": str(info.get("thumbnail_url") or "")}

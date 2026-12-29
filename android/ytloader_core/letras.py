# -*- coding: utf-8 -*-
"""
Letra sincronizada desde LRCLIB (https://lrclib.net), una base gratuita y sin clave. Se manda solo título y artista.
La letra va dentro del .mp3/.m4a y además en un .lrc junto al archivo. Si algo falla, la canción queda igual.
"""
from __future__ import annotations

import json
import logging
import os
import re
import urllib.parse
import urllib.request

log = logging.getLogger("ytloader.letras")
API = "https://lrclib.net/api/search"
MARGEN = 4.0  # segundos de diferencia: con más, los tiempos ya no cuadran
_RUIDO = re.compile(r"\s*[\(\[【][^\)\]】]*(official|oficial|video|audio|lyric|letra|visuali[sz]er|remaster|\bhd\b|\b4k\b|\bm/?v\b)[^\)\]】]*[\)\]】]", re.I)
_MARCA = re.compile(r"\[(\d{1,3}):(\d{2}(?:\.\d{1,3})?)\]")


def title_and_artist(info: dict) -> tuple[str, str]:
    """Los datos de música de la página; si no vienen, «Artista - Título» sacado del nombre del video."""
    title = str(info.get("track") or "").strip()
    artist = str(info.get("artist") or "").split(",")[0].strip()
    if not title:
        title = _RUIDO.sub("", str(info.get("title") or "")).strip()
        parts = re.split(r"\s+[-–—]\s+", title, maxsplit=1)
        if len(parts) == 2:
            artist, title = artist or parts[0].strip(), parts[1].strip()
    if not artist:
        artist = re.sub(r"\s*(- Topic|VEVO|Official)$", "", str(info.get("uploader") or info.get("channel") or ""), flags=re.I).strip()
    return title, artist


def _get(url: str, timeout: float = 15.0):
    request = urllib.request.Request(url, headers={"User-Agent": "YTLoader"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (https fijo)
        return json.loads(response.read(2_000_000))


def find(info: dict, fetch=_get) -> str:
    """Letra en formato LRC, o "" si no hay una cuya duración cuadre. Los errores de red salen como excepción."""
    title, artist = title_and_artist(info)
    duration = float(info.get("duration") or 0)
    if not title or duration <= 0:
        return ""
    best, gap = "", MARGEN
    for query in ({"track_name": title, "artist_name": artist}, {"q": f"{artist} {title}".strip()}):
        for item in fetch(API + "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v})) or []:
            synced = str(item.get("syncedLyrics") or "") if isinstance(item, dict) else ""
            diff = abs(float(item.get("duration") or 0) - duration) if synced else MARGEN + 1
            if diff <= gap:
                best, gap = synced, diff
        if best:
            break
    return best


def timed_lines(lrc: str) -> list[tuple[str, int]]:
    """[(texto, milisegundos)] para la etiqueta SYLT."""
    lines = []
    for raw in lrc.splitlines():
        marks = _MARCA.findall(raw)
        text = _MARCA.sub("", raw).strip()
        lines += [(text, int(int(m) * 60_000 + float(s) * 1000)) for m, s in marks]
    return sorted(lines, key=lambda x: x[1])


def save(path: str, lrc: str) -> str:
    """Mete la letra en la canción y escribe el .lrc. Devuelve la ruta del .lrc ("" si no se pudo escribir)."""
    try:
        if path.lower().endswith(".mp3"):
            from mutagen.id3 import ID3, SYLT, USLT, ID3NoHeaderError

            try:
                tags = ID3(path)
            except ID3NoHeaderError:
                tags = ID3()
            tags.setall("USLT", [USLT(encoding=3, lang="und", desc="", text=lrc)])
            tags.setall("SYLT", [SYLT(encoding=3, lang="und", format=2, type=1, desc="", text=timed_lines(lrc))])
            tags.save(path, v2_version=3)
        elif path.lower().endswith((".m4a", ".mp4")):
            from mutagen.mp4 import MP4

            tags = MP4(path)
            if tags.tags is None:
                tags.add_tags()
            tags["\xa9lyr"] = [lrc]
            tags.save()
    except Exception:
        log.exception("No se pudo guardar la letra dentro de %s", path)
    target = os.path.splitext(path)[0] + ".lrc"
    try:
        if not os.path.exists(target):
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(lrc)
            return target
    except OSError:
        log.exception("No se pudo escribir %s", target)
    return ""


def read(path: str) -> str:
    """La letra para leerla en pantalla: el .lrc sin las marcas de tiempo."""
    with open(path, encoding="utf-8") as handle:
        return "\n".join(_MARCA.sub("", line).strip() for line in handle.read().splitlines())


def remove(path: str) -> None:
    """Quita la letra de dentro de la canción (cuando no es la que toca)."""
    if path.lower().endswith(".mp3"):
        from mutagen.id3 import ID3

        tags = ID3(path)
        tags.delall("USLT")
        tags.delall("SYLT")
        tags.save(path, v2_version=3)
    elif path.lower().endswith((".m4a", ".mp4")):
        from mutagen.mp4 import MP4

        tags = MP4(path)
        if tags.tags is not None and "\xa9lyr" in tags:
            del tags["\xa9lyr"]
            tags.save()

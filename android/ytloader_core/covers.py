# -*- coding: utf-8 -*-
"""
Carátula incrustada SIN ffmpeg: mutagen (Python puro, compatible con python-for-android) escribe la portada
y las etiquetas en archivos .m4a y .mp3. Todo es opcional: si falta mutagen/Pillow o falla la red, no pasa nada.
"""
from __future__ import annotations

import io
import logging
import subprocess
import urllib.request
from urllib.parse import urlsplit

log = logging.getLogger("ytloader.covers")
_YT_THUMBS = ("maxresdefault", "sddefault", "hqdefault")
_ALLOWED_HOSTS = {"i.ytimg.com", "img.youtube.com", "i1.sndcdn.com", "i.scdn.co"}
# Servidores de imágenes de las demás plataformas (dominio y subdominios)
_ALLOWED_DOMAINS = ("ytimg.com", "sndcdn.com", "scdn.co", "tiktokcdn.com", "tiktokcdn-us.com", "tiktokcdn-eu.com", "vimeocdn.com",
                    "dmcdn.net", "twimg.com", "redd.it", "hdslb.com", "jtvnw.net", "bcbits.com")


def _host_allowed(url: str) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and (host in _ALLOWED_HOSTS or any(host.endswith("." + d) for d in _ALLOWED_DOMAINS))


def candidate_urls(info: dict, any_format: bool = False) -> list[str]:
    """JPEG conocidos; con any_format (hay ffmpeg para convertir) también WebP y demás. En YouTube se construyen desde el id."""
    urls: list[str] = []
    if str(info.get("extractor_key", "")).lower().startswith("youtube") and info.get("id"):
        urls += [f"https://i.ytimg.com/vi/{info['id']}/{name}.jpg" for name in _YT_THUMBS]
    thumb = str(info.get("thumbnail") or "")
    if thumb and (any_format or thumb.lower().split("?")[0].endswith((".jpg", ".jpeg"))):
        urls.append(thumb)
    return [u for u in urls if _host_allowed(u)]


_last_error = ""  # por qué falló la última imagen, para poder contarlo en la app


def _download(url: str, timeout: float = 15.0, limit: int = 3_000_000) -> bytes | None:
    global _last_error
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (https + host permitido)
            data = response.read(limit + 1)
        if 1000 < len(data) <= limit:
            return data
        _last_error = f"la imagen pesa {len(data)} bytes"
    except Exception as exc:
        _last_error = str(exc)[:120]
        log.warning("No se pudo bajar la carátula %s: %s", url, exc)
    return None


def _square(data: bytes) -> bytes:
    """Recorte central cuadrado (ideal para reproductores). Sin Pillow se deja tal cual."""
    try:
        from PIL import Image

        image = Image.open(io.BytesIO(data)).convert("RGB")
        side = min(image.size)
        left, top = (image.width - side) // 2, (image.height - side) // 2
        out = io.BytesIO()
        image.crop((left, top, left + side, top + side)).save(out, "JPEG", quality=92)
        return out.getvalue()
    except Exception:
        return data


def _ffmpeg_square(data: bytes, ffmpeg: str) -> bytes | None:
    """Cualquier imagen → JPEG cuadrado (recorte central) con ffmpeg."""
    try:
        out = subprocess.run([ffmpeg, "-v", "error", "-i", "pipe:0", "-frames:v", "1", "-vf", "crop='min(iw,ih)':'min(iw,ih)'",
                              "-pix_fmt", "yuvj420p", "-c:v", "mjpeg", "-q:v", "3", "-f", "image2pipe", "pipe:1"],
                             input=data, capture_output=True, timeout=30).stdout
        return out if out.startswith(b"\xff\xd8") else None
    except (OSError, subprocess.SubprocessError):
        return None


def _cover_data(info: dict, fetch, ffmpeg: str | None) -> bytes | None:
    """Primera portada utilizable, siempre en JPEG."""
    for url in candidate_urls(info, any_format=bool(ffmpeg)):
        data = fetch(url)
        if not data:
            continue
        square = _ffmpeg_square(data, ffmpeg) if ffmpeg else None
        if square:
            return square
        if data.startswith(b"\xff\xd8") or not ffmpeg:
            return _square(data)
    return None


def why_missing(info: dict, ffmpeg: str | None = None) -> str:
    """Explicación corta para cuando se pidió carátula y no quedó."""
    if not candidate_urls(info, any_format=bool(ffmpeg)):
        return "la página no dio ninguna imagen que se pueda usar"
    return _last_error or "no se pudo escribir en el archivo"


def _embed_mp3(path: str, info: dict, data: bytes | None) -> bool:
    try:
        from mutagen.id3 import APIC, ID3, TALB, TIT2, TPE1, ID3NoHeaderError
    except ImportError:
        return False
    try:
        try:
            tags = ID3(path)
        except ID3NoHeaderError:
            tags = ID3()
        for frame, value in ((TIT2, info.get("track") or info.get("title")), (TALB, info.get("album")),
                             (TPE1, info.get("artist") or info.get("uploader") or info.get("channel"))):
            if value:
                tags.setall(frame.__name__, [frame(encoding=3, text=[str(value)])])
        if data:
            tags.setall("APIC", [APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=data)])
        tags.save(path, v2_version=3)  # 2.3: la que entienden todos los reproductores
        return bool(data)
    except Exception:
        log.exception("No se pudo incrustar la carátula en %s", path)
        return False


def embed_cover(path: str, info: dict, fetch=_download, cover: bool = True, ffmpeg: str | None = None) -> bool:
    """Incrusta portada + título/artista en un .m4a o .mp3. Devuelve True si quedó la carátula.
    cover=False: solo etiquetas. ffmpeg: permite portadas WebP y las recorta cuadradas."""
    if path.lower().endswith(".mp3"):
        return _embed_mp3(path, info, _cover_data(info, fetch, ffmpeg) if cover else None)
    if not path.lower().endswith((".m4a", ".mp4")):
        return False
    try:
        from mutagen.mp4 import MP4, MP4Cover
    except ImportError:
        return False
    try:
        data = _cover_data(info, fetch, ffmpeg) if cover else None
        tags = MP4(path)
        if tags.tags is None:
            tags.add_tags()
        if info.get("track") or info.get("title"):
            tags["\xa9nam"] = [str(info.get("track") or info.get("title"))]
        artist = info.get("artist") or info.get("uploader") or info.get("channel")
        if artist:
            tags["\xa9ART"] = [str(artist)]
        if info.get("album"):
            tags["\xa9alb"] = [str(info["album"])]
        if data:
            tags["covr"] = [MP4Cover(data, imageformat=MP4Cover.FORMAT_JPEG)]
        tags.save()
        return bool(data)
    except Exception:
        log.exception("No se pudo incrustar la carátula en %s", path)
        return False

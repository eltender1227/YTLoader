# -*- coding: utf-8 -*-
"""
Video de alta calidad SIN ffmpeg (Android): se bajan video y audio por separado y se unen con MediaMuxer
(media_android.MediaTools) sin recodificar. Lo usan el motor clásico y el adaptador de ytl-mds.

  · ≤1080p → H.264 + AAC en .mp4
  · 1440p / 4K / «mejor» → VP9 + Opus en .webm (H.264 si no hay VP9)
"""
from __future__ import annotations

import copy
import os
from pathlib import Path

from .files import unique_path


class MergeError(RuntimeError):
    """No se pudo unir video + audio con las herramientas de Android."""


def video_format(height: int) -> str:
    hf = f"[height<={height}]" if height else ""
    avc = f"bv*[ext=mp4][vcodec^=avc1]{hf}"       # H.264: YouTube lo da hasta 1080p
    vp9 = f"bv*[ext=webm][vcodec~='^vp0?9']{hf}"  # VP9 en WebM: 1440p / 4K (MediaMuxer WebM, Android 5+)
    if height == 0 or height > 1080:
        return f"{vp9}[dynamic_range=SDR]/{vp9}/{avc}/b{hf}/b"
    return f"{avc}/bv*[ext=mp4]{hf}/b[ext=mp4]{hf}/b{hf}/b"


def audio_format(webm: bool) -> str:
    return "ba[ext=webm]/ba[acodec=opus]" if webm else "ba[ext=m4a]/ba[acodec^=mp4a]/ba"


def _files(info: dict) -> list[str]:
    return [f for f in ((rd.get("filepath") or rd.get("_filename")) for rd in (info.get("requested_downloads") or [])) if f]


def split_download(yt, base_opts: dict, url: str, height: int, out_dir, media, stem: str = "%(title).120s",
                   check=None) -> tuple[dict, list[str]]:
    """
    base_opts: opciones de yt-dlp (hooks, reintentos…); aquí se ponen «format» y «outtmpl».
    check(info): opcional, se llama con los datos ANTES de descargar (p. ej. bloqueo de contenido); puede lanzar.
    Devuelve (info, [archivo_final]). Lanza MergeError si la unión falla.
    """
    out_dir = Path(out_dir)
    with yt.YoutubeDL(dict(base_opts, outtmpl=str(out_dir / f"{stem}.video.%(ext)s"),
                           format=video_format(height))) as ydl:
        raw = ydl.extract_info(url, download=False) or {}
        if check is not None:
            check(raw)
        pristine = copy.deepcopy(raw)
        info = ydl.process_ie_result(raw, download=True) or {}
    vfiles = _files(info)
    if not vfiles:
        return info, []
    video = Path(vfiles[0])
    webm = video.suffix.lower() == ".webm"
    clean = video.with_name(video.name.replace(".video.", ".", 1))
    if (info.get("acodec") or "none") != "none":  # el formato elegido ya traía audio
        final = unique_path(clean)
        os.replace(video, final)
        return info, [str(final)]
    with yt.YoutubeDL(dict(base_opts, outtmpl=str(out_dir / f"{stem}.audio.%(ext)s"),
                           format=audio_format(webm))) as ydl:
        ainfo = ydl.process_ie_result(pristine, download=True) or {}
    afiles = _files(ainfo)
    if not afiles:
        raise MergeError("Se descargó el video, pero no se encontró una pista de audio.")
    final = unique_path(clean.with_suffix(".webm" if webm else ".mp4"))
    err = media.mux(str(video), afiles[0], str(final))
    if err:
        try:
            final.unlink()
        except OSError:
            pass
        raise MergeError(err)
    for tmp in (str(video), afiles[0]):
        try:
            os.remove(tmp)
        except OSError:
            pass
    return info, [str(final)]


def convert_mp3(media, src: str, kbps: int) -> tuple[str, str]:
    """Convierte a MP3. Devuelve (ruta_resultante, error). Si falla, se conserva el original."""
    if src.lower().endswith(".mp3"):
        return src, ""
    out = unique_path(Path(src).with_suffix(".mp3"))
    err = media.to_mp3(src, str(out), int(kbps))
    if err or not out.is_file() or out.stat().st_size <= 0:
        try:
            out.unlink()
        except OSError:
            pass
        return src, err or "el MP3 quedó vacío"
    try:
        os.remove(src)
    except OSError:
        pass
    return str(out), ""

# -*- coding: utf-8 -*-
"""Opciones de yt-dlp para música y video. Sin ffmpeg (lo normal en Android) se usan formatos ya mezclados."""
from __future__ import annotations

from pathlib import Path

MUSIC_QUALITIES = {"max": "Máxima", "320": "320 kbps", "192": "192 kbps", "128": "128 kbps"}
VIDEO_QUALITIES = {"max": "Máxima", "4320": "8K", "2160": "4K", "1440": "1440p", "1080": "1080p", "720": "720p", "480": "480p", "360": "360p"}


MUSIC_FORMATS = {"mp3": "MP3", "m4a": "M4A"}
VIDEO_FORMATS = {"mp4": "MP4", "mkv": "MKV"}
FPS_OPTIONS = {"30": "30 fps", "60": "60 fps", "120": "120 fps"}  # «hasta»: si el video no los tiene, el más cercano


def mp3_bitrate(quality: str) -> int:
    """kbps del MP3. «Máxima» = 320 (el tope del formato)."""
    return int(quality) if quality in MUSIC_QUALITIES and quality.isdigit() else 320


def video_height(quality: str) -> int:
    return int(quality) if quality.isdigit() else 0


def build_ydl_opts(job, out_dir: Path, *, ffmpeg: str | None, hook, logger) -> dict:
    """
    ffmpeg=None (típico en Android):
      · música → mejor audio m4a/AAC tal cual (sin convertir a MP3); la carátula la incrusta mutagen (covers.py).
      · video  → mejor formato YA MEZCLADO (en YouTube suele ser ≤ 720p). Para 1080p+ hace falta ffmpeg.
    ffmpeg=ruta (el APK lo incluye):
      · música → se baja el mejor audio y el MOTOR lo convierte a MP3 (ver engine._to_mp3). No se usa
        FFmpegExtractAudio porque yt-dlp exige libmp3lame y el ffmpeg de Android trae libshine.
      · video  → video y audio por separado, mezclados en MP4 (permite 1080p).
    """
    opts: dict = {
        "outtmpl": str(Path(out_dir) / "%(title).120s.%(ext)s"),
        "noplaylist": True,  # cada tarea es UN elemento; las listas se expanden en paquetes antes de descargar
        "continuedl": True,  # reanudar desde el .part (así funciona «Reanudar»)
        "retries": 5, "fragment_retries": 5, "socket_timeout": 20,
        "windowsfilenames": True, "overwrites": False,
        "quiet": True, "no_warnings": True, "noprogress": True,
        "progress_hooks": [hook], "logger": logger,
    }
    if ffmpeg:
        opts["ffmpeg_location"] = ffmpeg
    height = video_height(job.quality)
    if job.live:
        opts.update({"live_from_start": False, "hls_use_mpegts": True,
                     "format": (f"b[height<={height}]/b/bv*+ba" if height else "b/bv*+ba")})
        return opts
    if job.kind == "music":
        opts["format"] = "bestaudio[ext=m4a]/bestaudio/best"
    else:
        if ffmpeg:
            # Manda la resolución («res» usa el lado corto: vale para videos verticales), luego los fps y, a igualdad,
            # H.264 + AAC, que lo reproduce cualquier celular. 4K y 8K solo existen en VP9/AV1.
            opts["format"] = "bv*+ba/b"
            opts["format_sort"] = [f"res:{height}" if height else "res", f"fps:{job.fps}", "vcodec:h264", "acodec:m4a"]
            opts["merge_output_format"] = "mkv" if job.fmt == "mkv" else "mp4"
        else:
            opts["format"] = (f"b[ext=mp4][height<={height}]/b[height<={height}]/b[ext=mp4]/b" if height
                              else "b[ext=mp4]/b")
            opts["format_sort"] = ["res", f"fps:{job.fps}"]
    return opts

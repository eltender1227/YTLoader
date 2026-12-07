# -*- coding: utf-8 -*-
"""
Alternativa a ffmpeg en Android (clase Java org.ytloader.media.MediaTools, vía pyjnius):
  · mux(video, audio, salida)  → une video + audio en MP4 sin recodificar (MediaMuxer).
  · to_mp3(entrada, salida, kbps) → decodifica con MediaCodec y codifica a MP3 (LAME en Java, jump3r).
En PC (o si algo falla al cargar) load() devuelve None y la app sigue como antes.
"""
from __future__ import annotations

import logging

log = logging.getLogger("ytloader.media")


class MediaTools:
    def __init__(self, java_class) -> None:
        self._j = java_class

    def mux(self, video: str, audio: str, out: str) -> str:
        """'' si todo bien; si no, el texto del error."""
        return str(self._j.mux(video, audio, out) or "")

    def to_mp3(self, src: str, out: str, kbps: int) -> str:
        return str(self._j.toMp3(src, out, int(kbps)) or "")


def load() -> MediaTools | None:
    try:
        from jnius import autoclass  # type: ignore
        return MediaTools(autoclass("org.ytloader.media.MediaTools"))
    except Exception as exc:  # noqa: BLE001
        log.info("Herramientas multimedia de Android no disponibles: %s", exc)
        return None

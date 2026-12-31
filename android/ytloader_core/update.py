# -*- coding: utf-8 -*-
"""¿Hay un APK más nuevo en GitHub? Se mira la carpeta `descargas/` del repositorio."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import urllib.request

log = logging.getLogger("ytloader.update")
VERSION = "0.5.3"  # igual que la de buildozer.spec (lo comprueba tests/test_update.py)
CARPETA = ("https://api.github.com/repos/eltender1227/YTLoader/contents/descargas"
           "?ref=claude/sleepy-pasteur-50abx2")
ORIGEN = "https://raw.githubusercontent.com/eltender1227/YTLoader/"
_APK = re.compile(r"YTLoader-(\d+(?:\.\d+)+)-android-arm64\.apk")


def _get(url: str, timeout: float = 10.0):
    request = urllib.request.Request(url, headers={"User-Agent": "YTLoader"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec - URL fija de GitHub
        return json.load(response)


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in version.split("."))


def newer(current: str = VERSION, fetch=_get) -> tuple[str, str] | None:
    """(versión, enlace) del APK más nuevo que `current`; None si no hay o no se puede saber."""
    best = None
    try:
        for item in fetch(CARPETA):
            found = _APK.fullmatch(str(item.get("name", "")))
            url = str(item.get("download_url") or "")
            if not found or not url.startswith(ORIGEN):
                continue
            version = found.group(1)
            if _numbers(version) > _numbers(best[0] if best else current):
                best = (version, url)
    except Exception as exc:  # noqa: BLE001  (sin red no pasa nada: se mira la próxima vez)
        log.info("No se pudo mirar si hay una versión nueva: %s", exc)
    return best


def _text(url: str, timeout: float = 15.0) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "YTLoader"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec - URL fija de GitHub
        return response.read(1024).decode("ascii", "replace")


def intacto(path: str, url: str, fetch=_text) -> bool:
    """¿El APK bajado es el publicado? Se compara con el .sha256 que está a su lado en GitHub. Sin él, no vale."""
    try:
        expected = fetch(url + ".sha256").split()[0].lower()
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    except Exception as exc:  # noqa: BLE001
        log.warning("No se pudo comprobar la actualización: %s", exc)
        return False
    return digest.hexdigest() == expected

# -*- coding: utf-8 -*-
"""Una foto del usuario como fondo del modo cristal: la foto oscurecida y sus dos versiones desenfocadas."""
from __future__ import annotations

import io
import logging
import os

log = logging.getLogger("ytloader.fondo")
NOMBRE = "propia"


def listo(folder: str) -> bool:
    return all(os.path.isfile(os.path.join(folder, NOMBRE + layer + ".jpg")) for layer in ("", "_vidrio", "_panel"))


def crear(data: bytes, folder: str) -> bool:
    """Guarda las tres capas en `folder`. False si lo que llegó no es una imagen que se pueda leer."""
    try:
        from PIL import Image, ImageFilter, ImageOps

        photo = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        photo.thumbnail((1280, 1280))
        photo = photo.point(lambda v: int(v * .62))  # más oscura: encima van letras blancas
        os.makedirs(folder, exist_ok=True)
        small = photo.resize((max(1, photo.width // 4), max(1, photo.height // 4)))
        for layer, image in (("", photo), ("_vidrio", small.filter(ImageFilter.GaussianBlur(3))),
                             ("_panel", small.filter(ImageFilter.GaussianBlur(10)))):
            image.save(os.path.join(folder, NOMBRE + layer + ".jpg"), "JPEG", quality=88)
        return True
    except Exception:  # noqa: BLE001  (archivo que no es imagen, o demasiado grande)
        log.exception("No se pudo usar esa imagen de fondo")
        return False

# -*- coding: utf-8 -*-
"""
Todo lo específico de Android vive aquí (pyjnius). Fuera de Android cada función hace algo inofensivo,
así que el resto del programa se puede probar en un ordenador.
⚠ Estas funciones NO se han podido probar en un dispositivo real (ver README).
"""
from __future__ import annotations

import logging
import mimetypes
import os
import sys

log = logging.getLogger("ytloader.android")
IS_ANDROID = "ANDROID_ARGUMENT" in os.environ or hasattr(sys, "getandroidapilevel")


def use_certifi() -> None:
    """Android no da a Python los certificados del sistema: sin esto, urllib (portadas, ytl-mds) falla en HTTPS.
    yt-dlp ya usa certifi por su cuenta; esto lo extiende a todo el programa. Solo en Android."""
    if not IS_ANDROID:
        return
    try:
        import ssl

        import certifi

        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
        ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=certifi.where())
    except Exception:
        log.exception("No se pudieron cargar los certificados de certifi")


def _activity():
    from jnius import autoclass

    return autoclass("org.kivy.android.PythonActivity").mActivity


def default_download_dir() -> str:
    """Carpeta propia de la app (no necesita permisos). Android: .../Android/data/<paquete>/files/YTLoader."""
    if IS_ANDROID:
        try:
            return os.path.join(str(_activity().getExternalFilesDir(None).getAbsolutePath()), "YTLoader")
        except Exception:
            log.exception("No se pudo obtener getExternalFilesDir")
    return os.path.join(os.path.expanduser("~"), "YTLoader_downloads")


def _sdk() -> int:
    from jnius import autoclass

    return int(autoclass("android.os.Build$VERSION").SDK_INT)


def request_permissions() -> None:
    """Android 13+: notificaciones. Android 9 o menos: escribir en Descargas (en 10+ no hace falta permiso)."""
    if not IS_ANDROID:
        return
    try:
        from android.permissions import request_permissions as request

        perms = ["android.permission.POST_NOTIFICATIONS"]
        if _sdk() < 29:
            perms.append("android.permission.WRITE_EXTERNAL_STORAGE")
        request(perms)
    except Exception:
        log.exception("No se pudieron pedir permisos")


DOWNLOADS_SUBDIR = "YTLoader"


def public_folder(private_dir: str, base_dir: str) -> str:
    """Ruta que verá el usuario en Descargas para una carpeta de la app (para mostrarla en los avisos)."""
    try:
        rel = os.path.relpath(private_dir, base_dir)
    except ValueError:
        rel = "."
    parts = ["Descargas", DOWNLOADS_SUBDIR] + ([] if rel in (".", "") or rel.startswith("..") else rel.split(os.sep))
    return "/".join(parts)


def publish_to_downloads(path: str, base_dir: str, move: bool = True) -> bool:
    """
    Pone el archivo en Descargas/YTLoader/<Musica|Videos>/<lista> (visible en «Archivos», galería y reproductores).
    Android 10+: MediaStore.Downloads (sin permisos). Android 7-9: copia directa a la carpeta pública.
    move=True borra la copia de la carpeta privada SOLO si la copia pública quedó completa.
    """
    if not IS_ANDROID or not os.path.isfile(path):
        return False
    try:
        rel = os.path.relpath(os.path.dirname(path), base_dir)
    except ValueError:
        rel = "."
    sub = [] if rel in (".", "") or rel.startswith("..") else rel.split(os.sep)
    size = os.path.getsize(path)
    try:
        from jnius import autoclass

        if _sdk() >= 29:
            Integer = autoclass("java.lang.Integer")  # pyjnius no adivina el tipo de un int de Python en put()
            MediaStore = autoclass("android.provider.MediaStore")
            values = autoclass("android.content.ContentValues")()
            resolver = _activity().getContentResolver()
            mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
            if path.lower().endswith(".ts"):
                mime = "video/mp2t"
            values.put("_display_name", os.path.basename(path))
            values.put("mime_type", mime)
            values.put("relative_path", "/".join(["Download", DOWNLOADS_SUBDIR] + sub) + "/")
            values.put("is_pending", Integer(1))
            uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
            if uri is None:
                return False
            source = autoclass("java.io.FileInputStream")(path)
            target = resolver.openOutputStream(uri)
            copied = int(autoclass("android.os.FileUtils").copy(source, target))
            source.close()
            target.close()
            if copied != size:
                resolver.delete(uri, None, None)
                log.warning("Copia incompleta a Descargas (%s de %s bytes): %s", copied, size, path)
                return False
            values.clear()
            values.put("is_pending", Integer(0))
            resolver.update(uri, values, None, None)
        else:
            import shutil

            Environment = autoclass("android.os.Environment")
            root = str(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS).getAbsolutePath())
            folder = os.path.join(root, DOWNLOADS_SUBDIR, *sub)
            os.makedirs(folder, exist_ok=True)
            name, ext = os.path.splitext(os.path.basename(path))
            dest, n = os.path.join(folder, name + ext), 1
            while os.path.exists(dest):
                dest, n = os.path.join(folder, f"{name} ({n}){ext}"), n + 1
            shutil.copyfile(path, dest)
            if os.path.getsize(dest) != size:
                os.remove(dest)
                return False
            autoclass("android.media.MediaScannerConnection").scanFile(_activity(), [dest], None, None)
        if move:
            try:
                os.remove(path)
            except OSError:
                pass
        return True
    except Exception:
        log.exception("No se pudo mover %s a Descargas", path)
        return False


def _text_from_intent(intent) -> str:
    try:
        if intent is None:
            return ""
        action = str(intent.getAction() or "")
        if action == "android.intent.action.SEND":
            return str(intent.getStringExtra("android.intent.extra.TEXT") or "")
        if action == "android.intent.action.VIEW":
            return str(intent.getDataString() or "")
    except Exception:
        log.exception("No se pudo leer el intent")
    return ""


def get_shared_text() -> str:
    """Texto enviado con «Compartir → YTLoader» al abrir la app."""
    if not IS_ANDROID:
        return ""
    try:
        return _text_from_intent(_activity().getIntent())
    except Exception:
        return ""


def bind_new_intent(callback) -> None:
    """callback(texto) cuando llega un «Compartir» con la app ya abierta."""
    if not IS_ANDROID:
        return
    try:
        from android import activity

        activity.bind(on_new_intent=lambda intent: callback(_text_from_intent(intent)))
    except Exception:
        log.exception("No se pudo enlazar on_new_intent")


def move_to_background() -> bool:
    """Envía la app al fondo (como pulsar Inicio). Sin servicio en primer plano Android puede cerrarla."""
    if not IS_ANDROID:
        return False
    try:
        return bool(_activity().moveTaskToBack(True))
    except Exception:
        return False


def publish_to_media_store(path: str, kind: str) -> bool:
    """
    Copia el archivo a Música/YTLoader o Películas/YTLoader (visible para reproductores y galería). Android 10+.
    El original se conserva en la carpeta de la app (así nunca se pierde nada si algo falla).
    """
    if not IS_ANDROID or not os.path.isfile(path):
        return False
    try:
        from jnius import autoclass

        sdk = autoclass("android.os.Build$VERSION").SDK_INT
        if sdk < 29:
            return False
        MediaStore = autoclass("android.provider.MediaStore")
        values = autoclass("android.content.ContentValues")()
        resolver = _activity().getContentResolver()
        mime = mimetypes.guess_type(path)[0] or ("audio/mp4" if kind == "music" else "video/mp4")
        if path.lower().endswith(".ts"):
            mime = "video/mp2t"
        music = kind == "music"
        collection = (MediaStore.Audio.Media if music else MediaStore.Video.Media).EXTERNAL_CONTENT_URI
        values.put("_display_name", os.path.basename(path))
        values.put("mime_type", mime)
        values.put("relative_path", "Music/YTLoader" if music else "Movies/YTLoader")
        values.put("is_pending", autoclass("java.lang.Integer")(1))
        uri = resolver.insert(collection, values)
        if uri is None:
            return False
        source = autoclass("java.io.FileInputStream")(path)
        target = resolver.openOutputStream(uri)
        autoclass("android.os.FileUtils").copy(source, target)
        source.close()
        target.close()
        values.clear()
        values.put("is_pending", autoclass("java.lang.Integer")(0))
        resolver.update(uri, values, None, None)
        return True
    except Exception:
        log.exception("No se pudo publicar %s en MediaStore", path)
        return False

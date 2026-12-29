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
import shutil
import sys

log = logging.getLogger("ytloader.android")
IS_ANDROID = "ANDROID_ARGUMENT" in os.environ or hasattr(sys, "getandroidapilevel")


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


def find_ffmpeg() -> str | None:
    """
    ffmpeg incluido en el APK (receta de python-for-android). Android solo deja EJECUTAR archivos de la carpeta de
    bibliotecas nativas, por eso el binario se llama libffmpegbin.so. None = no está: música en M4A, sin MP3.
    """
    if not IS_ANDROID:
        return os.environ.get("YTLOADER_FFMPEG") or shutil.which("ffmpeg")
    try:
        folder = str(_activity().getApplicationInfo().nativeLibraryDir)
        path = os.path.join(folder, "libffmpegbin.so")
        if not os.path.isfile(path):
            return None
        old = os.environ.get("LD_LIBRARY_PATH", "")
        os.environ["LD_LIBRARY_PATH"] = folder + (":" + old if old else "")  # libavcodec.so y compañía
        return path
    except Exception:
        log.exception("No se pudo localizar ffmpeg")
        return None


def find_whisper() -> str | None:
    """whisper.cpp incluido en el APK (receta recipes/whispercpp). La versión rápida exige fp16 y dotprod."""
    if not IS_ANDROID:
        return os.environ.get("YTLOADER_WHISPER") or shutil.which("whisper-cli")
    try:
        folder = str(_activity().getApplicationInfo().nativeLibraryDir)
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as fh:
            features = fh.read().split()
        names = (["libwhisperfast.so"] if "asimddp" in features and "asimdhp" in features else []) + ["libwhisperbin.so"]
        return next((p for p in (os.path.join(folder, n) for n in names) if os.path.isfile(p)), None)
    except Exception:
        log.exception("No se pudo localizar Whisper")
        return None


def find_npu() -> dict | None:
    """
    Whisper para la NPU Hexagon (Snapdragon 8 Gen 2 en adelante y parecidos). Aquí solo se mira si están las piezas;
    que funcione lo decide engine.check_npu(). Otras NPU (MediaTek, Exynos, Tensor) no tienen soporte en whisper.cpp.
    """
    if not IS_ANDROID:
        return None
    try:
        folder = str(_activity().getApplicationInfo().nativeLibraryDir)
        cli, probe = os.path.join(folder, "libwhispernpu.so"), os.path.join(folder, "libnpuprobe.so")
        driver = next((d for d in ("/vendor/lib64", "/system/vendor/lib64") if os.path.exists(d + "/libcdsprpc.so")), None)
        if driver is None or not (os.path.isfile(cli) and os.path.isfile(probe)):
            return None
        return {"cli": cli, "probe": probe, "env": {"LD_LIBRARY_PATH": f"{folder}:{driver}", "ADSP_LIBRARY_PATH": folder,
                                                    "GGML_HEXAGON_LIBHTP_DIR": folder}}
    except Exception:
        log.exception("No se pudo buscar la NPU")
        return None


def use_certifi() -> None:
    """Android no expone sus certificados a Python: sin esto fallan las carátulas y la descarga de Whisper."""
    if IS_ANDROID:
        try:
            import certifi

            os.environ.setdefault("SSL_CERT_FILE", certifi.where())
        except ImportError:
            log.warning("Falta certifi")


def request_permissions() -> None:
    """Android 13+: permiso para mostrar notificaciones (no hace falta ninguno para descargar a la carpeta propia)."""
    if not IS_ANDROID:
        return
    try:
        from android.permissions import request_permissions as request

        request(["android.permission.POST_NOTIFICATIONS"])
    except Exception:
        log.exception("No se pudieron pedir permisos")


def _text_from_intent(intent) -> str:
    try:
        if intent is None:
            return ""
        if intent.getFlags() & 0x00100000:  # FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY: reabierta desde «Recientes»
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
        Integer = autoclass("java.lang.Integer")  # evita que pyjnius elija otra sobrecarga de put()
        values = autoclass("android.content.ContentValues")()
        resolver = _activity().getContentResolver()
        mime = mimetypes.guess_type(path)[0] or ("audio/mp4" if kind == "music" else "video/mp4")
        if path.lower().endswith(".ts"):
            mime = "video/mp2t"
        music = kind == "music"
        collection = autoclass("android.provider.MediaStore$" + ("Audio" if music else "Video") + "$Media").EXTERNAL_CONTENT_URI
        values.put("_display_name", os.path.basename(path))
        values.put("mime_type", mime)
        values.put("relative_path", "Music/YTLoader" if music else "Movies/YTLoader")
        values.put("is_pending", Integer(1))
        uri = resolver.insert(collection, values)
        if uri is None:
            return False
        source = autoclass("java.io.FileInputStream")(path)
        target = resolver.openOutputStream(uri)
        autoclass("android.os.FileUtils").copy(source, target)
        source.close()
        target.close()
        values.clear()
        values.put("is_pending", Integer(0))
        resolver.update(uri, values, None, None)
        return True
    except Exception:
        log.exception("No se pudo publicar %s en MediaStore", path)
        return False

# -*- coding: utf-8 -*-
"""
Todo lo específico de Android vive aquí (pyjnius). Fuera de Android cada función hace algo inofensivo,
así que el resto del programa se puede probar en un ordenador.
⚠ Estas funciones NO se han podido probar en un dispositivo real (ver README).
"""
from __future__ import annotations

import itertools
import logging
import mimetypes
import os
import platform
import shutil
import sys
import time

log = logging.getLogger("ytloader.android")
LIST_LIMIT = 2 * 1024 * 1024
_codes = itertools.count(4200)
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


def _ffmpeg_libs(folder: str, links: str) -> str:
    """
    Carpeta con enlaces solo a las bibliotecas de ffmpeg. La carpeta completa de la app trae libcrypto y libssl, que
    tapan las del sistema (se llaman igual) y pueden impedir que un programa arranque. Si falla, la carpeta completa.
    """
    try:
        os.makedirs(links, exist_ok=True)
        for name in os.listdir(links):
            os.remove(os.path.join(links, name))  # al actualizar la app cambia la carpeta a la que apuntan
        for name in os.listdir(folder):
            if name.startswith(("libav", "libsw", "libshine", "libpostproc")):
                os.symlink(os.path.join(folder, name), os.path.join(links, name))
        return links
    except OSError:
        log.exception("No se pudieron enlazar las bibliotecas de ffmpeg")
        return folder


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
        libs = _ffmpeg_libs(folder, os.path.join(str(_activity().getFilesDir().getAbsolutePath()), "ffmpeg_libs"))
        old = [p for p in os.environ.get("LD_LIBRARY_PATH", "").split(":") if p and p not in (folder, libs)]
        os.environ["LD_LIBRARY_PATH"] = ":".join([libs] + old)  # libavcodec.so y compañía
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


def find_js() -> str | None:
    """QuickJS incluido en el APK (receta recipes/quickjs). Sin él, YouTube solo deja una vía y suele dar error 403."""
    if not IS_ANDROID:
        return os.environ.get("YTLOADER_QJS") or shutil.which("qjs")
    try:
        activity = _activity()
        os.environ.setdefault("TMPDIR", str(activity.getCacheDir().getAbsolutePath()))  # yt-dlp le pasa el código en un archivo
        path = os.path.join(str(activity.getApplicationInfo().nativeLibraryDir), "libqjsbin.so")
        return path if os.path.isfile(path) else None
    except Exception:
        log.exception("No se pudo localizar QuickJS")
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
            import functools
            import ssl

            import certifi

            os.environ.setdefault("SSL_CERT_FILE", certifi.where())
            # En algunos celulares OpenSSL no hace caso de SSL_CERT_FILE: se le indica el archivo también a urllib
            ssl._create_default_https_context = functools.partial(ssl.create_default_context, cafile=certifi.where())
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


def _from_intent(intent) -> str | bytes:
    """Texto compartido (enlaces) o el contenido de un archivo compartido o abierto (una lista .ytl)."""
    try:
        if intent is None:
            return ""
        if intent.getFlags() & 0x00100000:  # FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY: reabierta desde «Recientes»
            return ""
        action = str(intent.getAction() or "")
        if action == "android.intent.action.SEND":
            text = intent.getStringExtra("android.intent.extra.TEXT")
            if text:
                return str(text)
            stream = intent.getParcelableExtra("android.intent.extra.STREAM")
            return read_uri(stream, LIST_LIMIT) if stream is not None else ""
        if action == "android.intent.action.VIEW":
            uri = intent.getData()
            if uri is not None and str(uri.getScheme()) == "content":
                return read_uri(uri, LIST_LIMIT)
            return str(intent.getDataString() or "")
    except Exception:
        log.exception("No se pudo leer el intent")
    return ""


_SU = ("/system/bin/su", "/system/xbin/su", "/sbin/su", "/su/bin/su", "/data/adb/magisk", "/data/adb/ksu")


def components(folder: str) -> dict:
    """RAM, procesador y espacio. Lo que no se pueda leer queda como «?»."""
    ram = cpu = space = "?"
    try:
        with open("/proc/meminfo", encoding="ascii") as handle:
            kb = next(int(line.split()[1]) for line in handle if line.startswith("MemTotal:"))
        ram = f"{kb // 1024} MB"
    except (OSError, StopIteration, ValueError, IndexError):
        pass
    try:
        name = platform.machine()
        if IS_ANDROID:
            from jnius import autoclass

            build = autoclass("android.os.Build")
            sdk = autoclass("android.os.Build$VERSION").SDK_INT
            name = f"{build.SOC_MANUFACTURER} {build.SOC_MODEL}" if sdk >= 31 else str(build.HARDWARE)
        cpu = f"{name} ({os.cpu_count() or '?'} núcleos)"
    except Exception:
        logging.getLogger("ytloader.bridge").exception("No se pudo leer el procesador")
    try:
        usage = shutil.disk_usage(folder if os.path.isdir(folder) else ".")
        space = f"{usage.free // 1048576} MB libres de {usage.total // 1048576} MB"
    except OSError:
        pass
    return {"ram": ram, "cpu": cpu, "space": space}


def device_info() -> dict:
    """Datos para la terminal del registro. Para el root solo se mira si existe «su»: no se ejecuta ni se pide permiso."""
    rooted = bool(shutil.which("su")) or any(os.path.exists(path) for path in _SU)
    system = f"{platform.system()} {platform.release()}"
    if IS_ANDROID:
        try:
            from jnius import autoclass

            build = autoclass("android.os.Build$VERSION")
            system = f"Android {build.RELEASE} (API {build.SDK_INT})"
        except Exception:
            logging.getLogger("ytloader.bridge").exception("No se pudo leer la versión de Android")
            system = "Android"
    return {"root": "sí" if rooted else "no detectado", "system": system, "kernel": platform.release() or "?"}


APK_TYPE = "application/vnd.android.package-archive"


def download_update(url: str) -> tuple[int, str] | None:
    """Baja el APK con el gestor de descargas de Android. Bloquea: llamar desde un hilo. (id, ruta) o None."""
    if not IS_ANDROID:
        return None
    try:
        from jnius import autoclass

        activity, name = _activity(), url.rsplit("/", 1)[-1]
        Request = autoclass("android.app.DownloadManager$Request")
        manager = activity.getSystemService("download")
        path = os.path.join(activity.getExternalFilesDir("Download").getAbsolutePath(), name)
        if os.path.exists(path):
            os.remove(path)  # si no, Android la guardaría con otro nombre
        request = Request(autoclass("android.net.Uri").parse(url))
        request.setTitle(name)
        request.setMimeType(APK_TYPE)
        request.setNotificationVisibility(1)  # avance y «descargado» en las notificaciones
        request.setDestinationInExternalFilesDir(activity, "Download", name)
        ident = manager.enqueue(request)
        Query = autoclass("android.app.DownloadManager$Query")
        stuck, last, deadline = time.monotonic(), -1, time.monotonic() + 1800
        while time.monotonic() < deadline:
            query = Query()
            query.setFilterById([ident])
            cursor = manager.query(query)
            try:
                if not cursor.moveToFirst():
                    return None  # la quitaron desde la notificación
                status = cursor.getInt(cursor.getColumnIndex("status"))
                done = cursor.getLong(cursor.getColumnIndex("bytes_so_far"))
            finally:
                cursor.close()
            if status == 8:  # terminada
                return ident, path
            if status == 16:  # falló
                return None
            if done != last:
                stuck, last = time.monotonic(), done
            elif time.monotonic() - stuck > 120:
                break
            time.sleep(1)
        manager.remove([ident])
    except Exception:
        logging.getLogger("ytloader.bridge").exception("No se pudo bajar la actualización")
    return None


def install_update(ident: int) -> bool:
    """Abre el instalador de Android: es él quien pregunta si se quiere instalar."""
    try:
        from jnius import autoclass

        Intent = autoclass("android.content.Intent")
        uri = _activity().getSystemService("download").getUriForDownloadedFile(ident)
        intent = Intent(Intent.ACTION_VIEW)
        intent.setDataAndType(uri, APK_TYPE)
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK)
        _activity().startActivity(intent)
        return True
    except Exception:
        logging.getLogger("ytloader.bridge").exception("No se pudo abrir el instalador")
        return False


def open_url(url: str) -> None:
    """Abre un enlace con el navegador del celular."""
    try:
        if not IS_ANDROID:
            import webbrowser

            webbrowser.open(url)
            return
        from jnius import autoclass

        Intent, Uri = autoclass("android.content.Intent"), autoclass("android.net.Uri")
        _activity().startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
    except Exception:
        logging.getLogger("ytloader.bridge").exception("No se pudo abrir %s", url)


def get_shared() -> str | bytes:
    """Lo enviado con «Compartir → YTLoader» al abrir la app."""
    if not IS_ANDROID:
        return ""
    try:
        return _from_intent(_activity().getIntent())
    except Exception:
        return ""


def bind_new_intent(callback) -> None:
    """callback(texto o bytes) cuando llega un «Compartir» con la app ya abierta."""
    if not IS_ANDROID:
        return
    try:
        from android import activity

        activity.bind(on_new_intent=lambda intent: callback(_from_intent(intent)))
    except Exception:
        log.exception("No se pudo enlazar on_new_intent")


def read_uri(uri, limit: int) -> bytes:
    """Contenido de un archivo de otra app. Lee como mucho limit + 1 bytes: quien llama ve así que se pasa del tamaño."""
    from jnius import autoclass, cast

    uri = cast("android.net.Uri", uri)
    fd = _activity().getContentResolver().openFileDescriptor(uri, "r").detachFd()
    with os.fdopen(fd, "rb") as fh:
        return fh.read(limit + 1)


def _document(intent, handle, done) -> None:
    """Abre el selector de archivos de Android. done(resultado), o done(None) si se cancela o falla."""
    from android import activity

    code = next(_codes)

    def result(request, status, data):
        if request != code:
            return
        activity.unbind(on_activity_result=result)
        value = None
        try:
            if status == -1 and data is not None:  # RESULT_OK
                value = handle(data.getData())
        except Exception:
            log.exception("No se pudo usar el archivo elegido")
        done(value)

    activity.bind(on_activity_result=result)
    _activity().startActivityForResult(intent, code)


def pick_file(mime: str, limit: int, done) -> bool:
    """done(bytes | None). False = no se pudo abrir el selector."""
    if not IS_ANDROID:
        return False
    try:
        from jnius import autoclass

        intent = autoclass("android.content.Intent")("android.intent.action.OPEN_DOCUMENT")
        intent.addCategory("android.intent.category.OPENABLE")
        intent.setType(mime)
        _document(intent, lambda uri: read_uri(uri, limit), done)
        return True
    except Exception:
        log.exception("No se pudo abrir el selector")
        return False


def save_file(name: str, content: bytes, done) -> bool:
    """Pregunta dónde guardar y escribe. done(True | None)."""
    if not IS_ANDROID:
        return False

    def write(uri):
        fd = _activity().getContentResolver().openFileDescriptor(uri, "wt").detachFd()
        with os.fdopen(fd, "wb") as fh:
            fh.write(content)
        return True

    try:
        from jnius import autoclass

        intent = autoclass("android.content.Intent")("android.intent.action.CREATE_DOCUMENT")
        intent.addCategory("android.intent.category.OPENABLE")
        intent.setType("application/octet-stream")
        intent.putExtra("android.intent.extra.TITLE", name)
        _document(intent, write, done)
        return True
    except Exception:
        log.exception("No se pudo abrir el selector")
        return False


def _sdk() -> int:
    from jnius import autoclass

    return autoclass("android.os.Build$VERSION").SDK_INT


def default_music_name() -> str:
    """Dónde acaba la música si no se elige carpeta (ver publish_to_media_store)."""
    try:
        return "Música/YTLoader" if not IS_ANDROID or _sdk() >= 29 else "la carpeta de la app"
    except Exception:
        return "la carpeta de la app"


def default_video_name() -> str:
    """Lo mismo que default_music_name, para los videos."""
    try:
        return "Películas/YTLoader" if not IS_ANDROID or _sdk() >= 29 else "la carpeta de la app"
    except Exception:
        return "la carpeta de la app"


def needs_public_copy() -> bool:
    """Android 10+: lo descargado queda dentro de la app y hay que copiarlo fuera para que se vea."""
    try:
        return IS_ANDROID and _sdk() >= 29
    except Exception:
        return False


def tree_name(authority: str, ident: str) -> str:
    """Nombre legible de una carpeta elegida: «primary:Music/Rock» -> «Music/Rock»."""
    volume, colon, path = ident.partition(":")
    if authority != "com.android.externalstorage.documents" or not colon:
        return "carpeta elegida"
    place = "" if volume == "primary" else "Tarjeta SD"
    return "/".join(x for x in (place, path) if x) or "Memoria interna"


def pick_folder(done) -> bool:
    """done({"uri", "name"} | None). El permiso sobre esa carpeta se conserva al cerrar la app. False = no se pudo abrir."""
    if not IS_ANDROID:
        return False

    def keep(uri):
        from jnius import autoclass

        _activity().getContentResolver().takePersistableUriPermission(uri, 3)  # leer y escribir
        ident = str(autoclass("android.provider.DocumentsContract").getTreeDocumentId(uri))
        return {"uri": str(uri.toString()), "name": tree_name(str(uri.getAuthority()), ident)}

    try:
        from jnius import autoclass

        _document(autoclass("android.content.Intent")("android.intent.action.OPEN_DOCUMENT_TREE"), keep, done)
        return True
    except Exception:
        log.exception("No se pudo abrir el selector de carpetas")
        return False


def copy_to_folder(path: str, tree: str) -> str:
    """Copia el archivo a la carpeta elegida con pick_folder. Devuelve la dirección de la copia ("" si no se pudo). Si ya hay uno con ese nombre, Android le pone «(1)»."""
    if not IS_ANDROID or not os.path.isfile(path):
        return ""
    try:
        from jnius import autoclass

        Contract = autoclass("android.provider.DocumentsContract")
        resolver = _activity().getContentResolver()
        uri = autoclass("android.net.Uri").parse(tree)
        folder = Contract.buildDocumentUriUsingTree(uri, Contract.getTreeDocumentId(uri))
        extension = os.path.splitext(path)[1][1:].lower()
        # El tipo que Android asocia a la extensión: con otro, añadiría una segunda extensión al nombre.
        mime = autoclass("android.webkit.MimeTypeMap").getSingleton().getMimeTypeFromExtension(extension)
        target = Contract.createDocument(resolver, folder, str(mime or "application/octet-stream"), os.path.basename(path))
        if target is None:
            return ""
        try:
            fd = resolver.openFileDescriptor(target, "w").detachFd()
            with open(path, "rb") as source, os.fdopen(fd, "wb") as out:
                shutil.copyfileobj(source, out, 1024 * 1024)
        except Exception:
            Contract.deleteDocument(resolver, target)  # la copia a medias que se acaba de crear
            raise
        return str(target.toString())
    except Exception:
        log.exception("No se pudo copiar %s a la carpeta elegida", path)
        return ""


def replace_copy(copy: str, path: str) -> bool:
    """Vuelve a escribir una copia que hizo esta app (p. ej. tras quitarle la letra)."""
    if not IS_ANDROID:
        return False
    try:
        from jnius import autoclass

        resolver = _activity().getContentResolver()
        fd = resolver.openFileDescriptor(autoclass("android.net.Uri").parse(copy), "wt").detachFd()
        with open(path, "rb") as source, os.fdopen(fd, "wb") as out:
            shutil.copyfileobj(source, out, 1024 * 1024)
        return True
    except Exception:
        log.exception("No se pudo actualizar la copia %s", copy)
        return False


def delete_copy(copy: str) -> bool:
    """Borra una copia suelta que hizo esta app en la carpeta elegida (el .lrc)."""
    if not IS_ANDROID:
        return False
    try:
        from jnius import autoclass

        uri = autoclass("android.net.Uri").parse(copy)
        return bool(autoclass("android.provider.DocumentsContract").deleteDocument(_activity().getContentResolver(), uri))
    except Exception:
        log.exception("No se pudo borrar %s", copy)
        return False


def set_launcher_icon(ident: str, idents: list[str]) -> bool:
    """Icono del menú de apps: activa el alias de esa plantilla y apaga los demás (los crea logo_hook.py)."""
    if not IS_ANDROID:
        return False
    try:
        from jnius import autoclass

        activity = _activity()
        package, manager = str(activity.getPackageName()), activity.getPackageManager()
        Component = autoclass("android.content.ComponentName")
        for item in [ident] + [i for i in idents if i != ident]:  # primero se enciende el nuevo: nunca queda sin icono
            component = Component(package, f"{package}.Logo_{item.replace('-', '_')}")
            state = 1 if item == ident else 2  # ENABLED / DISABLED
            if manager.getComponentEnabledSetting(component) != state:
                manager.setComponentEnabledSetting(component, state, 1)  # DONT_KILL_APP
        return True
    except Exception:
        log.exception("No se pudo cambiar el icono")
        return False


def _shortcuts():
    from jnius import autoclass, cast

    if autoclass("android.os.Build$VERSION").SDK_INT < 26:
        return None
    manager = cast("android.content.pm.ShortcutManager", _activity().getSystemService("shortcut"))
    return manager if manager is not None and manager.isRequestPinShortcutSupported() else None


def can_pin() -> bool:
    if not IS_ANDROID:
        return False
    try:
        return _shortcuts() is not None
    except Exception:
        log.exception("No se pudo consultar los accesos directos")
        return False


def pin_shortcut(png: str) -> bool:
    """Acceso directo en la pantalla de inicio con CUALQUIER logo (Android 8+). El sistema pide confirmación."""
    try:
        from jnius import autoclass, cast

        activity = _activity()
        label = cast("java.lang.CharSequence", autoclass("java.lang.String")("YTLoader"))
        icon = autoclass("android.graphics.drawable.Icon").createWithBitmap(
            autoclass("android.graphics.BitmapFactory").decodeFile(png))
        intent = autoclass("android.content.Intent")("android.intent.action.MAIN")
        intent.setClassName(str(activity.getPackageName()), "org.kivy.android.PythonActivity")
        info = autoclass("android.content.pm.ShortcutInfo$Builder")(activity, f"logo-{int(time.time())}") \
            .setShortLabel(label).setIcon(icon).setIntent(intent).build()
        return bool(_shortcuts().requestPinShortcut(info, None))
    except Exception:
        log.exception("No se pudo crear el acceso directo")
        return False


def notify(title: str, text: str) -> bool:
    """Notificación de Android; al tocarla se abre la app."""
    if not IS_ANDROID:
        return False
    try:
        from jnius import autoclass, cast

        activity = _activity()
        chars = lambda value: cast("java.lang.CharSequence", autoclass("java.lang.String")(value))
        manager = cast("android.app.NotificationManager", activity.getSystemService("notification"))
        Builder = autoclass("android.app.Notification$Builder")
        if _sdk() >= 26:
            manager.createNotificationChannel(autoclass("android.app.NotificationChannel")("descargas", chars("Descargas"), 3))
            builder = Builder(activity, "descargas")
        else:
            builder = Builder(activity)
        intent = autoclass("android.content.Intent")("android.intent.action.MAIN")
        intent.setClassName(str(activity.getPackageName()), "org.kivy.android.PythonActivity")
        opener = autoclass("android.app.PendingIntent").getActivity(activity, 0, intent, 0x0C000000)  # UPDATE_CURRENT | IMMUTABLE
        builder.setSmallIcon(autoclass("android.R$drawable").stat_sys_download_done)
        builder.setContentTitle(chars(title))
        builder.setContentText(chars(text))
        builder.setContentIntent(opener)
        builder.setAutoCancel(True)
        manager.notify(1, builder.build())
        return True
    except Exception:
        log.exception("No se pudo mostrar la notificación")
        return False


_progress_class = None


def prepare_progress() -> None:
    """Llamar desde el hilo principal: Android no encuentra las clases de la app desde los demás."""
    global _progress_class
    if IS_ANDROID:
        try:
            from jnius import autoclass

            _progress_class = autoclass("org.ytloader.Descargando")
        except Exception:
            log.exception("Sin notificación de avance")


def show_progress(title: str, text: str, percent: float | None) -> str:
    """Notificación con barra, que además mantiene viva la descarga con la app cerrada. Devuelve el botón tocado o ''."""
    if _progress_class is None:
        return ""
    try:
        _progress_class.mostrar(_activity().getApplicationContext(), title, text, -1 if percent is None else int(percent))
        return str(_progress_class.tocado() or "")
    except Exception:
        log.exception("No se pudo mostrar el avance")
        return ""


def hide_progress() -> None:
    if _progress_class is not None:
        try:
            _progress_class.quitar()
        except Exception:
            log.exception("No se pudo quitar el avance")


def move_to_background() -> bool:
    """Envía la app al fondo (como pulsar Inicio). La notificación de avance la mantiene viva mientras descarga."""
    if not IS_ANDROID:
        return False
    try:
        return bool(_activity().moveTaskToBack(True))
    except Exception:
        return False


def publish_to_media_store(path: str, kind: str) -> str:
    """
    Copia el archivo a Música/YTLoader o Películas/YTLoader (visible para reproductores y galería). Android 10+.
    El original se conserva en la carpeta de la app (así nunca se pierde nada si algo falla).
    """
    if not IS_ANDROID or not os.path.isfile(path):
        return ""
    try:
        from jnius import autoclass

        sdk = autoclass("android.os.Build$VERSION").SDK_INT
        if sdk < 29:
            return ""
        Integer = autoclass("java.lang.Integer")  # evita que pyjnius elija otra sobrecarga de put()
        values = autoclass("android.content.ContentValues")()
        resolver = _activity().getContentResolver()
        mime = mimetypes.guess_type(path)[0] or ("audio/mp4" if kind == "music" else "video/mp4")
        if path.lower().endswith(".mkv"):
            mime = "video/x-matroska"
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
            return ""
        source = autoclass("java.io.FileInputStream")(path)
        target = resolver.openOutputStream(uri)
        autoclass("android.os.FileUtils").copy(source, target)
        source.close()
        target.close()
        values.clear()
        values.put("is_pending", Integer(0))
        resolver.update(uri, values, None, None)
        return str(uri.toString())
    except Exception:
        log.exception("No se pudo publicar %s en MediaStore", path)
        return ""

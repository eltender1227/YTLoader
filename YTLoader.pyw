# -*- coding: utf-8 -*-
"""
YTLoader: Fast, Portable & Seamless Downloader (Música y Video)
===============================================================
Requisitos en la MISMA carpeta que este archivo:
    - yt-dlp.exe               (obligatorio)
    - ffmpeg.exe / ffprobe.exe (necesarios para convertir formatos)
Opcional:
    - Pillow (miniaturas de los enlaces + banner de inicio)
    - banner.png / icon.ico / icon.png

Novedades de esta versión:
    - Panel unificado: cada enlace aparece en UNA sola tabla con miniatura,
      título, sitio, duración, tamaño aproximado, formato, destino y estado.
    - Soporte de TikTok (videos, enlaces cortos vm./vt. y perfiles) y de
      cualquier sitio que yt-dlp entienda.
    - El registro (log) vuelve como ventana aparte: Ver → Mostrar registro.
    - Archivo → Actualizar yt-dlp (TikTok cambia a menudo y necesita versiones recientes).
    - Plataformas: YouTube, TikTok, Facebook, Instagram, X/Twitter, Reddit, Twitch,
      SoundCloud, Vimeo, Dailymotion y Bilibili (listas, colecciones y canales incluidos).
    - Archivo → Sesión / cookies: usa tu propia sesión del navegador (o cookies.txt) para
      contenido que exige iniciar sesión (Instagram, Facebook, X, historias...).
    - Transmisiones en vivo: se marcan con 🔴 y se graban hasta que pulses Detener.
    - Navegador integrado opcional (pip install tkinterweb) para explorar y capturar enlaces.
    - YouTube necesita deno.exe junto a yt-dlp.exe (se avisa en el registro si falta).
    - Música: la miniatura del video se incrusta como carátula (cuadrada) + título/artista,
      pensado para reproductores como el iPod.
    - Progreso real: porcentaje global, tamaño, velocidad y ETA (indeterminado si no se conocen los tamaños).
    - Pausar / Reanudar (yt-dlp continúa desde el .part) y «Cancelar y borrar parciales».
    - Cerrar con descargas: segundo plano (bandeja con pystray, o minimizada) · cancelar y cerrar · cancelar y borrar.
    - Directos (.part → archivo validado con ffprobe) y diálogos estilo Windows XP al terminar.
    - Sonidos opcionales (carpeta «sounds»; Ver → Sonidos).
    - Ver → Tema: modo claro / oscuro (Ctrl+D). Ver → Estilo de interfaz: Clásico o JDownloader 2
      (paquetes expandibles con tamaño, velocidad, ETA, descargado y progreso).
    - Playlists como carpetas: se abren con doble clic, se desmarcan canciones, se mueven
      entre carpetas o se sacan a la lista; también se pueden crear carpetas a mano.

Estructura del código:
    1. Rutas, constantes y utilidades de arranque
    2. Pantalla de inicio, utilidades de archivos y formato
    3. Lectura de datos del enlace (metadatos + miniatura)
    4. Constructor de comandos y motor de descarga (hilo)
    5. Interfaz: ventana de registro, tabla unificada, diálogos
    6. Aplicación principal
    7. Punto de entrada con captura global de errores
"""
from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import faulthandler
import io
import itertools
import json
import locale
import os
import queue
import random
import re
import math
import shutil
import subprocess
import sys
import base64
import tempfile
import threading
import time
import traceback
import urllib.request
import webbrowser
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

# ============================================================================
# 1. RUTAS, CONSTANTES Y UTILIDADES DE ARRANQUE
# ============================================================================
NONBRE_DEL_CHUNCHE = "YTLoader: Fast, Portable & Seamless Downloader"
APP_VERSION = "1.4.1"              # ← sube este número en cada versión nueva
GITHUB_REPO = "eltender1227/YTLoader"   # usuario/repositorio de GitHub


def _resolve_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


LA_KASITA = _resolve_app_dir()
# El instalador deja «sin_ia.txt» si se desmarca el chat con IA: el compañero se queda solo con los consejos
KON_SEREBRITO = not (LA_KASITA / "sin_ia.txt").exists()
# Igual para los subtítulos con IA (Whisper)
KON_OREGOTAS = not (LA_KASITA / "sin_subs_ia.txt").exists()


def limpiar_temporales_viejos() -> int:
    """Borra las carpetas _MEI… que dejan en Temp los .exe de PyInstaller (YTLoader de un solo archivo, yt-dlp)
    cuando se cierran mal. Solo las que tienen más de 10 minutos y que nadie usa: antes de borrar, cada una
    se renombra, y Windows no deja renombrar una carpeta con archivos abiertos (así no se rompe un YTLoader o
    un yt-dlp que esté funcionando). Devuelve cuántas borró."""
    import shutil, tempfile, time as _t
    propia = os.path.normcase(os.path.abspath(getattr(sys, "_MEIPASS", ""))) if hasattr(sys, "_MEIPASS") else ""
    borradas = 0
    try:
        entradas = list(os.scandir(tempfile.gettempdir()))
    except OSError:
        return 0
    for e in entradas:
        try:
            if not (e.name.startswith("_MEI") and e.is_dir(follow_symlinks=False)):
                continue
            if os.path.normcase(os.path.abspath(e.path)) == propia or _t.time() - e.stat().st_mtime < 600:
                continue
            if not os.path.isfile(os.path.join(e.path, "base_library.zip")):   # solo carpetas de PyInstaller
                continue
            aparte = e.path + "_ytl_borrar"
            os.rename(e.path, aparte)          # falla si algún programa la está usando
        except OSError:
            continue
        shutil.rmtree(aparte, ignore_errors=True)
        borradas += 1
    return borradas
ES_BENTANITAS = sys.platform == "win32"
EXE = ".exe" if ES_BENTANITAS else ""  # sufijo de los ejecutables (en Linux/macOS no llevan extensión)


def _buscar_ytdlp() -> Path:
    """yt-dlp junto al programa; en Linux/macOS, si no está, el que haya instalado en el sistema (PATH)."""
    local = LA_KASITA / f"yt-dlp{EXE}"
    if local.is_file() or ES_BENTANITAS:
        return local
    return Path(shutil.which("yt-dlp") or local)


EL_CHALAM = _buscar_ytdlp()
EL_TIRADERO_DE_VASURA = LA_KASITA / "temp"
KIND_DIRS = {"music": EL_TIRADERO_DE_VASURA / "Musica", "video": EL_TIRADERO_DE_VASURA / "Videos"}
EL_MURO_DE_LOZ_LAMENTOZ = LA_KASITA / "error_log.txt"
LA_LIVRETITA = LA_KASITA / "config.json"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _parse_version(text: str) -> tuple:
    """'v1.2.3' -> (1, 2, 3). Ignora texto no numérico."""
    nums = re.findall(r"\d+", str(text).split("-")[0])      # «v1.3.6-linux32» → 1.3.6 (sin el 32)
    return tuple(int(n) for n in nums) if nums else (0,)


def _sufijo_release() -> str:
    """Cada sistema tiene su release: vX (Windows), vX-linux, vX-linux32 y vX-macos."""
    if ES_BENTANITAS:
        return ""
    if sys.platform == "darwin":
        return "-macos"
    return "-linux" if sys.maxsize > 2 ** 32 else "-linux32"


def elegir_release(releases: list, sufijo: str) -> dict:
    """La de mayor versión para este sistema (no vale la marcada «Latest»: puede ser la de otro)."""
    patron = re.compile(r"v?\d+(\.\d+)*" + re.escape(sufijo))
    mias = [r for r in releases if not r.get("draft") and patron.fullmatch(str(r.get("tag_name") or ""))]
    if not mias:
        raise RuntimeError("No hay ninguna versión publicada para este sistema.")
    return max(mias, key=lambda r: _parse_version(r["tag_name"]))


def fetch_latest_release(repo: str = GITHUB_REPO, timeout: float = 10.0) -> dict:
    """Consulta la última release publicada en GitHub. Lanza excepción si falla."""
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases" + ("?per_page=40" if repo == GITHUB_REPO else "/latest"),
        headers={"Accept": "application/vnd.github+json", "User-Agent": "YTLoader-updater"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if repo == GITHUB_REPO:
        data = elegir_release(data, _sufijo_release())
    tag = str(data.get("tag_name") or "")
    asset_url, asset_name, asset_sha = "", "", ""
    # Solo Windows se actualiza solo (instalador .exe); en Linux se abre la página de la release
    exes = [a for a in data.get("assets", []) if str(a.get("name", "")).lower().endswith(".exe")] if ES_BENTANITAS else []
    # Primero los instaladores y, entre ellos, el de la misma arquitectura que este programa (x64 / x86)
    # El instalador de 32 bits se llama «x32» desde la 1.1.1 (antes «x86»)
    arch, other = (("x64",), ("x86", "x32")) if sys.maxsize > 2 ** 32 else (("x32", "x86"), ("x64",))
    exes.sort(key=lambda a: (0 if any(k in a["name"].lower() for k in ("setup", "install")) else 1,
                             0 if any(k in a["name"].lower() for k in arch)
                             else 1 if not any(k in a["name"].lower() for k in other) else 2))
    if exes:
        asset_url = exes[0].get("browser_download_url", "")
        asset_name = exes[0].get("name", "")
        digest = str(exes[0].get("digest") or "")
        if digest.lower().startswith("sha256:"):
            asset_sha = digest.split(":", 1)[1].lower()
    return {"tag": tag, "version": _parse_version(tag), "notes": str(data.get("body") or "").strip(),
            "page": data.get("html_url", f"https://github.com/{repo}/releases"),
            "asset_url": asset_url, "asset_name": asset_name, "sha256": asset_sha}


def write_crash_log(text: str) -> None:
    """Guarda errores en un archivo (un .pyw no tiene consola)."""
    try:
        with EL_MURO_DE_LOZ_LAMENTOZ.open("a", encoding="utf-8") as fh:
            fh.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} =====\n{text}\n")
    except Exception:
        pass


_INFORMADO: list = []      # el informador se abre una sola vez por sesión, para no llenar la pantalla de ventanas
_CAIDA: list = []          # el archivo donde Python apunta una caída de golpe (debe seguir abierto)


def abrir_informador(texto: str) -> bool:
    """Abre «YTLOADER MEMORYDUMP INFORMER», un programa aparte que enseña qué falló."""
    if _INFORMADO:
        return True
    try:
        exe = LA_KASITA / "YTLOADER MEMORYDUMP INFORMER.exe"
        script = LA_KASITA / "memorydump_informer.pyw"
        if getattr(sys, "frozen", False):
            if not exe.is_file():
                return False
            orden = [str(exe)]
        elif script.is_file():
            orden = [sys.executable, str(script)]
        else:
            return False
        informe = LA_KASITA / "memorydump.txt"
        sistema = f"{sys.platform} · Python {sys.version.split()[0]}"
        informe.write_text(f"YTLoader {APP_VERSION} · {sistema}\n{datetime.now():%Y-%m-%d %H:%M:%S}\n\n{texto}",
                           encoding="utf-8")
        subprocess.Popen([*orden, str(informe)])
        _INFORMADO.append(True)
        return True
    except Exception:
        return False


def vigilar_caidas() -> None:
    """Los errores que nadie atrapa abren el informador. Una caída de golpe (sin tiempo de avisar) la apunta
    faulthandler y se enseña al volver a abrir."""
    def en_hilo(args) -> None:
        texto = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        write_crash_log(texto)
        abrir_informador(texto)

    threading.excepthook = en_hilo
    try:
        duro = LA_KASITA / "caida.txt"
        anterior = duro.read_text(encoding="utf-8", errors="replace").strip() if duro.is_file() else ""
        if anterior:
            write_crash_log(anterior)
            abrir_informador("La vez anterior YTLoader se cerró de golpe:\n\n" + anterior)
        _CAIDA[:] = [duro.open("w", encoding="utf-8")]
        faulthandler.enable(file=_CAIDA[0])
    except Exception:
        pass               # otra ventana de YTLoader tiene el archivo, o la carpeta no deja escribir


def fatal_error(message: str) -> None:
    """Muestra un error grave sin depender de Tkinter."""
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, message, NONBRE_DEL_CHUNCHE, 0x10)
    except Exception:
        try:
            print(message)
        except Exception:
            pass


try:
    import tkinter as tk
    from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
    from tkinter import font as tkfont
except Exception:  # Tkinter ausente o roto
    write_crash_log(traceback.format_exc())
    fatal_error("No se pudo cargar Tkinter. Reinstala Python marcando la opción 'tcl/tk'.")
    sys.exit(1)

# Pillow es opcional: sin él no hay miniaturas ni banner, pero todo lo demás funciona.
try:
    from PIL import Image, ImageTk

    PIL_OK = True
except Exception:
    Image = ImageTk = None
    PIL_OK = False

# Métricas reales de E/S del disco (opcional; nunca se simulan si falta psutil).
try:
    import psutil
    PSUTIL_OK = True
except Exception:
    psutil = None
    PSUTIL_OK = False

# Letra de las canciones (ytl_mds/letras.py, solo biblioteca estándar + mutagen). Sin él, todo lo demás funciona.
try:
    if str(LA_KASITA) not in sys.path:
        sys.path.insert(0, str(LA_KASITA))
    from ytl_mds import letras
except Exception:
    letras = None
try:
    from ytl_mds import halflife, portada, rapido, terminal
except Exception:
    halflife = portada = rapido = terminal = None

# Motor ytl-mds (opcional): carpeta ytl_mds/ junto a este archivo y yt-dlp instalado como biblioteca.
# Si falta, YTLoader sigue funcionando con el motor clásico (yt-dlp.exe).
try:
    if str(LA_KASITA) not in sys.path:
        sys.path.insert(0, str(LA_KASITA))
    from ytl_mds import MotorYTL, EstadoDescarga as MdsEstado
    from ytl_mds.bloqueo import motivo_bloqueo
    from ytl_mds.control import ControlTarea as MdsControl
    from ytl_mds.descargadores import Cancelada as MdsCancelada
    from ytl_mds.motor import Bloqueada as MdsBloqueada, _importar_yt_dlp as mds_importar_yt_dlp
    MDS_OK, MDS_ERROR = True, ""
except Exception as _exc:
    MDS_OK, MDS_ERROR = False, f"{type(_exc).__name__}: {_exc}"

    def motivo_bloqueo(url, info=None):  # sin ytl_mds no hay lista que consultar
        return None

# ----------------------------------------------------------------------------
# Formatos y calidades
# ----------------------------------------------------------------------------
AUDIO_NATIVE = {
    "mp3": "mp3", "wav": "wav", "flac": "flac", "m4a": "m4a", "aac": "aac",
    "ogg": "vorbis", "opus": "opus", "alac": "alac",
    "original": "best",
}
EXTRA_AUDIO = {
    "aiff": (".aiff", ["-vn", "-c:a", "pcm_s16be"]),
    "wma": (".wma", ["-vn", "-c:a", "wmav2", "-b:a", "192k"]),
}
SAVORES_DE_RUIDO = tuple(AUDIO_NATIVE) + tuple(EXTRA_AUDIO)

VIDEO_NATIVE = ("mp4", "mkv", "mov", "webm", "avi", "flv")
EXTRA_VIDEO = {
    "m4v": (".m4v", ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-b:a", "192k", "-f", "ipod"]),
    "wmv": (".wmv", ["-c:v", "wmv2", "-q:v", "3", "-pix_fmt", "yuv420p",
                     "-c:a", "wmav2", "-b:a", "192k"]),
    "mpg": (".mpg", ["-c:v", "mpeg2video", "-q:v", "3", "-pix_fmt", "yuv420p",
                     "-c:a", "mp2", "-b:a", "192k"]),
    "ts": (".ts", ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "192k", "-f", "mpegts"]),
}
SAVORES_DE_PELIKULA = VIDEO_NATIVE + tuple(EXTRA_VIDEO) + ("original",)

# Formatos de audio donde yt-dlp sabe incrustar la miniatura como carátula.
COVER_FORMATS = ("mp3", "m4a", "flac", "opus", "vorbis", "alac")
# Recorta la miniatura a cuadrado al convertirla a JPG (si esta opción no aplica, queda sin recortar).
COVER_PPA = "ThumbnailsConvertor+ffmpeg_o:-vf crop=\"'min(iw,ih)':'min(iw,ih)'\""
MAX_FOLDER_ITEMS = 1000  # máximo de elementos que se cargan al abrir una playlist como carpeta

KE_TAN_VONITO_SUENA = {"Máxima": "0", "320 kbps": "320K", "192 kbps": "192K", "128 kbps": "128K"}
KE_TAN_VONITO_SE_BE = {"Mejor disponible": 0, "8K experimental": 4320, "4K experimental": 2160, "2K (1440p)": 1440,
                   "1080p": 1080, "720p": 720, "480p": 480, "360p": 360}
QUALITY_4K = "4K experimental"  # 2160p: VP9/AV1 en YouTube (no hay H.264 a esa resolución)

STATUS_PENDING = "⏳ Pendiente"
STATUS_RUNNING = "⬇ Descargando"
STATUS_OK = "✅ Completado"
STATUS_ERROR = "❌ Error"
STATUS_CANCELLED = "⏹ Cancelado"
STATUS_PAUSED = "⏸ Pausado"

URL_RE = re.compile(r"https?://[^\s,;]+")
PROGRESS_RE = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")
MAX_LOG_LINES = 4000
THUMB_SIZE = (96, 54)
LA_LETRITA = {"activa": True}        # buscar la letra al bajar música (Ver → 📝 Letra de las canciones)
# Lo que yt-dlp sabe de cada canción, para buscar su letra
INFO_LETRA = "after_move:%(.{filepath,id,extractor_key,track,artist,uploader,channel,title,duration})j"



@dataclass(eq=False)
class Job:
    uid: int
    url: str
    kind: str  # "music" | "video"
    fmt: str
    quality: str
    dest: str = ""  # "" = carpeta temporal; si no, ruta de la carpeta elegida
    status: str = STATUS_PENDING
    removed: bool = False
    playlist: bool = False
    live: bool = False  # transmisión en vivo (se detecta al leer el enlace)
    pct: float = 0.0
    # Datos leídos del enlace
    meta_state: str = "loading"  # loading | ok | fail
    title: str = ""
    music_title: str = ""
    site: str = ""
    duration: float = 0.0
    count: int = 0
    size_music: int = 0
    sizes_video: dict = field(default_factory=dict)
    # Carátula y carpetas de playlist
    cover: bool = True  # incrustar la miniatura como carátula (solo música)
    subtitles: bool = False  # descargar subtítulos (solo video)
    sub_langs: str = "es,en.*"
    sub_format: str = "srt"  # srt | vtt
    sub_mode: str = "external"  # external | embed | burn
    audio_multistreams: bool = False  # descargar todas las pistas de audio (multiaudio en video)
    audio_langs: str = "all"  # idiomas de audio a conservar
    available_subs: list = field(default_factory=list)  # subtítulos detectados en el enlace
    include: bool = True  # dentro de una carpeta: ¿se descarga?
    folder: object = field(default=None, repr=False)  # Folder al que pertenece (None = fila suelta)
    # Estadísticas de la descarga en curso (se leen de la salida de yt-dlp)
    speed: float = 0.0  # bytes/s
    eta: float = 0.0  # segundos
    loaded: float = 0.0  # bytes descargados
    total: float = 0.0  # bytes totales de la descarga actual
    base_bytes: float = 0.0  # bytes de las corrientes ya terminadas (video + audio van por separado)
    # Seguimiento de archivos, directos y errores
    artifacts: list = field(default_factory=list)  # rutas que ESTA tarea escribe (se pueden borrar al cancelar)
    preexisting: list = field(default_factory=list)  # rutas que ya existían: NUNCA se borran
    rec_seconds: float = 0.0  # directo: tiempo grabado
    rec_started: float = 0.0
    validated: bool = False  # el archivo final se comprobó (ffprobe) y está completo
    error_text: str = ""
    blocked: str = ""  # motivo si ytl-mds rechazó el enlace (contenido para adultos)
    lyrics: list = field(default_factory=list)  # una ficha por canción: {path, source, text, lrc, notes}
    covers: list = field(default_factory=list)  # canciones terminadas que llevan carátula dentro
    quick: bool = False  # solo se leyó título y miniatura: el resto se lee al descargar
    file_title: str = ""  # el título con el que se llamará el archivo (lectura rápida)


@dataclass(eq=False, repr=False)
class Folder:
    """Carpeta de playlist: agrupa canciones/videos y se descarga en una subcarpeta con su nombre."""

    fid: int
    name: str
    kind: str
    fmt: str
    quality: str
    dest: str = ""
    cover: bool = True
    site: str = ""
    source_url: str = ""
    children: list = field(default_factory=list)  # list[Job]
    subtitles: bool = False
    sub_langs: str = "es,en.*"
    sub_format: str = "srt"
    sub_mode: str = "external"
    audio_multistreams: bool = False
    audio_langs: str = "all"


# ============================================================================
# 2. PANTALLA DE INICIO, UTILIDADES DE ARCHIVOS Y FORMATO
# ============================================================================
def is_tiktok_url(url: str) -> bool:
    return "tiktok.com" in url.lower()


# Plataformas soportadas: clave -> (nombre mostrado, dominios)
PLATFORMS = {
    "youtube": ("YouTube", ("youtube.com", "youtu.be", "youtube-nocookie.com")),
    "tiktok": ("TikTok", ("tiktok.com",)),
    "facebook": ("Facebook", ("facebook.com", "fb.watch", "fb.com")),
    "instagram": ("Instagram", ("instagram.com", "instagr.am")),
    "twitter": ("X / Twitter", ("twitter.com", "x.com")),
    "reddit": ("Reddit", ("reddit.com", "redd.it")),
    "twitch": ("Twitch", ("twitch.tv",)),
    "soundcloud": ("SoundCloud", ("soundcloud.com", "snd.sc")),
    "vimeo": ("Vimeo", ("vimeo.com",)),
    "dailymotion": ("Dailymotion", ("dailymotion.com", "dai.ly")),
    "bilibili": ("Bilibili", ("bilibili.com", "b23.tv", "bilibili.tv")),
}
BROWSERS = ("firefox", "chrome", "edge", "brave", "opera", "vivaldi", "chromium")
LAS_GAYETITAS: dict = {"mode": "none", "browser": "firefox", "file": ""}
# Argumentos extra solo para YouTube. Está VACÍO a propósito: forzar el cliente «web_safari»
# provocaba «Requested format is not available» en muchos videos.
YOUTUBE_ARGS: list[str] = []


def set_cookies(cfg) -> None:
    """Carga la configuración de sesión (validando lo que venga del config.json)."""
    LAS_GAYETITAS.update({"mode": "none", "browser": "firefox", "file": ""})
    if isinstance(cfg, dict):
        if cfg.get("mode") in ("none", "browser", "file"):
            LAS_GAYETITAS["mode"] = cfg["mode"]
        if cfg.get("browser") in BROWSERS:
            LAS_GAYETITAS["browser"] = cfg["browser"]
        if isinstance(cfg.get("file"), str):
            LAS_GAYETITAS["file"] = cfg["file"]


def cookie_args() -> list[str]:
    """Argumentos de yt-dlp para usar TU sesión (navegador o cookies.txt), si la configuraste."""
    if LAS_GAYETITAS.get("mode") == "browser" and LAS_GAYETITAS.get("browser") in BROWSERS:
        return ["--cookies-from-browser", str(LAS_GAYETITAS["browser"])]
    if LAS_GAYETITAS.get("mode") == "file":
        path = str(LAS_GAYETITAS.get("file") or "")
        if path and Path(path).is_file():
            return ["--cookies", path]
    return []


ES_DE_LOZ_GRANDOTEZ = sys.maxsize > 2 ** 32
# yt-dlp ≥ 2025.11 necesita un runtime de JavaScript para YouTube. deno solo existe en 64 bits,
# así que la versión de 32 bits usa node.exe (node 22 es la última rama con build x86) o bun si lo hay.
JS_RUNTIMES = ("deno", "node", "bun") if ES_DE_LOZ_GRANDOTEZ else ("node", "bun", "deno")


def js_runtime() -> tuple[str, str]:
    """(nombre, ruta) del primer runtime de JavaScript encontrado: junto al programa o en el PATH."""
    for name in JS_RUNTIMES:
        local = LA_KASITA / f"{name}{EXE}"
        if local.is_file():
            return name, str(local)
    for name in JS_RUNTIMES:
        found = shutil.which(name)
        if found:
            return name, found
    return "", ""


def deno_found() -> bool:
    """¿Hay algún runtime de JavaScript (deno, node o bun) para YouTube?"""
    return bool(js_runtime()[0])


def js_runtime_args() -> list[str]:
    """yt-dlp solo activa deno por defecto: node/bun (y deno fuera del PATH) se indican con su ruta."""
    name, path = js_runtime()
    return ["--js-runtimes", f"{name}:{path}"] if name else []


def _export_js_runtime() -> None:
    """El motor ytl-mds (yt-dlp como biblioteca) lee el runtime de esta variable de entorno."""
    name, path = js_runtime()
    if name:
        os.environ["YTL_JS_RUNTIME"] = f"{name}:{path}"


JS_MISSING_MSG = (f"YouTube necesita deno{EXE} (64 bits) o node{EXE} (32 bits) "
                  f"en la misma carpeta que yt-dlp{EXE}" + ("." if ES_BENTANITAS else " (o instalado en el sistema)."))


def _host(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
    except ValueError:
        return ""
    return host.rsplit("@", 1)[-1].split(":")[0]


def platform_key(url: str) -> str:
    host = _host(url)
    for key, (_name, domains) in PLATFORMS.items():
        if any(host == d or host.endswith("." + d) for d in domains):
            return key
    return ""


def guess_site(url: str) -> str:
    key = platform_key(url)
    if key:
        return PLATFORMS[key][0]
    parts = [p for p in _host(url).split(".") if p]
    if not parts:
        return ""
    name = parts[-2] if len(parts) >= 2 else parts[0]
    if name in ("co", "com") and len(parts) >= 3:
        name = parts[-3]
    return name.capitalize()


def is_playlist_url(url: str) -> bool:
    """Heurística inicial por plataforma (luego los datos leídos del enlace la confirman)."""
    try:
        path = urlparse(url).path.lower()
    except ValueError:
        return False
    parts = [p for p in path.split("/") if p]
    if any(p in path for p in ("/playlist", "/collection/", "/series/", "/mix/")):
        return True
    key = platform_key(url)
    if key == "youtube":  # canales: /@nombre, /channel/, /c/, /user/
        return bool(parts) and (parts[0].startswith("@") or parts[0] in ("channel", "c", "user"))
    if key == "tiktok":  # perfil: tiktok.com/@usuario
        return len(parts) == 1 and parts[0].startswith("@")
    if key == "instagram":  # perfil o historias de un usuario
        if parts[:2] == ["stories", "highlights"]:
            return True
        if parts[:1] == ["stories"]:
            return len(parts) == 2
        return len(parts) == 1 and parts[0] not in ("reel", "reels", "p", "tv", "explore", "stories")
    if key == "twitch":  # canal: /videos, /clips, /collections (twitch.tv/usuario = en vivo)
        return len(parts) >= 2 and parts[-1] in ("videos", "clips", "collections")
    if key == "soundcloud":  # /sets/ (listas y álbumes) o página de artista
        if "sets" in parts:
            return True
        return len(parts) == 1 or (len(parts) == 2 and parts[1] in ("tracks", "albums", "reposts", "likes"))
    if key == "vimeo":  # showcase/álbum/canal o portafolio de usuario
        if parts[:1] and parts[0] in ("showcase", "album", "channels", "groups"):
            return True
        return (len(parts) == 1 and not parts[0].isdigit()) or (len(parts) >= 2 and parts[1] == "videos")
    if key == "dailymotion":
        return parts[:1] in (["playlist"], ["user"])
    if key == "bilibili":  # listas/series; temporadas de bangumi (ss…) pero no episodios (ep…)
        if any(p in parts for p in ("list", "medialist", "favlist", "lists", "series")):
            return True
        return parts[:2] == ["bangumi", "play"] and len(parts) >= 3 and parts[2].startswith("ss")
    return False


def failure_hints(url: str, detail: str = "") -> list[str]:
    """Consejos concretos cuando falla la lectura o la descarga de un enlace."""
    key = platform_key(url)
    low = url.lower()
    text = detail.lower()
    if key == "tiktok" and "/shortdrama/" in low:
        return ["Los minidramas de TikTok (/shortdrama/) no son compatibles con yt-dlp; actualizar no lo arregla."]
    if key == "tiktok" and "/photo/" in low:
        return ["Las publicaciones de fotos de TikTok no son compatibles con yt-dlp."]
    if "requested format is not available" in text:
        found = ["yt-dlp no obtuvo formatos para este enlace: prueba Archivo → Actualizar yt-dlp."]
        if key == "youtube" and not deno_found():
            found.append(JS_MISSING_MSG)
        found.append("Si pasa con un video concreto, puede ser privado, con restricción de edad o de pago.")
        return found
    hints: list[str] = []
    needs_login = key in ("instagram", "facebook", "twitter") or any(
        w in text for w in ("login", "log in", "sign in", "cookies", "empty media response",
                            "age-restricted", "confirm your age", "private"))
    if needs_login:
        hints.append("Puede exigir iniciar sesión: usa Archivo → Sesión / cookies… con tu propia cuenta.")
    if key == "youtube":
        if not deno_found():
            hints.append(JS_MISSING_MSG)
        hints.append("Prueba Archivo → Actualizar yt-dlp.")
    elif key == "tiktok":
        hints.append("TikTok cambia con frecuencia: prueba Archivo → Actualizar yt-dlp.")
    elif key == "bilibili":
        hints.append("Algunos videos de Bilibili tienen restricción regional o son de pago.")
    elif key == "vimeo":
        hints.append("Un video privado o con contraseña no se puede descargar.")
    elif key == "twitch":
        hints.append("Las retransmisiones solo para suscriptores o privadas exigen sesión.")
    if not hints:
        hints.append("Revisa el enlace y prueba Archivo → Actualizar yt-dlp.")
    return hints


def format_duration(seconds) -> str:
    try:
        total = int(float(seconds))
    except (TypeError, ValueError):
        return "—"
    if total <= 0:
        return "—"
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def format_size(num_bytes) -> str:
    try:
        size = float(num_bytes)
    except (TypeError, ValueError):
        return "—"
    if size <= 0:
        return "—"
    if size < 1024:
        return f"≈ {size:.0f} B"
    for unit in ("KB", "MB", "GB"):
        size /= 1024
        if size < 1024 or unit == "GB":
            return f"≈ {size:.1f} {unit}"
    return "—"


def status_text(job: Job) -> str:
    if job.status == STATUS_RUNNING and job.live:
        return tr(f"🔴 Grabando {hms(job.rec_seconds)}")
    if job.status == STATUS_RUNNING and job.pct > 0:
        return f"{tr(STATUS_RUNNING)} {job.pct:.0f}%"
    return tr(job.status)


def letra_celda(job: "Job") -> str:
    """El «botón» de la columna Letra."""
    if not job.lyrics or job.status != STATUS_OK:
        return ""
    return tr("📝 Ver letra") if any(f["text"] for f in job.lyrics) else tr("⚠ Sin letra")


def caratula_celda(job: "Job") -> str:
    """El «botón» de la columna Carátula."""
    return tr("🖼 Ver carátula") if job.covers and job.status == STATUS_OK else ""


A_LA_BEZ = 3        # descargas simultáneas (motor clásico)


def open_path(path: Path) -> None:
    """Abre un archivo o carpeta con el programa del sistema (Windows: startfile · macOS: open · Linux: xdg-open)."""
    if ES_BENTANITAS:
        os.startfile(str(path))  # type: ignore[attr-defined]
        return
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([opener, str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def mostrar_en_carpeta(ruta: Path) -> None:
    """Abre la carpeta del archivo con el archivo ya marcado (en Windows); en otros sistemas, la carpeta."""
    try:
        if ES_BENTANITAS and ruta.is_file():
            subprocess.Popen(["explorer", "/select,", str(ruta)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            open_folder(ruta.parent if ruta.suffix else ruta)
    except Exception:
        write_crash_log(traceback.format_exc())


# Por qué falló una descarga, en palabras normales (lo de yt-dlp va en inglés y con detalles técnicos)
MOTIVOS_ERROR = (
    (("private video", "video is private"), "es un video privado"),
    (("sign in to confirm your age", "age-restricted", "inappropriate for some users"),
     "pide confirmar la edad (prueba con las cookies del navegador)"),
    (("sign in to confirm you", "not a bot"), "YouTube pide iniciar sesión (prueba con las cookies del navegador)"),
    (("members-only", "join this channel"), "es solo para miembros del canal"),
    (("video unavailable", "this video is not available", "has been removed", "removed by the uploader"),
     "el video ya no está disponible"),
    (("not available in your country", "geo restrict", "blocked it in your country"), "no está disponible en tu país"),
    (("premieres in", "this live event will begin"), "todavía no se ha estrenado"),
    (("unsupported url",), "ese enlace no es compatible"),
    (("http error 403", "403: forbidden"), "el sitio bloqueó la descarga (error 403)"),
    (("http error 404", "404: not found"), "no se encontró (error 404)"),
    (("http error 429", "too many requests"), "el sitio pide esperar un rato (demasiadas descargas seguidas)"),
    (("timed out", "unable to download webpage", "getaddrinfo failed", "connection", "network is unreachable"),
     "falló la conexión a internet"),
    (("no space left", "disk full", "errno 28"), "no queda espacio en el disco"),
    (("permission denied", "access is denied", "errno 13"), "no se pudo escribir en la carpeta de destino"),
    (("ffmpeg",), "hubo un problema con ffmpeg al unir o convertir"),
)


def motivo_error(texto: str) -> str:
    bajo = (texto or "").lower()
    for claves, motivo in MOTIVOS_ERROR:
        if any(c in bajo for c in claves):
            return motivo
    limpio = re.sub(r"^\s*ERROR:\s*(\[[^\]]+\]\s*)?([\w-]{6,20}:\s*)?", "", (texto or "").strip().splitlines()[-1]
                    if (texto or "").strip() else "")
    return (limpio[:90] + "…") if len(limpio) > 90 else (limpio or "error desconocido")


def duracion_texto(segundos: float) -> str:
    s = int(round(segundos))
    if s < 60:
        return f"{max(1, s)} s"
    if s < 3600:
        return f"{s // 60} min {s % 60:02d} s"
    return f"{s // 3600} h {s % 3600 // 60:02d} min"


def open_folder(path: Path) -> None:
    try:
        path.mkdir(parents=True, exist_ok=True)
        open_path(path)
    except Exception:
        write_crash_log(traceback.format_exc())


# ── Formato estilo JDownloader 2 y lectura del progreso de yt-dlp ───────────
_UNIT_BYTES = {"B": 1, "KIB": 1024, "MIB": 1024 ** 2, "GIB": 1024 ** 3, "TIB": 1024 ** 4,
               "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4}
SIZE_RE = re.compile(r"\bof\s+~?\s*([\d.]+)\s*([KMGT]?i?B)\b")
SPEED_RE = re.compile(r"\bat\s+([\d.]+)\s*([KMGT]?i?B)/s\b")
ETA_RE = re.compile(r"\bETA\s+(\d+:\d{2}(?::\d{2})?)")


def _scaled(num_bytes, decimals: int) -> tuple[str, str]:
    """(número, unidad) en potencias de 1024: 591.396 / 'MiB'."""
    try:
        size = float(num_bytes)
    except (TypeError, ValueError):
        size = 0.0
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    index = 0
    while size >= 1024 and index < len(units) - 1:
        size /= 1024
        index += 1
    return (f"{size:.0f}" if index == 0 else f"{size:.{decimals}f}"), units[index]


def jd_size(num_bytes, decimals: int = 3) -> str:
    """'591.396 MiB' (3 decimales como JDownloader; 2 para lo descargado)."""
    number, unit = _scaled(num_bytes, decimals)
    return f"{number} {unit}"


def jd_speed(bytes_per_second) -> str:
    """'360.12 KiB/s'."""
    number, unit = _scaled(bytes_per_second, 2)
    return f"{number} {unit}/s"


def jd_eta(seconds) -> str:
    """'23m:44s' · '1h:02m:44s' · '45s'."""
    try:
        total = max(int(seconds), 0)
    except (TypeError, ValueError):
        return ""
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h:{minutes:02d}m:{secs:02d}s"
    if minutes:
        return f"{minutes}m:{secs:02d}s"
    return f"{secs}s"


def jd_bar(pct: float, width: int = 12) -> str:
    """Barra de progreso estilo Windows Aero/Cristal con bloques lisos y porcentaje."""
    pct = min(max(float(pct), 0.0), 100.0)
    filled = round(pct / 100 * width)
    # Bloque sólido ▰ y bloque vacío ▱ para un aspecto limpio y moderno
    bar_str = "▰" * filled + "▱" * (width - filled)
    return f"{bar_str}  {pct:.1f}%"


def _to_bytes(value: str, unit: str) -> float:
    try:
        return float(value) * _UNIT_BYTES.get(unit.upper(), 1)
    except ValueError:
        return 0.0


def read_progress_stats(line: str, pct: float, job: "Job") -> None:
    """Extrae tamaño, velocidad y ETA de una línea «[download]  15.3% of 591.40MiB at 360KiB/s ETA 23:44»."""
    size = SIZE_RE.search(line)
    if size:
        job.total = _to_bytes(size.group(1), size.group(2))
        job.loaded = job.total * pct / 100
    speed = SPEED_RE.search(line)
    job.speed = _to_bytes(speed.group(1), speed.group(2)) if speed else 0.0
    eta = ETA_RE.search(line)
    seconds = 0
    if eta:
        for part in eta.group(1).split(":"):
            seconds = seconds * 60 + int(part)
    job.eta = float(seconds)


# ── Servicios de plataforma: lo específico de cada sistema vive aquí ────────
ES_BENTANITAS = sys.platform == "win32"
ES_LA_MANSANITA = sys.platform == "darwin"


class SoundPlayer:
    """
    Sonidos opcionales. Busca los .wav en la carpeta «sounds» junto al programa; si no existen o no se
    pueden reproducir, no pasa nada. Windows: winsound (sin dependencias) · macOS: afplay · Linux: paplay/aplay.
    """

    FILES = {"startup": "startup.wav", "download_start": "download_start.wav", "download_done": "download_done.wav",
             "live_done": "live_done.wav", "error": "error.wav", "cancel": "cancel.wav"}

    def __init__(self, folder: Path, enabled: bool = True) -> None:
        self.folder = folder
        self.enabled = enabled

    def play(self, event: str) -> bool:
        """Reproduce sin bloquear. Devuelve True si se lanzó el sonido."""
        name = self.FILES.get(event)
        if not self.enabled or name is None:
            return False
        path = self.folder / name
        # Lo elegido por el usuario (panel de sonido de Windows o «Ver → Sonidos de YTLoader…») manda;
        # si nunca eligió nada, vale un .wav puesto en la carpeta «sounds».
        valor = eleccion_usuario(event)
        if valor == "":
            return False
        if valor:
            path = resolver_sonido(valor) or path
        if not path.is_file():
            return False
        try:
            if ES_BENTANITAS:
                import winsound

                winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                return True
            player = "afplay" if ES_LA_MANSANITA else next((p for p in ("paplay", "aplay", "play") if shutil.which(p)), None)
            if player is None:
                return False
            subprocess.Popen([player, str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False


def generar_sonidos_avisos(carpeta: Path) -> dict[str, Path]:
    """Sonidos propios de los avisos de YTLoader (info, advertencia, error y pregunta), generados aquí mismo como
    .wav cortos: no hace falta incluir archivos de audio. Se crean una vez en `carpeta` y se reutilizan."""
    import struct
    import wave

    tasa = 22050
    # (frecuencia Hz, duración s) de cada nota
    melodias = {
        "info": [(659.25, 0.09), (880.0, 0.20)],                 # Mi → La: campanita suave hacia arriba
        "pregunta": [(523.25, 0.08), (659.25, 0.08), (783.99, 0.18)],   # Do → Mi → Sol
        "advertencia": [(587.33, 0.12), (0, 0.05), (587.33, 0.18)],    # Re, Re: dos toques
        "error": [(392.0, 0.12), (293.66, 0.26)],                # Sol → Re: hacia abajo, más grave
    }
    rutas = {}
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
    except OSError:
        return rutas
    for nombre, notas in melodias.items():
        ruta = carpeta / f"aviso_{nombre}.wav"
        rutas[nombre] = ruta
        if ruta.is_file():
            continue
        muestras = bytearray()
        for freq, dur in notas:
            n = int(tasa * dur)
            for i in range(n):
                t = i / tasa
                if freq <= 0:
                    v = 0.0
                else:
                    ataque = min(1.0, i / (tasa * 0.008))                 # sin chasquido al empezar
                    caida = math.exp(-4.0 * t / dur)                      # se apaga como una campana
                    v = ataque * caida * (0.75 * math.sin(2 * math.pi * freq * t)
                                           + 0.25 * math.sin(4 * math.pi * freq * t))
                muestras += struct.pack("<h", int(v * 0.35 * 32767))
        try:
            with wave.open(str(ruta), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(tasa)
                w.writeframes(bytes(muestras))
        except OSError:
            rutas.pop(nombre, None)
    return rutas


# ---- Sonidos editables desde Windows (Panel de control → Sonido → pestaña Sonidos → «YTLoader»)
# Cada evento se registra en HKCU\AppEvents (sin permisos de administrador). Windows guarda ahí el .wav que elija el
# usuario («.Current»); YTLoader lo lee al reproducir. «(Ninguno)» deja el evento en silencio.
SONIDOS_DIR = (Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share") / "YTLoader" / "sonidos")
SONIDOS_APP = "YTLoader"
# clave del registro, nombre que se ve en Windows, sonido de fábrica (aviso_*.wav generado) o None (sin sonido)
EVENTOS_SONIDO = {
    "info": ("YTLoader_AvisoInfo", "Aviso: información", "info"),
    "advertencia": ("YTLoader_AvisoAtencion", "Aviso: atención", "advertencia"),
    "error_aviso": ("YTLoader_AvisoError", "Aviso: error", "error"),
    "pregunta": ("YTLoader_AvisoPregunta", "Aviso: pregunta", "pregunta"),
    "startup": ("YTLoader_Inicio", "Abrir YTLoader", None),
    "download_start": ("YTLoader_DescargaInicio", "Descarga iniciada", None),
    "download_done": ("YTLoader_DescargaFin", "Descargas terminadas", None),
    "live_done": ("YTLoader_DirectoFin", "Directo terminado", None),
    "error": ("YTLoader_DescargaError", "Error en una descarga", None),
    "cancel": ("YTLoader_Cancelar", "Descarga cancelada", None),
}


def registrar_sonidos_windows(fabrica: dict[str, Path]) -> None:
    """Da de alta los eventos de YTLoader en el Panel de control de sonido. No pisa lo que el usuario ya eligió."""
    if not ES_BENTANITAS:
        return
    import winreg

    def poner(ruta: str, valor: str, solo_si_falta: bool = False) -> None:
        clave = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, ruta, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE)
        with clave:
            if solo_si_falta:
                try:
                    winreg.QueryValueEx(clave, "")
                    return
                except OSError:
                    pass
            winreg.SetValueEx(clave, "", 0, winreg.REG_SZ, valor)

    try:
        poner(rf"AppEvents\Schemes\Apps\{SONIDOS_APP}", "YTLoader")
        for clave, etiqueta, defecto in EVENTOS_SONIDO.values():
            poner(rf"AppEvents\EventLabels\{clave}", etiqueta)
            archivo = str(fabrica[defecto]) if defecto and defecto in fabrica else ""
            base = rf"AppEvents\Schemes\Apps\{SONIDOS_APP}\{clave}"
            poner(base + r"\.Default", archivo)
            poner(base + r"\.Current", archivo, solo_si_falta=True)
    except OSError:
        pass


# En Linux y macOS no existe el panel de sonido de Windows: lo elegido en «Ver → Sonidos de YTLoader…» se guarda
# aquí (y en config.json, clave «sonidos_eventos»). evento → ruta del archivo, o "" para «(Ninguno)».
SONIDOS_USUARIO: dict[str, str] = {}


def eleccion_usuario(evento: str) -> str | None:
    """Lo que eligió el usuario para `evento`: una ruta, "" (Ninguno) o None (nunca lo tocó)."""
    clave = EVENTOS_SONIDO.get(evento, (None,))[0]
    if clave is None:
        return None
    if ES_BENTANITAS:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                rf"AppEvents\Schemes\Apps\{SONIDOS_APP}\{clave}\.Current") as k:
                return str(winreg.QueryValueEx(k, "")[0] or "").strip()
        except OSError:
            return None
    return SONIDOS_USUARIO.get(evento)


def guardar_eleccion(evento: str, valor: str) -> None:
    clave = EVENTOS_SONIDO[evento][0]
    if ES_BENTANITAS:
        import winreg

        try:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,
                                    rf"AppEvents\Schemes\Apps\{SONIDOS_APP}\{clave}\.Current", 0,
                                    winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, valor)
        except OSError:
            pass
        return
    SONIDOS_USUARIO[evento] = valor


def resolver_sonido(valor: str) -> Path | None:
    ruta = Path(os.path.expandvars(valor))
    if ES_BENTANITAS and not ruta.is_absolute():
        ruta = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Media" / ruta
    return ruta if ruta.is_file() else None


def sonido_elegido(evento: str, fabrica: dict[str, Path]) -> Path | None:
    """El sonido que toca para `evento`: el elegido por el usuario o, si nunca eligió, el de fábrica."""
    valor = eleccion_usuario(evento)
    if valor is None:
        defecto = EVENTOS_SONIDO.get(evento, (None, None, None))[2]
        return fabrica.get(defecto) if defecto else None
    return resolver_sonido(valor) if valor else None


def reproducir_wav(ruta: Path) -> bool:
    try:
        if ES_BENTANITAS:
            import winsound

            winsound.PlaySound(str(ruta), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return True
        player = "afplay" if ES_LA_MANSANITA else next((p for p in ("paplay", "aplay", "play") if shutil.which(p)), None)
        if player:
            subprocess.Popen([player, str(ruta)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return True
    except Exception:
        pass
    return False


# Imágenes propias para los iconos de los avisos (Ver → Personalizar… → Avisos). Se guarda una copia en PNG,
# así la imagen sigue aunque el archivo original se mueva o se borre.
ICONOS_AVISOS_DIR = SONIDOS_DIR.parent / "iconos_avisos"


def icono_aviso_propio(tipo: str) -> Path | None:
    ruta = ICONOS_AVISOS_DIR / f"{tipo}.png"
    return ruta if ruta.is_file() else None


def poner_icono_aviso(tipo: str, origen: Path) -> Path:
    """Copia `origen` (.ico, .png, .jpg…) como icono de `tipo`: cuadrada, con transparencia, 128×128."""
    lienzo = preparar_icono_aviso(origen)
    ICONOS_AVISOS_DIR.mkdir(parents=True, exist_ok=True)
    destino = ICONOS_AVISOS_DIR / f"{tipo}.png"
    lienzo.save(destino)
    return destino


def preparar_icono_aviso(origen: Path):
    if origen.stat().st_size > 15 * 1024 * 1024:
        raise ValueError("La imagen pesa más de 15 MB.")
    with Image.open(origen) as im:
        if getattr(im, "format", "") == "ICO" and hasattr(im, "ico"):
            try:     # de un .ico, la imagen más grande que traiga
                im.size = max(im.ico.sizes(), key=lambda s: s[0] * s[1])
            except Exception:
                pass
        im.seek(0) if getattr(im, "is_animated", False) else None
        img = im.convert("RGBA")
    img.thumbnail((128, 128), Image.LANCZOS)
    lienzo = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    lienzo.paste(img, ((128 - img.width) // 2, (128 - img.height) // 2), img)
    return lienzo


def quitar_icono_aviso(tipo: str) -> None:
    try:
        (ICONOS_AVISOS_DIR / f"{tipo}.png").unlink()
    except OSError:
        pass


# Formas de los iconos de los avisos (Ver → Personalizar… → Avisos): 10 por tipo, como las plantillas del icono de la
# app. Se dibujan con Pillow en el color del tema; sin Pillow, el círculo de siempre.
FORMAS_AVISO = (("circulo", "Círculo"), ("cuadrado", "Cuadrado"), ("triangulo", "Triángulo"), ("rombo", "Rombo"),
                ("hexagono", "Hexágono"), ("escudo", "Escudo"), ("bocadillo", "Bocadillo"), ("sello", "Sello"),
                ("anillo", "Anillo"), ("cristal", "Cristal"))
SIMBOLOS_AVISO = (("", "Del tipo de aviso"), ("i", "i"), ("!", "!"), ("?", "?"), ("x", "✕ Cruz"),
                  ("check", "✓ Visto"), ("estrella", "★ Estrella"), ("corazon", "♥ Corazón"),
                  ("flecha", "⬇ Descarga"), ("rayo", "⚡ Rayo"))
SIMBOLO_DEL_TIPO = {"info": "i", "advertencia": "!", "error": "x", "pregunta": "?"}
# Símbolos dibujados por el usuario (Personalizar → «Dibujar…»): PNG en escala de grises, blanco = símbolo.
# Sirven para los avisos («propio:<nombre>») y para el icono de la app (campo «dibujo»).
SIMBOLOS_DIR = SONIDOS_DIR.parent / "simbolos"
PROPIO = "propio:"


def simbolos_propios() -> list[str]:
    try:
        return sorted((p.stem for p in SIMBOLOS_DIR.glob("*.png")), key=str.lower)
    except OSError:
        return []


def mascara_simbolo(nombre: str):
    """El dibujo `nombre` como imagen «L» (Pillow), o None si no existe."""
    if not nombre or not PIL_OK:
        return None
    ruta = SIMBOLOS_DIR / f"{nombre}.png"
    try:
        if ruta.is_file():
            with Image.open(ruta) as im:
                return im.convert("L")
    except Exception:
        pass
    return None


def imagen_a_mascara(origen: Path, lado: int = 256):
    """Convierte una imagen en símbolo: con transparencia, lo opaco; sin ella, lo oscuro (sobre fondo claro)."""
    from PIL import Image as PI, ImageOps

    if origen.stat().st_size > 15 * 1024 * 1024:
        raise ValueError("La imagen pesa más de 15 MB.")
    with PI.open(origen) as im:
        im = im.convert("RGBA")
    alfa = im.split()[3]
    if alfa.getextrema()[0] < 250:                 # tiene transparencia
        mascara = alfa
    else:
        gris = ImageOps.grayscale(im)
        fondo_claro = gris.resize((1, 1)).getpixel((0, 0)) > 127
        mascara = ImageOps.invert(gris) if fondo_claro else gris
    mascara.thumbnail((lado, lado), PI.LANCZOS)
    lienzo = PI.new("L", (lado, lado), 0)
    lienzo.paste(mascara, ((lado - mascara.width) // 2, (lado - mascara.height) // 2))
    return lienzo
_FUENTE_AVISO: dict[int, object] = {}


def _fuente_aviso(tam: int):
    if tam in _FUENTE_AVISO:
        return _FUENTE_AVISO[tam]
    from PIL import ImageFont

    candidatas = [Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts" / n for n in ("segoeuib.ttf", "arialbd.ttf")]
    candidatas += [Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"), Path("/Library/Fonts/Arial Bold.ttf"),
                   Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                   Path("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
                   Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf")]
    fuente = None
    for ruta in candidatas:
        try:
            if ruta.is_file():
                fuente = ImageFont.truetype(str(ruta), tam)
                break
        except Exception:
            continue
    if fuente is None:
        try:
            fuente = ImageFont.load_default(size=tam)
        except TypeError:
            fuente = ImageFont.load_default()
    _FUENTE_AVISO[tam] = fuente
    return fuente


def _mezclar(color: str, con: str, cuanto: float) -> tuple[int, int, int]:
    a = tuple(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    b = tuple(int(con.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(round(x + (y - x) * cuanto) for x, y in zip(a, b))  # type: ignore[return-value]


def construir_icono_aviso(forma: str, tipo: str, color: str, lado: int = 44, simbolo: str = "",
                          color_simbolo: str = ""):
    """Imagen RGBA (Pillow) del icono de un aviso: `forma` de FORMAS_AVISO en `color`, con `simbolo` de
    SIMBOLOS_AVISO ("" = el del tipo) en `color_simbolo` ("" = blanco, o el color de la forma si es un anillo)."""
    from PIL import Image as PI, ImageDraw as PD

    S = lado * 4                                  # se dibuja grande y se reduce: bordes suaves
    img = PI.new("RGBA", (S, S), (0, 0, 0, 0))
    d = PD.Draw(img)
    c = _mezclar(color, color, 0) + (255,)
    m = S * 0.04
    cx, cy, tam_simbolo = S / 2, S / 2, 0.56
    blanco = (255, 255, 255, 255)
    tinta = blanco

    def poligono(puntos: int, radio: float, giro: float = -90.0, radio2: float | None = None) -> list:
        import math

        pts = []
        total = puntos * (2 if radio2 else 1)
        for k in range(total):
            r = radio2 if radio2 and k % 2 else radio
            ang = math.radians(giro + 360 * k / total)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        return pts

    if forma == "cuadrado":
        d.rounded_rectangle((m, m, S - m, S - m), radius=S * 0.22, fill=c)
    elif forma == "triangulo":
        d.polygon([(S / 2, m), (S - m, S - m * 2), (m, S - m * 2)], fill=c)
        cy, tam_simbolo = S * 0.62, 0.44
    elif forma == "rombo":
        d.polygon([(S / 2, m), (S - m, S / 2), (S / 2, S - m), (m, S / 2)], fill=c)
        tam_simbolo = 0.46
    elif forma == "hexagono":
        d.polygon(poligono(6, S / 2 - m, giro=-90), fill=c)
    elif forma == "escudo":
        d.polygon([(S * 0.12, S * 0.08), (S * 0.88, S * 0.08), (S * 0.88, S * 0.5), (S * 0.5, S - m),
                   (S * 0.12, S * 0.5)], fill=c)
        cy, tam_simbolo = S * 0.44, 0.48
    elif forma == "bocadillo":
        d.rounded_rectangle((m, m, S - m, S * 0.78), radius=S * 0.2, fill=c)
        d.polygon([(S * 0.22, S * 0.7), (S * 0.46, S * 0.7), (S * 0.16, S - m)], fill=c)
        cy, tam_simbolo = S * 0.41, 0.5
    elif forma == "sello":
        d.polygon(poligono(12, S / 2 - m, radio2=S * 0.4), fill=c)
        tam_simbolo = 0.5
    elif forma == "anillo":
        d.ellipse((m, m, S - m, S - m), outline=c, width=round(S * 0.09))
        tinta, tam_simbolo = c, 0.5
    elif forma == "cristal":
        claro, oscuro = _mezclar(color, "#ffffff", 0.45), _mezclar(color, "#000000", 0.25)
        degradado = PI.new("RGBA", (S, S))
        dd = PD.Draw(degradado)
        for y in range(S):
            f = y / S
            dd.line([(0, y), (S, y)], fill=tuple(round(a + (b - a) * f) for a, b in zip(claro, oscuro)) + (255,))
        mascara = PI.new("L", (S, S), 0)
        PD.Draw(mascara).ellipse((m, m, S - m, S - m), fill=255)
        img.paste(degradado, (0, 0), mascara)
        brillo = PI.new("RGBA", (S, S), (0, 0, 0, 0))
        PD.Draw(brillo).ellipse((S * 0.2, S * 0.07, S * 0.8, S * 0.45), fill=(255, 255, 255, 90))
        img = PI.alpha_composite(img, brillo)
        d = PD.Draw(img)
    else:                                         # círculo
        d.ellipse((m, m, S - m, S - m), fill=c)

    if color_simbolo:
        tinta = _mezclar(color_simbolo, color_simbolo, 0) + (255,)
    dibujo = simbolo if hasattr(simbolo, "size") else (
        mascara_simbolo(simbolo[len(PROPIO):]) if isinstance(simbolo, str) and simbolo.startswith(PROPIO) else None)
    if dibujo is None and not isinstance(simbolo, str):
        simbolo = ""
    simbolo = simbolo or SIMBOLO_DEL_TIPO.get(tipo, "i")
    R = S * tam_simbolo * 0.5                     # media altura del símbolo
    g = round(S * 0.085)                          # grosor de los trazos

    def trazo(puntos: list) -> None:
        d.line(puntos, fill=tinta, width=g, joint="curve")
        for x, y in (puntos[0], puntos[-1]):
            d.ellipse((x - g / 2, y - g / 2, x + g / 2, y + g / 2), fill=tinta)

    def escalar(puntos) -> list:
        return [(cx + x * R, cy + y * R) for x, y in puntos]

    if dibujo is not None:                        # símbolo dibujado por el usuario
        lado_d = max(1, round(R * 2.3))
        trozo = dibujo.convert("L").resize((lado_d, lado_d), PI.LANCZOS)
        img.paste(PI.new("RGBA", (lado_d, lado_d), tinta), (round(cx - lado_d / 2), round(cy - lado_d / 2)), trozo)
    elif simbolo == "x":                          # los símbolos se dibujan con trazos: no dependen de la fuente
        r = R * 0.66
        trazo([(cx - r, cy - r), (cx + r, cy + r)])
        trazo([(cx - r, cy + r), (cx + r, cy - r)])
    elif simbolo == "check":
        trazo(escalar([(-0.72, 0.0), (-0.22, 0.52), (0.75, -0.55)]))
    elif simbolo == "estrella":
        d.polygon(poligono(5, R * 1.0, radio2=R * 0.42), fill=tinta)
    elif simbolo == "corazon":
        for lado_x in (-1, 1):
            ox = cx + lado_x * R * 0.43
            d.ellipse((ox - R * 0.5, cy - R * 0.75, ox + R * 0.5, cy + R * 0.25), fill=tinta)
        d.polygon(escalar([(-0.9, -0.12), (0.9, -0.12), (0.0, 0.85)]), fill=tinta)
    elif simbolo == "flecha":
        d.rectangle((cx - R * 0.17, cy - R * 0.85, cx + R * 0.17, cy + R * 0.05), fill=tinta)
        d.polygon(escalar([(-0.6, -0.1), (0.6, -0.1), (0.0, 0.6)]), fill=tinta)
        d.rectangle((cx - R * 0.7, cy + R * 0.72, cx + R * 0.7, cy + R * 0.92), fill=tinta)
    elif simbolo == "rayo":
        d.polygon(escalar([(0.25, -0.95), (-0.55, 0.12), (-0.05, 0.12), (-0.25, 0.95), (0.55, -0.15),
                           (0.05, -0.15)]), fill=tinta)
    else:
        d.text((cx, cy), simbolo if simbolo in ("i", "!", "?") else "i", fill=tinta,
               font=_fuente_aviso(round(S * tam_simbolo)), anchor="mm")
    return img.resize((lado, lado), PI.LANCZOS)


class ResumenDescarga:
    """Ventana de fin de descarga (1.3.5): arriba, el mensaje con el estilo elegido en Personalizar → Mensajes
    (icono con insignia, título, barra); abajo, la lista de archivos o de fallos y los botones."""

    def __init__(self, app: "App", titulo: str, texto: str, insignia: str, progreso, filas: list[tuple[str, str, str]],
                 pie: str, botones: list[tuple[str, str]], defecto: str) -> None:
        self.app, self.eleccion = app, None
        p = app.theme.palette
        fuente = p.font or "Segoe UI"
        w = self.win = tk.Toplevel(app.root)
        w.title(NONBRE_DEL_CHUNCHE)
        w.transient(app.root)
        w.resizable(False, False)
        w.configure(bg=p.bg)
        cabecera = self._cabecera(titulo, texto, insignia, progreso)
        if cabecera is not None:
            self._foto = ImageTk.PhotoImage(cabecera)
            tk.Label(w, image=self._foto, bd=0, bg=p.bg).pack()
        else:                                           # sin Pillow: título en texto
            tk.Label(w, text=titulo, bg=p.bg, fg=p.fg, font=(fuente, 14, "bold"), padx=16, pady=12).pack(anchor="w")
        cuerpo = tk.Frame(w, bg=p.bg, padx=16, pady=10)
        cuerpo.pack(fill="both", expand=True)
        for simbolo, nombre, detalle in filas:
            fila = tk.Frame(cuerpo, bg=p.surface, highlightthickness=1, highlightbackground=p.border, padx=8, pady=5)
            fila.pack(fill="x", pady=2)
            color = {"✕": p.error, "✓": p.ok}.get(simbolo, p.fg)
            tk.Label(fila, text=simbolo, bg=p.surface, fg=color, font=(fuente, 11, "bold"), width=2).pack(side="left")
            tk.Label(fila, text=nombre, bg=p.surface, fg=p.fg, font=(fuente, 9, "bold"), anchor="w",
                     wraplength=300, justify="left").pack(side="left", fill="x", expand=True)
            if detalle:
                tk.Label(fila, text=detalle, bg=p.surface, fg=p.fg_muted, font=(fuente, 9), anchor="e",
                         wraplength=150, justify="right").pack(side="right")
        if pie:
            tk.Label(cuerpo, text=pie, bg=p.bg, fg=p.fg_muted, font=(fuente, 9), anchor="w", justify="left",
                     wraplength=440).pack(fill="x", pady=(8, 0))
        barra = tk.Frame(w, bg=p.bg, padx=16, pady=12)
        barra.pack(fill="x")
        for clave, rotulo in reversed(botones):
            b = ttk.Button(barra, text=rotulo, command=lambda c=clave: self._elegir(c))
            b.pack(side="right", padx=(6, 0))
            if clave == defecto:
                b.focus_set()
        w.bind("<Return>", lambda _e: self._elegir(defecto))
        w.bind("<Escape>", lambda _e: self._elegir(None))
        w.protocol("WM_DELETE_WINDOW", lambda: self._elegir(None))
        w.update_idletasks()
        r = app.root
        x = r.winfo_rootx() + max(0, (r.winfo_width() - w.winfo_width()) // 2)
        y = r.winfo_rooty() + max(0, (r.winfo_height() - w.winfo_height()) // 3)
        w.geometry(f"+{x}+{y}")
        try:
            w.grab_set()
        except tk.TclError:
            pass

    def _cabecera(self, titulo: str, texto: str, insignia: str, progreso):
        """El mensaje dibujado igual que los de abajo a la derecha (sin la ✕), con su estilo y su barra."""
        if not PIL_OK:
            return None
        try:
            app = self.app
            cfg = mensajes_cfg(app.settings.get("mensajes"))
            col = colores_mensaje(cfg["estilo"], app.theme.palette, cfg["colores"])
            icono = con_insignia(icono_mensajes(cfg, app.icon_cfg, 64), insignia) if insignia else \
                icono_mensajes(cfg, app.icon_cfg, 64)
            datos = {"remitente": "YTLoader", "titulo": titulo, "texto": texto, "tip": ""}
            e = elementos_mensaje(cfg["estilo"], col, datos, icono, progreso, con_tip=False, barra=cfg["barra"],
                                  texto_centrado=icono_encima(cfg["pos"], cfg["escala"]))
            e = escalar_elementos(e, cfg["escala"], rehacer_icono_barra(
                app.icon_cfg, lambda w, h: barra_mensaje(cfg["barra"], cfg["estilo"], w, h, progreso, 0, col), cfg,
                insignia))
            pos = acomodar_mensaje(e, cfg["pos"])
            alto = max(max(pos[k][1] + img.height for k, img in e.items()) + 10, 90)
            fondo = fondo_mensaje(cfg["estilo"], MENSAJE_ANCHO, alto, col,
                                  pos["barra"][1] - 14 if "barra" in e else None)
            for k, img in e.items():
                pegar(fondo, img, *pos[k])
            return fondo
        except Exception:
            write_crash_log(traceback.format_exc())
            return None

    def _elegir(self, clave) -> None:
        self.eleccion = clave
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        self.win.destroy()

    def show(self):
        self.app.root.wait_window(self.win)
        return self.eleccion


class AvisosYTL:
    """Sustituye los avisos de Windows (tkinter.messagebox) por ventanas propias de YTLoader: con los colores del
    tema activo, su icono y su sonido. Mantiene la misma forma de uso (messagebox.showinfo(...), askyesno(...)…) y
    lo que devuelve cada función, así que el resto del programa no cambia. Si algo falla, usa el aviso de Windows."""

    TIPOS = {   # icono, color del tema, sonido
        "info": ("i", "info", "info"),
        "advertencia": ("!", "warn", "advertencia"),
        "error": ("✕", "error", "error"),
        "pregunta": ("?", "accent", "pregunta"),
    }
    ENCABEZADOS = {"info": "Información", "advertencia": "Atención", "error": "Algo salió mal", "pregunta": "Confirmar"}
    TEXTOS = {"ok": "Aceptar", "yes": "Sí", "no": "No", "cancel": "Cancelar", "retry": "Reintentar"}

    def __init__(self, app: "App") -> None:
        self.app = app
        self.originales = {n: getattr(messagebox, n) for n in
                           ("showinfo", "showwarning", "showerror", "askyesno", "askyesnocancel",
                            "askokcancel", "askquestion", "askretrycancel")}
        self.sonidos = generar_sonidos_avisos(SONIDOS_DIR)
        registrar_sonidos_windows(self.sonidos)
        # (función, tipo, botones, botón por defecto, qué devuelve cada botón)
        si_no = {"yes": True, "no": False}
        formas = {
            "showinfo": ("info", ("ok",), "ok", {"ok": "ok"}),
            "showwarning": ("advertencia", ("ok",), "ok", {"ok": "ok"}),
            "showerror": ("error", ("ok",), "ok", {"ok": "ok"}),
            "askyesno": ("pregunta", ("yes", "no"), "yes", si_no),
            "askyesnocancel": ("pregunta", ("yes", "no", "cancel"), "yes", {"yes": True, "no": False, "cancel": None}),
            "askokcancel": ("pregunta", ("ok", "cancel"), "ok", {"ok": True, "cancel": False}),
            "askquestion": ("pregunta", ("yes", "no"), "yes", {"yes": "yes", "no": "no"}),
            "askretrycancel": ("advertencia", ("retry", "cancel"), "retry", {"retry": True, "cancel": False}),
        }
        for nombre, (tipo, botones, defecto, valores) in formas.items():
            setattr(messagebox, nombre, self._hacer(nombre, tipo, botones, defecto, valores))

    def restaurar(self) -> None:
        for n, f in self.originales.items():
            setattr(messagebox, n, f)

    def _hacer(self, nombre, tipo, botones, defecto, valores):
        original = self.originales[nombre]

        def aviso(title=None, message=None, **opciones):
            try:
                return self.mostrar(title or NONBRE_DEL_CHUNCHE, message or "", tipo, botones,
                                    opciones.get("default", defecto), valores, opciones)
            except Exception:
                return original(title, message, **opciones)

        return aviso

    def sonar(self, tipo: str) -> None:
        sonidos = getattr(self.app, "sounds_var", None)
        if sonidos is not None and not sonidos.get():
            return
        ruta = sonido_elegido("error_aviso" if tipo == "error" else tipo, self.sonidos)
        if ruta is not None:
            reproducir_wav(ruta)

    def forma(self, tipo: str) -> str:
        formas = self.app.settings.get("formas_avisos")
        valor = formas.get(tipo, "circulo") if isinstance(formas, dict) else "circulo"
        return valor if valor in dict(FORMAS_AVISO) else "circulo"

    def estilo(self, tipo: str) -> dict:
        """Símbolo y colores propios de un tipo de aviso ("" = los de siempre)."""
        todos = self.app.settings.get("avisos_estilo")
        e = todos.get(tipo, {}) if isinstance(todos, dict) else {}
        e = e if isinstance(e, dict) else {}
        simbolo = str(e.get("simbolo", ""))
        valido = simbolo in dict(SIMBOLOS_AVISO) or (simbolo.startswith(PROPIO)
                                                    and simbolo[len(PROPIO):] in simbolos_propios())
        return {"simbolo": simbolo if valido else "",
                "c_forma": str(e.get("c_forma", "")), "c_simbolo": str(e.get("c_simbolo", ""))}

    def imagen_icono(self, tipo: str, p, lado: int = 44, forma: str | None = None, estilo: dict | None = None):
        """Imagen (Pillow) del icono: la imagen propia si hay una (y no se pide otra forma), si no la forma elegida."""
        propia = icono_aviso_propio(tipo) if forma is None else None
        if propia is not None:
            with Image.open(propia) as im:
                return im.convert("RGBA").resize((lado, lado), Image.LANCZOS)
        e = estilo if estilo is not None else self.estilo(tipo)
        color = e["c_forma"] or getattr(p, self.TIPOS[tipo][1], p.accent)
        return construir_icono_aviso(forma or self.forma(tipo), tipo, color, lado, e["simbolo"], e["c_simbolo"])

    def dibujar_icono(self, lienzo: "tk.Canvas", tipo: str, p, fondo: str | None = None) -> None:
        """El icono del aviso en un lienzo de 44×44: imagen propia, la forma elegida o (sin Pillow) el círculo."""
        lienzo.delete("all")
        lienzo.configure(bg=fondo or p.bg)
        simbolo, clave_color, _sonido = self.TIPOS[tipo]
        if PIL_OK:
            try:
                foto = ImageTk.PhotoImage(self.imagen_icono(tipo, p))
                lienzo.create_image(22, 22, image=foto)
                lienzo._foto = foto  # type: ignore[attr-defined]   # que no se borre
                return
            except Exception:
                pass
        color = getattr(p, clave_color, p.accent)
        lienzo.create_oval(2, 2, 42, 42, fill=color, outline="")
        lienzo.create_text(22, 23, text=simbolo, fill="#ffffff", font=(p.font or "Segoe UI", 18, "bold"))

    def mostrar(self, titulo, texto, tipo, botones, defecto, valores, opciones):
        raiz = self.app.root
        padre = opciones.get("parent") or raiz
        if not raiz.winfo_exists():
            raise RuntimeError("sin ventana principal")
        p = self.app.theme.palette
        simbolo, clave_color, sonido = self.TIPOS[tipo]
        color = (self.estilo(tipo)["c_forma"] if not icono_aviso_propio(tipo) else "") or getattr(p, clave_color, p.accent)
        fuente = p.font or "Segoe UI"
        detalle = opciones.get("detail")

        v = tk.Toplevel(padre)
        v.withdraw()
        v.title(titulo)
        v.configure(bg=p.bg)
        v.resizable(False, False)
        try:
            v.transient(padre.winfo_toplevel() if padre.winfo_viewable() else None)
        except tk.TclError:
            pass
        tk.Frame(v, bg=color, height=4).pack(fill="x")      # franja de color según el tipo de aviso
        cuerpo = tk.Frame(v, bg=p.bg, padx=20, pady=16)
        cuerpo.pack(fill="both", expand=True)
        icono = tk.Canvas(cuerpo, width=44, height=44, bg=p.bg, highlightthickness=0)
        icono.grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 14))
        self.dibujar_icono(icono, tipo, p)
        encabezado = self.ENCABEZADOS[tipo] if titulo in (NONBRE_DEL_CHUNCHE, "YTLoader") else titulo   # «YTLoader» ya está en la barra
        tk.Label(cuerpo, text=encabezado, font=(fuente, 11, "bold"), bg=p.bg, fg=p.fg, anchor="w",
                 justify="left").grid(row=0, column=1, sticky="w")
        tk.Label(cuerpo, text=texto, font=(fuente, 10), bg=p.bg, fg=p.fg, anchor="w", justify="left",
                 wraplength=440).grid(row=1, column=1, sticky="w", pady=(4, 0))
        if detalle:
            tk.Label(cuerpo, text=detalle, font=(fuente, 9), bg=p.bg, fg=p.fg_muted, anchor="w", justify="left",
                     wraplength=440).grid(row=2, column=1, sticky="w", pady=(6, 0))
        pie = tk.Frame(v, bg=p.surface_alt, padx=14, pady=10)
        pie.pack(fill="x")
        resultado = {"v": valores[botones[-1]] if len(botones) > 1 else valores[botones[0]]}

        def elegir(clave: str) -> None:
            resultado["v"] = valores[clave]
            v.destroy()

        foco = None
        for clave in reversed(botones):     # de derecha a izquierda: el principal queda a la izquierda del resto
            b = ttk.Button(pie, text=self.TEXTOS[clave], command=lambda c=clave: elegir(c))
            b.pack(side="right", padx=(6, 0))
            if clave == defecto:
                foco = b
        # ✕ y Escape: «Cancelar» si existe, si no «No», si no el único botón
        escape = next((c for c in ("cancel", "no", "ok") if c in botones), botones[-1])
        v.protocol("WM_DELETE_WINDOW", lambda: elegir(escape))
        v.bind("<Escape>", lambda _e: elegir(escape))

        def intro(_e=None) -> None:     # Intro pulsa el botón que tiene el foco (o el principal)
            actual = v.focus_get()
            (actual if isinstance(actual, ttk.Button) else foco).invoke()

        v.bind("<Return>", intro)

        # Centrada sobre la ventana de la que sale (o en la pantalla si esa no se ve)
        v.update_idletasks()
        ancho, alto = v.winfo_reqwidth(), v.winfo_reqheight()
        top = padre.winfo_toplevel()
        if top.winfo_viewable():
            x = top.winfo_rootx() + (top.winfo_width() - ancho) // 2
            y = top.winfo_rooty() + (top.winfo_height() - alto) // 3
        else:
            x, y = (v.winfo_screenwidth() - ancho) // 2, (v.winfo_screenheight() - alto) // 3
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        v.deiconify()
        v.lift()
        v.attributes("-topmost", True)
        v.after(200, lambda: v.winfo_exists() and v.attributes("-topmost", False))
        if foco is not None:
            foco.focus_set()
        try:
            v.grab_set()
        except tk.TclError:
            pass
        self.sonar(sonido)
        v.wait_window()
        return resultado["v"]


def hms(seconds) -> str:
    """'00:12:34' (para el tiempo grabado de un directo)."""
    try:
        total = max(int(seconds), 0)
    except (TypeError, ValueError):
        total = 0
    return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


def job_estimated_bytes(job: "Job") -> float:
    """Tamaño estimado por los metadatos (0 si no se conoce)."""
    if job.meta_state != "ok" or job.playlist:
        return 0.0
    if job.kind == "music":
        return float(job.size_music or 0)
    return float(job.sizes_video.get(KE_TAN_VONITO_SE_BE.get(job.quality, 0), 0) or 0)


def job_total_bytes(job: "Job") -> float:
    """Total de la tarea: lo mayor entre la estimación y lo que yt-dlp va informando (suma de video + audio)."""
    return max(job_estimated_bytes(job), job.base_bytes + job.total)


def job_loaded_bytes(job: "Job") -> float:
    return job.base_bytes + job.loaded


def find_ffprobe() -> str | None:
    return ffprobe_path()


def validate_media_file(path: Path) -> tuple[bool, str]:
    """¿El archivo está completo y se puede abrir? Con ffprobe se comprueba la duración; sin él, solo el tamaño."""
    try:
        size = path.stat().st_size
    except OSError:
        return False, "el archivo no existe"
    if size <= 0:
        return False, "el archivo está vacío"
    ffprobe = find_ffprobe()
    if ffprobe is None:
        return True, "solo se pudo comprobar el tamaño (no hay ffprobe)"
    try:
        out = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of",
                              "default=nw=1:nk=1", str(path)], capture_output=True, text=True, timeout=60,
                             stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
        duration = float((out.stdout or "0").strip().splitlines()[0] or 0) if out.returncode == 0 else 0.0
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        duration = 0.0
    if duration > 0:
        return True, f"duración {hms(duration)}"
    return False, "ffprobe no pudo leer la duración (archivo dañado o incompleto)"


def real_size(files) -> int:
    """Suma del tamaño REAL en disco (no estimaciones)."""
    total = 0
    for file in files:
        try:
            total += Path(file).stat().st_size
        except OSError:
            pass
    return total


# ── Qué archivos escribe cada tarea (para cancelar/borrar sin tocar nada ajeno) ──
DEST_RE = re.compile(r"^\[download\]\s+Destination:\s+(.+)$")
MERGE_RE = re.compile(r'^\[Merger\]\s+Merging formats into\s+"(.+)"$')
EXTRACT_RE = re.compile(r"^\[ExtractAudio\]\s+Destination:\s+(.+)$")
EXISTS_RE = re.compile(r"^\[download\]\s+(.+?)\s+has already been downloaded")
INTERMEDIATE_RE = re.compile(r"\.f\d+\.[A-Za-z0-9]{2,5}$")
LIVE_RE = re.compile(r"\[download\]\s+([\d.]+)\s*([KMGT]?i?B)\s+at\s+(?:([\d.]+)\s*([KMGT]?i?B)/s|Unknown B/s)"
                     r"(?:\s+\((\d+(?::\d{2}){1,2})\))?")


def _register_path(job: "Job", path: str) -> None:
    # Si el archivo YA existía antes de que yt-dlp lo toque, no es nuestro: nunca se borra.
    own = (not os.path.exists(path)) or bool(INTERMEDIATE_RE.search(path))
    target = job.artifacts if own else job.preexisting
    if path not in target:
        target.append(path)


def track_artifacts(line: str, job: "Job") -> None:
    match = DEST_RE.match(line)
    if match:
        job.base_bytes += job.loaded  # la corriente anterior (video/audio) ya terminó
        job.loaded = job.total = 0.0
        _register_path(job, match.group(1).strip())
        return
    match = MERGE_RE.match(line) or EXTRACT_RE.match(line)
    if match:
        _register_path(job, match.group(1).strip())
        return
    match = EXISTS_RE.match(line)
    if match:
        path = match.group(1).strip()
        _register_path(job, path)
        try:
            job.base_bytes += os.path.getsize(path)
        except OSError:
            pass


def read_live_stats(line: str, job: "Job") -> bool:
    """Directo: «[download]  5.20MiB at 1.20MiB/s (00:00:04)» → tamaño grabado, velocidad y tiempo."""
    match = LIVE_RE.search(line)
    if not match:
        return False
    job.loaded = _to_bytes(match.group(1), match.group(2))
    job.speed = _to_bytes(match.group(3), match.group(4)) if match.group(3) else 0.0
    if match.group(5):
        seconds = 0
        for part in match.group(5).split(":"):
            seconds = seconds * 60 + int(part)
        job.rec_seconds = float(seconds)
    elif job.rec_started:
        job.rec_seconds = max(time.time() - job.rec_started, 0.0)
    return True


def _inside(path: Path, folder: Path) -> bool:
    try:
        Path(os.path.normcase(os.path.abspath(path))).relative_to(os.path.normcase(os.path.abspath(folder)))
        return True
    except ValueError:
        return False


def discard_partial_files(job: "Job") -> list[Path]:
    """
    Borra SOLO lo que escribió esta tarea: .part / .ytdl / fragmentos / intermedios y el archivo que ella creó.
    Nunca toca archivos que ya existían antes (job.preexisting) ni nada fuera de su carpeta de destino.
    """
    out_dir = job_out_dir(job)
    keep = {os.path.normcase(os.path.abspath(p)) for p in job.preexisting}
    candidates: list[str] = []
    for raw in job.artifacts:
        candidates += [raw, raw + ".part", raw + ".ytdl"]
    removed: list[Path] = []

    def delete(path: Path) -> None:
        if os.path.normcase(os.path.abspath(path)) in keep or not _inside(path, out_dir):
            return
        try:
            if path.is_file():
                path.unlink()
                removed.append(path)
        except OSError:
            pass

    for raw in dict.fromkeys(candidates):
        delete(Path(raw))
    try:
        listing = list(out_dir.iterdir()) if out_dir.is_dir() else []
    except OSError:
        listing = []
    for raw in job.artifacts:  # fragmentos sueltos: «archivo.mp4.part-Frag12»
        prefix = Path(raw).name + ".part-Frag"
        for entry in listing:
            if entry.name.startswith(prefix):
                delete(entry)
    job.artifacts.clear()
    return removed


# ============================================================================
# IDIOMAS DE LA INTERFAZ (1.3.5)
# ============================================================================
# El código está escrito en español. Cada texto se traduce al dibujarse (botones, menús, títulos, ventanas de aviso,
# mensajes y registro) con los catálogos de la carpeta «idiomas» (español → otro idioma; los genera
# herramientas/traducir_idiomas.py). Lo que no está en el catálogo se queda en español. Los valores internos
# (formatos, calidades guardadas…) no se tocan: solo lo que se ve.
IDIOMAS_UI = {"es": "Español", "en": "English", "pt": "Português", "fr": "Français", "it": "Italiano",
              "de": "Deutsch", "nl": "Nederlands", "pl": "Polski", "ru": "Русский", "uk": "Українська",
              "tr": "Türkçe", "ca": "Català", "ro": "Română", "cs": "Čeština", "sv": "Svenska",
              "id": "Bahasa Indonesia", "ja": "日本語", "ko": "한국어", "zh": "中文"}
IDIOMA: dict = {"codigo": "es", "exacto": {}, "plantillas": {}, "cache": {}}
_PH_IDIOMA = re.compile(r"\{(\d+)\}")
SIN_TRADUCIR = "\u2060"        # al final de un texto: no se traduce (p. ej. el nombre de cada idioma en su idioma)


def carpeta_idiomas() -> Path | None:
    for c in [LA_KASITA / "idiomas"] + ([Path(sys._MEIPASS) / "idiomas"] if hasattr(sys, "_MEIPASS") else []):
        if c.is_dir():
            return c
    return None


def idioma_del_sistema() -> str:
    """El idioma de Windows (o de LANG en Linux/macOS) si YTLoader lo tiene; si no, inglés."""
    codigo = ""
    try:
        if ES_BENTANITAS:
            import ctypes
            codigo = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        else:
            codigo = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    except Exception:
        codigo = ""
    codigo = codigo.split("_")[0].split(".")[0].split("-")[0].lower()
    return codigo if codigo in IDIOMAS_UI else ("es" if not codigo else "en")


def cargar_idioma(codigo: str) -> None:
    IDIOMA.update(codigo="es", exacto={}, plantillas={}, cache={})
    carpeta = carpeta_idiomas()
    if codigo == "es" or codigo not in IDIOMAS_UI or carpeta is None:
        return
    try:
        datos = json.loads((carpeta / f"{codigo}.json").read_text(encoding="utf-8"))
    except Exception:
        return
    exacto: dict = {}
    plantillas: dict = {}
    for es, otro in datos.items():
        if not isinstance(es, str) or not isinstance(otro, str):
            continue
        if not _PH_IDIOMA.search(es):
            exacto[es] = otro
            continue
        partes = re.split(r"(\{\d+\})", es)
        orden, patron, literal = [], "", 0
        for p in partes:
            m = _PH_IDIOMA.fullmatch(p)
            if m:
                orden.append(int(m.group(1)))
                patron += "(.*?)"
            else:
                p = p.replace("{{", "{").replace("}}", "}")
                patron += re.escape(p)
                literal += len(p)
        cubo = partes[0][:2] if partes[0] else ""
        plantillas.setdefault(cubo, []).append((literal, re.compile(patron, re.S), orden, otro))
    for lista in plantillas.values():
        lista.sort(key=lambda x: -x[0])          # la más concreta primero
    IDIOMA.update(codigo=codigo, exacto=exacto, plantillas=plantillas)


def _tr_uno(t: str) -> str | None:
    ex = IDIOMA["exacto"]
    r = ex.get(t)
    if r is not None:
        return r
    s = t.strip()
    if s and s != t and s in ex:
        return t[:len(t) - len(t.lstrip())] + ex[s] + t[len(t.rstrip()):]
    for _l, patron, orden, otro in IDIOMA["plantillas"].get(t[:2], []) + IDIOMA["plantillas"].get("", []):
        m = patron.fullmatch(t)
        if m:
            valores = {i: ex.get(v, v) for i, v in zip(orden, m.groups())}
            return _PH_IDIOMA.sub(lambda x: valores.get(int(x.group(1)), x.group(0)), otro) \
                .replace("{{", "{").replace("}}", "}")
    return None


def tr(texto):
    """El texto en el idioma elegido (si no está en el catálogo, tal cual)."""
    if IDIOMA["codigo"] == "es" or not isinstance(texto, str) or len(texto) < 2 or texto.startswith("["):
        return texto
    if texto.endswith(SIN_TRADUCIR):
        return texto[:-1]
    cache = IDIOMA["cache"]
    if texto in cache:
        return cache[texto]
    r = _tr_uno(texto)
    if r is None:
        r = "\n".join(_tr_uno(l) or l for l in texto.split("\n")) if "\n" in texto else texto
    if len(cache) > 4000:
        cache.clear()
    cache[texto] = r
    return r


def _instalar_traduccion() -> None:
    """Engancha la traducción a Tk: texto de widgets, menús, pestañas, columnas, títulos y ventanas de aviso."""
    claves = ("text", "label", "title", "-text", "-label", "-title")

    def traducir_dict(d):
        if not isinstance(d, dict) or IDIOMA["codigo"] == "es" or not any(k in d for k in claves):
            return d
        return {k: (tr(v) if k in claves and isinstance(v, str) else v) for k, v in d.items()}

    opciones = tk.Misc._options

    def _options(self, cnf, kw=None):
        return opciones(self, traducir_dict(cnf), traducir_dict(kw))
    tk.Misc._options = _options

    formato = ttk._format_optdict

    def _format_optdict(optdict, script=False, ignore=None):
        return formato(traducir_dict(optdict), script, ignore)
    ttk._format_optdict = _format_optdict

    titulo = tk.Wm.wm_title

    def wm_title(self, string=None):
        return titulo(self, tr(string) if isinstance(string, str) else string)
    tk.Wm.wm_title = tk.Wm.title = wm_title

    _instalar_combos()

    mostrar = messagebox._show

    def _show(title=None, message=None, *args, **kw):
        if "detail" in kw:
            kw["detail"] = tr(kw["detail"])
        return mostrar(tr(title), tr(message), *args, **kw)
    messagebox._show = _show


class TextoVar(tk.StringVar):
    """Variable de un texto que se ve (estado, contadores…): se traduce cada vez que cambia."""

    def __init__(self, master=None, value=None, name=None) -> None:
        super().__init__(master, tr(value) if isinstance(value, str) else value, name)

    def set(self, value) -> None:
        super().set(tr(value) if isinstance(value, str) else value)


def _instalar_combos() -> None:
    """Listas desplegables: se ven traducidas, pero el programa sigue recibiendo el valor original en español
    (así lo guardado en config.json vale para cualquier idioma)."""
    C = ttk.Combobox
    iniciar, configurar, leer, poner = C.__init__, C.configure, C.get, C.set

    def traducidos(self, valores):
        if valores is None or isinstance(valores, str):
            return valores
        inverso = self.__dict__.setdefault("_tr_inverso", {})
        salida = []
        for v in valores:
            if isinstance(v, str):
                t = tr(v)
                inverso[t] = v
                salida.append(t)
            else:
                salida.append(v)
        return salida

    def original(self, texto):
        return self.__dict__.get("_tr_inverso", {}).get(texto, texto) if isinstance(texto, str) else texto

    def enlazar(self, var, master):
        """Una variable «visible» (traducida) por lista; sigue a la variable original aunque se cambie después."""
        previo = self.__dict__.get("_tr_enlace")
        if previo:
            try:
                previo[0].trace_remove("write", previo[1])
            except (tk.TclError, ValueError):
                pass
        visible = self.__dict__.get("_tr_visible")
        if visible is None:
            visible = tk.StringVar(master=master)
            self._tr_visible = visible

            def desde_visible(*_a) -> None:
                actual = self.__dict__.get("_tr_var")
                if actual is None or self.__dict__.get("_tr_bloqueo"):
                    return
                self._tr_bloqueo = True
                try:
                    actual.set(original(self, visible.get()))
                except tk.TclError:
                    pass
                finally:
                    self._tr_bloqueo = False
            visible.trace_add("write", desde_visible)
        self._tr_var = var

        def desde_original(*_a) -> None:
            if self.__dict__.get("_tr_bloqueo"):
                return
            self._tr_bloqueo = True
            try:
                visible.set(tr(str(var.get())))
            except tk.TclError:
                pass
            finally:
                self._tr_bloqueo = False
        self._tr_enlace = (var, var.trace_add("write", desde_original))
        desde_original()
        return visible

    def preparar(self, opciones: dict, master) -> dict:
        if IDIOMA["codigo"] == "es" or not opciones:
            return opciones
        opciones = dict(opciones)
        if "values" in opciones:
            opciones["values"] = traducidos(self, opciones["values"])
        if isinstance(opciones.get("textvariable"), tk.Variable):
            opciones["textvariable"] = enlazar(self, opciones["textvariable"], master)
        return opciones

    def __init__(self, master=None, **kw):
        iniciar(self, master, **preparar(self, kw, master))

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            cnf = preparar(self, cnf, self)
        return configurar(self, cnf, **preparar(self, kw, self))

    def get(self):
        return original(self, leer(self))

    def set(self, value):
        return poner(self, tr(value) if isinstance(value, str) else value)

    C.__init__ = __init__
    C.configure = C.config = configure
    C.get = get
    C.set = set


try:
    _instalar_traduccion()
except Exception:            # si una versión de Tk cambia algo, YTLoader sigue (en español)
    pass


def load_config() -> dict:
    try:
        data = json.loads(LA_LIVRETITA.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(data: dict) -> None:
    try:
        LA_LIVRETITA.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        write_crash_log(traceback.format_exc())


def _known_folder(reg_name: str, fallback: str) -> Path:
    """Carpeta de usuario (respeta redirecciones como OneDrive; en Linux, las carpetas XDG del usuario)."""
    if sys.platform == "darwin":  # macOS: ~/Music y ~/Movies
        return Path.home() / ("Music" if "Music" in reg_name else "Movies")
    if not ES_BENTANITAS:
        try:
            xdg = "MUSIC" if "Music" in reg_name else "VIDEOS"
            res = subprocess.run(["xdg-user-dir", xdg], capture_output=True, text=True, timeout=5)
            ruta = Path(res.stdout.strip()) if res.returncode == 0 and res.stdout.strip() else None
            if ruta and ruta != Path.home():
                return ruta
        except Exception:
            pass
        return Path.home() / fallback
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _ = winreg.QueryValueEx(key, reg_name)
        return Path(os.path.expandvars(value))
    except Exception:
        return Path.home() / fallback


def official_dirs() -> tuple[Path, Path]:
    return _known_folder("My Music", "Music"), _known_folder("My Video", "Videos")


def safe_dirname(name: str, fallback: str = "Lista") -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return cleaned[:80] or fallback


def folder_out_dir(folder: Folder) -> Path:
    base = Path(folder.dest) if folder.dest else KIND_DIRS[folder.kind]
    return base / safe_dirname(folder.name)


def job_out_dir(job: Job) -> Path:
    base = Path(job.dest) if job.dest else KIND_DIRS[job.kind]
    if job.folder is not None:
        base = base / safe_dirname(job.folder.name)
    return base


def is_partial(path: Path) -> bool:
    name = path.name.lower()
    return name.endswith((".part", ".ytdl", ".temp")) or ".part-" in name


def iter_temp_files() -> list[Path]:
    if not EL_TIRADERO_DE_VASURA.exists():
        return []
    return [p for p in EL_TIRADERO_DE_VASURA.rglob("*") if p.is_file() and not is_partial(p)]


def unique_path(dest: Path) -> Path:
    if not dest.exists():
        return dest
    for n in itertools.count(1):
        candidate = dest.with_name(f"{dest.stem} ({n}){dest.suffix}")
        if not candidate.exists():
            return candidate
    return dest  # inalcanzable


def purge_leftovers() -> None:
    """Elimina restos parciales y carpetas vacías dentro de temp."""
    if not EL_TIRADERO_DE_VASURA.exists():
        return
    for p in list(EL_TIRADERO_DE_VASURA.rglob("*")):
        if p.is_file() and is_partial(p):
            try:
                p.unlink()
            except OSError:
                pass
    folders = sorted((p for p in EL_TIRADERO_DE_VASURA.rglob("*") if p.is_dir()),
                     key=lambda p: len(p.parts), reverse=True)
    for folder in folders:
        try:
            folder.rmdir()  # solo si está vacía
        except OSError:
            pass


def move_temp_files() -> tuple[int, list[str]]:
    music_dir, video_dir = official_dirs()
    targets = {"music": music_dir, "video": video_dir}
    moved, errors = 0, []
    for kind, src_root in KIND_DIRS.items():
        if not src_root.exists():
            continue
        files = sorted((p for p in src_root.rglob("*") if p.is_file() and not is_partial(p)),
                       key=lambda p: (p.suffix.lower() == ".lrc", p))
        for src in files:
            if not src.exists():                  # un .lrc que ya se fue con su canción
                continue
            dest = unique_path(targets[kind] / src.relative_to(src_root))
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                letra = src.with_suffix(".lrc")
                shutil.move(str(src), str(dest))
                moved += 1
                # si la canción se renombró «(1)», su .lrc también, para que sigan juntos
                if src != letra and letra.is_file() and not dest.with_suffix(".lrc").exists():
                    shutil.move(str(letra), str(dest.with_suffix(".lrc")))
                    moved += 1
            except Exception as exc:
                errors.append(f"{src.name}: {exc}")
    purge_leftovers()
    return moved, errors


def delete_temp_files() -> None:
    shutil.rmtree(EL_TIRADERO_DE_VASURA, ignore_errors=True)


# Alternativa elegida por el usuario (Archivo → ffmpeg). Vacía = se usa el ffmpeg incluido.
FFMPEG_OVERRIDE = ""


def set_ffmpeg_custom(path: str | None) -> None:
    global FFMPEG_OVERRIDE
    FFMPEG_OVERRIDE = path if path and Path(path).is_file() else ""


def ffmpeg_path() -> str | None:
    if FFMPEG_OVERRIDE:
        return FFMPEG_OVERRIDE
    local = LA_KASITA / f"ffmpeg{EXE}"
    if local.is_file():
        return str(local)
    return shutil.which("ffmpeg")


def ffprobe_junto(ruta: str) -> str | None:
    """ffprobe en la misma carpeta que la ffmpeg indicada (mismo nombre con 'ffprobe', o ffprobe.exe)."""
    ff = Path(ruta)
    for candidato in (ff.parent / ff.name.replace("ffmpeg", "ffprobe", 1), ff.parent / "ffprobe.exe",
                      ff.parent / "ffprobe"):
        if candidato.is_file():
            return str(candidato)
    return None


def ffprobe_path() -> str | None:
    """ffprobe junto a la ffmpeg elegida; si no hay, el incluido o el del PATH."""
    if FFMPEG_OVERRIDE and ffprobe_junto(FFMPEG_OVERRIDE):
        return ffprobe_junto(FFMPEG_OVERRIDE)
    local = LA_KASITA / ("ffprobe.exe" if ES_BENTANITAS else "ffprobe")
    if local.is_file():
        return str(local)
    return shutil.which("ffprobe")


def comprobar_ffmpeg(path: str) -> tuple[bool, str]:
    """Ejecuta «<ruta> -version» y comprueba que es ffmpeg de verdad."""
    try:
        res = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=20,
                             creationflags=0x08000000 if ES_BENTANITAS else 0)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"no se pudo ejecutar: {exc}"
    primera = (res.stdout or "").splitlines()[:1]
    if res.returncode != 0 or not primera or not primera[0].lower().startswith("ffmpeg version"):
        return False, "no parece un ejecutable de ffmpeg"
    return True, primera[0]


def read_path_list(list_path: Path) -> list[Path]:
    """Rutas finales que yt-dlp escribió con --print-to-file (solo las que existen)."""
    try:
        text = list_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    files: list[Path] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        path = Path(line)
        if path not in files and path.is_file():
            files.append(path)
    return files


def find_defender() -> Path | None:
    candidates: list[Path] = []
    platform_dir = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Microsoft" / "Windows Defender" / "Platform"
    if platform_dir.is_dir():
        versions = sorted(
            (d for d in platform_dir.iterdir() if d.is_dir()),
            key=lambda d: tuple(int(x) for x in re.findall(r"\d+", d.name)),
            reverse=True,
        )
        candidates += [d / "MpCmdRun.exe" for d in versions]
    candidates.append(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Windows Defender" / "MpCmdRun.exe")
    for exe in candidates:
        if exe.is_file():
            return exe
    return None


def kill_process_tree(proc: subprocess.Popen) -> None:
    """yt-dlp.exe lanza procesos hijos: se cierra todo el árbol."""
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=NO_WINDOW, timeout=15,
            )
        else:
            proc.terminate()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


# ============================================================================
# 3. LECTURA DE DATOS DEL ENLACE (METADATOS + MINIATURA)
# ============================================================================
def _num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _format_bytes(fmt: dict, duration: float) -> int:
    """Tamaño de un formato: dato real, o estimado con la tasa de bits."""
    size = _num(fmt.get("filesize")) or _num(fmt.get("filesize_approx"))
    if size:
        return int(size)
    tbr = _num(fmt.get("tbr"))
    if tbr and duration:
        return int(tbr * 125 * duration)  # kbps → bytes/s = ×125
    return 0


def estimate_sizes(info: dict) -> tuple[int, dict]:
    """(tamaño del mejor audio, {altura_máxima: tamaño de video+audio}) aproximados."""
    duration = _num(info.get("duration"))
    fmts = [f for f in (info.get("formats") or []) if isinstance(f, dict)]

    def has_video(f: dict) -> bool:
        return f.get("vcodec") not in (None, "none")

    def has_audio(f: dict) -> bool:
        return f.get("acodec") not in (None, "none")

    audio_only = [f for f in fmts if has_audio(f) and not has_video(f)]
    video_only = [f for f in fmts if has_video(f) and not has_audio(f)]
    combined = [f for f in fmts if has_video(f) and has_audio(f)]
    heights = set(KE_TAN_VONITO_SE_BE.values())

    if not (audio_only or video_only or combined):
        top = _format_bytes(info, duration)
        return top, {h: top for h in heights}

    best_audio = max(audio_only, key=lambda f: _num(f.get("abr")) or _num(f.get("tbr")), default=None)
    if best_audio is not None:
        size_music = _format_bytes(best_audio, duration)
    elif combined:
        size_music = _format_bytes(max(combined, key=lambda f: _num(f.get("tbr"))), duration)
    else:
        size_music = 0

    def rank(f: dict) -> tuple[float, float]:
        return _num(f.get("height")), _num(f.get("tbr"))

    sizes: dict = {}
    for limit in heights:
        v_ok = [f for f in video_only if not limit or _num(f.get("height")) <= limit]
        c_ok = [f for f in combined if not limit or _num(f.get("height")) <= limit]
        if v_ok:
            total = _format_bytes(max(v_ok, key=rank), duration)
            if best_audio is not None:
                total += _format_bytes(best_audio, duration)
            sizes[limit] = total
        elif c_ok:
            sizes[limit] = _format_bytes(max(c_ok, key=rank), duration)
        elif video_only:  # nada ≤ límite: se usa la más pequeña disponible
            total = _format_bytes(min(video_only, key=rank), duration)
            if best_audio is not None:
                total += _format_bytes(best_audio, duration)
            sizes[limit] = total
        elif combined:
            sizes[limit] = _format_bytes(min(combined, key=rank), duration)
        else:
            sizes[limit] = 0
    return size_music, sizes


def pick_thumbnail(info: dict) -> str:
    thumbs = [t for t in (info.get("thumbnails") or []) if isinstance(t, dict) and t.get("url")]
    medium = [t for t in thumbs if 160 <= _num(t.get("width")) <= 800]
    if medium:
        return str(max(medium, key=lambda t: _num(t.get("width")))["url"])
    if info.get("thumbnail"):
        return str(info["thumbnail"])
    return str(thumbs[-1]["url"]) if thumbs else ""


def summarize_info(info: dict) -> dict:
    """Reduce el JSON de yt-dlp a lo que muestra la tabla."""
    entries = [e for e in (info.get("entries") or []) if isinstance(e, dict)]
    playlist = info.get("_type") == "playlist" or bool(entries)
    title = str(info.get("title") or info.get("id") or "")
    live = bool(info.get("is_live")) or info.get("live_status") == "is_live"
    meta: dict = {"title": title, "playlist": playlist, "thumb": pick_thumbnail(info), "live": live}
    if playlist:
        meta["count"] = int(_num(info.get("playlist_count")) or len(entries))
        meta["duration"] = sum(_num(e.get("duration")) for e in entries)
        meta["music_title"] = title
        meta["size_music"] = 0
        meta["sizes_video"] = {}
        items, seen = [], set()
        for entry in entries:
            url = str(entry.get("url") or entry.get("webpage_url") or "")
            if not url.startswith(("http://", "https://")) or url in seen:
                continue
            seen.add(url)
            items.append({"url": url, "title": str(entry.get("title") or entry.get("id") or url),
                          "duration": _num(entry.get("duration"))})
            if len(items) >= MAX_FOLDER_ITEMS:
                break
        meta["items"] = items
        meta["entry_count"] = len(entries)
        if not meta["thumb"] and entries:
            meta["thumb"] = pick_thumbnail(entries[0])
    else:
        meta["count"] = 1
        meta["duration"] = _num(info.get("duration"))
        meta["size_music"], meta["sizes_video"] = estimate_sizes(info)
        artists = info.get("artists")
        artist = info.get("artist") or (", ".join(map(str, artists)) if isinstance(artists, list) else "")
        track = info.get("track")
        if artist and track:
            meta["music_title"] = f"{artist} – {track}"
        else:
            meta["music_title"] = str(track or title)

        # Detectar subtítulos disponibles (manuales + automáticos)
        subs_dict = info.get("subtitles") or {}
        auto_dict = info.get("automatic_captions") or {}
        combined_subs = sorted(list(set(list(subs_dict.keys()) + list(auto_dict.keys()))))
        meta["available_subs"] = combined_subs
    return meta


def fetch_thumbnail(url: str):
    """Descarga y reduce la miniatura. Devuelve una imagen PIL o None (nunca lanza)."""
    if not (PIL_OK and url):
        return None
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        if is_tiktok_url(url):
            headers["Referer"] = "https://www.tiktok.com/"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as resp:
            data = resp.read(5_000_000)
        image = Image.open(io.BytesIO(data))
        image.load()
        image = image.convert("RGB")
        resample = getattr(Image, "Resampling", Image).LANCZOS
        image.thumbnail(THUMB_SIZE, resample)
        canvas = Image.new("RGB", THUMB_SIZE, (30, 30, 30))
        canvas.paste(image, ((THUMB_SIZE[0] - image.width) // 2, (THUMB_SIZE[1] - image.height) // 2))
        return canvas
    except Exception:
        return None


class MetadataFetcher:
    """Lee título, duración, tamaño y miniatura de cada enlace en segundo plano."""

    def __init__(self, events: "queue.Queue[tuple]", workers: int = 3) -> None:
        self.events = events
        self.tasks: "queue.Queue[Job | None]" = queue.Queue()
        self._procs: set[subprocess.Popen] = set()
        self._lock = threading.Lock()
        self._closing = False
        self._threads = [threading.Thread(target=self._worker, daemon=True) for _ in range(workers)]
        for thread in self._threads:
            thread.start()

    def enqueue(self, job: Job) -> None:
        if job.blocked:  # enlace bloqueado: no se consulta nada del sitio
            return
        self.tasks.put(job)

    def shutdown(self) -> None:
        self._closing = True
        for _ in self._threads:
            self.tasks.put(None)
        with self._lock:
            procs = list(self._procs)
        for proc in procs:
            if proc.poll() is None:
                kill_process_tree(proc)

    def _log(self, text: str, tag: str | None = None) -> None:
        self.events.put(("log", text, tag))

    def _worker(self) -> None:
        while True:
            job = self.tasks.get()
            if job is None or self._closing:
                return
            if job.removed:
                continue
            try:
                self._process(job)
            except Exception:
                write_crash_log(traceback.format_exc())
                self.events.put(("meta", job, None, None))

    def _process(self, job: Job) -> None:
        if rapido is not None and not is_playlist_url(job.url):     # un video suelto de YouTube: basta oEmbed
            corto = rapido.datos(job.url)
            if corto:
                if job.removed or self._closing:
                    return
                meta = {"title": corto["title"], "music_title": corto["title"], "file_title": corto["name"],
                        "playlist": False, "live": False, "duration": 0.0, "count": 1, "size_music": 0,
                        "sizes_video": {}, "available_subs": [], "quick": True}
                self.events.put(("meta", job, meta, fetch_thumbnail(corto["thumbnail"])))
                return
        self.leer_todo(job)

    def leer_todo(self, job: Job) -> None:
        """La lectura completa con yt-dlp (duración, tamaños, directos, subtítulos, listas)."""
        cmd = [str(EL_CHALAM), "--dump-single-json", "--no-warnings", "--skip-download",
               "--flat-playlist", "--ignore-no-formats-error", "--socket-timeout", "20",
               *YOUTUBE_ARGS, *js_runtime_args(), *cookie_args()]
        if not is_playlist_url(job.url):
            cmd.append("--no-playlist")
        cmd.append(job.url)
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        if not EL_CHALAM.is_file() and MDS_OK:
            return self._leer_con_modulo(job)
        try:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace", cwd=str(LA_KASITA), env=env,
                creationflags=NO_WINDOW,
            )
        except OSError as exc:
            self._log(f"No se pudo ejecutar yt-dlp.exe: {exc}", "error")
            self.events.put(("meta", job, None, None))
            return

        with self._lock:
            self._procs.add(proc)
        try:
            try:
                out, err = proc.communicate(timeout=120)
            except subprocess.TimeoutExpired:
                kill_process_tree(proc)
                out, _ = proc.communicate()
                err = "ERROR: tiempo de espera agotado (120 s)"
        finally:
            with self._lock:
                self._procs.discard(proc)
        if job.removed or self._closing:
            return

        info = None
        if proc.returncode == 0 and out.strip():
            try:
                info = json.loads(out)
            except ValueError:
                info = None
        self._entregar(job, info, err)

    def _leer_con_modulo(self, job: Job) -> None:
        """Lo mismo sin yt-dlp.exe: con yt-dlp como biblioteca (la de ytl-mds)."""
        info, err = None, ""
        try:
            yt_dlp = mds_importar_yt_dlp()
            _export_js_runtime()
            from ytl_mds.motor import _runtimes_js
            opciones = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": "in_playlist",
                        "noplaylist": not is_playlist_url(job.url), "ignore_no_formats_error": True,
                        "socket_timeout": 20, **_runtimes_js()}
            with yt_dlp.YoutubeDL(opciones) as ydl:
                info = ydl.sanitize_info(ydl.extract_info(job.url, download=False))
        except Exception as exc:
            err = f"ERROR: {exc}"
        if not (job.removed or self._closing):
            self._entregar(job, info, err)

    def _entregar(self, job: Job, info: object, err: str) -> None:
        if not isinstance(info, dict):
            lines = [ln.strip() for ln in (err or "").splitlines() if ln.strip()]
            detail = next((ln for ln in lines if ln.startswith("ERROR")), lines[-1] if lines else "sin detalles")
            self._log(f"⚠ No se pudieron leer los datos de {job.url}\n   {detail[:300]}", "warn")
            for hint in failure_hints(job.url, detail):
                self._log("   💡 " + hint, "dim")
            self.events.put(("meta", job, None, None))
            return

        meta = summarize_info(info)
        image = fetch_thumbnail(meta.pop("thumb", ""))
        self.events.put(("meta", job, meta, image))


# ============================================================================
# 4. CONSTRUCTOR DE COMANDOS Y MOTOR DE DESCARGA
# ============================================================================
_CON_PORTADA = {".mp3", ".m4a", ".flac", ".ogg", ".opus", ".wav"}
_EXT_CANCION = {"." + e for e in (*SAVORES_DE_RUIDO, "webm")}


def extra_spec(job: Job) -> tuple[str, list[str]] | None:
    """Devuelve (extensión, argumentos ffmpeg) si el formato requiere conversión propia."""
    table = EXTRA_AUDIO if job.kind == "music" else EXTRA_VIDEO
    return table.get(job.fmt)


# Velocidad de descarga (Ver → Velocidad de descarga): conexiones a la vez por archivo.
# yt-dlp: trozos (fragmentos DASH/HLS) que baja en paralelo; ytl-mds: su perfil de energía.
VELOCIDADES = {"ahorro": ("🔋 Ahorro (2 conexiones)", 2),
               "equilibrado": ("⚖ Equilibrado (4 conexiones)", 4),
               "rendimiento": ("🚀 Rápido (8 conexiones)", 8)}
LAZ_PATITAZ = {"perfil": "equilibrado", "workers": 4}    # «personalizado»: el número de «workers» (1-16)
# Fluidez del video (Ver → Fluidez del video): 0 = lo que haya; 60/120 = se prefiere (si no existe, la mejor)
FPS_OPCIONES = {0: "Normal (la que tenga el video)", 60: "60 fps", 120: "120 fps (si el video los tiene)"}
LOZ_PARPADEOZ = {"fps": 0}
# Códec de video (Ver → Códec de video): «fluido» = VP9 antes que AV1/HDR; «calidad» = el mejor que haya (AV1/HDR)
CODEC_OPCIONES = {"fluido": "▶ Fluido en esta PC (VP9, recomendado)", "calidad": "💎 Máxima calidad (AV1 / HDR)"}
EL_ESPRIMIDOR = {"modo": "fluido"}
# Canales de audio (Ver → Canales de audio): se aplican a música y video al terminar la descarga
CANALES_OPCIONES = {"original": "Original (sin cambios)", "estereo": "🎧 Estéreo (2 canales)", "mono": "🔈 Mono (1 canal)"}
LAS_VOSINAS = {"modo": "estereo"}
# Códec con el que se rehace solo la pista de audio, según el contenedor
_CODEC_AUDIO = {".mp3": ["-c:a", "libmp3lame", "-q:a", "2"], ".m4a": ["-c:a", "aac", "-b:a", "192k"],
                ".mp4": ["-c:a", "aac", "-b:a", "192k"], ".mov": ["-c:a", "aac", "-b:a", "192k"],
                ".mkv": ["-c:a", "aac", "-b:a", "192k"], ".aac": ["-c:a", "aac", "-b:a", "192k"],
                ".webm": ["-c:a", "libopus", "-b:a", "128k"], ".opus": ["-c:a", "libopus", "-b:a", "128k"],
                ".ogg": ["-c:a", "libvorbis", "-q:a", "5"], ".flac": ["-c:a", "flac"],
                ".wav": ["-c:a", "pcm_s16le"], ".aiff": ["-c:a", "pcm_s16be"]}


def canales_del_archivo(ruta: Path) -> list[int]:
    """Canales de cada pista de audio (vacío si no hay audio o no hay ffprobe)."""
    probe = ffprobe_path()
    if not probe:
        return []
    try:
        r = subprocess.run([probe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=channels",
                            "-of", "csv=p=0", str(ruta)], capture_output=True, text=True, timeout=60,
                           creationflags=NO_WINDOW)
        return [int(x) for x in r.stdout.split() if x.strip().isdigit()]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def conexiones() -> int:
    if LAZ_PATITAZ["perfil"] == "personalizado":
        return max(1, min(16, int(LAZ_PATITAZ.get("workers") or 4)))
    return VELOCIDADES.get(LAZ_PATITAZ["perfil"], VELOCIDADES["equilibrado"])[1]


def build_command(job: Job, out_dir: Path, list_path: Path, cover: bool = True,
                  info_path: Path | None = None) -> list[str]:
    # Preferencia independiente: permite quitar el prefijo 001 - de los archivos de playlist.
    # Se lee de la configuración existente para no alterar el motor ni las estructuras de Job.
    numbering_enabled = bool(load_config().get("playlist_numbering", True))
    if job.playlist and numbering_enabled:
        template = "%(playlist_title|Lista)s/%(playlist_index)03d - %(title).120s.%(ext)s"
    elif job.playlist:
        template = "%(playlist_title|Lista)s/%(title).120s.%(ext)s"
    else:
        template = "%(title).120s.%(ext)s"
    cmd = [
        str(EL_CHALAM), "--newline", "--no-colors", "--windows-filenames", "--ignore-errors",
        "--retries", "5", "--fragment-retries", "5",
        "--yes-playlist" if job.playlist else "--no-playlist",
        "-P", str(out_dir), "-o", template,
        # Ruta final de cada archivo (para convertir extras y para el escaneo).
        "--print-to-file", "after_move:filepath", str(list_path),
    ]
    if info_path is not None:
        cmd += ["--print-to-file", INFO_LETRA, str(info_path)]
    cmd += YOUTUBE_ARGS + js_runtime_args() + cookie_args()
    if job.live:
        # En directo se conserva el .part (MPEG-TS, reproducible) para poder finalizarlo al detener.
        cmd += ["--hls-use-mpegts"]
    else:
        cmd += ["--concurrent-fragments", str(conexiones())]
    if FFMPEG_OVERRIDE:
        cmd += ["--ffmpeg-location", FFMPEG_OVERRIDE]
    elif (LA_KASITA / f"ffmpeg{EXE}").is_file():
        # La ruta exacta del .exe, no la carpeta: si junto a él hay una carpeta «ffmpeg», yt-dlp la toma por el
        # programa, cree que no hay ffmpeg y deja el video y el audio sin unir (sin sonido).
        cmd += ["--ffmpeg-location", str(LA_KASITA / f"ffmpeg{EXE}")]

    if job.kind == "music":
        audio_fmt = "flac" if job.fmt in EXTRA_AUDIO else AUDIO_NATIVE.get(job.fmt, "mp3")
        cmd += ["-f", "bestaudio/best", "-x", "--audio-format", audio_fmt]
        if audio_fmt in ("mp3", "aac", "m4a", "opus", "vorbis"):
            cmd += ["--audio-quality", KE_TAN_VONITO_SUENA.get(job.quality, "0")]
        if cover and job.cover and audio_fmt in COVER_FORMATS and not job.live:
            # Carátula = miniatura del video (JPG cuadrado) + título/artista en las etiquetas.
            cmd += ["--embed-thumbnail", "--convert-thumbnails", "jpg", "--embed-metadata"]
            if not LAZ_PORTADITAZ["completas"]:
                cmd += ["--ppa", COVER_PPA]
    else:
        height = KE_TAN_VONITO_SE_BE.get(job.quality, 0)
        multi = bool(getattr(job, "audio_multistreams", False))
        a_langs = getattr(job, "audio_langs", "all").strip()

        # Configuración del selector de flujo y multiaudio
        if multi:
            cmd += ["--audio-multistreams"]
            if a_langs and a_langs != "all":
                # Seleccionar audios específicos con mergeall
                audio_sel = f"mergeall[vcodec=none][language^={a_langs}]"
            else:
                # Descargar TODAS las pistas de doblaje/audio disponibles
                audio_sel = "mergeall[format_id~=251]/mergeall[format_id~=140]/mergeall[vcodec=none]"
            if height:
                selector = f"bv*[height<={height}]+{audio_sel}/bv*[height<={height}]+ba/b"
            else:
                selector = f"bv*+{audio_sel}/bv*+ba/b"
        elif a_langs and a_langs != "all":
            # Idioma de audio preferido específico (ej. es, en)
            if height:
                selector = f"bv*[height<={height}]+ba[language^={a_langs}]/bv*[height<={height}]+ba/b"
            else:
                selector = f"bv*+ba[language^={a_langs}]/bv*+ba/b"
        elif job.live:
            # Un solo flujo ya mezclado: así lo grabado queda reproducible aunque se detenga.
            selector = f"b[height<={height}]/b/bv*+ba" if height else "b/bv*+ba"
        elif height:
            # Si el sitio no ofrece nada ≤ a esa altura (p. ej. TikTok), toma la más pequeña disponible.
            selector = f"bv*[height<={height}]+ba/b[height<={height}]/wv*+wa/w"
        else:
            selector = "bv*+ba/b"
        fps = int(LOZ_PARPADEOZ["fps"] or 0)
        if fps and not job.live and not multi and not (a_langs and a_langs != "all"):
            # ytl-mds 2.0 (también en el motor clásico): primero 120 → 60 fps, sin bajar de resolución por ello
            filtro = f"[height<={height}]" if height else ""
            selector = "".join(f"bv*{filtro}[fps>={f}]+ba/" for f in (120, 60) if f <= fps) + selector
        cmd += ["-f", selector]
        if job.fmt in EXTRA_VIDEO or job.live:
            cmd += ["--merge-output-format", "mkv"]  # intermedio; luego convierte ffmpeg
        elif job.fmt == "original":
            pass  # sin conversión: yt-dlp elige el contenedor
        else:
            merge = job.fmt if job.fmt in ("mp4", "mkv", "webm") else "mkv"
            # Si se descargan múltiples audios, MKV o MP4 moderno sin -S limitante
            if multi and job.fmt == "mp4":
                cmd += ["--merge-output-format", "mp4"]
            else:
                # --recode-video garantiza el contenedor final exacto (conversión estricta).
                cmd += ["--merge-output-format", merge, "--recode-video", job.fmt]
                fps_s = "fps," if LOZ_PARPADEOZ["fps"] else ""
                fps_s += "vcodec:vp9," if EL_ESPRIMIDOR["modo"] == "fluido" else ""
                if job.fmt == "mp4" and not multi:
                    if height > 1080:
                        # 2K/4K/8K: H.264 no existe a esa resolución; primero la resolución (VP9/AV1 dentro del MP4)
                        cmd += ["-S", f"res,{fps_s}channels:2,acodec:aac"]
                    else:
                        # Prioriza H.264/AAC por compatibilidad (en MP4 limita el tope a ~1080p).
                        cmd += ["-S", f"vcodec:h264,res,{fps_s.replace('vcodec:vp9,', '')}channels:2,acodec:aac"]
                elif not multi:
                    # Audio estéreo antes que 5.1 (E-AC-3/Dolby): muchos reproductores dejan mudo el multicanal
                    cmd += ["-S", f"res,{fps_s}channels:2"]
        if job.subtitles:
            langs = (job.sub_langs or "es,en.*").strip()
            sub_fmt = job.sub_format if job.sub_format in ("srt", "vtt") else "srt"
            # Incluye subtítulos humanos y automáticos cuando la plataforma los ofrece.
            cmd += ["--write-subs", "--write-auto-subs", "--sub-langs", langs,
                    "--sub-format", f"{sub_fmt}/best", "--convert-subs", sub_fmt]
            if job.sub_mode == "embed":
                cmd += ["--embed-subs"]
            elif job.sub_mode == "burn":
                # Se descargan externamente y FFmpeg los quemará después de validar el video.
                cmd += ["--no-embed-subs"]
    cmd.append(job.url)
    return cmd


# ============================================================================
# Subtítulos con IA: si el video no trae subtítulos en el idioma pedido, Whisper (whisper.cpp, sin internet)
# escribe lo que se dice y, si hace falta, un traductor sin internet (modelos de Argos Translate con
# ctranslate2 + sentencepiece) lo pasa al idioma pedido. Después ffmpeg los junta como pidió el usuario
# (archivo aparte, pista seleccionable o quemados en la imagen).
# ============================================================================
EL_CHIZMOZO = {"activo": True, "modelo": "base", "guardar": None}     # modelo: base (rápido) | small (preciso)
MODELOS_WHISPER = {"base": "⚡ Rápido", "small": "🎯 Preciso (más lento)"}
LA_VODEGA = SONIDOS_DIR.parent                      # %LOCALAPPDATA%\YTLoader
TRADUCTOR_DIR = LA_VODEGA / "traductor"
ARGOS_INDICE = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
IDIOMAS_ISO3 = {"es": "spa", "en": "eng", "pt": "por", "fr": "fra", "it": "ita", "de": "deu", "nl": "nld",
                "ru": "rus", "ja": "jpn", "zh": "zho", "ko": "kor", "ar": "ara", "tr": "tur", "pl": "pol",
                "uk": "ukr", "ca": "cat", "sv": "swe", "hi": "hin", "id": "ind", "vi": "vie"}
_SUBS_IA_VAR = None
_SUBS_MODELO_VAR = None


def subs_modelo_var():
    """Modelo de Whisper elegido (compartido por las pestañas). Guarda el texto visible del combobox."""
    global _SUBS_MODELO_VAR
    if _SUBS_MODELO_VAR is None:
        _SUBS_MODELO_VAR = tk.StringVar(value=MODELOS_WHISPER.get(EL_CHIZMOZO["modelo"], MODELOS_WHISPER["base"]))

        def cambio(*_a) -> None:
            EL_CHIZMOZO["modelo"] = next((k for k, v in MODELOS_WHISPER.items() if v == _SUBS_MODELO_VAR.get()), "base")
            if callable(EL_CHIZMOZO["guardar"]):
                EL_CHIZMOZO["guardar"]()
        _SUBS_MODELO_VAR.trace_add("write", cambio)
    return _SUBS_MODELO_VAR


def subs_ia_var():
    """Casilla «generar con IA» compartida por todas las pestañas (se guarda en config.json)."""
    global _SUBS_IA_VAR
    if _SUBS_IA_VAR is None:
        _SUBS_IA_VAR = tk.BooleanVar(value=bool(EL_CHIZMOZO["activo"]))

        def cambio(*_a) -> None:
            EL_CHIZMOZO["activo"] = bool(_SUBS_IA_VAR.get())
            if callable(EL_CHIZMOZO["guardar"]):
                EL_CHIZMOZO["guardar"]()
        _SUBS_IA_VAR.trace_add("write", cambio)
    return _SUBS_IA_VAR


def _carpetas_whisper() -> list[Path]:
    """Junto al programa (instalado), en los datos del usuario y, al probar desde el código, en deps/<arq>/whisper."""
    arq = "x64" if sys.maxsize > 2 ** 32 else "x86"
    return [LA_KASITA / "whisper", LA_VODEGA / "whisper", LA_KASITA / "deps" / arq / "whisper"]


def whisper_cli() -> Path | None:
    if not KON_OREGOTAS:
        return None
    nombre = "whisper-cli" + EXE
    for carpeta in _carpetas_whisper():
        if (carpeta / nombre).is_file():
            return carpeta / nombre
    encontrado = shutil.which("whisper-cli")
    return Path(encontrado) if encontrado else None


def whisper_modelo() -> Path | None:
    """El modelo elegido (base o small); si no está, el otro."""
    carpetas = _carpetas_whisper()
    orden = ["small", "base"] if EL_CHIZMOZO.get("modelo") == "small" else ["base", "small"]
    for nombre in [f"ggml-{o}{s}.bin" for o in orden for s in ("-q5_1", "")]:
        for c in carpetas:
            if (c / nombre).is_file():
                return c / nombre
    for c in carpetas:
        otros = sorted(c.glob("ggml-*.bin")) if c.is_dir() else []
        if otros:
            return otros[0]
    return None


def traductor_disponible() -> bool:
    try:
        import ctranslate2  # noqa: F401
        import sentencepiece  # noqa: F401
        import sacremoses  # noqa: F401
        import subword_nmt  # noqa: F401
        return True
    except Exception:
        return False


def idiomas_pedidos(sub_langs: str) -> list[str]:
    """«es,en.*» → ['es', 'en']. «all» (o nada válido) → [] = el idioma que se habla en el video."""
    salida: list[str] = []
    for parte in re.split(r"[,\s]+", (sub_langs or "").lower()):
        codigo = re.match(r"^([a-z]{2,3})(?![a-z])", parte.strip("^-"))
        if codigo and codigo.group(1) not in ("all", "liv") and codigo.group(1) not in salida:
            salida.append(codigo.group(1))
    return salida


def _leer_srt(ruta: Path) -> list[tuple[str, str]]:
    """[(tiempos, texto)] de un .srt."""
    bloques = []
    for trozo in re.split(r"\r?\n\s*\r?\n", ruta.read_text(encoding="utf-8", errors="replace").strip()):
        lineas = [l for l in trozo.splitlines() if l.strip()]
        i = next((k for k, l in enumerate(lineas) if "-->" in l), None)
        if i is not None:
            bloques.append((lineas[i].strip(), "\n".join(lineas[i + 1:]).strip()))
    return bloques


def _escribir_srt(ruta: Path, bloques: list[tuple[str, str]]) -> None:
    ruta.write_text("".join(f"{n}\n{t}\n{x}\n\n" for n, (t, x) in enumerate(bloques, 1)), encoding="utf-8")


def _troceador(ruta: Path, origen: str, destino: str):
    """(trocear, juntar) del paquete: SentencePiece (paquetes viejos) o BPE de subword-nmt + Moses (los 1.9)."""
    if (ruta / "sentencepiece.model").is_file():
        import sentencepiece
        sp = sentencepiece.SentencePieceProcessor(model_file=str(ruta / "sentencepiece.model"))
        return ((lambda texto: sp.encode(texto, out_type=str)),
                (lambda piezas: re.sub(r" {2,}", " ", sp.decode(piezas).replace("\u2581", " ")).strip()))
    from sacremoses import MosesDetokenizer, MosesPunctNormalizer, MosesTokenizer
    from subword_nmt.apply_bpe import BPE
    with open(ruta / "bpe.model", encoding="utf-8") as fh:
        bpe = BPE(fh)
    normal, tok, detok = MosesPunctNormalizer(lang=origen), MosesTokenizer(lang=origen), MosesDetokenizer(lang=destino)

    def trocear(texto: str) -> list[str]:
        return bpe.process_line(" ".join(tok.tokenize(normal.normalize(texto), escape=False))).split()

    def juntar(piezas: list[str]) -> str:
        return detok.detokenize(" ".join(piezas).replace("@@ ", "").replace("@@", "").split())
    return trocear, juntar


class TraductorIA:
    """Traduce texto sin internet con los modelos de Argos Translate (se descargan la primera vez)."""

    def __init__(self, log) -> None:
        self.log = log
        self._indice: list | None = None
        self._cargados: dict = {}

    def _paquetes(self) -> list:
        if self._indice is None:
            req = urllib.request.Request(ARGOS_INDICE, headers={"User-Agent": "YTLoader"})
            with urllib.request.urlopen(req, timeout=30) as r:
                self._indice = json.loads(r.read().decode("utf-8"))
        return self._indice

    def _ruta(self, origen: str, destino: str, detener) -> Path | None:
        """Carpeta del modelo origen→destino (lo descarga si falta)."""
        carpeta = TRADUCTOR_DIR / f"{origen}_{destino}"
        listo = next((p for p in carpeta.glob("*") if (p / "model").is_dir() and
                      ((p / "sentencepiece.model").is_file() or (p / "bpe.model").is_file())),
                     None) if carpeta.is_dir() else None
        if listo:
            return listo
        paquete = next((p for p in self._paquetes() if p.get("from_code") == origen and p.get("to_code") == destino), None)
        if paquete is None:
            return None
        url = (paquete.get("links") or [""])[0]
        if not url.startswith("https://"):
            return None
        self.log(f"   🌐 Descargando el traductor {origen}→{destino} (solo la primera vez, unos 100 MB)…", "info")
        TRADUCTOR_DIR.mkdir(parents=True, exist_ok=True)
        tmp = TRADUCTOR_DIR / f"{origen}_{destino}.descargando"
        req = urllib.request.Request(url, headers={"User-Agent": "YTLoader"})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as fh:
            while True:
                if detener():
                    raise InterruptedError
                bloque = r.read(1 << 20)
                if not bloque:
                    break
                fh.write(bloque)
        try:
            with zipfile.ZipFile(tmp) as z:
                for nombre in z.namelist():            # nada fuera de la carpeta (rutas con «..» o absolutas)
                    if nombre.startswith(("/", "\\")) or ".." in Path(nombre).parts:
                        raise ValueError(f"ruta no válida en el paquete: {nombre}")
                z.extractall(carpeta)
        finally:
            tmp.unlink(missing_ok=True)
        return next((p for p in carpeta.glob("*") if (p / "model").is_dir()), None)

    def _par(self, origen: str, destino: str, lineas: list[str], detener) -> list[str]:
        ruta = self._ruta(origen, destino, detener)
        if ruta is None:
            raise LookupError(f"no hay traductor {origen}→{destino}")
        if ruta not in self._cargados:
            import ctranslate2
            self._cargados[ruta] = (ctranslate2.Translator(str(ruta / "model"), device="cpu", compute_type="int8"),
                                    _troceador(ruta, origen, destino))
        traductor, (trocear, juntar) = self._cargados[ruta]
        salida: list[str] = []
        for i in range(0, len(lineas), 32):
            if detener():
                raise InterruptedError
            lote = [trocear(l or " ") for l in lineas[i:i + 32]]
            salida += [juntar(r.hypotheses[0]) for r in traductor.translate_batch(lote, beam_size=2)]
        return salida

    def traducir(self, lineas: list[str], origen: str, destino: str, detener) -> list[str]:
        if origen == destino:
            return lineas
        try:
            return self._par(origen, destino, lineas, detener)
        except LookupError:
            if "en" in (origen, destino):
                raise
            return self._par("en", destino, self._par(origen, "en", lineas, detener), detener)   # pasando por inglés


def subtitulos_del_video(video: Path) -> dict[str, Path]:
    """Subtítulos que ya hay junto al video: {'es': Path(«video.es.srt»), 'en': …}."""
    hay: dict[str, Path] = {}
    for ext in ("srt", "vtt", "ass"):
        for q in video.parent.glob(glob_escape(video.stem) + f".*.{ext}"):
            idioma = q.name[len(video.stem) + 1:-(len(ext) + 1)].lower()
            codigo = re.match(r"[a-z]{2,3}", idioma)
            if codigo and q.stat().st_size > 0:
                hay.setdefault(codigo.group(0), q)
    return hay


def glob_escape(texto: str) -> str:
    return re.sub(r"([\[\]*?])", r"[\1]", texto)


def pistas_subtitulos(video: Path) -> list[str]:
    """Idiomas (2 letras si se puede) de las pistas de subtítulos metidas en el video."""
    probe = ffprobe_path()
    if not probe:
        return []
    try:
        res = subprocess.run([probe, "-v", "error", "-select_streams", "s", "-show_entries", "stream_tags=language",
                              "-of", "csv=p=0", str(video)], capture_output=True, text=True, timeout=60,
                             creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return []
    inverso = {v: k for k, v in IDIOMAS_ISO3.items()}
    return [inverso.get(l.strip().lower(), l.strip().lower()[:2] or "und") for l in res.stdout.splitlines()
            if res.returncode == 0]


class DownloadManager:
    """Ejecuta las descargas en un hilo y comunica el progreso por una cola."""

    def __init__(self, events: "queue.Queue[tuple]") -> None:
        self.events = events
        self.thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self._procs: set = set()                      # procesos en marcha (hasta A_LA_BEZ descargas)
        self._propio = threading.local()              # lo que cada descarga anota de sí misma
        self._lectores: set = set()                   # lecturas completas en curso (para poder detenerlas)
        self._lock = threading.Lock()
        self.pausing = False  # pausa (conserva parciales) en lugar de cancelación
        self.finalize_live = True  # al detener un directo, finalizar lo grabado
        self.batch: list[Job] = []  # tarea actual (para el progreso global)
        self.last_batch: dict = {}  # resultado de la última tarea (lo lee la interfaz)
        self._last_live_emit = 0.0
        self._traductor: TraductorIA | None = None    # subtítulos con IA (se crea al primer uso)

    # cada hilo de descarga tiene los suyos
    @property
    def _last_error(self) -> str:
        return getattr(self._propio, "error", "")

    @_last_error.setter
    def _last_error(self, value: str) -> None:
        self._propio.error = value

    @property
    def _thumb_issue(self) -> bool:
        return getattr(self._propio, "miniatura", False)

    @_thumb_issue.setter
    def _thumb_issue(self, value: bool) -> None:
        self._propio.miniatura = value

    @property
    def _infos(self) -> dict:
        """Datos de cada canción de esta tarea, para buscar su carátula y su letra."""
        if not hasattr(self._propio, "infos"):
            self._propio.infos = {}
        return self._propio.infos

    @property
    def running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def emit(self, *event) -> None:
        self.events.put(event)

    def log(self, text: str, tag: str | None = None) -> None:
        self.emit("log", text, tag)

    def start(self, jobs: list[Job], scan: bool) -> None:
        self.stop_event.clear()
        self.pausing = False
        self.finalize_live = True
        self.batch = list(jobs)
        self.last_batch = {}
        self.thread = threading.Thread(target=self._run, args=(list(jobs), scan), daemon=True)
        self.thread.start()

    def pause(self) -> None:
        """Detiene yt-dlp CONSERVANDO los .part; al reanudar, yt-dlp continúa desde ahí."""
        self.pausing = True
        self.stop(finalize_live=False)

    def stop(self, finalize_live: bool = True) -> None:
        self.finalize_live = finalize_live
        self.stop_event.set()
        with self._lock:
            procs = list(self._procs)
        for proc in procs:
            if proc.poll() is None:
                kill_process_tree(proc)
        with self._lock:
            lectores = list(self._lectores)
        for lector in lectores:
            lector.shutdown()

    def join(self, timeout: float | None = None) -> None:
        if self.thread is not None:
            self.thread.join(timeout)

    # ------------------------------------------------------------------ hilo
    def _run(self, jobs: list[Job], scan: bool) -> None:
        ok = fail = 0
        scan_state = "skipped"
        total = len(jobs)
        finished: list[tuple[Job, list[Path]]] = []
        fallidos: list[Job] = []
        empezadas = 0

        def una(job: Job) -> None:
            """Una descarga completa, en su propio hilo."""
            nonlocal ok, fail, empezadas
            if self.stop_event.is_set() or job.removed:
                return
            with self._lock:
                empezadas += 1
                orden = empezadas
            self.emit("overall", orden, total)
            self.emit("status", job, STATUS_RUNNING)
            self.emit("progress", 0.0, job)
            self._infos.clear()
            job.lyrics, job.covers = [], []
            try:
                if job.quick:
                    self._completar_lectura(job)
                result, files = self._download(job)
                if result == "ok" and files and LAS_VOSINAS["modo"] != "original" and not job.live:
                    files = [self._ajustar_canales(f) for f in files]
                if result == "ok" and files and job.kind == "music" and not job.live:
                    self._poner_portadas(job, files)
                    if LA_LETRITA["activa"] and letras:
                        self._buscar_letras(job, files)
                    job.covers = [f for f in files if leer_caratula(f)]
            except Exception:
                text = traceback.format_exc()
                write_crash_log(text)
                self.log(text, "error")
                result, files = "error", []
            with self._lock:
                if files and result != "cancelled":
                    finished.append((job, files))
                if result == "ok":
                    ok += 1
                elif result != "cancelled":
                    fail += 1
                    job.error_text = self._last_error
                    fallidos.append(job)
            if result == "ok":
                self.emit("status", job, STATUS_OK)
                self.log(f"   📁 Guardado en: {job_out_dir(job)}", "ok")
            elif result == "cancelled":
                self.emit("status", job, STATUS_PAUSED if self.pausing else STATUS_CANCELLED)
            else:
                self.emit("status", job, STATUS_ERROR)

        try:
            self._repartir(jobs, una)
            if scan and finished and not self.stop_event.is_set():
                states = []
                for target in self._scan_targets(finished):
                    if self.stop_event.is_set():
                        break
                    states.append(self._scan(target))
                for level in ("threat", "error", "clean", "skipped"):
                    if level in states:
                        scan_state = level
                        break
        except Exception:
            fail += 1
            text = traceback.format_exc()
            write_crash_log(text)
            self.log(text, "error")
        finally:
            self.last_batch = {"finished": finished, "ok": ok, "fail": fail, "paused": self.pausing, "fallidos": fallidos,
                               "cancelled": self.stop_event.is_set() and not self.pausing}
            self.emit("batch_done", ok, fail, scan_state)

    limite = A_LA_BEZ

    @staticmethod
    def _nombre(job: Job) -> str:
        return (job.file_title or job.title).strip().casefold()

    @staticmethod
    def _va_sola(job: Job) -> bool:
        """Con subtítulos (la IA usa todo el equipo), una lista entera o algo sin título: nada a su lado."""
        return (job.kind == "video" and job.subtitles) or job.playlist or not job.title

    def _repartir(self, jobs: list[Job], una) -> None:
        """Hasta `limite` a la vez: primero la música; dos con el mismo nombre van una detrás de otra."""
        cola = sorted(jobs, key=lambda j: j.kind != "music")
        activas: dict = {}
        with ThreadPoolExecutor(max_workers=self.limite, thread_name_prefix="descarga") as pool:
            while True:
                if self.stop_event.is_set():
                    cola.clear()
                for job in list(cola):
                    if len(activas) >= self.limite or any(self._va_sola(o) for o in activas.values()):
                        break
                    if job.removed:
                        cola.remove(job)
                    elif self._va_sola(job) and activas:
                        break
                    elif not any(job.url == o.url and job.kind == o.kind or self._nombre(job) == self._nombre(o)
                                 for o in activas.values()):
                        cola.remove(job)
                        activas[pool.submit(una, job)] = job
                if not activas:
                    return
                for hecha in wait(activas, timeout=0.3, return_when=FIRST_COMPLETED).done:
                    activas.pop(hecha)
                    hecha.result()

    def _completar_lectura(self, job: Job) -> None:
        """Lo que la lectura rápida no trajo (sobre todo, si es un directo) se lee justo antes de bajarlo."""
        buzon: queue.Queue = queue.Queue()
        lector = MetadataFetcher(buzon, workers=0)
        with self._lock:
            self._lectores.add(lector)
        try:
            lector.leer_todo(job)
        finally:
            with self._lock:
                self._lectores.discard(lector)
        while not buzon.empty():
            evento = buzon.get()
            if evento[0] == "meta" and evento[2] is not None:
                job.live = bool(evento[2].get("live"))
                job.duration = evento[2].get("duration") or job.duration
                self.events.put(evento)
            elif evento[0] == "log":
                self.events.put(evento)
        job.quick = False

    def _poner_portadas(self, job: Job, files: list[Path]) -> None:
        """Cambia la miniatura del video por la carátula cuadrada de YouTube Music, si la hay."""
        if not (job.cover and portada and letras and PIL_OK) or LAZ_PORTADITAZ["completas"]:
            return
        for archivo in (f for f in files if f.suffix.lower() in _CON_PORTADA and f.is_file()):
            if self.stop_event.is_set():
                return
            datos = self._infos.get(archivo.stem) or {}
            vid = str(datos.get("id") or "") if str(datos.get("extractor_key") or "").lower() == "youtube" else ""
            vid = vid or ("" if job.playlist else letras.video_id(job.url))
            if not vid:
                continue                               # no es de YouTube: se queda la miniatura
            self.emit("statusbar", "Buscando la carátula…")
            try:
                titulo, artista = letras.title_and_artist(datos or {"title": job.file_title or job.title})
                url = portada.direccion(vid, titulo, artista)
                if not url:
                    continue
                poner_caratula(archivo, *preparar_caratula(portada.bajar(url), 0))
                self.log(f"🖼 Carátula de YouTube Music: {archivo.name}", "ok")
            except Exception as exc:                   # sin red o formato raro: queda la miniatura
                self.log(f"🖼 Se deja la miniatura en {archivo.name}: {exc}", "dim")

    @staticmethod
    def _scan_targets(finished: list[tuple[Job, list[Path]]]) -> list[Path]:
        """Qué escanear: la carpeta temp completa, o solo lo descargado en carpetas propias."""
        targets: list[Path] = []

        def add(path: Path) -> None:
            if path not in targets:
                targets.append(path)

        for job, files in finished:
            if not job.dest:
                add(EL_TIRADERO_DE_VASURA)
            elif job.playlist or job.folder is not None:
                add(files[0].parent)
            else:
                for file in files:
                    add(file)
        return targets

    def _download(self, job: Job) -> tuple[str, list[Path]]:
        out_dir = job_out_dir(job)
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.log(f"No se pudo usar la carpeta de destino {out_dir}: {exc}", "error")
            return "error", []

        fd, list_name = tempfile.mkstemp(prefix="ytdl_paths_", suffix=".txt")
        os.close(fd)
        list_path = Path(list_name)
        info_path = None
        if job.kind == "music" and not job.live and letras and (LA_LETRITA["activa"] or job.cover):
            info_path = list_path.with_suffix(".info")
        try:
            cmd = build_command(job, out_dir, list_path, info_path=info_path)
            self.log(f"▶ {job.url}", "info")
            self.log(f"   Formato: {job.fmt.upper()}   Destino: {out_dir}", "dim")
            job.base_bytes = job.loaded = job.total = 0.0
            job.error_text = ""
            job.validated = False
            if job.live:
                job.rec_started = time.time()
                job.rec_seconds = 0.0
                self.log("   🔴 Transmisión en vivo: se graba hasta que termine o pulses ⏹ Detener "
                         "(se conservará lo grabado).", "warn")
            result = self._run_ytdlp(cmd, job)
            if (result == "error" and self._thumb_issue and "--embed-thumbnail" in cmd
                    and not self.stop_event.is_set()):
                self.log("   ↻ No se pudo incrustar la carátula; reintentando sin ella…", "warn")
                cmd = build_command(job, out_dir, list_path, cover=False, info_path=info_path)
                result = self._run_ytdlp(cmd, job)
            files = read_path_list(list_path)
            if info_path is not None:
                self._leer_infos(info_path)
            if result == "cancelled" and job.live and self.finalize_live and not self.pausing:
                files = self._finalize_live(job)  # el usuario detuvo el directo: cerrar y validar lo grabado
                result = "ok" if files else "cancelled"
            elif result == "ok" and files:
                result, files = self._verify_outputs(job, files)
            if result == "error":
                for hint in failure_hints(job.url, self._last_error):
                    self.log("   💡 " + hint, "dim")
        finally:
            for temporal in (list_path, info_path):
                try:
                    if temporal is not None:
                        temporal.unlink()
                except OSError:
                    pass

        if result == "ok" and files and job.kind == "video" and job.subtitles and EL_CHIZMOZO["activo"] and KON_OREGOTAS:
            files = self._subtitulos_ia(job, files)
        if result == "ok" and files and job.kind == "video" and job.subtitles and job.sub_mode == "burn":
            files = self._burn_subtitles(job, files)
        if result != "cancelled" and files and extra_spec(job) is not None:
            self.emit("statusbar", f"Convirtiendo a {job.fmt.upper()}…")
            files = self._convert_extras(job, files)
        return result, files

    # ---- letra de las canciones
    def _leer_infos(self, info_path: Path) -> None:
        try:
            lineas = info_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return
        for linea in lineas:
            try:
                datos = json.loads(linea)
                self._infos[Path(datos["filepath"]).stem] = datos    # por nombre sin extensión: aiff/wma la cambian
            except (ValueError, KeyError, TypeError):
                continue

    def _buscar_letras(self, job: Job, files: list[Path]) -> None:
        """Busca y guarda la letra de cada canción. La descarga ya está bien: si algo falla, solo se anota."""
        canciones = [f for f in files if f.suffix.lower() in _EXT_CANCION and f.is_file()]
        for archivo in canciones:
            if self.stop_event.is_set():
                break
            self.emit("statusbar", "Buscando la letra…")
            try:
                datos = self._infos.get(archivo.stem) or {}
                info = dict(datos) if datos else {"title": job.title or archivo.stem, "duration": job.duration}
                vid = str(datos.get("id") or "") if str(datos.get("extractor_key") or "").lower() == "youtube" else ""
                info["video_id"] = vid or ("" if job.playlist else letras.video_id(job.url))
                if not info.get("duration"):
                    import mutagen
                    info["duration"] = getattr(getattr(mutagen.File(archivo), "info", None), "length", 0)
                limite = time.monotonic() + 40          # con la red muy lenta no se queda esperando para siempre
                ficha = letras.apply(str(archivo), info,
                                     detener=lambda: self.stop_event.is_set() or time.monotonic() > limite)
            except Exception:
                write_crash_log(traceback.format_exc())
                ficha = {"path": str(archivo), "source": "", "text": "", "lrc": "",
                         "notes": ["No se pudo buscar la letra."]}
            ficha["info"] = info
            job.lyrics.append(ficha)
            if ficha["text"]:
                tiempos = "con tiempos" if letras.timed_lines(ficha["text"]) else "sin tiempos"
                self.log(f"📝 Letra de {archivo.name}: {ficha['source']} ({tiempos})", "ok")
            else:
                self.log(f"📝 Sin letra: {archivo.name}", "warn")
            for nota in ficha["notes"]:
                self.log("   " + tr(nota), "dim")

    # ---- canales de audio (estéreo / mono)
    def _ajustar_canales(self, ruta: Path) -> Path:
        """Pasa el audio a estéreo (solo si tiene más de 2 canales) o a mono; el video no se toca."""
        objetivo = 1 if LAS_VOSINAS["modo"] == "mono" else 2
        codec = _CODEC_AUDIO.get(ruta.suffix.lower())
        canales = canales_del_archivo(ruta) if ruta.is_file() else []
        ffmpeg = ffmpeg_path()
        if not codec or not ffmpeg or not canales:
            return ruta
        if all(c == objetivo for c in canales) or (objetivo == 2 and all(c <= 2 for c in canales)):
            return ruta                       # ya está como se pidió (un audio mono no se «inventa» en estéreo)
        nombre = "mono" if objetivo == 1 else "estéreo"
        self.emit("statusbar", f"Pasando el audio a {nombre}…")
        temp_out = ruta.with_name(ruta.stem + ".ytl-canales" + ruta.suffix)
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(ruta), "-map", "0", "-c", "copy",
               *codec, "-ac", str(objetivo)]
        if ruta.suffix.lower() == ".mp3":
            cmd += ["-id3v2_version", "3"]
        cmd.append(str(temp_out))
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=3600, creationflags=NO_WINDOW)
            ok = r.returncode == 0 and temp_out.is_file() and temp_out.stat().st_size > 0
        except (OSError, subprocess.SubprocessError):
            ok, r = False, None
        if ok:
            os.replace(temp_out, ruta)
            self.log(f"   🎧 Audio pasado a {nombre}: {ruta.name}", "ok")
        else:
            temp_out.unlink(missing_ok=True)
            detalle = r.stderr.decode("utf-8", "replace")[-300:] if r is not None else ""
            self.log(f"   ⚠ No se pudo pasar el audio a {nombre}; se deja como estaba. {detalle}", "warn")
        return ruta

    # ---- subtítulos con IA (Whisper + traductor sin internet)
    def _subtitulos_ia(self, job: Job, files: list[Path]) -> list[Path]:
        """Genera los subtítulos que falten en los idiomas pedidos; deja el video como estaba si algo falla."""
        detener = self.stop_event.is_set
        pedidos = idiomas_pedidos(job.sub_langs)
        cli, modelo, ffmpeg = whisper_cli(), whisper_modelo(), ffmpeg_path()
        for video in files:
            if detener():
                break
            if not video.is_file() or video.suffix.lower() not in (".mp4", ".mkv", ".webm", ".mov"):
                continue
            hay = set(subtitulos_del_video(video)) | set(pistas_subtitulos(video))
            faltan = [l for l in pedidos if l not in hay] if pedidos else ([] if hay else ["*"])
            if not faltan:
                continue
            if not (cli and modelo and ffmpeg):
                que = "Whisper" if not (cli and modelo) else "FFmpeg"
                self.log(f"⚠ {video.name} no trae subtítulos ({', '.join(faltan)}) y no se pueden generar: "
                         f"falta {que}.", "warn")
                continue
            carpeta_tmp = Path(tempfile.mkdtemp(prefix="ytl_whisper_"))
            try:
                srt_hablado, hablado = self._transcribir(video, cli, modelo, ffmpeg, carpeta_tmp)
                nuevos: list[tuple[str, Path]] = []
                for idioma in faltan:
                    destino = hablado if idioma == "*" else idioma
                    ruta = video.with_name(f"{video.stem}.{destino}.srt")
                    if destino in hay or ruta.exists() or destino in (n for n, _r in nuevos):
                        continue
                    if destino == hablado:
                        shutil.copyfile(srt_hablado, ruta)
                    elif hablado == "und" or not traductor_disponible():
                        self.log(f"   ⚠ No se pueden traducir los subtítulos a «{destino}» "
                                 f"({'no se reconoció el idioma' if hablado == 'und' else 'falta el traductor en esta versión'}); "
                                 f"se guardan en el idioma del video.", "warn")
                        destino = hablado
                        ruta = video.with_name(f"{video.stem}.{destino}.srt")
                        if ruta.exists() or destino in (n for n, _r in nuevos):
                            continue
                        shutil.copyfile(srt_hablado, ruta)
                    else:
                        if self._traductor is None:
                            self._traductor = TraductorIA(self.log)
                        bloques = _leer_srt(srt_hablado)
                        self.emit("statusbar", f"Traduciendo subtítulos a «{destino}»…")
                        textos = self._traductor.traducir([x for _t, x in bloques], hablado, destino, detener)
                        _escribir_srt(ruta, [(t, x) for (t, _x), x in zip(bloques, textos)])
                    nuevos.append((destino, ruta))
                    self.log(f"   ✨ Subtítulos «{destino}» generados con IA: {ruta.name}", "ok")
                if job.sub_format == "vtt":
                    convertidos = []
                    for idioma, ruta in nuevos:
                        vtt = ruta.with_suffix(".vtt")
                        r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(ruta), str(vtt)],
                                           capture_output=True, timeout=120, creationflags=NO_WINDOW)
                        if r.returncode == 0 and vtt.is_file():
                            ruta.unlink(missing_ok=True)
                            ruta = vtt
                        convertidos.append((idioma, ruta))
                    nuevos = convertidos
                if job.sub_mode == "embed" and nuevos:
                    self._meter_subtitulos(video, nuevos, ffmpeg)
            except InterruptedError:
                break
            except Exception as exc:
                self.log(f"⚠ No se pudieron generar los subtítulos con IA de {video.name}: {exc}", "warn")
                write_crash_log(traceback.format_exc())
            finally:
                shutil.rmtree(carpeta_tmp, ignore_errors=True)
        return files

    def _transcribir(self, video: Path, cli: Path, modelo: Path, ffmpeg: str, tmp: Path) -> tuple[Path, str]:
        """Audio del video → .srt en el idioma hablado. Devuelve (ruta, código del idioma o «und»)."""
        self.log(f"🎙 {video.name}: no trae subtítulos; escuchando el audio con Whisper ({modelo.stem})…", "info")
        self.emit("statusbar", "Generando subtítulos con IA: preparando el audio…")
        wav = tmp / "audio.wav"
        r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-vn", "-ac", "1",
                            "-ar", "16000", "-c:a", "pcm_s16le", str(wav)],
                           capture_output=True, timeout=7200, creationflags=NO_WINDOW)
        if r.returncode != 0 or not wav.is_file():
            raise RuntimeError("FFmpeg no pudo sacar el audio: " + r.stderr.decode("utf-8", "replace")[-300:])
        hilos = max(1, min(8, os.cpu_count() or 2))
        cmd = [str(cli), "-m", str(modelo), "-f", str(wav), "-l", "auto", "-osrt", "-of", str(tmp / "subs"),
               "-t", str(hilos), "-pp"]
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=NO_WINDOW, cwd=str(cli.parent))
        with self._lock:
            self._procs.add(proc)
        hablado, ultimo = "und", -1
        try:
            for linea in io.TextIOWrapper(proc.stdout, encoding="utf-8", errors="replace"):
                if self.stop_event.is_set():
                    proc.kill()
                    raise InterruptedError
                m = re.search(r"auto-detected language:\s*([a-z]{2,3})", linea)
                if m:
                    hablado = m.group(1)
                    self.log(f"   Idioma que se habla: «{hablado}».", "dim")
                m = re.search(r"progress\s*=\s*(\d+)%", linea)
                if m and int(m.group(1)) != ultimo:
                    ultimo = int(m.group(1))
                    self.emit("statusbar", f"Generando subtítulos con IA… {ultimo}%")
            proc.wait(timeout=60)
        finally:
            with self._lock:
                self._procs.discard(proc)
        if self.stop_event.is_set():
            raise InterruptedError
        srt = tmp / "subs.srt"
        if proc.returncode != 0 or not srt.is_file():
            raise RuntimeError(f"Whisper terminó con código {proc.returncode}")
        if not _leer_srt(srt):
            raise RuntimeError("Whisper no encontró voz en el audio")
        return srt, hablado

    def _meter_subtitulos(self, video: Path, nuevos: list[tuple[str, Path]], ffmpeg: str) -> None:
        """Pista seleccionable: mete los .srt/.vtt en el video sin recodificar y borra los archivos sueltos."""
        codec = {".mp4": "mov_text", ".mov": "mov_text", ".mkv": "srt", ".webm": "webvtt"}.get(video.suffix.lower())
        if codec is None:
            return
        ya = len(pistas_subtitulos(video))
        temp_out = video.with_name(video.stem + ".ytl-subs" + video.suffix)
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video)]
        for _idioma, ruta in nuevos:
            cmd += ["-i", str(ruta)]
        cmd += ["-map", "0"] + [x for i in range(len(nuevos)) for x in ("-map", str(i + 1))] + ["-c", "copy", "-c:s", codec]
        for i, (idioma, _ruta) in enumerate(nuevos):
            cmd += [f"-metadata:s:s:{ya + i}", f"language={IDIOMAS_ISO3.get(idioma, idioma)}"]
        cmd.append(str(temp_out))
        r = subprocess.run(cmd, capture_output=True, timeout=3600, creationflags=NO_WINDOW)
        if r.returncode == 0 and temp_out.is_file() and temp_out.stat().st_size > 0:
            os.replace(temp_out, video)
            for _idioma, ruta in nuevos:
                ruta.unlink(missing_ok=True)
            self.log(f"   ✔ Subtítulos metidos en {video.name} como pista seleccionable.", "ok")
        else:
            temp_out.unlink(missing_ok=True)
            self.log("   ⚠ No se pudieron meter en el video; se quedan como archivo aparte. "
                     + r.stderr.decode("utf-8", "replace")[-300:], "warn")

    def _burn_subtitles(self, job: Job, files: list[Path]) -> list[Path]:
        """Quema una pista SRT/VTT disponible conservando el original si FFmpeg falla."""
        ffmpeg = ffmpeg_path()
        if not ffmpeg:
            self.log("⚠ Se pidió quemar subtítulos, pero falta FFmpeg; se conserva el video original.", "warn")
            return files
        result = []
        for video in files:
            if not video.is_file() or video.suffix.lower() not in (".mp4", ".mkv", ".webm", ".mov", ".ts", ".avi"):
                result.append(video)
                continue
            candidates = []
            for ext in ("srt", "vtt", "ass", "lrc"):
                candidates.extend(sorted(video.parent.glob(video.stem + f".*.{ext}")))
                exact = video.with_suffix("." + ext)
                if exact.is_file():
                    candidates.append(exact)
            subtitle = next((q for q in candidates if q.is_file() and q.stat().st_size > 0), None)
            if subtitle is None:
                self.log(f"⚠ No se encontró un archivo de subtítulos para quemar en {video.name}; se conserva sin cambios.", "warn")
                result.append(video)
                continue
            temp_out = video.with_name(video.stem + ".ytl-burn" + video.suffix)
            # Escapado del nombre para el filtro subtitles de FFmpeg en Windows y rutas con espacios.
            filter_path = str(subtitle.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
            cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
                   "-vf", f"subtitles='{filter_path}'", "-c:v", "libx264", "-preset", "medium",
                   "-crf", "20", "-c:a", "copy", str(temp_out)]
            self.log(f"🎞 Quemando subtítulos ({subtitle.name}) en {video.name}…", "info")
            try:
                proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      timeout=3600, creationflags=NO_WINDOW, cwd=str(LA_KASITA))
                if proc.returncode == 0 and temp_out.is_file() and temp_out.stat().st_size > 0:
                    os.replace(temp_out, video)
                    self.log(f"✔ Subtítulos quemados en {video.name}.", "ok")
                else:
                    detail = proc.stderr.decode("utf-8", "replace")[-700:] if proc.stderr else "FFmpeg no generó salida"
                    self.log(f"⚠ No se pudieron quemar los subtítulos; se conserva el original. {detail}", "warn")
                    try: temp_out.unlink(missing_ok=True)
                    except OSError: pass
            except Exception as exc:
                self.log(f"⚠ Falló la integración de subtítulos; se conserva el original: {exc}", "warn")
                try: temp_out.unlink(missing_ok=True)
                except OSError: pass
            result.append(video)
        return result

    def _verify_outputs(self, job: Job, files: list[Path]) -> tuple[str, list[Path]]:
        """Nunca se da por completa una descarga con archivos ausentes, vacíos o con su .part pendiente."""
        bad = []
        for file in files:
            try:
                if file.stat().st_size <= 0 or Path(str(file) + ".part").exists():
                    bad.append(file)
            except OSError:
                bad.append(file)
        if bad:
            self._last_error = "ERROR: archivo incompleto o vacío: " + ", ".join(p.name for p in bad)
            self.log("   ⚠ " + self._last_error.replace("ERROR: ", ""), "error")
            return "error", [f for f in files if f not in bad]
        if job.live:
            valid, detail = validate_media_file(files[0])
            if not valid:
                self._last_error = f"ERROR: la grabación no es válida ({detail})"
                self.log("   ⚠ " + self._last_error.replace("ERROR: ", ""), "error")
                return "error", []
            job.validated = True
            self.log(f"   ✔ Grabación validada ({detail}).", "ok")
        return "ok", files

    def _finalize_live(self, job: Job) -> list[Path]:
        """Directo detenido por el usuario: convierte el .part (MPEG-TS) en archivo final y lo valida."""
        parts = []
        for raw in job.artifacts:
            for candidate in (Path(raw + ".part"), Path(raw) if raw.endswith(".part") else None):
                if candidate is not None and candidate.is_file() and candidate.stat().st_size > 0:
                    parts.append(candidate)
        if not parts:
            self.log("   ⚠ No hay nada grabado que conservar.", "warn")
            return []
        part = max(parts, key=lambda p: p.stat().st_size)
        base = Path(str(part)[:-5]) if part.name.endswith(".part") else part
        final = unique_path(base.with_suffix(".ts"))
        try:
            os.replace(part, final)
        except OSError as exc:
            self.log(f"   ⚠ No se pudo finalizar la grabación: {exc}", "error")
            return []
        valid, detail = validate_media_file(final)
        if not valid:
            self.log(f"   ⚠ La grabación finalizada no es válida ({detail}); se conserva en: {final}", "error")
            return []
        job.artifacts.append(str(final))
        job.validated = True
        self.log(f"   ✔ Grabación finalizada y validada ({detail}): {final.name}", "ok")
        return [final]

    def _run_ytdlp(self, cmd: list[str], job: Job) -> str:
        self._last_error = ""
        self._thumb_issue = False
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        try:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                cwd=str(LA_KASITA), env=env, creationflags=NO_WINDOW,
            )
        except OSError as exc:
            self.log(f"No se pudo ejecutar yt-dlp.exe: {exc}", "error")
            return "error"

        with self._lock:
            self._procs.add(proc)
        if self.stop_event.is_set():
            kill_process_tree(proc)
        try:
            assert proc.stdout is not None
            for raw in proc.stdout:
                line = raw.rstrip()
                if not line:
                    continue
                track_artifacts(line, job)
                if line.startswith(("ERROR", "WARNING")):
                    low = line.lower()
                    if line.startswith("ERROR"):
                        self._last_error = line
                    if "thumbnail" in low or "postprocessing" in low or "embed" in low:
                        self._thumb_issue = True
                match = PROGRESS_RE.search(line)
                if match:
                    pct = float(match.group(1))
                    read_progress_stats(line, pct, job)
                    self.emit("progress", pct, job)
                    if pct < 100:
                        continue  # no inundar el registro con cada porcentaje
                elif job.live and read_live_stats(line, job):
                    now = time.monotonic()
                    if now - self._last_live_emit >= 1.0:
                        self._last_live_emit = now
                        self.emit("live", job)
                    continue
                tag = "error" if line.startswith("ERROR") else "warn" if line.startswith("WARNING") else None
                self.log(f"[{job.uid}] {line}" if len(self._procs) > 1 else line, tag)
            proc.wait()
        finally:
            with self._lock:
                self._procs.discard(proc)

        if self.stop_event.is_set():
            return "cancelled"
        return "ok" if proc.returncode == 0 else "error"

    # -------------------------------------------------- conversión con ffmpeg
    def _convert_extras(self, job: Job, files: list[Path]) -> list[Path]:
        spec = extra_spec(job)
        if spec is None:
            return files
        extension, args = spec
        ffmpeg = ffmpeg_path()
        if ffmpeg is None:
            self.log("⚠ No se encontró ffmpeg.exe: se conserva el archivo sin convertir.", "warn")
            return files

        result: list[Path] = []
        for src in files:
            if self.stop_event.is_set() or not src.is_file():
                if src.is_file():
                    result.append(src)
                continue
            dest = unique_path(src.with_suffix(extension))
            self.log(f"🔄 Convirtiendo a {job.fmt.upper()}: {src.name}", "info")
            cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), *args, str(dest)]
            if self._run_ffmpeg(cmd) and dest.is_file():
                try:
                    src.unlink()
                except OSError:
                    pass
                result.append(dest)
            else:
                self.log(f"⚠ No se pudo convertir {src.name}; se conserva el original.", "warn")
                try:
                    dest.unlink()
                except OSError:
                    pass
                result.append(src)
        return result

    def _run_ffmpeg(self, cmd: list[str]) -> bool:
        try:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
            )
        except OSError as exc:
            self.log(f"No se pudo ejecutar ffmpeg: {exc}", "error")
            return False
        with self._lock:
            self._procs.add(proc)
        try:
            output, _ = proc.communicate()
        finally:
            with self._lock:
                self._procs.discard(proc)
        for line in (output or "").splitlines()[-6:]:
            if line.strip():
                self.log("   " + line.strip(), "dim")
        return proc.returncode == 0 and not self.stop_event.is_set()

    # ---------------------------------------------------------- Defender
    def _scan(self, target: Path) -> str:
        exe = find_defender()
        if exe is None:
            self.log("🛡 Windows Defender (MpCmdRun.exe) no encontrado: se omite el escaneo." if ES_BENTANITAS
                     else "🛡 El escaneo con antivirus solo existe en Windows: se omite.", "warn")
            return "skipped"
        self.log(f"🛡 Escaneando con Windows Defender: {target}", "info")
        self.emit("statusbar", "Escaneando con Windows Defender…")
        cmd = [str(exe), "-Scan", "-ScanType", "3", "-File", str(target)]
        try:
            result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                    timeout=3600, creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            self.log("⚠ El escaneo excedió el tiempo máximo (60 min).", "warn")
            return "error"
        except OSError as exc:
            self.log(f"⚠ No se pudo ejecutar Defender: {exc}", "warn")
            return "error"

        try:
            output = result.stdout.decode(locale.getpreferredencoding(False), errors="replace")
        except Exception:
            output = result.stdout.decode("utf-8", errors="replace")
        for line in output.splitlines():
            if line.strip():
                self.log("   " + line.strip(), "dim")

        if result.returncode == 0:
            self.log("✅ Escaneo finalizado: no se detectaron amenazas.", "ok")
            return "clean"
        if result.returncode == 2:
            self.log("🚨 Defender detectó amenazas. Revisa el historial de protección.", "error")
            return "threat"
        self.log(f"⚠ El escaneo terminó con código {result.returncode}.", "warn")
        return "error"


# ── Motor ytl-mds ────────────────────────────────────────────────────────────
ENGINES = {"classic": "Clásico (yt-dlp.exe)", "ytl-mds": "ytl-mds (experimental)"}
MDS_TEMP_DIR = EL_TIRADERO_DE_VASURA / "_ytl-mds"  # parciales de ytl-mds (una carpeta por enlace para poder reanudar)
MDS_AUDIO = ("m4a", "mp3", "flac", "opus", "wav")
MDS_VIDEO = ("mp4", "mkv", "webm")


def mds_available() -> tuple[bool, str]:
    """¿Se puede usar ytl-mds? Devuelve (sí/no, motivo si no)."""
    if not MDS_OK:
        return False, f"No se pudo cargar la carpeta ytl_mds ({MDS_ERROR})."
    try:
        mds_importar_yt_dlp()
    except Exception as exc:
        return False, str(exc)
    return True, ""


def mds_check(job: Job) -> str:
    """Motivo por el que ytl-mds NO cubre esta tarea ('' si la cubre). Lo no cubierto va al motor clásico."""
    if job.live:
        return "transmisión en directo"
    if job.playlist:
        return "lista completa en un solo elemento"
    if LAS_GAYETITAS.get("mode") != "none":
        return "sesión / cookies configuradas"
    if job.kind == "music":
        if job.fmt not in MDS_AUDIO:
            return f"formato {job.fmt.upper()}"
        if not job.cover:
            return "carátula desactivada"
        return ""
    if job.fmt not in MDS_VIDEO:
        return f"formato {job.fmt.upper()}"
    if job.subtitles:
        return "subtítulos"
    if job.audio_multistreams or (job.audio_langs or "all").strip() != "all":
        return "multiaudio / idioma de audio"
    return ""


def mds_task_dir(url: str) -> Path:
    """Misma carpeta que usa MotorYTL para los parciales de un enlace."""
    import hashlib
    return MDS_TEMP_DIR / ("tarea_" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12])


def mds_discard_partials(job: Job) -> list[Path]:
    """Borra la carpeta temporal de ytl-mds de esta tarea (solo dentro de temp/_ytl-mds)."""
    folder = mds_task_dir(job.url)
    if not folder.is_dir() or not _inside(folder, MDS_TEMP_DIR):
        return []
    removed = [p for p in folder.rglob("*") if p.is_file()]
    shutil.rmtree(folder, ignore_errors=True)
    try:
        MDS_TEMP_DIR.rmdir()  # solo si quedó vacía
    except OSError:
        pass
    return removed


class YtlMdsManager(DownloadManager):
    """
    Mismo ciclo que DownloadManager (cola secuencial, estados, escaneo, pausa = detener conservando parciales),
    pero cada tarea se descarga con ytl-mds. Lo que ytl-mds no cubre se delega al motor clásico.
    """

    limite = 1          # ytl-mds comparte su carpeta temporal: de una en una

    def __init__(self, events: "queue.Queue[tuple]") -> None:
        super().__init__(events)
        self._control = None
        # yt-dlp como biblioteca busca deno/ffmpeg en el PATH: la carpeta del programa va primero
        if str(LA_KASITA).lower() not in os.environ.get("PATH", "").lower().split(os.pathsep):
            os.environ["PATH"] = str(LA_KASITA) + os.pathsep + os.environ.get("PATH", "")
        _export_js_runtime()

    def stop(self, finalize_live: bool = True) -> None:
        super().stop(finalize_live)
        with self._lock:
            control = self._control
        if control is not None:
            control.cancelar()

    def _download(self, job: Job) -> tuple[str, list[Path]]:
        motivo = motivo_bloqueo(job.url)
        if motivo:
            job.blocked = motivo
            self._last_error = f"ERROR: {motivo}"
            self.log(f"🚫 Enlace rechazado: {motivo}. YTLoader no descarga contenido para adultos.", "error")
            return "error", []
        razon = mds_check(job)
        if razon and not EL_CHALAM.is_file():
            self._last_error = f"ERROR: falta {EL_CHALAM.name}"
            self.log(f"⚠ Esta descarga ({razon}) necesita {EL_CHALAM.name}: ytl-mds no la cubre.", "error")
            return "error", []
        if razon:
            self.log(f"↪ ytl-mds no cubre esta descarga ({razon}): se usa el motor clásico.", "warn")
            return super()._download(job)

        base = Path(job.dest) if job.dest else KIND_DIRS[job.kind]
        folder = job.folder
        album = folder.name if folder is not None else None
        pista = folder.children.index(job) + 1 if folder is not None and job in folder.children else None
        if job.kind == "music":
            modo, calidad = "musica", KE_TAN_VONITO_SUENA.get(job.quality, "0")
        else:
            modo, calidad = "video", str(KE_TAN_VONITO_SE_BE.get(job.quality, 0) or "mejor")
        ffmpeg = ffmpeg_path()
        control = MdsControl()
        with self._lock:
            self._control = control
        if self.stop_event.is_set():
            control.cancelar()
        job.base_bytes = job.loaded = job.total = 0.0
        job.error_text = ""
        job.validated = False
        temp = str(mds_task_dir(job.url))
        if temp not in job.artifacts:
            job.artifacts.append(temp)  # así «Cancelar y borrar parciales» sabe que hay algo que borrar
        self.log(f"▶ {job.url}", "info")
        self.log(f"   Motor: ytl-mds   Formato: {job.fmt.upper()}   Destino: {job_out_dir(job)}", "dim")
        try:
            motor = MotorYTL(str(base), str(MDS_TEMP_DIR), perfil="equilibrado", workers=conexiones(),
                             fluido=EL_ESPRIMIDOR["modo"] == "fluido",
                             al_evento=lambda e: self._on_mds_event(e, job),
                             carpeta_ffmpeg=ffmpeg if ffmpeg else None)
            final = motor.descargar(job.url, modo=modo, formato=job.fmt, calidad=calidad, id_tarea=job.uid,
                                    control=control, album=album, numero_pista=pista,
                                    fps=LOZ_PARPADEOZ["fps"] if modo == "video" else 0,
                                    subcarpeta=safe_dirname(folder.name) if folder is not None else None)
        except MdsCancelada:
            return "cancelled", []
        except MdsBloqueada as exc:
            job.blocked = str(exc)
            self._last_error = f"ERROR: {exc}"
            self.log(f"🚫 Enlace rechazado: {exc}. YTLoader no descarga contenido para adultos.", "error")
            return "error", []
        except Exception as exc:
            if self.stop_event.is_set():
                return "cancelled", []
            self._last_error = f"ERROR: {exc}"
            self.log(f"   ⚠ ytl-mds: {exc}", "error")
            for hint in failure_hints(job.url, str(exc)):
                self.log("   💡 " + hint, "dim")
            return "error", []
        finally:
            with self._lock:
                self._control = None
        job.validated = True
        datos = getattr(motor, "info_yt", None)
        if isinstance(datos, dict):
            self._infos[Path(final).stem] = datos
        return "ok", [Path(final)]

    def _on_mds_event(self, e, job: Job) -> None:
        """Traduce los eventos de ytl-mds (hilo de descarga) a los de la interfaz."""
        if e.estado is not getattr(self, "_fase", None):  # la barra de estado solo cambia al cambiar de fase
            self._fase = e.estado
            if e.estado is MdsEstado.DESCARGANDO:
                self.emit("statusbar", "ytl-mds: descargando…")
        if e.estado is MdsEstado.DESCARGANDO:
            if e.total:
                loaded = float(e.descargado or 0)
                if loaded < job.loaded:  # empezó otra corriente (video y audio se bajan por separado)
                    job.base_bytes += job.loaded
                job.total, job.loaded = float(e.total), loaded
                job.speed, job.eta = float(e.velocidad or 0), float(e.eta or 0)
                self.emit("progress", min(loaded / job.total * 100, 100.0), job)
            if e.mensaje:
                self.log("   " + e.mensaje, "warn")
        elif e.estado in (MdsEstado.RESOLVIENDO, MdsEstado.VERIFICANDO, MdsEstado.UNIENDO, MdsEstado.ESCANEANDO):
            self.emit("statusbar", f"ytl-mds: {e.estado.value}…")
            if e.mensaje:
                self.log("   ℹ " + e.mensaje, "dim")
        elif e.estado is MdsEstado.REINTENTANDO:
            self.log("   ↻ ytl-mds: reintentando…" + (f" {e.mensaje}" if e.mensaje else ""), "warn")
        elif e.estado is MdsEstado.COMPLETADO and e.ruta:
            self.log(f"   ✔ {Path(e.ruta).name}", "ok")


# ============================================================================
# 5. INTERFAZ: VENTANA DE REGISTRO, TABLA UNIFICADA Y DIÁLOGOS
# ============================================================================
# ═══════════════════════════════════════════════════════════════════════════
# TEMAS: modo claro / oscuro
# ═══════════════════════════════════════════════════════════════════════════
@dataclass(frozen=True)
class Palette:
    """Variables de color de un tema (formato #RRGGBB)."""

    name: str
    bg: str  # fondo de la ventana
    surface: str  # tablas y paneles
    surface_alt: str  # pestañas inactivas, surcos
    fg: str  # texto principal
    fg_muted: str  # texto secundario
    border: str
    button_bg: str
    button_fg: str
    button_hover: str
    button_active: str
    accent: str  # color de marca
    accent_fg: str  # texto sobre el acento
    entry_bg: str
    entry_fg: str
    select_bg: str
    select_fg: str
    ok: str
    warn: str
    error: str
    info: str
    font: str = ""  # familia de letra del tema ("" = la del sistema)


DARK = Palette(
    name="dark", bg="#1e1e1e", surface="#252526", surface_alt="#2d2d30", fg="#e6e6e6", fg_muted="#a0a4ab",
    border="#3c3c3c", button_bg="#333337", button_fg="#f0f0f0", button_hover="#3e3e42", button_active="#4a4a4f",
    accent="#2bd4a5", accent_fg="#0b1220", entry_bg="#2b2b2b", entry_fg="#f0f0f0", select_bg="#264f78",
    select_fg="#ffffff", ok="#4ec27a", warn="#e5c07b", error="#f47067", info="#58a6ff",
)
LIGHT = Palette(
    name="light", bg="#f0f0f0", surface="#ffffff", surface_alt="#e8e8e8", fg="#1b1b1b", fg_muted="#555a60",
    border="#c8c8c8", button_bg="#e1e1e1", button_fg="#1b1b1b", button_hover="#d4d4d4", button_active="#c6c6c6",
    accent="#0a7a5e", accent_fg="#ffffff", entry_bg="#ffffff", entry_fg="#1b1b1b", select_bg="#cce4f7",
    select_fg="#000000", ok="#1a7f37", warn="#8a5a00", error="#c62828", info="#0b5cad",
)
# Temas adicionales integrados en el propio archivo; no requieren descargas.
AERO = Palette(
    name="aero", bg="#dceef8", surface="#f3fbff", surface_alt="#c4e4f5", fg="#12334a", fg_muted="#456b80",
    border="#8bbbd5", button_bg="#d8effb", button_fg="#12334a", button_hover="#b7e2f8", button_active="#8fcde9",
    accent="#168ac0", accent_fg="#ffffff", entry_bg="#ffffff", entry_fg="#12334a", select_bg="#79c9ee",
    select_fg="#082b40", ok="#23834b", warn="#9b6500", error="#bd3434", info="#087bb5",
)
METRO = Palette(
    name="metro", bg="#f3f5f7", surface="#ffffff", surface_alt="#e3e9ee", fg="#17212b", fg_muted="#52616e",
    border="#c4d0d9", button_bg="#e4edf3", button_fg="#17212b", button_hover="#cce8f7", button_active="#a9d9f0",
    accent="#0078d4", accent_fg="#ffffff", entry_bg="#ffffff", entry_fg="#17212b", select_bg="#00a4ef",
    select_fg="#ffffff", ok="#107c10", warn="#ca5010", error="#d13438", info="#0078d4",
)
MAC_GLASS = Palette(
    name="macglass", bg="#e9ebef", surface="#f7f8fa", surface_alt="#dfe2e8", fg="#24262a", fg_muted="#656b75",
    border="#c5c9d1", button_bg="#e1e4e9", button_fg="#24262a", button_hover="#d0d5de", button_active="#bcc3ce",
    accent="#3478f6", accent_fg="#ffffff", entry_bg="#ffffff", entry_fg="#24262a", select_bg="#3478f6",
    select_fg="#ffffff", ok="#248a50", warn="#a86b00", error="#c43c35", info="#3478f6",
)
YTLOADER = Palette(
    name="ytloader", bg="#3F48CC", surface="#2E36A8", surface_alt="#1A1F6B", fg="#FFF200", fg_muted="#C9CDF5",
    border="#1A1F6B", button_bg="#FFF200", button_fg="#1A1F6B", button_hover="#FFF866", button_active="#E6DA00",
    accent="#FFF200", accent_fg="#1A1F6B", entry_bg="#2A31A0", entry_fg="#FFF200", select_bg="#FFF200",
    select_fg="#1A1F6B", ok="#7CFC8A", warn="#FFF200", error="#FF8A80", info="#9BD4FF",
)
LA_KAJA_DE_KRAYOLAS = {"light": LIGHT, "dark": DARK, "aero": AERO, "metro": METRO, "macglass": MAC_GLASS,
            "ytloader": YTLOADER}

# ── Temas de la comunidad ────────────────────────────────────────────────────
# Un tema es un archivo de DATOS (nunca código): «temas\<nombre>.json» o «temas\<nombre>.ytltema»
# (un zip con un «tema.json» dentro). Solo se leen colores y el nombre de una fuente instalada.
TEMAS_DIR = LA_KASITA / "temas"
TEMA_MAX_BYTES = 64 * 1024            # tamaño máximo del tema.json
TEMA_MAX_ARCHIVO = 60 * 1024 * 1024   # tamaño máximo del archivo .ytltema / .json (con imágenes y sonidos)
TEMA_CAMPOS_COLOR = ("bg", "surface", "surface_alt", "fg", "fg_muted", "border", "button_bg", "button_fg",
                     "button_hover", "button_active", "accent", "accent_fg", "entry_bg", "entry_fg",
                     "select_bg", "select_fg", "ok", "warn", "error", "info")
TEMAS_PERSONALIZADOS: dict[str, str] = {}  # id → nombre visible
TEMAS_ERRORES: list[str] = []
_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}")


def _es_oscuro(hex_color: str) -> bool:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255 < 0.5


def validar_tema(datos: object, ident: str, familias: set[str]) -> tuple[str, Palette]:
    """Convierte el JSON de un tema en una paleta. Lo que falta se toma del modo claro (o del oscuro con "base": "oscuro")."""
    if not isinstance(datos, dict):
        raise ValueError("el tema debe ser un objeto JSON")
    base = DARK if datos.get("base") == "oscuro" else LIGHT
    valores = {}
    for campo in TEMA_CAMPOS_COLOR:
        valor = datos.get(campo, getattr(base, campo))
        if not isinstance(valor, str) or not _COLOR_RE.fullmatch(valor):
            raise ValueError(f"color no válido en «{campo}»: {valor!r} (usa #RRGGBB)")
        valores[campo] = valor
    fuente = datos.get("fuente")
    fuente = fuente if isinstance(fuente, str) and fuente in familias else ""  # fuente no instalada → la del sistema
    nombre = "".join(c for c in str(datos.get("nombre") or ident) if c.isprintable())[:40].strip() or ident
    return nombre, Palette(name=ident, font=fuente, **valores)


def leer_tema(ruta: Path, familias: set[str]) -> tuple[str, str, Palette]:
    """Lee un tema (.json o .ytltema) y devuelve (id, nombre visible, paleta). Lanza ValueError si no es válido."""
    if ruta.stat().st_size > TEMA_MAX_ARCHIVO:
        raise ValueError("el archivo es demasiado grande")
    sufijo = ruta.suffix.lower()
    try:
        if sufijo == ".json":
            if ruta.stat().st_size > TEMA_MAX_BYTES:
                raise ValueError("el tema.json es demasiado grande")
            crudo = ruta.read_bytes()
        elif sufijo == ".ytltema":
            with zipfile.ZipFile(ruta) as z:       # solo se lee «tema.json»; no se extrae nada a disco
                try:
                    info = z.getinfo("tema.json")
                except KeyError:
                    raise ValueError("falta «tema.json» dentro del .ytltema") from None
                if info.file_size > TEMA_MAX_BYTES:
                    raise ValueError("el tema.json es demasiado grande")
                crudo = z.read(info)
        else:
            raise ValueError("solo se admiten archivos .json y .ytltema")
        datos = json.loads(crudo.decode("utf-8-sig"))
    except (zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"archivo dañado o con formato incorrecto ({exc})") from None
    ident = "tema-" + (re.sub(r"[^a-z0-9]+", "-", ruta.stem.lower()).strip("-")[:30] or "sin-nombre")
    nombre, paleta = validar_tema(datos, ident, familias)
    return ident, nombre, paleta


# ── Personalización completa en un .ytltema ──────────────────────────────────
# Además de «tema.json» (colores y letra), un .ytltema puede traer «personalizacion.json» con el icono (forma,
# colores, gorro, imagen, dibujo), los avisos, los mensajes, la pantalla de carga y los sonidos, y sus archivos
# en «archivos/…». Todo son DATOS: solo se leen nombres conocidos, las imágenes se vuelven a guardar con Pillow
# (nunca se copian tal cual, salvo un GIF animado ya comprobado) y los sonidos deben ser WAV de verdad.
PERSONALIZACION_JSON = "personalizacion.json"
PAQ_MAX_IMAGEN = 15 * 1024 * 1024
PAQ_MAX_SONIDO = 5 * 1024 * 1024
PAQ_MAX_TOTAL = 120 * 1024 * 1024      # suma descomprimida (evita «bombas zip»)


def _datos_seguros(valor, nivel: int = 0):
    """Copia de un JSON de terceros con solo tipos simples, textos cortos y tamaños limitados."""
    if isinstance(valor, bool) or valor is None:
        return valor
    if isinstance(valor, (int, float)):
        return valor if abs(valor) < 1e7 else 0
    if isinstance(valor, str):
        return "".join(c for c in valor if c.isprintable())[:200]
    if nivel >= 4:
        return None
    if isinstance(valor, list):
        return [_datos_seguros(v, nivel + 1) for v in valor[:50]]
    if isinstance(valor, dict):
        return {str(k)[:40]: _datos_seguros(v, nivel + 1) for k, v in list(valor.items())[:60]}
    return None


def _nombre_seguro(texto: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", str(texto)).strip("-")[:40] or "dibujo"


def exportar_personalizacion(app: "App", destino: Path, nombre: str) -> list[str]:
    """Crea un .ytltema con el tema activo y toda la personalización. Devuelve lo que se incluyó."""
    p = app.theme.palette
    tema = {"nombre": nombre, "base": "oscuro" if _es_oscuro(p.bg) else "claro",
            **{c: getattr(p, c) for c in TEMA_CAMPOS_COLOR}}
    if p.font:
        tema["fuente"] = p.font
    incluido = ["colores y letra"]
    archivos: dict[str, bytes] = {}
    datos: dict = {"version": 1, "creado_con": APP_VERSION}

    spec = icono_spec(app.icon_cfg)
    icono = {k: spec.get(k, "") for k in ("id", "c1", "c2", "simbolo", "gorro", "forma")}
    if spec.get("imagen") and Path(spec["imagen"]).is_file():
        archivos["archivos/icono_fondo.png"] = Path(spec["imagen"]).read_bytes()
        icono["imagen"] = "archivos/icono_fondo.png"
    if spec.get("dibujo") and (SIMBOLOS_DIR / f"{spec['dibujo']}.png").is_file():
        nombre_d = _nombre_seguro(spec["dibujo"])
        archivos[f"archivos/simbolos/{nombre_d}.png"] = (SIMBOLOS_DIR / f"{spec['dibujo']}.png").read_bytes()
        icono["dibujo"] = nombre_d
    datos["icono"] = icono
    incluido.append(f"icono ({FORMAS_ICONO.get(icono['forma'], '')})")

    iconos_avisos = {}
    for tipo in AvisosYTL.TIPOS:
        propio = icono_aviso_propio(tipo)
        if propio is not None:
            archivos[f"archivos/avisos/{tipo}.png"] = propio.read_bytes()
            iconos_avisos[tipo] = f"archivos/avisos/{tipo}.png"
    datos["avisos"] = {"formas": app.settings.get("formas_avisos", {}), "estilo": app.settings.get("avisos_estilo", {}),
                       "iconos": iconos_avisos}
    incluido.append("avisos")
    datos["mensajes"] = dict(app.settings.get("mensajes", {}))
    propio_m = LA_VODEGA / ICONO_MENSAJES_ARCHIVO
    if datos["mensajes"].get("icono") == "propio" and propio_m.is_file():
        archivos["archivos/icono_mensajes.png"] = propio_m.read_bytes()
    incluido.append("mensajes")

    splash = dict(splash_cfg(app.settings.get("splash")))
    propia = splash_imagen_propia()
    if splash.get("modo") == "imagen" and propia is not None:
        archivos[f"archivos/{propia.name}"] = propia.read_bytes()
        splash["imagen"] = f"archivos/{propia.name}"
    datos["splash"] = splash
    incluido.append("pantalla de carga")

    sonidos = {}
    for evento in EVENTOS_SONIDO:
        valor = eleccion_usuario(evento)
        if valor is None:
            continue
        if valor == "":
            sonidos[evento] = ""
            continue
        ruta = resolver_sonido(valor)
        if ruta is not None and ruta.suffix.lower() == ".wav" and ruta.stat().st_size <= PAQ_MAX_SONIDO:
            archivos[f"archivos/sonidos/{evento}.wav"] = ruta.read_bytes()
            sonidos[evento] = f"archivos/sonidos/{evento}.wav"
    datos["sonidos"] = sonidos
    if sonidos:
        incluido.append(f"{len(sonidos)} sonido(s)")

    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("tema.json", json.dumps(tema, indent=2, ensure_ascii=False))
        z.writestr(PERSONALIZACION_JSON, json.dumps(datos, indent=2, ensure_ascii=False))
        for nombre_a, contenido in archivos.items():
            z.writestr(nombre_a, contenido)
    return incluido


def leer_personalizacion(ruta: Path) -> tuple[dict, dict[str, bytes]] | None:
    """Lee «personalizacion.json» y sus archivos (solo los que nombra). None si el .ytltema no trae nada más."""
    if ruta.suffix.lower() != ".ytltema":
        return None
    with zipfile.ZipFile(ruta) as z:
        try:
            info = z.getinfo(PERSONALIZACION_JSON)
        except KeyError:
            return None
        if info.file_size > TEMA_MAX_BYTES * 4:
            raise ValueError("personalizacion.json es demasiado grande")
        if sum(i.file_size for i in z.infolist()) > PAQ_MAX_TOTAL:
            raise ValueError("el contenido del tema es demasiado grande")
        datos = _datos_seguros(json.loads(z.read(info).decode("utf-8-sig")))
        if not isinstance(datos, dict):
            raise ValueError("personalizacion.json no es válido")
        archivos: dict[str, bytes] = {}

        def pedir(nombre: object, limite: int) -> None:
            if isinstance(nombre, str) and re.fullmatch(r"archivos/[A-Za-z0-9_/.-]{1,80}", nombre) and ".." not in nombre:
                try:
                    i = z.getinfo(nombre)
                except KeyError:
                    return
                if i.file_size <= limite:
                    archivos[nombre] = z.read(i)
        icono = datos.get("icono") if isinstance(datos.get("icono"), dict) else {}
        pedir(icono.get("imagen"), PAQ_MAX_IMAGEN)
        if icono.get("dibujo"):
            pedir(f"archivos/simbolos/{_nombre_seguro(icono['dibujo'])}.png", PAQ_MAX_IMAGEN)
        avisos = datos.get("avisos") if isinstance(datos.get("avisos"), dict) else {}
        for nombre in (avisos.get("iconos") or {}).values() if isinstance(avisos.get("iconos"), dict) else ():
            pedir(nombre, PAQ_MAX_IMAGEN)
        splash = datos.get("splash") if isinstance(datos.get("splash"), dict) else {}
        pedir(splash.get("imagen"), PAQ_MAX_IMAGEN)
        pedir("archivos/icono_mensajes.png", PAQ_MAX_IMAGEN)
        for nombre in (datos.get("sonidos") or {}).values() if isinstance(datos.get("sonidos"), dict) else ():
            pedir(nombre, PAQ_MAX_SONIDO)
    return datos, archivos


def _imagen_de_bytes(contenido: bytes):
    """Abre una imagen de terceros con límites y la devuelve como RGBA (Pillow) o lanza ValueError."""
    import io
    from PIL import Image as PI
    try:
        with PI.open(io.BytesIO(contenido)) as im:
            if max(im.size) > ICONO_MAX_LADO:
                raise ValueError("imagen demasiado grande")
            return im.convert("RGBA")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"imagen dañada ({exc})") from None


def aplicar_personalizacion(app: "App", datos: dict, archivos: dict[str, bytes]) -> list[str]:
    """Aplica lo que trae el .ytltema. Cada parte por separado: si una falla, las demás siguen."""
    hecho, fallos = [], []
    LA_VODEGA.mkdir(parents=True, exist_ok=True)

    icono = datos.get("icono")
    if isinstance(icono, dict):
        try:
            cfg = {k: icono.get(k) for k in ("id", "c1", "c2", "simbolo", "gorro", "forma")}
            if icono.get("imagen") in archivos:
                fondo = _imagen_de_bytes(archivos[icono["imagen"]]).convert("RGB")
                lado = min(fondo.size)
                w, h = fondo.size
                fondo = fondo.crop(((w - lado) // 2, (h - lado) // 2, (w + lado) // 2, (h + lado) // 2)).resize((512, 512))
                destino = LA_VODEGA / "icono_fondo_tema.png"
                fondo.save(destino)
                cfg.update(id=ICONO_PERSONAL, imagen=str(destino))
            nombre_d = _nombre_seguro(icono.get("dibujo") or "") if icono.get("dibujo") else ""
            clave_d = f"archivos/simbolos/{nombre_d}.png"
            if nombre_d and clave_d in archivos:
                SIMBOLOS_DIR.mkdir(parents=True, exist_ok=True)
                _imagen_de_bytes(archivos[clave_d]).save(SIMBOLOS_DIR / f"{nombre_d}.png")
                cfg.update(id=ICONO_PERSONAL, dibujo=nombre_d)
            app.apply_app_icon(icono_spec(cfg))
            hecho.append("icono")
        except Exception as exc:
            fallos.append(f"icono: {exc}")

    avisos = datos.get("avisos")
    if isinstance(avisos, dict):
        try:
            if isinstance(avisos.get("formas"), dict):
                app.settings["formas_avisos"] = {k: v for k, v in avisos["formas"].items() if k in AvisosYTL.TIPOS}
            if isinstance(avisos.get("estilo"), dict):
                app.settings["avisos_estilo"] = avisos["estilo"]
            for tipo, nombre in (avisos.get("iconos") or {}).items() if isinstance(avisos.get("iconos"), dict) else ():
                if tipo in AvisosYTL.TIPOS and nombre in archivos:
                    img = _imagen_de_bytes(archivos[nombre])
                    img.thumbnail((128, 128))
                    lienzo = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
                    lienzo.paste(img, ((128 - img.width) // 2, (128 - img.height) // 2), img)
                    ICONOS_AVISOS_DIR.mkdir(parents=True, exist_ok=True)
                    lienzo.save(ICONOS_AVISOS_DIR / f"{tipo}.png")
            hecho.append("avisos")
        except Exception as exc:
            fallos.append(f"avisos: {exc}")

    if isinstance(datos.get("mensajes"), dict):
        mensajes = dict(datos["mensajes"])
        try:
            if mensajes.get("icono") == "propio":
                contenido = archivos.get("archivos/icono_mensajes.png")
                if contenido is None:
                    mensajes["icono"] = "ytloader"
                else:
                    img = _imagen_de_bytes(contenido)
                    img.thumbnail((128, 128))
                    lienzo = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
                    lienzo.paste(img, ((128 - img.width) // 2, (128 - img.height) // 2), img)
                    lienzo.save(LA_VODEGA / ICONO_MENSAJES_ARCHIVO)
        except Exception as exc:
            mensajes["icono"] = "ytloader"
            fallos.append(f"icono de los mensajes: {exc}")
        app.settings["mensajes"] = mensajes
        hecho.append("mensajes")

    splash = datos.get("splash")
    if isinstance(splash, dict):
        try:
            nuevo = splash_cfg({k: v for k, v in splash.items() if k != "imagen"})
            if nuevo["modo"] == "imagen":
                contenido = archivos.get(splash.get("imagen") or "")
                if contenido is None:
                    nuevo["modo"] = "disenada"
                else:
                    _imagen_de_bytes(contenido)          # que sea una imagen de verdad
                    temp = LA_VODEGA / ("splash_tema" + (".gif" if contenido[:6] in (b"GIF87a", b"GIF89a") else ".png"))
                    temp.write_bytes(contenido)
                    try:
                        poner_splash_propio(temp)
                    finally:
                        temp.unlink(missing_ok=True)
            app.settings["splash"] = nuevo
            hecho.append("pantalla de carga")
        except Exception as exc:
            fallos.append(f"pantalla de carga: {exc}")

    sonidos = datos.get("sonidos")
    if isinstance(sonidos, dict):
        n = 0
        carpeta = SONIDOS_DIR / "tema"
        for evento, nombre in sonidos.items():
            if evento not in EVENTOS_SONIDO:
                continue
            if nombre == "":
                guardar_eleccion(evento, "")
                n += 1
                continue
            contenido = archivos.get(nombre)
            if contenido and contenido[:4] == b"RIFF" and contenido[8:12] == b"WAVE":
                carpeta.mkdir(parents=True, exist_ok=True)
                (carpeta / f"{evento}.wav").write_bytes(contenido)
                guardar_eleccion(evento, str(carpeta / f"{evento}.wav"))
                n += 1
        if n:
            hecho.append(f"{n} sonido(s)")
    app.save_settings()
    for fallo in fallos:
        app.log(f"⚠ Del tema no se pudo aplicar {fallo}", "warn")
    return hecho


def registrar_tema(ident: str, nombre: str, paleta: Palette) -> None:
    LA_KAJA_DE_KRAYOLAS[ident] = paleta
    TEMAS_PERSONALIZADOS[ident] = nombre


def cargar_temas(familias: set[str]) -> None:
    """Carga los temas de la carpeta «temas»; los que fallan se anotan en TEMAS_ERRORES y se ignoran."""
    if not TEMAS_DIR.is_dir():
        return
    for ruta in sorted(list(TEMAS_DIR.glob("*.json")) + list(TEMAS_DIR.glob("*.ytltema"))):
        try:
            ident, nombre, paleta = leer_tema(ruta, familias)
            if ident in TEMAS_PERSONALIZADOS:  # mismo nombre de archivo (.json y .ytltema): se queda el primero
                raise ValueError("ya hay otro tema con el mismo nombre de archivo; renombra uno de los dos")
            registrar_tema(ident, nombre, paleta)
        except Exception as exc:  # un tema roto nunca debe impedir que arranque YTLoader
            TEMAS_ERRORES.append(f"{ruta.name}: {exc}")


# ── Listas de descargas compartibles (.ytl) ──────────────────────────────────
# Un .ytl es un JSON de DATOS: nombre de carpeta, tipo, formato, calidad y una lista de {titulo, enlace}.
# Al importarlo se aplican los mismos filtros que a un enlace pegado (solo http/https y bloqueo de adultos).
YTL_VERSION = 1
YTL_MAX_BYTES = 2 * 1024 * 1024
YTL_MAX_ELEMENTOS = 2000
YTL_MAX_ENLACE = 2048
_NOMBRES_RESERVADOS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def nombre_carpeta_seguro(texto: object, por_defecto: str = "Lista") -> str:
    """Nombre válido como carpeta de Windows: sin rutas, sin caracteres prohibidos, sin nombres reservados."""
    limpio = "".join(c for c in str(texto or "") if c.isprintable() and c not in '<>:"/\\|?*')
    limpio = re.sub(r"\s+", " ", limpio).strip(" .")[:80].strip(" .")
    if not limpio or limpio.split(".")[0].lower() in _NOMBRES_RESERVADOS:
        return por_defecto
    return limpio


def enlace_valido(url: object) -> str:
    """Devuelve el enlace limpio si es http/https con servidor; si no, ''."""
    if not isinstance(url, str):
        return ""
    url = url.strip()
    if not url or len(url) > YTL_MAX_ENLACE or any(c.isspace() or ord(c) < 32 for c in url):
        return ""
    try:
        partes = urlparse(url)
    except ValueError:
        return ""
    return url if partes.scheme in ("http", "https") and partes.netloc and "@" not in partes.netloc else ""


def leer_lista_ytl(ruta: Path) -> dict:
    """Lee y valida un .ytl. Devuelve {nombre, tipo, formato, calidad, caratula, elementos:[(titulo, url)], omitidos}.
    Lanza ValueError si el archivo no sirve."""
    if ruta.suffix.lower() != ".ytl":
        raise ValueError("solo se admiten archivos .ytl")
    if ruta.stat().st_size > YTL_MAX_BYTES:
        raise ValueError("el archivo es demasiado grande")
    try:
        datos = json.loads(ruta.read_bytes().decode("utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"archivo dañado o con formato incorrecto ({exc})") from None
    version = datos.get("ytl") if isinstance(datos, dict) else None
    if isinstance(version, bool) or version != YTL_VERSION:  # True == 1 en Python: no vale como versión
        raise ValueError("no es una lista de YTLoader (falta «ytl»: 1)")
    tipo = datos.get("tipo")
    if tipo not in ("music", "video"):
        raise ValueError("«tipo» debe ser «music» o «video»")
    crudos = datos.get("elementos")
    if not isinstance(crudos, list) or not crudos:
        raise ValueError("la lista no tiene elementos")
    if len(crudos) > YTL_MAX_ELEMENTOS:
        raise ValueError(f"demasiados elementos (máximo {YTL_MAX_ELEMENTOS})")
    vistos: set[str] = set()
    elementos: list[tuple[str, str]] = []
    omitidos = 0
    for el in crudos:
        url = enlace_valido(el.get("enlace") if isinstance(el, dict) else el)
        if not url or url in vistos:
            omitidos += 1
            continue
        vistos.add(url)
        titulo = el.get("titulo") if isinstance(el, dict) else ""
        titulo = "".join(c for c in str(titulo or "") if c.isprintable())[:120].strip() or url
        elementos.append((titulo, url))
    if not elementos:
        raise ValueError("ningún enlace de la lista es válido (solo se admiten http:// y https://)")
    formatos = SAVORES_DE_RUIDO if tipo == "music" else SAVORES_DE_PELIKULA
    calidades = KE_TAN_VONITO_SUENA if tipo == "music" else KE_TAN_VONITO_SE_BE
    formato, calidad = datos.get("formato"), datos.get("calidad")
    return {
        "nombre": nombre_carpeta_seguro(datos.get("nombre"), "Lista importada"), "tipo": tipo,
        "formato": formato if isinstance(formato, str) and formato in formatos else "",
        "calidad": calidad if isinstance(calidad, str) and calidad in calidades else "",
        "caratula": datos.get("caratula") is not False, "elementos": elementos, "omitidos": omitidos,
    }


def escribir_lista_ytl(ruta: Path, nombre: str, tipo: str, formato: str, calidad: str, caratula: bool,
                       elementos: list[tuple[str, str]]) -> None:
    datos = {"ytl": YTL_VERSION, "nombre": nombre, "tipo": tipo, "formato": formato, "calidad": calidad,
             "caratula": caratula, "elementos": [{"titulo": t, "enlace": u} for t, u in elementos]}
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")


# ── Iconos de la aplicación: plantillas «fondo + símbolo + gorro» ────────────────────────────────────────────
# Un icono es DATOS: {id, nombre, c1, c2 (degradado del fondo), imagen (opcional, sustituye al degradado),
# simbolo (color del play y la bandeja), gorro ("", "navidad" o "bruja")}. Se compone en el momento con Pillow.
ICONO_MAX_IMAGEN = 15 * 1024 * 1024
ICONO_MAX_LADO = 8000
ICONO_DEFECTO = "navidad"
ICONOS_PLANTILLAS: list[dict] = [
    {"id": "clasico", "nombre": "Clásico", "c1": "#3F48CC", "c2": "#242A96", "simbolo": "#FFF200", "gorro": ""},
    {"id": "positivo", "nombre": "Positivo", "c1": "#FFFFFF", "c2": "#E2E6F5", "simbolo": "#3F48CC", "gorro": ""},
    {"id": "negativo", "nombre": "Negativo", "c1": "#1A1C2E", "c2": "#080914", "simbolo": "#FFF200", "gorro": ""},
    {"id": "navidad", "nombre": "Navidad", "c1": "#3F48CC", "c2": "#242A96", "simbolo": "#FFF200", "gorro": "navidad"},
    {"id": "halloween", "nombre": "Halloween", "c1": "#3F48CC", "c2": "#242A96", "simbolo": "#FFF200", "gorro": "bruja"},
    {"id": "navidad-oscuro", "nombre": "Navidad oscuro", "c1": "#1A1C2E", "c2": "#080914", "simbolo": "#FFF200", "gorro": "navidad"},
    {"id": "halloween-oscuro", "nombre": "Halloween oscuro", "c1": "#1A1C2E", "c2": "#080914", "simbolo": "#FF8000", "gorro": "bruja"},
    {"id": "rojo", "nombre": "Rojo", "c1": "#C62828", "c2": "#7F1010", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "verde", "nombre": "Verde", "c1": "#2E7D32", "c2": "#12441A", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "morado", "nombre": "Morado", "c1": "#6A1B9A", "c2": "#38006B", "simbolo": "#FFD54F", "gorro": ""},
    {"id": "naranja", "nombre": "Naranja", "c1": "#EF6C00", "c2": "#9A3F00", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "rosa", "nombre": "Rosa", "c1": "#D81B60", "c2": "#8A0B3A", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "turquesa", "nombre": "Turquesa", "c1": "#00897B", "c2": "#004D40", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "dorado", "nombre": "Dorado sobre negro", "c1": "#1A1A1A", "c2": "#000000", "simbolo": "#FFC107", "gorro": ""},
    {"id": "atardecer", "nombre": "Atardecer", "c1": "#FF8A00", "c2": "#6A1B9A", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "oceano", "nombre": "Océano", "c1": "#00B4D8", "c2": "#023E8A", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "bosque", "nombre": "Bosque", "c1": "#1B5E20", "c2": "#0B2A10", "simbolo": "#FFF176", "gorro": ""},
    {"id": "grafito", "nombre": "Grafito", "c1": "#455A64", "c2": "#1C262B", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "menta", "nombre": "Menta", "c1": "#A7F3D0", "c2": "#34D399", "simbolo": "#064E3B", "gorro": ""},
    {"id": "rojo-amarillo", "nombre": "Rojo y amarillo", "c1": "#D50000", "c2": "#7F0000", "simbolo": "#FFEA00", "gorro": ""},
]
ICONO_PERSONAL = "personal"
# Forma del icono (vale para cualquier plantilla): el recorte de la ficha
FORMAS_ICONO = {"redondeado": "Cuadrado redondeado", "circulo": "Círculo", "cuadrado": "Cuadrado",
                "hexagono": "Hexágono", "octogono": "Octógono", "gota": "Gota", "hoja": "Hoja",
                "escudo": "Escudo", "sello": "Sello"}
ICONO_ACTUAL: dict | None = None  # plantilla en uso (la lee la bandeja del sistema)


def _hex_rgb(valor: str) -> tuple[int, int, int]:
    return int(valor[1:3], 16), int(valor[3:5], 16), int(valor[5:7], 16)


def icono_spec(cfg: object) -> dict:
    """Convierte lo guardado en la configuración en una plantilla válida; lo que no sirva vuelve al icono por defecto."""
    defecto = next(p for p in ICONOS_PLANTILLAS if p["id"] == ICONO_DEFECTO)
    if not isinstance(cfg, dict):
        return dict(defecto, forma="redondeado")
    forma = cfg.get("forma") if cfg.get("forma") in FORMAS_ICONO else "redondeado"
    ident = cfg.get("id")
    if ident != ICONO_PERSONAL:
        return dict(next((p for p in ICONOS_PLANTILLAS if p["id"] == ident), defecto), forma=forma)
    spec = {"id": ICONO_PERSONAL, "nombre": "Personalizado", "imagen": ""}
    for campo, valor_def in (("c1", defecto["c1"]), ("c2", defecto["c2"]), ("simbolo", defecto["simbolo"])):
        valor = cfg.get(campo)
        spec[campo] = valor if isinstance(valor, str) and _COLOR_RE.fullmatch(valor) else valor_def
    spec["gorro"] = cfg.get("gorro") if cfg.get("gorro") in ("navidad", "bruja") else ""
    imagen = cfg.get("imagen")
    spec["imagen"] = imagen if isinstance(imagen, str) and imagen else ""
    dibujo = cfg.get("dibujo")
    spec["dibujo"] = dibujo if isinstance(dibujo, str) and dibujo in simbolos_propios() else ""
    spec["forma"] = forma
    return spec


def mascara_forma(forma: str, lado: int):
    """Máscara «L» (Pillow) lado×lado con la forma del icono; 255 = dentro."""
    from PIL import Image as PI, ImageDraw as PD
    m = PI.new("L", (lado, lado), 0)
    d = PD.Draw(m)
    s = lado - 1
    if forma == "circulo":
        d.ellipse((0, 0, s, s), fill=255)
    elif forma == "cuadrado":
        d.rounded_rectangle((0, 0, s, s), radius=max(1, int(lado * 0.04)), fill=255)
    elif forma in ("hexagono", "octogono", "sello"):
        lados, giro = {"hexagono": (6, -90.0), "octogono": (8, -67.5), "sello": (32, -90.0)}[forma]
        pts = []
        for k in range(lados):
            r = lado / 2 if forma != "sello" or k % 2 == 0 else lado * 0.45
            ang = math.radians(giro + 360 * k / lados)
            pts.append((lado / 2 + r * math.cos(ang), lado / 2 + r * math.sin(ang)))
        d.polygon(pts, fill=255)
    elif forma == "gota":       # círculo con la esquina de arriba a la derecha en punta
        d.ellipse((0, 0, s, s), fill=255)
        d.rounded_rectangle((lado // 2, 0, s, lado // 2), radius=int(lado * 0.06), fill=255)
    elif forma == "hoja":       # dos esquinas muy redondas y dos casi rectas
        d.rounded_rectangle((0, 0, s, s), radius=int(lado * 0.45), fill=255)
        d.rounded_rectangle((lado // 2, 0, s, lado // 2), radius=int(lado * 0.06), fill=255)
        d.rounded_rectangle((0, lado // 2, lado // 2, s), radius=int(lado * 0.06), fill=255)
    elif forma == "escudo":
        d.polygon([(0, 0), (s, 0)] + _bezier((s, lado * 0.5), (s, lado * 0.82), (lado / 2, s))
                  + _bezier((lado / 2, s), (0, lado * 0.82), (0, lado * 0.5)), fill=255)
    else:                       # «redondeado»: la ficha de siempre
        d.rounded_rectangle((0, 0, s, s), radius=int(lado * 0.22), fill=255)
    return m


def icono_de_temporada(hoy: "datetime | None" = None) -> str:
    """Icono de la época (diciembre = Navidad, octubre = Halloween); '' si no toca ninguno."""
    mes = (hoy or datetime.now()).month
    return "navidad" if mes == 12 else ("halloween" if mes == 10 else "")


def _bezier(p0, p1, p2, pasos: int = 40):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / pasos for i in range(pasos + 1))]


def _gorro_capa(tipo: str, big: int):
    """Capa RGBA (big×big) con el gorro, apoyado en la esquina superior derecha del icono."""
    from PIL import Image as PI, ImageDraw as PD
    W, H = (960, 760) if tipo == "navidad" else (960, 820)
    loc = PI.new("RGBA", (W, H), (0, 0, 0, 0))
    d = PD.Draw(loc)
    if tipo == "navidad":
        rojo, osc, blanco, gris = (218, 32, 48), (165, 18, 34), (255, 255, 255), (222, 228, 240)
        d.polygon(_bezier((70, 560), (110, 190), (440, 110)) + _bezier((440, 110), (700, 70), (800, 330)) + [(840, 560)], fill=rojo)
        d.polygon(_bezier((470, 118), (700, 100), (800, 330)) + [(840, 560), (640, 560), (610, 300)], fill=osc)
        d.rounded_rectangle((20, 520, 890, 690), radius=85, fill=blanco)
        d.rounded_rectangle((20, 640, 890, 690), radius=40, fill=gris)
        d.ellipse((700, 190, 900, 390), fill=blanco)
        d.ellipse((740, 330, 860, 390), fill=gris)
        giro, ancho_rel = -14, 0.60
    else:
        mor, osc, nar, amar = (92, 38, 140), (62, 22, 100), (255, 128, 0), (255, 214, 0)
        d.ellipse((10, 600, 950, 800), fill=osc)
        d.ellipse((10, 590, 950, 770), fill=mor)
        d.polygon(_bezier((250, 640), (330, 300), (470, 130)) + _bezier((470, 130), (560, 20), (700, 40))
                  + _bezier((700, 40), (610, 120), (640, 250)) + _bezier((640, 250), (660, 420), (720, 640)), fill=mor)
        d.polygon(_bezier((470, 130), (560, 20), (700, 40)) + _bezier((700, 40), (610, 120), (640, 250))
                  + [(640, 250), (700, 640), (560, 640), (560, 330)], fill=osc)
        d.polygon([(262, 560), (718, 560), (726, 650), (252, 650)], fill=nar)
        d.rounded_rectangle((440, 548, 550, 662), radius=14, fill=amar)
        d.rounded_rectangle((466, 574, 524, 636), radius=8, fill=nar)
        giro, ancho_rel = -12, 0.62
    loc = loc.rotate(giro, resample=PI.BICUBIC, expand=True)
    capa = PI.new("RGBA", (big, big), (0, 0, 0, 0))
    ancho = int(big * ancho_rel)
    alto = int(loc.height * ancho / loc.width)
    capa.alpha_composite(loc.resize((ancho, alto), PI.LANCZOS), (big - ancho + int(big * 0.015), 0))
    return capa


_PS_ACCESOS = r"""
$exe = $env:YTL_EXE; $ico = $env:YTL_ICO; $soloFabrica = $env:YTL_SOLO_FABRICA -eq '1'
$sh = New-Object -ComObject WScript.Shell
$carpetas = @(
  [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('CommonDesktopDirectory'),
  [Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('CommonPrograms'),
  "$env:APPDATA\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar")
foreach ($c in $carpetas) {
  if (-not $c -or -not (Test-Path $c)) { continue }
  Get-ChildItem $c -Filter *.lnk -Recurse -Depth 1 -ErrorAction SilentlyContinue | ForEach-Object {
    try {
      $l = $sh.CreateShortcut($_.FullName)
      if ($l.TargetPath -ieq $exe) {
        # Al abrir la app solo se tocan los accesos con el icono de fábrica (vacío o el del propio .exe):
        # así se respeta un icono que la persona puso a mano en Propiedades.
        $actual = ($l.IconLocation -replace ',-?\d+$', '').Trim()
        $deFabrica = ($actual -eq '') -or ($actual -ieq $exe)
        if ((-not $soloFabrica) -or $deFabrica) { $l.IconLocation = "$ico,0"; $l.Save() }
      }
    } catch { }
  }
}
"""


def actualizar_accesos_directos(spec: dict, solo_fabrica: bool = False) -> None:
    """Cambia el icono de los accesos directos de YTLoader (escritorio, menú Inicio y barra de tareas) al elegido.
    Con `solo_fabrica` (al abrir la app) solo cambia los que siguen con el icono de fábrica, para no pisar uno
    puesto a mano. Solo en Windows y con el programa instalado (.exe). Los accesos de «todos los usuarios» pueden
    no ser modificables sin permisos de administrador: esos se dejan como están."""
    if not (ES_BENTANITAS and getattr(sys, "frozen", False)):
        return
    try:
        ico = None
        for carpeta in (LA_KASITA, Path(os.environ.get("LOCALAPPDATA", "")) / "YTLoader"):
            try:
                carpeta.mkdir(parents=True, exist_ok=True)
                destino = carpeta / "icono_elegido.ico"
                construir_icono(spec, 256).save(destino, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
                ico = destino
                break
            except OSError:
                continue
        if ico is None:
            return
        entorno = dict(os.environ, YTL_EXE=str(Path(sys.executable).resolve()), YTL_ICO=str(ico),
                       YTL_SOLO_FABRICA="1" if solo_fabrica else "0")
        import base64
        orden = base64.b64encode(_PS_ACCESOS.encode("utf-16-le")).decode("ascii")  # sin problemas de comillas
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", orden],
                       env=entorno, creationflags=NO_WINDOW, timeout=60, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)  # SHCNE_ASSOCCHANGED: refresca los iconos del Explorador
    except Exception:
        write_crash_log(traceback.format_exc())


def construir_icono(spec: dict, n: int = 256):
    """Compone el icono (PIL RGBA n×n): fondo (degradado o imagen) + símbolo del color pedido + gorro opcional."""
    from PIL import Image as PI, ImageDraw as PD, ImageFilter as PF
    k = 3
    big = n * k
    u = big / 100.0
    # fondo: imagen recortada al cuadrado, o degradado vertical entre c1 y c2
    base = None
    if spec.get("imagen"):
        try:
            ruta = Path(spec["imagen"])
            if ruta.is_file() and ruta.stat().st_size <= ICONO_MAX_IMAGEN:
                with PI.open(ruta) as im:
                    if max(im.size) <= ICONO_MAX_LADO:
                        im = im.convert("RGB")
                        w, h = im.size
                        lado = min(w, h)
                        base = im.crop(((w - lado) // 2, (h - lado) // 2, (w + lado) // 2, (h + lado) // 2)).resize((big, big), PI.LANCZOS).convert("RGBA")
        except Exception:
            base = None
    if base is None:
        mascara_deg = PI.linear_gradient("L").resize((big, big), PI.BILINEAR)
        base = PI.composite(PI.new("RGB", (big, big), _hex_rgb(spec["c2"])), PI.new("RGB", (big, big), _hex_rgb(spec["c1"])), mascara_deg).convert("RGBA")
    color = _hex_rgb(spec["simbolo"]) + (255,)
    # símbolo: bandeja (U abierta) + play con esquinas suaves
    capa = PI.new("RGBA", (big, big), (0, 0, 0, 0))
    d = PD.Draw(capa)
    dib = spec.get("dibujo")
    mascara_dib = dib if hasattr(dib, "size") else (mascara_simbolo(dib) if isinstance(dib, str) and dib else None)
    if mascara_dib is not None:                  # símbolo dibujado por el usuario (Personalizar → «Dibujar…»)
        lado_d = int(72 * u)
        capa.paste(PI.new("RGBA", (lado_d, lado_d), color), (int(14 * u), int(14 * u)),
                   mascara_dib.convert("L").resize((lado_d, lado_d), PI.LANCZOS))
    else:
        grosor = int(6.2 * u)
        izq, der, sup, inf = 21 * u, 79 * u, 52 * u, 78 * u
        d.line([(izq, sup), (izq, inf), (der, inf), (der, sup)], fill=color, width=grosor, joint="curve")
        for (x, y) in ((izq, sup), (der, sup), (izq, inf), (der, inf)):
            d.ellipse((x - grosor / 2, y - grosor / 2, x + grosor / 2, y + grosor / 2), fill=color)
        r = 2.6 * u
        tri = [(33.5 * u, 17.5 * u), (33.5 * u, 62.5 * u), (71 * u, 40 * u)]
        cx = sum(p[0] for p in tri) / 3
        cy = sum(p[1] for p in tri) / 3
        interior = []
        for (x, y) in tri:
            vx, vy = cx - x, cy - y
            longitud = math.hypot(vx, vy)
            kk = r / (longitud * 0.5)
            interior.append((x + vx * kk, y + vy * kk))
        d.polygon(interior, fill=color)
        for (x, y) in interior:
            d.ellipse((x - r, y - r, x + r, y + r), fill=color)
        for i in range(3):
            d.line([interior[i], interior[(i + 1) % 3]], fill=color, width=int(r * 2))
    sombra = PI.new("RGBA", (big, big), (0, 0, 0, 0))
    sombra.paste((0, 0, 40, 110), (0, int(1.4 * u)), capa.split()[3])
    base = PI.alpha_composite(base, PI.alpha_composite(sombra.filter(PF.GaussianBlur(1.6 * u)), capa))
    # ficha con esquinas redondeadas; las fichas casi blancas llevan un contorno del color del símbolo
    claro = sum(_hex_rgb(spec["c1"])) > 690 and not spec.get("imagen")
    forma = spec.get("forma") if spec.get("forma") in FORMAS_ICONO else "redondeado"
    mascara = mascara_forma(forma, big)
    if claro:   # contorno siguiendo la forma: la forma menos la misma forma un poco más pequeña
        g = max(2, int(big * 0.022))
        interior = PI.new("L", (big, big), 0)
        interior.paste(mascara_forma(forma, big - 2 * g), (g, g))
        from PIL import ImageChops as PC
        base.paste(PI.new("RGBA", (big, big), color), (0, 0), PC.subtract(mascara, interior))
    base.putalpha(mascara)
    if spec.get("gorro") in ("navidad", "bruja"):  # el icono se encoge y el gorro puede asomar por arriba y a la derecha
        lado = int(big * 0.86)
        lienzo = PI.new("RGBA", (big, big), (0, 0, 0, 0))
        lienzo.alpha_composite(base.resize((lado, lado), PI.LANCZOS), (int(big * 0.02), big - lado - int(big * 0.02)))
        lienzo.alpha_composite(_gorro_capa(spec["gorro"], big))
        base = lienzo
    return base.resize((n, n), PI.LANCZOS)


# ---- Estilos de diseño para el banner de inicio y los mensajes (Personalizar). Cada parte (icono, título,
# texto, barra…) se dibuja como una imagen aparte y se coloca donde diga la disposición: así el editor de
# disposición («Mover elementos…») muestra exactamente lo que luego sale.
ESTILOS_DISENO = {"clasico": "Clásico", "futurista": "Futurista", "aero": "Frutiger Aero", "metro": "Metro",
                  "retro": "Retro (vaporwave)"}
# Colores recomendados de cada estilo (fondo 1, fondo 2, texto): se ponen al elegir el estilo
COLORES_ESTILO = {"clasico": ("#3B48CC", "#1E2580", "#FFE800"), "futurista": ("#00E5FF", "#7C4DFF", "#E0F7FF"),
                  "aero": ("#3FA9F5", "#7CC83C", "#0B2A4A"), "metro": ("#0078D7", "#0078D7", "#FFFFFF"),
                  "retro": ("#2B1055", "#D53369", "#FFF0F5")}
_FUENTES_ESTILO: dict[tuple, object] = {}


def _rgb(color: str) -> tuple[int, int, int]:
    return _mezclar(color, color, 0)


def _hexa(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(c) for c in rgb[:3])


def _luz(color: str) -> float:
    r, g, b = _rgb(color)
    return 0.299 * r + 0.587 * g + 0.114 * b


def fuente_estilo(tam: int, estilo: str = "clasico", negrita: bool = True):
    clave = (tam, estilo, negrita, IDIOMA["codigo"])
    if clave in _FUENTES_ESTILO:
        return _FUENTES_ESTILO[clave]
    from PIL import ImageFont

    win = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
    propias = {"futurista": ["bahnschrift.ttf"],
               "metro": ["seguisb.ttf" if negrita else "segoeuil.ttf"],
               "retro": ["impact.ttf"] if negrita and tam >= 30 else []}.get(estilo, [])
    normal = ["segoeuib.ttf", "arialbd.ttf"] if negrita else ["segoeui.ttf", "arial.ttf"]
    cjk = {"ja": ["YuGothB.ttc" if negrita else "YuGothM.ttc", "meiryo.ttc", "msgothic.ttc"],
           "ko": ["malgunbd.ttf" if negrita else "malgun.ttf"],
           "zh": ["msyhbd.ttc" if negrita else "msyh.ttc", "simsun.ttc"]}.get(IDIOMA["codigo"])
    if cjk:            # Segoe UI no tiene esas letras: saldrían cuadritos
        propias, normal = cjk, normal
    candidatas = [win / n for n in propias + normal]
    candidatas += [Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if negrita else
                        "/System/Library/Fonts/Supplemental/Arial.ttf"),
                   Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrita else
                        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                   Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf" if negrita else "/usr/share/fonts/TTF/DejaVuSans.ttf")]
    fuente = None
    for ruta in candidatas:
        try:
            if ruta.is_file():
                fuente = ImageFont.truetype(str(ruta), tam)
                break
        except Exception:
            continue
    if fuente is None:
        fuente = _fuente_aviso(tam)
    _FUENTES_ESTILO[clave] = fuente
    return fuente


def _partir(texto: str, fuente, ancho: int | None) -> list[str]:
    lineas = []
    for parrafo in (texto or "").split("\n"):
        if not ancho:
            lineas.append(parrafo)
            continue
        actual = ""
        for palabra in parrafo.split(" "):
            prueba = (actual + " " + palabra).strip()
            if actual and fuente.getlength(prueba) > ancho:
                lineas.append(actual)
                actual = palabra
            else:
                actual = prueba
        lineas.append(actual)
    return lineas


def texto_img(texto: str, tam: int, color: str, estilo: str = "clasico", ancho: int | None = None,
              centrado: bool = False, negrita: bool = True, brillo: str = ""):
    """El texto como imagen RGBA con el efecto del estilo (brillo neón, halo, sombra…)."""
    from PIL import Image as PI, ImageDraw as PD, ImageFilter as PF

    f = fuente_estilo(tam, estilo, negrita)
    lineas = _partir(texto, f, ancho)
    alto_l = int(tam * 1.28)
    pad = 6
    w = max([int(f.getlength(l)) for l in lineas] + [1])
    w = max(w, ancho or 0) if centrado else w
    img = PI.new("RGBA", (w + pad * 2, alto_l * len(lineas) + pad * 2), (0, 0, 0, 0))

    def pintar(capa, dx, dy, tinta) -> None:
        d = PD.Draw(capa)
        for i, l in enumerate(lineas):
            x = pad + dx + ((w - f.getlength(l)) / 2 if centrado else 0)
            d.text((x, pad + dy + i * alto_l), l, font=f, fill=tinta)

    efecto = PI.new("RGBA", img.size, (0, 0, 0, 0))
    if estilo == "futurista":
        pintar(efecto, 0, 0, _rgb(brillo or color) + (255,))
        efecto = efecto.filter(PF.GaussianBlur(3))
        img = PI.alpha_composite(img, efecto)
        img = PI.alpha_composite(img, efecto)
    elif estilo == "aero":
        pintar(efecto, 0, 1, (255, 255, 255, 230))
        img = PI.alpha_composite(img, efecto.filter(PF.GaussianBlur(2)))
    elif estilo == "retro":
        pintar(efecto, 2, 2, _rgb(brillo or "#00E5FF") + (220,))
        img = PI.alpha_composite(img, efecto)
    elif estilo != "metro":
        pintar(efecto, 1, 2, (0, 0, 0, 90))
        img = PI.alpha_composite(img, efecto.filter(PF.GaussianBlur(1)))
    pintar(img, 0, 0, _rgb(color) + (255,))
    return img


def fondo_estilo(estilo: str, w: int, h: int, c1: str, c2: str):
    """El fondo de un estilo (RGBA w×h) con los colores elegidos."""
    import random as _r
    from PIL import Image as PI, ImageChops, ImageDraw as PD, ImageFilter as PF

    def vertical(arriba, abajo):
        m = PI.linear_gradient("L").resize((w, h))
        return PI.composite(PI.new("RGB", (w, h), _rgb(abajo)), PI.new("RGB", (w, h), _rgb(arriba)), m).convert("RGBA")

    azar = _r.Random(7)
    if estilo == "futurista":
        neon = _hexa(_mezclar(c1, "#ffffff", 0.35))
        img = vertical("#03050d", "#0b1234")
        capa = PI.new("RGBA", (w, h), (0, 0, 0, 0))
        d = PD.Draw(capa)
        horizonte = int(h * 0.62)
        cx = w / 2
        for k in range(-12, 13):                       # rejilla en perspectiva
            d.line([(cx, horizonte), (cx + k * w / 6, h)], fill=_rgb(neon) + (110,), width=1)
        y, paso = horizonte, 3.0
        while y < h:
            d.line([(0, y), (w, y)], fill=_rgb(neon) + (110,), width=1)
            paso *= 1.35
            y += paso
        d.line([(0, horizonte), (w, horizonte)], fill=_rgb(neon) + (255,), width=2)
        brillo = capa.filter(PF.GaussianBlur(4))
        img = PI.alpha_composite(PI.alpha_composite(img, brillo), capa)
        d = PD.Draw(img)
        for y in range(0, h, 3):                       # líneas de pantalla
            d.line([(0, y), (w, y)], fill=(255, 255, 255, 10))
        L = max(12, min(w, h) // 10)                    # esquinas de mira
        for (x0, y0, sx, sy) in ((6, 6, 1, 1), (w - 7, 6, -1, 1), (6, h - 7, 1, -1), (w - 7, h - 7, -1, -1)):
            d.line([(x0, y0), (x0 + sx * L, y0)], fill=_rgb(neon) + (230,), width=2)
            d.line([(x0, y0), (x0, y0 + sy * L)], fill=_rgb(neon) + (230,), width=2)
        return img
    if estilo == "aero":
        img = vertical(_hexa(_mezclar(c1, "#ffffff", 0.15)), _hexa(_mezclar(c1, "#ffffff", 0.8)))
        d = PD.Draw(img)
        colina = _rgb(c2)
        d.ellipse((-w * 0.3, h * 0.78, w * 0.75, h * 1.6), fill=_mezclar(c2, "#ffffff", 0.25) + (255,))
        d.ellipse((w * 0.35, h * 0.85, w * 1.3, h * 1.7), fill=colina + (255,))
        burbujas = PI.new("RGBA", (w, h), (0, 0, 0, 0))
        b = PD.Draw(burbujas)
        for _ in range(9):
            r = azar.uniform(min(w, h) * 0.05, min(w, h) * 0.16)
            x, y = azar.uniform(0, w), azar.uniform(0, h * 0.8)
            b.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 40), outline=(255, 255, 255, 170), width=2)
            b.ellipse((x - r * 0.55, y - r * 0.7, x - r * 0.05, y - r * 0.35), fill=(255, 255, 255, 150))
        img = PI.alpha_composite(img, burbujas)
        brillo = PI.new("RGBA", (w, h), (0, 0, 0, 0))
        PD.Draw(brillo).rounded_rectangle((-20, -h * 0.6, w + 20, h * 0.45), radius=int(h * 0.5),
                                           fill=(255, 255, 255, 60))
        return PI.alpha_composite(img, brillo)
    if estilo == "metro":
        img = PI.new("RGBA", (w, h), _rgb(c1) + (255,))
        d = PD.Draw(img)
        lado = max(18, h // 5)
        for fila in range(4):
            for col in range(3):
                if azar.random() < 0.55:
                    x = w - (col + 1) * (lado + 6) - 10
                    y = 10 + fila * (lado + 6)
                    d.rectangle((x, y, x + lado, y + lado), fill=_mezclar(c1, "#ffffff", azar.uniform(0.06, 0.22)) + (255,))
        return img
    if estilo == "retro":
        img = vertical(c1, c2)
        d = PD.Draw(img)
        r = h * 0.32
        sx, sy = w * 0.78, h * 0.5
        sol = PI.new("RGBA", (w, h), (0, 0, 0, 0))
        ds = PD.Draw(sol)
        for i in range(int(r * 2)):
            y = sy - r + i
            dx = (max(0.0, r * r - (y - sy) ** 2)) ** 0.5
            if i > r and (i // 5) % 2:                  # franjas en la mitad de abajo
                continue
            ds.line([(sx - dx, y), (sx + dx, y)], fill=_mezclar("#FFE66D", "#FF3CAC", i / (2 * r)) + (255,))
        img = PI.alpha_composite(img, sol)
        d = PD.Draw(img)
        horizonte = int(h * 0.78)
        d.rectangle((0, horizonte, w, h), fill=(20, 4, 40, 255))
        for k in range(-10, 11):
            d.line([(w / 2, horizonte), (w / 2 + k * w / 5, h)], fill=(255, 60, 172, 200))
        y, paso = horizonte, 2.0
        while y < h:
            d.line([(0, y), (w, y)], fill=(255, 60, 172, 200))
            paso *= 1.5
            y += paso
        return img
    # clásico: degradado en diagonal
    vertical_m = PI.linear_gradient("L").resize((w, h)).point(lambda v: v // 2)
    horizontal_m = PI.linear_gradient("L").rotate(90).resize((w, h)).point(lambda v: v // 2)
    m = ImageChops.add(vertical_m, horizontal_m)
    return PI.composite(PI.new("RGB", (w, h), _rgb(c2)), PI.new("RGB", (w, h), _rgb(c1)), m).convert("RGBA")


def barra_img(estilo: str, w: int, h: int, progreso, fase: int, col: dict):
    """La barra de progreso de un mensaje en el estilo pedido (progreso 0-100 o "indet")."""
    from PIL import Image as PI, ImageDraw as PD, ImageFilter as PF

    img = PI.new("RGBA", (w, h), (0, 0, 0, 0))
    d = PD.Draw(img)
    radio = h // 2 if estilo == "aero" else (0 if estilo in ("metro", "clasico", "tema") else 3)
    fondo = {"futurista": (10, 15, 37, 235), "retro": (30, 6, 50, 235), "metro": (255, 255, 255, 70)}.get(
        estilo, (255, 255, 255, 255))
    borde = {"futurista": _rgb(col["c1"]), "retro": (255, 60, 172), "metro": None,
             "aero": (120, 160, 200)}.get(estilo, (0, 0, 0))
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radio, fill=fondo,
                        outline=borde + (255,) if borde else None, width=1)
    if progreso == "indet":
        x0 = (fase * 6) % (w + 120) - 120
        x1 = x0 + 120
    else:
        x0, x1 = 0, (w - 2) * max(0.0, min(100.0, float(progreso))) / 100
    x0, x1 = max(1, x0), min(w - 2, x1)
    if x1 > x0:
        a, b = col["relleno"], col.get("relleno2") or col["relleno"]
        relleno = PI.new("RGBA", (w, h), (0, 0, 0, 0))
        rd = PD.Draw(relleno)
        for x in range(int(x0), int(x1) + 1):
            rd.line([(x, 1), (x, h - 2)], fill=_mezclar(a, b, (x / max(1, w))) + (255,))
        if estilo == "futurista":                  # segmentos
            for x in range(int(x0) + 9, int(x1), 12):
                rd.line([(x, 1), (x + 2, h - 2)], fill=(0, 0, 0, 0), width=3)
        mascara = PI.new("L", (w, h), 0)
        PD.Draw(mascara).rounded_rectangle((1, 1, w - 2, h - 2), radius=max(0, radio - 1), fill=255)
        recorte = PI.new("L", (w, h), 0)
        PD.Draw(recorte).rectangle((x0, 0, x1, h), fill=255)
        from PIL import ImageChops

        relleno.putalpha(ImageChops.multiply(relleno.split()[3], ImageChops.multiply(mascara, recorte)))
        if estilo == "futurista":
            img = PI.alpha_composite(img, relleno.filter(PF.GaussianBlur(3)))
        img = PI.alpha_composite(img, relleno)
        brillo = PI.new("RGBA", (w, h), (0, 0, 0, 0))
        bd = PD.Draw(brillo)
        if estilo == "aero" and x1 - x0 > 8:
            bd.rounded_rectangle((x0 + 2, 2, x1 - 2, h // 2), radius=max(0, min(radio - 3, int((x1 - x0) / 2) - 2)),
                                 fill=(255, 255, 255, 110))
        elif estilo in ("clasico", "tema"):
            bd.line([(x0, 3), (x1, 3)], fill=_mezclar(a, "#ffffff", 0.45) + (255,), width=3)
        img = PI.alpha_composite(img, brillo)
    d = PD.Draw(img)
    f = fuente_estilo(int(h * 0.5), estilo, estilo != "metro")
    if progreso == "indet":
        d.text((w - 10, h / 2), "Descargando…", font=fuente_estilo(int(h * 0.34), estilo, False),
               fill=_rgb(col["pct_fuera"]) + (255,), anchor="rm")
    else:
        texto = f"{float(progreso):.0f}%"
        lleno = x1 if progreso else 0
        if lleno > f.getlength(texto) + 16:
            d.text((8, h / 2), texto, font=f, fill=_rgb(col["pct_dentro"]) + (255,), anchor="lm")
        else:
            d.text((lleno + 8, h / 2), texto, font=f, fill=_rgb(col["pct_fuera"]) + (255,), anchor="lm")
    return img


def colores_mensaje(estilo: str, p, propios: dict | None = None) -> dict:
    """Colores de los mensajes para cada estilo («tema» = los del tema activo); `propios` cambia los que se elijan
    en Personalizar → Mensajes (c1, c2, texto, relleno)."""
    if estilo == "futurista":
        c = {"c1": "#00E5FF", "c2": "#7C4DFF", "texto": "#E0F7FF", "relleno": "#00E5FF", "relleno2": "#7C4DFF"}
    elif estilo == "aero":
        c = {"c1": "#3FA9F5", "c2": "#7CC83C", "texto": "#0B2A4A", "relleno": "#5BD15B", "relleno2": "#2E9E3A"}
    elif estilo == "metro":
        base = p.accent if _COLOR_RE.fullmatch(str(p.accent)) and _luz(p.accent) < 170 else "#0078D7"
        c = {"c1": base, "c2": base, "texto": "#FFFFFF", "relleno": "#FFFFFF", "relleno2": "#FFFFFF"}
    elif estilo == "retro":
        c = {"c1": "#2B1055", "c2": "#D53369", "texto": "#FFF0F5", "relleno": "#FF3CAC", "relleno2": "#FFE66D"}
    elif estilo == "clasico":
        c = {"c1": "#3B48CC", "c2": "#1E2580", "texto": "#FFFFFF", "relleno": "#22AA44", "relleno2": "#22AA44"}
    else:   # tema
        arriba = p.bg if _COLOR_RE.fullmatch(str(p.bg)) else "#3B48CC"
        claro = _luz(arriba) > 150
        letra = p.fg if _COLOR_RE.fullmatch(str(p.fg)) and abs(_luz(p.fg) - _luz(arriba)) > 90 else (
            "#111111" if claro else "#FFFFFF")
        ok = p.ok if _COLOR_RE.fullmatch(str(p.ok)) else "#22AA44"
        c = {"c1": arriba, "c2": _hexa(_mezclar(arriba, "#000000", 0.12 if claro else 0.45)), "texto": letra,
             "relleno": ok, "relleno2": ok}
    for k, valor in (propios or {}).items():
        if k in ("c1", "c2", "texto", "relleno") and _COLOR_RE.fullmatch(str(valor)):
            c[k] = valor
            if k == "relleno":
                c["relleno2"] = _hexa(_mezclar(valor, "#000000", 0.25)) if estilo in ("futurista", "aero", "retro") else valor
    c["texto2"] = _hexa(_mezclar(c["texto"], c["c1"], 0.3))
    c["pct_dentro"] = "#FFFFFF" if _luz(c["relleno"]) < 170 else "#1A1A1A"
    c["pct_fuera"] = {"futurista": "#E0F7FF", "retro": "#FFF0F5", "metro": "#FFFFFF"}.get(estilo, "#222222")
    return c


# Disposición (dónde va cada parte). Se guarda en píxeles desde la esquina de arriba a la izquierda.
MENSAJE_ANCHO, MENSAJE_ALTO_EDITOR = 460, 232
MENSAJE_POS_DEFECTO = {"remitente": (8, 2), "icono": (14, 30), "titulo": (92, 24), "texto": (92, 62),
                       "barra": (22, 130), "tip": (16, 168)}
MENSAJE_NOMBRES = {"remitente": "Remitente", "icono": "Icono", "titulo": "Título", "texto": "Texto",
                   "barra": "Barra de progreso", "tip": "Tip"}


# Barra de progreso de los mensajes: la del estilo del mensaje o una a elegir (Personalizar → Mensajes)
BARRAS_MENSAJE = {"estilo": "La del estilo del mensaje", "win7": "Windows 7 (verde brillante)",
                  "winxp": "Windows XP (bloques verdes)", "futurista": "Futurista (neón)",
                  "aero": "Frutiger Aero (cristal)", "metro": "Metro (plana)", "retro": "Retro (vaporwave)"}
ICONO_MENSAJES_ARCHIVO = "icono_mensajes.png"     # en LA_VODEGA: el icono propio de los mensajes


def _texto_pct(img, progreso, x_lleno: float, color: str = "#000000") -> None:
    """El porcentaje (o «Descargando…») centrado sobre la barra, en negro con borde blanco: se lee en verde y en gris."""
    from PIL import ImageDraw as PD
    d = PD.Draw(img)
    w, h = img.size
    texto = "Descargando…" if progreso == "indet" else f"{float(progreso):.0f}%"
    f = fuente_estilo(max(9, int(h * 0.42)), "clasico", True)
    d.text((w / 2, h / 2), texto, font=f, fill=_rgb(color) + (255,), anchor="mm",
           stroke_width=2, stroke_fill=(255, 255, 255, 200))


def barra_win7(w: int, h: int, progreso, fase: int):
    """Como la de Windows 7: surco gris claro, relleno verde con brillo de cristal y un destello que pasa."""
    from PIL import Image as PI, ImageDraw as PD
    img = PI.new("RGBA", (w, h), (0, 0, 0, 0))
    d = PD.Draw(img)
    for y in range(h):                                       # surco: degradado gris
        f = y / max(1, h - 1)
        g = round(243 - 25 * f)
        d.line([(1, y), (w - 2, y)], fill=(g, g, g, 255))
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=3, outline=(178, 178, 178, 255), width=1)
    if progreso == "indet":
        x0 = (fase * 6) % (w + 120) - 120
        x1 = x0 + 120
    else:
        x0, x1 = 1, 1 + (w - 3) * max(0.0, min(100.0, float(progreso))) / 100
    x0, x1 = max(1, int(x0)), min(w - 2, int(x1))
    if x1 > x0:
        verde = PI.new("RGBA", (w, h), (0, 0, 0, 0))
        dv = PD.Draw(verde)
        for y in range(1, h - 1):
            f = y / max(1, h - 1)
            if f < 0.45:     # mitad de arriba: verde claro y brillante
                c = _mezclar("#B6F5B0", "#5FD35A", f / 0.45)
            else:            # mitad de abajo: verde intenso
                c = _mezclar("#06B025", "#4ED84A", (f - 0.45) / 0.55)
            dv.line([(x0, y), (x1, y)], fill=c + (255,))
        img = PI.alpha_composite(img, verde)
        if progreso != "indet":                              # el destello blanco que recorre la barra (encima)
            destello = PI.new("RGBA", (w, h), (0, 0, 0, 0))
            dd = PD.Draw(destello)
            cx = x0 + (fase * 7) % max(1, (x1 - x0) + 60) - 30
            for dx in range(-30, 31):
                a = int(90 * (1 - abs(dx) / 30))
                if x0 <= cx + dx <= x1 and a > 0:
                    dd.line([(cx + dx, 1), (cx + dx, h - 3)], fill=(255, 255, 255, a))
            img = PI.alpha_composite(img, destello)
        PD.Draw(img).line([(x0, h - 2), (x1, h - 2)], fill=(4, 140, 30, 255))
    _texto_pct(img, progreso, x1)
    return img


def barra_winxp(w: int, h: int, progreso, fase: int):
    """Como la de Windows XP: marco blanco redondeado y bloques verdes separados."""
    from PIL import Image as PI, ImageDraw as PD
    img = PI.new("RGBA", (w, h), (0, 0, 0, 0))
    d = PD.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=4, fill=(255, 255, 255, 255), outline=(104, 104, 104, 255))
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius=3, outline=(190, 190, 190, 255))
    bloque, hueco, m = max(6, int(h * 0.55)), 2, 3
    util = w - 2 * m
    if progreso == "indet":                                   # tres bloques que van y vienen
        n = util // (bloque + hueco)
        inicio = (fase // 2) % (n + 3) - 3
        bloques = [i for i in range(inicio, inicio + 3) if 0 <= i < n]
    else:
        lleno = util * max(0.0, min(100.0, float(progreso))) / 100
        bloques = list(range(int(lleno // (bloque + hueco)) + (1 if lleno % (bloque + hueco) > 1 else 0)))
    for i in bloques:
        x0 = m + i * (bloque + hueco)
        x1 = min(x0 + bloque - 1, w - m - 1)
        if x1 <= x0:
            continue
        for y in range(m, h - m):                             # verde con el centro más claro
            f = abs((y - m) / max(1, h - 2 * m - 1) - 0.4) / 0.6
            d.line([(x0, y), (x1, y)], fill=_mezclar("#BEF4B6", "#2EB42E", min(1.0, f)) + (255,))
    _texto_pct(img, progreso, 0)
    return img


def barra_mensaje(tipo: str, estilo: str, w: int, h: int, progreso, fase: int, col: dict):
    """La barra elegida para los mensajes (o la del estilo, con «estilo»)."""
    if tipo == "win7":
        return barra_win7(w, h, progreso, fase)
    if tipo == "winxp":
        return barra_winxp(w, h, progreso, fase)
    if tipo in ("futurista", "aero", "metro", "retro"):
        if tipo != estilo:       # puesta en un mensaje de otro estilo: con sus propios colores
            propios = {"futurista": ("#00E5FF", "#7C4DFF"), "aero": ("#7CC4F8", "#2F8FE0"),
                       "metro": ("#0078D7", "#0078D7"), "retro": ("#FF3CAC", "#784BA0")}[tipo]
            col = dict(col, relleno=propios[0], relleno2=propios[1], c1=propios[0],
                       pct_dentro="#FFFFFF", pct_fuera="#FFFFFF" if tipo in ("futurista", "retro", "metro") else "#000000")
        return barra_img(tipo, w, h, progreso, fase, col)
    return barra_img(estilo, w, h, progreso, fase, col)


def con_insignia(icono, tipo: str):
    """El icono con una insignia redonda abajo a la derecha: ✓ (ok), ! (aviso), ✕ (error) o ■ (cancel)."""
    from PIL import Image as PI, ImageDraw as PD
    k = 4
    lado = icono.width
    grande = icono.resize((lado * k, lado * k), PI.LANCZOS)
    d = PD.Draw(grande)
    r = int(lado * k * 0.22)
    cx = cy = lado * k - r - 2
    color = {"ok": "#16A34A", "aviso": "#F59E0B", "error": "#DC2626", "cancel": "#6B7280"}.get(tipo, "#6B7280")
    d.ellipse((cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6), fill=(255, 255, 255, 255))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_rgb(color) + (255,))
    g = max(4, int(r * 0.28))
    blanco = (255, 255, 255, 255)
    if tipo == "ok":
        d.line([(cx - r * 0.5, cy + r * 0.02), (cx - r * 0.12, cy + r * 0.42), (cx + r * 0.55, cy - r * 0.38)],
               fill=blanco, width=g, joint="curve")
    elif tipo == "error":
        for s in (1, -1):
            d.line([(cx - r * 0.42, cy - s * r * 0.42), (cx + r * 0.42, cy + s * r * 0.42)], fill=blanco, width=g)
    elif tipo == "aviso":
        d.line([(cx, cy - r * 0.5), (cx, cy + r * 0.12)], fill=blanco, width=g)
        d.ellipse((cx - g * 0.6, cy + r * 0.32, cx + g * 0.6, cy + r * 0.32 + g * 1.2), fill=blanco)
    else:
        d.rectangle((cx - r * 0.36, cy - r * 0.36, cx + r * 0.36, cy + r * 0.36), fill=blanco)
    return grande.resize((lado, lado), PI.LANCZOS)


def icono_mensajes(cfg: dict, icon_cfg: object, lado: int = 64):
    """El icono de los mensajes: el propio (si se eligió y existe) o el de YTLoader."""
    from PIL import Image as PI
    if cfg.get("icono") == "propio":
        ruta = LA_VODEGA / ICONO_MENSAJES_ARCHIVO
        try:
            with PI.open(ruta) as im:
                return im.convert("RGBA").resize((lado, lado), PI.LANCZOS)
        except Exception:
            pass
    return construir_icono(ICONO_ACTUAL or icono_spec(icon_cfg), lado)


def mensajes_cfg(cfg: object) -> dict:
    c = cfg if isinstance(cfg, dict) else {}
    estilo = c.get("estilo") if c.get("estilo") in (("tema",) + tuple(ESTILOS_DISENO)) else "tema"
    pos = dict(MENSAJE_POS_DEFECTO)
    if isinstance(c.get("pos"), dict):
        for k, v in c["pos"].items():
            if k in pos and isinstance(v, (list, tuple)) and len(v) == 2:
                pos[k] = (int(v[0]), int(v[1]))
    colores = {}
    if isinstance(c.get("colores"), dict):
        colores = {k: v for k, v in c["colores"].items()
                   if k in ("c1", "c2", "texto", "relleno") and isinstance(v, str) and _COLOR_RE.fullmatch(v)}
    return {"estilo": estilo, "pos": pos, "colores": colores, "escala": leer_escala(c.get("escala"), MENSAJE_POS_DEFECTO),
            "barra": c.get("barra") if c.get("barra") in BARRAS_MENSAJE else "estilo",
            "icono": "propio" if c.get("icono") == "propio" else "ytloader"}


def elementos_mensaje(estilo: str, col: dict, datos: dict, icono, progreso, fase: int = 0,
                      con_tip: bool = True, barra: str = "estilo", texto_centrado: bool = True) -> dict:
    """Las partes de un mensaje como imágenes: remitente, icono, título, texto, barra y tip."""
    datos = {k: tr(v) for k, v in datos.items()}
    e = {"remitente": texto_img(datos.get("remitente", ""), 11, col["texto2"], estilo, negrita=False),
         "titulo": texto_img(datos.get("titulo", ""), 24, col["texto"], estilo, ancho=340, brillo=col["c1"]),
         "texto": texto_img(datos.get("texto", ""), 13, col["texto"], estilo, ancho=330, centrado=texto_centrado,
                            brillo=col["c1"])}
    if icono is not None:
        e["icono"] = icono
    if progreso is not None:
        e["barra"] = barra_mensaje(barra, estilo, 414, 34, progreso, fase, col)
        if con_tip and datos.get("tip"):
            e["tip"] = texto_img(datos["tip"], 12, col["texto2"] if estilo != "tema" else col["texto"], estilo,
                                 ancho=414, centrado=True, negrita=False, brillo=col["c1"])
    return e


def icono_encima(pos: dict, escala: dict | None = None) -> bool:
    """¿El icono está encima del título (diseño en columna) y no a su lado?"""
    sy = (escala or {}).get("icono", (1.0, 1.0))[1] if isinstance(escala, dict) else 1.0
    return pos["icono"][1] + 64 * sy <= pos["titulo"][1] + 12


def acomodar_mensaje(e: dict, pos: dict) -> dict:
    """Posiciones finales de un mensaje a partir de las elegidas en «Mover elementos»:
    - si el icono está ENCIMA del título, título y texto se centran bajo el icono (el título cambia de largo según
      el mensaje y, alineado a la izquierda, quedaba torcido);
    - si el texto es más largo que el del ejemplo y pisa la barra, la barra y el tip bajan lo que haga falta."""
    p = {k: tuple(v) for k, v in pos.items()}
    if "texto" in e and "titulo" in e and not ("icono" in e and icono_encima(pos)) and abs(p["texto"][0] - p["titulo"][0]) < 40:
        p["texto"] = (p["titulo"][0], p["texto"][1])     # icono al lado: el texto empieza donde el título
    if "icono" in e and "titulo" in e:
        ix, iy = p["icono"]
        icono = e["icono"]
        if iy + icono.height <= p["titulo"][1] + 12:
            centro = ix + icono.width / 2
            for k in ("titulo", "texto"):
                if k in e:
                    p[k] = (round(centro - e[k].width / 2), p[k][1])
    if "texto" in e and "barra" in e:
        tx, ty = p["texto"]
        bx, by = p["barra"]
        if ty < by:
            sobra = ty + e["texto"].height - 4 - (by - 4)
            if sobra > 0:
                for k in ("barra", "tip"):
                    if k in p and p[k][1] >= by:
                        p[k] = (p[k][0], p[k][1] + sobra)
    return p


def fondo_mensaje(estilo: str, w: int, h: int, col: dict, banda_y: int | None):
    from PIL import Image as PI, ImageDraw as PD

    if estilo == "tema":
        img = PI.new("RGBA", (w, h), _rgb(col["c1"]) + (255,))
        if banda_y is not None:
            PD.Draw(img).rectangle((0, banda_y, w, h), fill=_rgb(col["c2"]) + (255,))
        return img
    return fondo_estilo(estilo, w, h, col["c1"], col["c2"])


def escalar_elementos(e: dict, escala: dict, rehacer=None) -> dict:
    """Aplica el tamaño elegido en el editor (porcentaje de ancho y alto de cada parte). `rehacer(k, w, h)` puede
    volver a dibujar una parte a ese tamaño (barra, icono) para que salga nítida; si no, se estira la imagen."""
    from PIL import Image as PI

    salida = {}
    for k, img in e.items():
        sx, sy = escala.get(k, (1.0, 1.0)) if isinstance(escala, dict) else (1.0, 1.0)
        if abs(sx - 1) < 1e-3 and abs(sy - 1) < 1e-3:
            salida[k] = img
            continue
        w, h = max(4, round(img.width * sx)), max(4, round(img.height * sy))
        nueva = rehacer(k, w, h) if rehacer else None
        salida[k] = nueva if nueva is not None else img.resize((w, h), PI.LANCZOS)
    return salida


def rehacer_icono_barra(icono_cfg: object = None, barra=None, mensajes: dict | None = None, insignia: str = ""):
    """Para escalar_elementos: el icono (el de la app, o el propio de los mensajes) y la barra a su tamaño."""
    from PIL import Image as PI

    def rehacer(k: str, w: int, h: int):
        if k == "icono":
            try:
                if mensajes is not None:
                    img = icono_mensajes(mensajes, icono_cfg, max(w, h))
                    return (con_insignia(img, insignia) if insignia else img).resize((w, h), PI.LANCZOS)
                return construir_icono(ICONO_ACTUAL or icono_spec(icono_cfg), max(w, h)).resize((w, h), PI.LANCZOS)
            except Exception:
                return None
        if k == "barra" and barra is not None:
            return barra(w, h)
        return None

    return rehacer


def leer_escala(valor: object, validas) -> dict:
    escala = {}
    if isinstance(valor, dict):
        for k, v in valor.items():
            if k in validas and isinstance(v, (list, tuple)) and len(v) == 2:
                try:
                    escala[k] = (max(0.2, min(4.0, float(v[0]))), max(0.2, min(4.0, float(v[1]))))
                except (TypeError, ValueError):
                    pass
    return escala


class EditorDisposicion:
    """«Mover elementos…»: arrastra cada parte (icono, título, texto, barra…) a donde quieras y cambia su tamaño
    con los tiradores: el de la esquina cambia ancho y alto (con Mayús, sin deformar), el de la derecha solo el
    ancho y el de abajo solo el alto. Flechas: mueven 1 px (con Mayús, 10 px); + y −: tamaño."""

    TIRADOR = 9

    def __init__(self, app: "App", padre, titulo: str, fondo, elementos: dict, pos: dict, defecto: dict,
                 nombres: dict, al_guardar, escala: dict | None = None, rehacer=None) -> None:
        p = app.theme.palette
        fuente = p.font or "Segoe UI"
        self.originales, self.defecto, self.al_guardar, self.nombres = elementos, defecto, al_guardar, nombres
        self.rehacer = rehacer
        self.pos = {k: tuple(pos.get(k, defecto[k])) for k in elementos}
        self.escala = {k: tuple((escala or {}).get(k, (1.0, 1.0))) for k in elementos}
        self.actuales: dict = {}
        self.sel = None
        self.arrastre = None
        self.w, self.h = fondo.size
        v = self.win = tk.Toplevel(padre)
        v.title(titulo)
        v.configure(bg=p.bg)
        v.transient(padre)
        v.resizable(False, False)
        tk.Label(v, text="Arrastra cada parte a donde la quieras. Para cambiar su tamaño, tira de los cuadritos "
                         "(esquina: ancho y alto, con Mayús sin deformar · derecha: ancho · abajo: alto).",
                 bg=p.bg, fg=p.fg, font=(fuente, 9), wraplength=max(self.w, 460), justify="left").pack(
            anchor="w", padx=12, pady=(10, 6))
        self.lienzo = tk.Canvas(v, width=self.w, height=self.h, highlightthickness=1,
                                highlightbackground=p.border, bg="#000000")
        self.lienzo.pack(padx=12)
        self._fondo = ImageTk.PhotoImage(fondo)
        self.lienzo.create_image(0, 0, image=self._fondo, anchor="nw")
        self.fotos = {}
        for k in elementos:
            self.lienzo.create_image(0, 0, anchor="nw", tags=(k, "elem"))
            self.lienzo.create_rectangle(0, 0, 1, 1, outline="#FFFFFF", dash=(3, 3), tags=(k + "_marco", "marco"),
                                         state="hidden")
            self._pintar(k)
        t = self.TIRADOR
        for tir in ("esq", "der", "aba"):
            self.lienzo.create_rectangle(0, 0, t, t, fill="#FFFFFF", outline="#000000",
                                         tags=("tir_" + tir, "tirador"), state="hidden")
        self.sel = None
        self.arrastre = None
        self.estado = TextoVar(value="Haz clic en una parte para elegirla.")
        abajo = tk.Frame(v, bg=p.bg)
        abajo.pack(fill="x", padx=12, pady=10)
        tk.Label(abajo, textvariable=self.estado, bg=p.bg, fg=p.fg_muted, font=(fuente, 9)).pack(side="left")
        self.iman = tk.BooleanVar(value=False)
        ttk.Button(abajo, text="Cancelar", command=v.destroy).pack(side="right")
        ttk.Button(abajo, text="Guardar", command=self._guardar).pack(side="right", padx=(0, 6))
        ttk.Button(abajo, text="Restablecer", command=self._restablecer).pack(side="right", padx=(0, 12))
        self.b_tam = ttk.Button(abajo, text="Tamaño original", command=self._tam_original, state="disabled")
        self.b_tam.pack(side="right", padx=(0, 6))
        ttk.Checkbutton(abajo, text="Imán (8 px)", variable=self.iman).pack(side="right", padx=(0, 12))
        self.lienzo.tag_bind("elem", "<ButtonPress-1>", self._pulsar)
        self.lienzo.tag_bind("tirador", "<ButtonPress-1>", self._pulsar_tirador)
        self.lienzo.bind("<B1-Motion>", self._mover)
        self.lienzo.bind("<ButtonRelease-1>", lambda _e: setattr(self, "arrastre", None))
        self.lienzo.tag_bind("elem", "<Enter>", lambda _e: self.lienzo.configure(cursor="fleur"))
        self.lienzo.tag_bind("elem", "<Leave>", lambda _e: self.lienzo.configure(cursor=""))
        for tir, cursor in (("esq", "size_nw_se"), ("der", "sb_h_double_arrow"), ("aba", "sb_v_double_arrow")):
            self.lienzo.tag_bind("tir_" + tir, "<Enter>", lambda _e, c=cursor: self._cursor(c))
            self.lienzo.tag_bind("tir_" + tir, "<Leave>", lambda _e: self.lienzo.configure(cursor=""))
        for tecla, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            v.bind(f"<{tecla}>", lambda _e, dx=dx, dy=dy: self._empujar(dx, dy))
            v.bind(f"<Shift-{tecla}>", lambda _e, dx=dx, dy=dy: self._empujar(dx * 10, dy * 10))
        for tecla, f in (("plus", 1.05), ("KP_Add", 1.05), ("minus", 1 / 1.05), ("KP_Subtract", 1 / 1.05)):
            v.bind(f"<{tecla}>", lambda _e, f=f: self._zoom(f))
        v.bind("<Escape>", lambda _e: v.destroy())
        v.update_idletasks()
        top = padre.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - v.winfo_reqwidth()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - v.winfo_reqheight()) // 3
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        v.grab_set()
        v.focus_force()

    def _cursor(self, nombre: str) -> None:
        try:
            self.lienzo.configure(cursor=nombre)
        except tk.TclError:
            self.lienzo.configure(cursor="sizing")

    # -- dibujo de una parte con su tamaño
    def _imagen(self, k: str):
        return escalar_elementos({k: self.originales[k]}, {k: self.escala[k]}, self.rehacer)[k]

    def _pintar(self, k: str) -> None:
        img = self.actuales[k] = self._imagen(k)
        self.fotos[k] = ImageTk.PhotoImage(img)
        x, y = self.pos[k]
        self.lienzo.itemconfigure(k, image=self.fotos[k])
        self.lienzo.coords(k, x, y)
        self.lienzo.coords(k + "_marco", x, y, x + img.width, y + img.height)
        if self.sel == k:
            self._tiradores()

    def _tiradores(self) -> None:
        if not self.sel:
            self.lienzo.itemconfigure("tirador", state="hidden")
            return
        img = self.actuales[self.sel]
        x, y = self.pos[self.sel]
        t = self.TIRADOR
        x1, y1 = x + img.width, y + img.height
        for tir, (cx, cy) in (("esq", (x1, y1)), ("der", (x1, y + img.height / 2)), ("aba", (x + img.width / 2, y1))):
            self.lienzo.coords("tir_" + tir, cx - t / 2, cy - t / 2, cx + t / 2, cy + t / 2)
        self.lienzo.itemconfigure("tirador", state="normal")
        self.lienzo.tag_raise("tirador")

    def _info(self, k: str) -> None:
        x, y = self.pos[k]
        sx, sy = self.escala[k]
        tam = f"{sx * 100:.0f}%" if abs(sx - sy) < 0.005 else f"{sx * 100:.0f}% × {sy * 100:.0f}%"
        self.estado.set(f"{self.nombres.get(k, k)}: x {x}, y {y} · tamaño {tam}")

    def _colocar(self, k: str, x: float, y: float) -> None:
        img = self.actuales[k]
        if self.iman.get():
            x, y = round(x / 8) * 8, round(y / 8) * 8
        x = int(max(-6, min(self.w - img.width + 6, x)))
        y = int(max(-6, min(self.h - img.height + 6, y)))
        self.pos[k] = (x, y)
        self.lienzo.coords(k, x, y)
        self.lienzo.coords(k + "_marco", x, y, x + img.width, y + img.height)
        self._tiradores()
        self._info(k)

    def _seleccionar(self, k: str) -> None:
        self.lienzo.itemconfigure("marco", state="hidden")
        self.sel = k
        self.lienzo.itemconfigure(k + "_marco", state="normal")
        self.lienzo.tag_raise(k)
        self.lienzo.tag_raise(k + "_marco")
        self.b_tam.configure(state="normal")
        self._tiradores()
        self._info(k)

    def _pulsar(self, e) -> None:
        item = self.lienzo.find_withtag("current")
        if not item:
            return
        k = next((t for t in self.lienzo.gettags(item[0]) if t in self.originales), None)
        if k is None:
            return
        self._seleccionar(k)
        x, y = self.pos[k]
        self.arrastre = ("mover", k, e.x - x, e.y - y)

    def _pulsar_tirador(self, e) -> str:
        item = self.lienzo.find_withtag("current")
        if item and self.sel:
            tir = next(t for t in self.lienzo.gettags(item[0]) if t.startswith("tir_"))[4:]
            self.arrastre = ("tam", tir, self.sel)
        return "break"

    def _mover(self, e) -> None:
        if not self.arrastre:
            return
        if self.arrastre[0] == "mover":
            _m, k, dx, dy = self.arrastre
            self._colocar(k, e.x - dx, e.y - dy)
            return
        _t, tir, k = self.arrastre
        nat = self.originales[k]
        x, y = self.pos[k]
        sx, sy = self.escala[k]
        ancho = max(8, e.x - x) if tir in ("esq", "der") else nat.width * sx
        alto = max(8, e.y - y) if tir in ("esq", "aba") else nat.height * sy
        nsx, nsy = ancho / nat.width, alto / nat.height
        if tir == "esq" and (e.state & 0x0001):          # Mayús: sin deformar
            nsx = nsy = max(nsx, nsy)
        self.escala[k] = (max(0.2, min(4.0, nsx)), max(0.2, min(4.0, nsy)))
        self._pintar(k)
        self._info(k)

    def _zoom(self, f: float) -> None:
        if self.sel:
            sx, sy = self.escala[self.sel]
            self.escala[self.sel] = (max(0.2, min(4.0, sx * f)), max(0.2, min(4.0, sy * f)))
            self._pintar(self.sel)
            self._info(self.sel)

    def _tam_original(self) -> None:
        if self.sel:
            self.escala[self.sel] = (1.0, 1.0)
            self._pintar(self.sel)
            self._info(self.sel)

    def _empujar(self, dx: int, dy: int) -> None:
        if self.sel:
            x, y = self.pos[self.sel]
            iman = self.iman.get()
            self.iman.set(False)
            self._colocar(self.sel, x + dx, y + dy)
            self.iman.set(iman)

    def _restablecer(self) -> None:
        for k in self.originales:
            self.pos[k] = tuple(self.defecto[k])
            self.escala[k] = (1.0, 1.0)
            self._pintar(k)
        self.estado.set("Posiciones y tamaños de fábrica.")

    def _guardar(self) -> None:
        escala = {k: [round(sx, 3), round(sy, 3)] for k, (sx, sy) in self.escala.items()
                  if abs(sx - 1) > 1e-3 or abs(sy - 1) > 1e-3}
        self.al_guardar({k: list(v) for k, v in self.pos.items()}, escala)
        self.win.destroy()


# Pantalla de carga (Ver → Personalizar… → Pantalla de carga). Se guarda en config.json, clave «splash».
SPLASH_DEFECTO = {"modo": "original", "duracion": 2.0, "barra": False, "titulo": "YTLoader",
                  "subtitulo": "Fast, Portable & Seamless Downloader", "c1": "#3B48CC", "c2": "#1E2580",
                  "texto": "#FFE800", "icono": True, "estilo": "clasico", "pos": {}, "escala": {}}
SPLASH_MAX = (640, 360)


def splash_cfg(cfg: object) -> dict:
    s = dict(SPLASH_DEFECTO)
    if isinstance(cfg, dict):
        for k, v in cfg.items():
            if k in s and isinstance(v, type(s[k])) or (k == "duracion" and isinstance(v, (int, float))):
                s[k] = v
    if s["modo"] not in ("original", "imagen", "disenada", "ninguna"):
        s["modo"] = "original"
    if s["estilo"] not in ESTILOS_DISENO:
        s["estilo"] = "clasico"
    s["duracion"] = max(0.5, min(6.0, float(s["duracion"])))
    for k in ("c1", "c2", "texto"):
        if not _COLOR_RE.fullmatch(str(s[k])):
            s[k] = SPLASH_DEFECTO[k]
    return s


def splash_imagen_propia() -> Path | None:
    for nombre in ("splash.gif", "splash.png"):
        ruta = SONIDOS_DIR.parent / nombre
        if ruta.is_file():
            return ruta
    return None


def poner_splash_propio(origen: Path) -> Path:
    """Copia la imagen elegida (los GIF animados se copian tal cual, para que se muevan)."""
    if origen.stat().st_size > 15 * 1024 * 1024:
        raise ValueError("La imagen pesa más de 15 MB.")
    carpeta = SONIDOS_DIR.parent
    carpeta.mkdir(parents=True, exist_ok=True)
    with Image.open(origen) as im:
        animado = getattr(im, "is_animated", False) and (im.format or "").upper() == "GIF"
        if not animado:
            im = im.convert("RGBA")
            im.thumbnail(SPLASH_MAX, Image.LANCZOS)
            destino = carpeta / "splash.png"
            im.save(destino)
    if animado:
        destino = carpeta / "splash.gif"
        shutil.copyfile(origen, destino)
    for viejo in ("splash.gif", "splash.png"):
        if carpeta / viejo != destino:
            try:
                (carpeta / viejo).unlink()
            except OSError:
                pass
    return destino


SPLASH_W, SPLASH_H = 600, 320
SPLASH_NOMBRES = {"icono": "Icono", "titulo": "Título", "subtitulo": "Subtítulo", "version": "Versión"}


def elementos_splash(s: dict, icono_cfg: object = None) -> dict:
    """Las partes de la pantalla de carga «diseñada» como imágenes."""
    estilo, color = s["estilo"], s["texto"]
    brillo = _hexa(_mezclar(s["c1"], "#ffffff", 0.35))
    e = {}
    if s.get("icono"):
        try:
            e["icono"] = construir_icono(icono_spec(icono_cfg), 150)
        except Exception:
            pass
    x = 215 if "icono" in e else 48
    tam = 64
    while tam > 22 and fuente_estilo(tam, estilo).getlength(s.get("titulo") or "") > SPLASH_W - x - 30:
        tam -= 4
    e["titulo"] = texto_img(s.get("titulo") or " ", tam, color, estilo, brillo=brillo)
    tam_s = 20
    while tam_s > 10 and fuente_estilo(tam_s, estilo).getlength(s.get("subtitulo") or "") > SPLASH_W - x - 30:
        tam_s -= 2
    e["subtitulo"] = texto_img(s.get("subtitulo") or " ", tam_s, color, estilo, brillo=brillo)
    e["version"] = texto_img(f"v{APP_VERSION}", 13, color, estilo, negrita=False, brillo=brillo)
    return e


def splash_pos_defecto(e: dict) -> dict:
    x = 215 if "icono" in e else 48
    return {"icono": (40, 75), "titulo": (x - 6, 168 - e["titulo"].height),
            "subtitulo": (x - 4, 166), "version": (6, SPLASH_H - e["version"].height - 2)}


def pegar(base, img, x: int, y: int) -> None:
    """alpha_composite aunque la imagen se salga por la izquierda o por arriba."""
    sx, sy = max(-x, 0), max(-y, 0)
    if sx < img.width and sy < img.height:
        base.alpha_composite(img, dest=(max(x, 0), max(y, 0)), source=(sx, sy))


def componer_splash_disenada(s: dict, icono_cfg: object = None):
    """La pantalla «diseñada»: fondo del estilo elegido, icono de la app, título, subtítulo y versión."""
    fondo = fondo_estilo(s["estilo"], SPLASH_W, SPLASH_H, s["c1"], s["c2"])
    e = elementos_splash(s, icono_cfg)
    pos = splash_pos_defecto(e)
    e = escalar_elementos(e, leer_escala(s.get("escala"), SPLASH_NOMBRES), rehacer_icono_barra(icono_cfg))
    for k, v in (s.get("pos") or {}).items():
        if k in pos and isinstance(v, (list, tuple)) and len(v) == 2:
            pos[k] = (int(v[0]), int(v[1]))
    for k, img in e.items():
        pegar(fondo, img, *pos[k])
    return fondo


def cuadros_splash(s: dict, icono_cfg: object = None) -> tuple[list, int]:
    """Imágenes (Pillow) de la pantalla de carga y ms por cuadro (más de una si es un GIF animado)."""
    if s["modo"] == "ninguna" or not PIL_OK:
        return [], 0
    if s["modo"] == "disenada":
        return [componer_splash_disenada(s, icono_cfg)], 0
    ruta = splash_imagen_propia() if s["modo"] == "imagen" else None
    if ruta is None:
        # junto al programa o, en el .exe de PyInstaller, dentro del paquete (sys._MEIPASS): el instalador
        # no copia banner.png a la carpeta de instalación
        carpetas = [LA_KASITA] + ([Path(sys._MEIPASS)] if hasattr(sys, "_MEIPASS") else [])
        ruta = next((c / n for n in ("banner.png", "splash.png", "icon.png") for c in carpetas
                     if (c / n).is_file()), None)
    if ruta is None:     # sin ninguna imagen: mejor la pantalla diseñada que ninguna
        return [componer_splash_disenada(s, icono_cfg)], 0
    cuadros, espera = [], 0
    with Image.open(ruta) as im:
        espera = int(im.info.get("duration", 80) or 80)
        for i in range(min(getattr(im, "n_frames", 1), 300)):
            im.seek(i)
            c = im.convert("RGBA")
            c.thumbnail(SPLASH_MAX, Image.LANCZOS)
            cuadros.append(c)
    return cuadros, max(espera, 20)


def show_splash_screen(root: tk.Tk, cfg: dict | None = None, cargar=None) -> None:
    """Pantalla de carga al iniciar: la original, una imagen propia (también GIF animado) o una diseñada.
    «cargar(paso)» arma el programa mientras la pantalla se ve; al terminar (y pasada la duración) se cierra.
    «paso()» la repinta entre parte y parte: mueve la barra y el GIF."""
    splash = None
    paso = lambda: None
    try:
        ajustes = load_config() if cfg is None else cfg
        s = splash_cfg(ajustes.get("splash"))
        cuadros, espera = cuadros_splash(s, ajustes.get("icon"))
        if cuadros:
            splash = tk.Toplevel(root)
            splash.overrideredirect(True)
            splash.configure(bg="#181818")
            fotos = [ImageTk.PhotoImage(c) for c in cuadros]
            w, h = fotos[0].width(), fotos[0].height()
            alto_barra = 6 if s["barra"] else 0
            lienzo = tk.Canvas(splash, width=w, height=h + alto_barra, bg="#181818", bd=0, highlightthickness=0)
            lienzo.pack()
            imagen = lienzo.create_image(0, 0, image=fotos[0], anchor="nw")
            barra = lienzo.create_rectangle(0, h, 0, h + alto_barra, fill=s["texto"], width=0) if alto_barra else None
            x = (splash.winfo_screenwidth() - w) // 2
            y = (splash.winfo_screenheight() - h) // 2
            splash.geometry(f"{w}x{h + alto_barra}+{max(x, 0)}+{max(y, 0)}")
            splash.attributes("-topmost", True)
            inicio, lleno, pasos = time.monotonic(), 0.0, 0

            def pintar(parte: float) -> None:
                nonlocal lleno
                lleno = max(lleno, min(parte, 1.0))          # la barra nunca retrocede
                if len(fotos) > 1:
                    pasado = time.monotonic() - inicio
                    lienzo.itemconfigure(imagen, image=fotos[int(pasado * 1000 / espera) % len(fotos)])
                if barra is not None:
                    lienzo.coords(barra, 0, h, w * lleno, h + alto_barra)

            def paso() -> None:
                nonlocal pasos
                pasos += 1
                pintar(pasos / (pasos + 2))
                splash.update_idletasks()        # solo repinta: no atiende eventos con el programa a medio armar

            splash.update()
    except Exception:
        write_crash_log(traceback.format_exc())
        paso = lambda: None
    try:
        if cargar is not None:
            cargar(paso)                          # un error al armar el programa sale de aquí tal cual
        while splash is not None:
            pasado = time.monotonic() - inicio
            if pasado >= s["duracion"]:
                break
            pintar(pasado / s["duracion"])
            splash.update()
            time.sleep(0.015)
    finally:
        if splash is not None:
            try:
                splash.destroy()
            except tk.TclError:
                pass


_TK_FUENTES = ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont",
               "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont")
_FUENTES_BASE: dict[str, str] = {}


def aplicar_fuente(root: tk.Misc, familia: str) -> None:
    """Cambia la familia de las fuentes por defecto de Tk ("" = vuelve a la original del sistema)."""
    for nombre in _TK_FUENTES:
        try:
            f = tkfont.nametofont(nombre, root=root)
        except tk.TclError:
            continue
        _FUENTES_BASE.setdefault(nombre, f.actual("family"))
        f.configure(family=familia or _FUENTES_BASE[nombre])


def _hex_to_colorref(hex_color: str) -> int:
    """#RRGGBB  →  0x00BBGGRR (formato COLORREF de Windows: little-endian RGB)."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def _get_hwnd(window) -> int | None:
    """HWND real de la ventana Tk (el padre del ID de Tk en Windows)."""
    try:
        import ctypes

        window.update_idletasks()
        return ctypes.windll.user32.GetParent(window.winfo_id())
    except Exception:
        return None


def _set_dwm(hwnd: int, attribute: int, colorref: int) -> bool:
    try:
        import ctypes

        v = ctypes.c_int(colorref)
        return ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(v), ctypes.sizeof(v)) == 0
    except Exception:
        return False


def apply_titlebar_theme(window, palette: "Palette") -> None:
    """
    Aplica el tema a la barra de título NATIVA de Windows 11/10 mediante APIs DWM.

    Atributos usados (todos documentados por Microsoft):
      · DWMWA_USE_IMMERSIVE_DARK_MODE (19/20) → modo claro/oscuro del sistema.
      · DWMWA_CAPTION_COLOR           (35)    → color de fondo de la barra (Win 11 22000+).
      · DWMWA_TEXT_COLOR              (36)    → color del texto del título (Win 11 22000+).
      · DWMWA_BORDER_COLOR            (34)    → color del borde de la ventana (Win 11 22000+).

    La barra de título NATIVA se conserva íntegra: botones min/max/cerrar,
    snap de Windows 11, integración con la barra de tareas, redimensionado y
    atajos de sistema siguen funcionando exactamente igual que antes.

    En Windows 10 solo funciona el modo claro/oscuro (35/36/34 devuelven error
    sin efecto visible). En Linux/macOS la función no hace nada.

    Resultado visual por tema:
      · light    → barra gris claro del sistema, texto oscuro, borde verde teal.
      · dark     → barra muy oscura (#1e1e1e), texto claro, borde verde (#2bd4a5).
      · aero     → barra azul cielo (#dceef8), texto azul oscuro, borde #168ac0.
      · metro    → barra blanca fría (#f3f5f7), texto casi negro, borde azul #0078d4.
      · macglass → barra gris plata (#e9ebef), texto oscuro, borde azul #3478f6.

    Limitación honesta: NO es una barra personalizada con canvas/overrideredirect.
    Es la barra nativa de Windows pintada con los colores de la paleta. No podemos
    cambiar la forma, los iconos de los botones ni añadir widgets dentro de la barra.
    A cambio, todo el comportamiento nativo (snap, barra de tareas, foco…) es perfecto.
    """
    if sys.platform != "win32":
        return
    hwnd = _get_hwnd(window)
    if hwnd is None:
        return
    # Modo oscuro/claro (todos los temas excepto light son oscuros o de color, no "white")
    dark_mode = 1 if _es_oscuro(palette.bg) else 0
    try:
        import ctypes

        v = ctypes.c_int(dark_mode)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0:
                break
    except Exception:
        pass
    # Color de la barra de título, texto y borde (Win 11 22000+; sin efecto en Win 10)
    _set_dwm(hwnd, 35, _hex_to_colorref(palette.bg))      # DWMWA_CAPTION_COLOR
    _set_dwm(hwnd, 36, _hex_to_colorref(palette.fg))      # DWMWA_TEXT_COLOR
    _set_dwm(hwnd, 34, _hex_to_colorref(palette.accent))  # DWMWA_BORDER_COLOR


def _dark_titlebar(window, dark: bool) -> None:
    """Compat: solo modo oscuro/claro para Toplevel secundarios que no necesitan color completo."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        hwnd = _get_hwnd(window)
        if hwnd is None:
            return
        value = ctypes.c_int(1 if dark else 0)
        for attribute in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value),
                                                          ctypes.sizeof(value)) == 0:
                break
    except Exception:
        pass


class ThemeManager:
    """
    Aplica una paleta a toda la interfaz y permite alternar claro/oscuro en caliente.
    · Claro  → tema nativo de Windows de siempre («vista»).
    · Temas personalizados → motor «clam» para que los colores se apliquen de verdad.
    Además recolorea los widgets tk clásicos y avisa a la App para repintar las tablas.
    """

    def __init__(self, root: tk.Tk, mode: str, on_palette=None) -> None:
        self.root = root
        self.mode = mode if mode in LA_KAJA_DE_KRAYOLAS else "light"
        self.on_palette = on_palette
        self._native_theme = ttk.Style(root).theme_use()

    @property
    def palette(self) -> Palette:
        return LA_KAJA_DE_KRAYOLAS[self.mode]

    def aplicar(self, mode: str | None = None) -> None:
        if mode is not None:
            if mode not in LA_KAJA_DE_KRAYOLAS:
                raise ValueError(f"Modo de tema desconocido: {mode!r}")
            self.mode = mode
        try:
            self.root.configure(bg=self.palette.bg)
        except tk.TclError:
            pass
        aplicar_fuente(self.root, self.palette.font)
        self._configure_ttk()
        self._register_options()
        self._walk(self.root)
        for child in self._children(self.root):
            if self._class(child) == "Toplevel":
                _dark_titlebar(child, _es_oscuro(self.palette.bg))
        apply_titlebar_theme(self.root, self.palette)
        if self.on_palette is not None:
            self.on_palette(self.palette)

    # ── ttk ────────────────────────────────────────────────────────────────
    def _configure_ttk(self) -> None:
        p = self.palette
        style = ttk.Style(self.root)
        # Todos los modos, también el claro, se dibujan con «clam»: es el motor ttk que permite colorear
        # (el nativo de Windows ignora gran parte de los colores).
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        self._paint_ttk(style, p)
        # Alturas de fila: se definen por tema, así que hay que repetirlas tras cada cambio.
        style.configure("Treeview", rowheight=24)
        style.configure("Media.Treeview", rowheight=THUMB_SIZE[1] + 10)
        style.configure("JD.Treeview", rowheight=24)

    @staticmethod
    def _paint_ttk(style: ttk.Style, p: Palette) -> None:
        style.configure(".", background=p.bg, foreground=p.fg, fieldbackground=p.entry_bg, bordercolor=p.border,
                        lightcolor=p.border, darkcolor=p.border, troughcolor=p.surface_alt,
                        focuscolor=p.accent, insertcolor=p.entry_fg)
        style.configure("TFrame", background=p.bg)
        style.configure("TLabel", background=p.bg, foreground=p.fg)
        style.configure("TLabelframe", background=p.bg, bordercolor=p.border)
        style.configure("TLabelframe.Label", background=p.bg, foreground=p.fg_muted)
        style.configure("TButton", background=p.button_bg, foreground=p.button_fg, bordercolor=p.border,
                        focusthickness=1, padding=(10, 4))
        style.map("TButton", background=[("pressed", p.button_active), ("active", p.button_hover),
                                         ("disabled", p.surface_alt)], foreground=[("disabled", p.fg_muted)])
        for name in ("TCheckbutton", "TRadiobutton"):
            style.configure(name, background=p.bg, foreground=p.fg, indicatorbackground=p.entry_bg,
                            indicatorforeground=p.accent)
            style.map(name, background=[("active", p.bg)], indicatorbackground=[("selected", p.accent)])
        style.configure("TEntry", fieldbackground=p.entry_bg, foreground=p.entry_fg, insertcolor=p.entry_fg)
        style.configure("TCombobox", fieldbackground=p.entry_bg, background=p.button_bg, foreground=p.entry_fg,
                        arrowcolor=p.fg, selectbackground=p.select_bg, selectforeground=p.select_fg)
        style.map("TCombobox", fieldbackground=[("readonly", p.entry_bg)], foreground=[("readonly", p.entry_fg)])
        style.configure("TNotebook", background=p.bg, bordercolor=p.border)
        style.configure("TNotebook.Tab", background=p.surface_alt, foreground=p.fg_muted, padding=(12, 5))
        style.map("TNotebook.Tab", background=[("selected", p.surface)], foreground=[("selected", p.fg)])
        style.configure("Treeview", background=p.surface, fieldbackground=p.surface, foreground=p.fg,
                        bordercolor=p.border)
        style.map("Treeview", background=[("selected", p.select_bg)], foreground=[("selected", p.select_fg)])
        style.configure("Treeview.Heading", background=p.button_bg, foreground=p.button_fg, relief="flat")
        style.map("Treeview.Heading", background=[("active", p.button_hover)])
        style.configure("TScrollbar", background=p.button_bg, troughcolor=p.surface_alt, bordercolor=p.border,
                        arrowcolor=p.fg)
        style.map("TScrollbar", background=[("active", p.button_hover)])
        # Barra de progreso estilo Windows Aero / Gel Cristal (verde esmeralda brillante con relieve)
        aero_green = "#10b981" if p.name == "dark" else "#059669"
        style.configure("Horizontal.TProgressbar", background=aero_green, troughcolor=p.surface_alt,
                        bordercolor=p.border, lightcolor="#34d399", darkcolor="#047857",
                        thickness=18)
        style.configure("Aero.Horizontal.TProgressbar", background="#10b981", troughcolor="#e5e7eb",
                        bordercolor="#9ca3af", lightcolor="#6ee7b7", darkcolor="#059669",
                        thickness=18)
        style.configure("TPanedwindow", background=p.bg)
        style.configure("TSeparator", background=p.border)

    # ── tk clásico ─────────────────────────────────────────────────────────
    def _register_options(self) -> None:
        """option_add: los widgets tk que se creen DESPUÉS (diálogos, menús…) ya nacen con la paleta."""
        p = self.palette
        add = self.root.option_add
        for pattern, value in (
                ("*Toplevel.background", p.bg), ("*Frame.background", p.bg),
                ("*Label.background", p.bg), ("*Label.foreground", p.fg),
                ("*Menu.background", p.surface), ("*Menu.foreground", p.fg),
                ("*Menu.activeBackground", p.select_bg), ("*Menu.activeForeground", p.select_fg),
                ("*Listbox.background", p.entry_bg), ("*Listbox.foreground", p.entry_fg),
                ("*Listbox.selectBackground", p.select_bg), ("*Listbox.selectForeground", p.select_fg),
                ("*TCombobox*Listbox.background", p.entry_bg), ("*TCombobox*Listbox.foreground", p.entry_fg),
                ("*TCombobox*Listbox.selectBackground", p.select_bg),
                ("*TCombobox*Listbox.selectForeground", p.select_fg)):
            add(pattern, value)

    def _options_for(self, widget_class: str) -> dict:
        p = self.palette
        if widget_class in ("Tk", "Toplevel", "Frame", "Canvas"):
            return {"bg": p.bg}
        if widget_class in ("Label", "Labelframe"):
            return {"bg": p.bg, "fg": p.fg}
        if widget_class == "Listbox":
            return {"bg": p.entry_bg, "fg": p.entry_fg, "selectbackground": p.select_bg,
                    "selectforeground": p.select_fg, "highlightbackground": p.border}
        if widget_class == "Menu":
            return {"bg": p.surface, "fg": p.fg, "activebackground": p.select_bg, "activeforeground": p.select_fg}
        return {}

    @staticmethod
    def _class(widget) -> str:
        try:
            return widget.winfo_class()
        except tk.TclError:
            return ""

    @staticmethod
    def _children(widget) -> list:
        try:
            return list(widget.winfo_children())
        except tk.TclError:
            return []

    def _walk(self, widget) -> None:
        """Recolorea el widget y sus descendientes (los ttk, clase «T…», se tematizan con Style)."""
        if getattr(widget, "ytl_fixed", False):  # p. ej. el registro, que conserva su aspecto de consola
            return
        widget_class = self._class(widget)
        if widget_class in ("Tk", "Toplevel") or (widget_class and not widget_class.startswith("T")):
            for option, value in self._options_for(widget_class).items():
                try:
                    widget.configure(**{option: value})
                except tk.TclError:
                    pass
        for child in self._children(widget):
            self._walk(child)


class LogWindow:
    """Registro en vivo en una ventana independiente (se oculta, no se destruye)."""

    def __init__(self, root: tk.Tk, on_visibility) -> None:
        self.root = root
        self.on_visibility = on_visibility
        self.al_mostrar = None          # la app pone aquí cómo rellenar la cabecera
        self.visible = False
        self._placed = False

        self.top = tk.Toplevel(root)
        self.top.title("YTLOADER TERMINAL DEBUG" + SIN_TRADUCIR)
        self.marca = "$"
        self._cabecera_hecha = False
        self.top.geometry("820x440")
        self.top.minsize(520, 260)
        self.top.protocol("WM_DELETE_WINDOW", self.hide)

        header = ttk.Frame(self.top, padding=(8, 8, 8, 4))
        header.pack(fill="x")
        ttk.Label(header, text="📜 Registro en vivo", font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Button(header, text="Limpiar", command=self.clear).pack(side="right")
        ttk.Button(header, text="Guardar…", command=self.save).pack(side="right", padx=(0, 6))
        ttk.Button(header, text="Copiar todo", command=self.copy_all).pack(side="right", padx=(0, 6))

        body = ttk.Frame(self.top, padding=(8, 0, 8, 8))
        body.pack(fill="both", expand=True)
        self.text = tk.Text(body, wrap="word", state="disabled", bg="#000000", fg="#ffffff",
                            selectbackground="#ffffff", selectforeground="#000000",
                            inactiveselectbackground="#bbbbbb",
                            font=("Consolas", 10), relief="flat", padx=6, pady=6)
        self.text.bind("<Button-1>", lambda _e: self.text.focus_set(), add="+")    # para poder copiar con Ctrl+C
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        self.text.ytl_fixed = True  # el registro conserva su aspecto de consola en ambos temas
        self.text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.top.withdraw()
        # Al mostrarse por primera vez aplica el tema de barra de título.
        self.top.bind("<Map>", lambda _e: apply_titlebar_theme(
            self.top, LA_KAJA_DE_KRAYOLAS.get(getattr(self.top, "_palette_name", "light"), LIGHT)))

    def write(self, message: str, tag: str | None = None) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.text.configure(state="normal")
        for linea in str(message).splitlines() or [""]:
            self.text.insert("end", f"{self.marca} [{stamp}] {linea}\n", (tag,) if tag else ())
        lines = int(self.text.index("end-1c").split(".")[0])
        if lines > MAX_LOG_LINES:
            primera = int(self.text.index("cuerpo").split(".")[0]) if self._cabecera_hecha else 1
            self.text.delete(f"{primera}.0", f"{primera + lines - MAX_LOG_LINES}.0")
        self.text.see("end")
        self.text.configure(state="disabled")

    def cabecera(self, lineas: list[str], admin: bool) -> None:
        """Datos del equipo, arriba del todo. Las líneas del registro empiezan con «$», o «#» con administrador."""
        self.marca = "#" if admin else "$"
        self.text.configure(state="normal")
        if self._cabecera_hecha:
            self.text.delete("1.0", "cuerpo")
        elif admin:
            for n in range(1, int(self.text.index("end-1c").split(".")[0])):
                self.text.delete(f"{n}.0")
                self.text.insert(f"{n}.0", self.marca)
        self.text.mark_set("cuerpo", "1.0")
        self.text.mark_gravity("cuerpo", "right")
        self.text.insert("1.0", "\n".join(lineas) + "\n\n")
        self._cabecera_hecha = True
        self.text.configure(state="disabled")

    def clear(self) -> None:
        self.text.configure(state="normal")
        self.text.delete("cuerpo" if self._cabecera_hecha else "1.0", "end")
        self.text.configure(state="disabled")

    def copy_all(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(self.text.get("1.0", "end-1c"))

    def save(self) -> None:
        path = filedialog.asksaveasfilename(parent=self.top, defaultextension=".txt",
                                            initialfile="ytloader_registro.txt",
                                            filetypes=[("Texto", "*.txt"), ("Todos", "*.*")])
        if not path:
            return
        try:
            Path(path).write_text(self.text.get("1.0", "end-1c"), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo guardar el registro:\n{exc}", parent=self.top)

    def show(self) -> None:
        if not self._placed:
            try:
                x = self.root.winfo_rootx() + 70
                y = self.root.winfo_rooty() + 70
                self.top.geometry(f"820x440+{max(x, 0)}+{max(y, 0)}")
            except tk.TclError:
                pass
            self._placed = True
        self.top.deiconify()
        self.top.lift()
        self.visible = True
        self.on_visibility(True)
        if self.al_mostrar is not None:
            self.al_mostrar()

    def hide(self) -> None:
        self.top.withdraw()
        self.visible = False
        self.on_visibility(False)

    def toggle(self) -> None:
        if self.visible:
            self.hide()
        else:
            self.show()


def pick_folder(parent, folders: list) -> tuple[str, object]:
    """Diálogo modal. Devuelve ('folder', Folder) | ('new', None) | ('cancel', None)."""
    result: dict = {"action": "cancel", "folder": None}
    win = tk.Toplevel(parent)
    win.title("Mover a carpeta")
    win.resizable(False, False)
    win.transient(parent)

    frame = ttk.Frame(win, padding=14)
    frame.pack()
    ttk.Label(frame, text="Elige la carpeta de playlist de destino:").pack(anchor="w")
    listbox = tk.Listbox(frame, height=min(10, max(3, len(folders))), width=52, exportselection=False)
    for folder in folders:
        listbox.insert("end", f"📁 {folder.name}  ({len(folder.children)})")
    if folders:
        listbox.selection_set(0)
    listbox.pack(fill="x", pady=(6, 10))

    def finish(action: str) -> None:
        if action == "folder":
            picked = listbox.curselection()
            if not picked:
                return
            result["folder"] = folders[picked[0]]
        result["action"] = action
        win.destroy()

    row = ttk.Frame(frame)
    row.pack(fill="x")
    ttk.Button(row, text="Mover aquí", command=lambda: finish("folder")).pack(side="left")
    ttk.Button(row, text="➕ Nueva carpeta…", command=lambda: finish("new")).pack(side="left", padx=6)
    ttk.Button(row, text="Cancelar", command=lambda: finish("cancel")).pack(side="right")
    listbox.bind("<Double-1>", lambda _e: finish("folder"))
    win.protocol("WM_DELETE_WINDOW", lambda: finish("cancel"))

    win.update_idletasks()
    try:
        x = parent.winfo_rootx() + 120
        y = parent.winfo_rooty() + 120
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
    except tk.TclError:
        pass
    win.grab_set()
    win.wait_window()
    return result["action"], result["folder"]


class MediaTab(ttk.Frame):
    """Pestaña (Música o Video): enlaces + tabla unificada con carpetas de playlist."""

    COLUMNS = ("title", "site", "dur", "size", "fmt", "dest", "status", "lyrics", "cover")
    CONTENT_COLUMNS = ("sel", "title", "dur", "status", "lyrics", "cover")

    def __init__(self, master, app: "App", kind: str, saved: dict) -> None:
        super().__init__(master, padding=8)
        self.app = app
        self.kind = kind
        self.photos: dict[int, object] = {}         # miniaturas de filas sueltas (evita que Tk las pierda)
        self.folder_photos: dict[int, object] = {}  # miniaturas de carpetas
        self.current_folder: Folder | None = None   # carpeta abierta en el panel inferior
        is_music = kind == "music"
        formats = SAVORES_DE_RUIDO if is_music else SAVORES_DE_PELIKULA
        qualities = KE_TAN_VONITO_SUENA if is_music else KE_TAN_VONITO_SE_BE

        fmt, quality = saved.get("fmt"), saved.get("quality")
        path, mode = saved.get("path"), saved.get("mode")
        default_dir = official_dirs()[0 if is_music else 1]

        width, height = THUMB_SIZE
        self.placeholder = tk.PhotoImage(master=self, width=width, height=height)
        self.placeholder.put("#2a2a2a", to=(0, 0, width, height))
        self.folder_icon = tk.PhotoImage(master=self, width=width, height=height)
        self.folder_icon.put("#2a2a2a", to=(0, 0, width, height))
        self.folder_icon.put("#e3b341", to=(14, 16, width - 14, height - 8))  # cuerpo de la carpeta
        self.folder_icon.put("#c99a2e", to=(14, 10, 40, 17))                  # pestaña

        self.url_var = tk.StringVar()
        self.fmt_var = tk.StringVar(value=fmt if fmt in formats else formats[0])
        self.quality_var = tk.StringVar(value=quality if quality in qualities else next(iter(qualities)))
        self.cover_var = tk.BooleanVar(value=bool(saved.get("cover", True)))
        self.subtitles_var = tk.BooleanVar(value=bool(saved.get("subtitles", False)))
        self.sub_langs_var = tk.StringVar(value=str(saved.get("sub_langs", "es,en.*")))
        self.sub_format_var = tk.StringVar(value=saved.get("sub_format", "srt") if saved.get("sub_format", "srt") in ("srt", "vtt") else "srt")
        self.sub_mode_var = tk.StringVar(value=saved.get("sub_mode", "external") if saved.get("sub_mode", "external") in ("external", "embed", "burn") else "external")
        self.multiaudio_var = tk.BooleanVar(value=bool(saved.get("audio_multistreams", False)))
        self.audio_langs_var = tk.StringVar(value=str(saved.get("audio_langs", "all")))
        self.detected_subs: list[str] = []
        # Ya no existe el destino «carpeta temporal»: siempre se guarda en una carpeta propia (por defecto Música/Videos).
        self.dest_mode_var = tk.StringVar(value="custom")
        self.dest_path_var = tk.StringVar(value=path if isinstance(path, str) and path else str(default_dir))
        self._build()
        # Escribir una ruta a mano activa automáticamente «carpeta propia».
        self.dest_path_var.trace_add("write", lambda *_: self.dest_mode_var.set("custom"))

    # ------------------------------------------------------------ construcción
    def _build(self) -> None:
        is_music = self.kind == "music"

        top = ttk.LabelFrame(self, text="Agregar enlace (YouTube, TikTok, Facebook, Instagram, X, Reddit, Twitch, SoundCloud, Vimeo…)", padding=8)
        top.pack(fill="x")
        self.entry = ttk.Entry(top, textvariable=self.url_var)
        self.entry.grid(row=0, column=0, sticky="ew")
        self.entry.bind("<Return>", lambda _e: self.add_links())
        ttk.Button(top, text="📋 Pegar", command=self.paste_clipboard).grid(row=0, column=1, padx=(6, 0))
        ttk.Button(top, text="➕ Agregar", command=self.add_links).grid(row=0, column=2, padx=(6, 0))
        ttk.Button(top, text="🌐 Navegador", command=self.app.open_browser).grid(row=0, column=3, padx=(6, 0))
        top.columnconfigure(0, weight=1)

        middle = ttk.Frame(self)
        middle.pack(fill="x", pady=(8, 0))
        middle.columnconfigure(1, weight=1)

        opts = ttk.LabelFrame(middle, text="Conversión", padding=8)
        opts.grid(row=0, column=0, sticky="nsw")
        ttk.Label(opts, text="Formato:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(opts, textvariable=self.fmt_var, state="readonly", width=10,
                     values=SAVORES_DE_RUIDO if is_music else SAVORES_DE_PELIKULA).grid(row=0, column=1, padx=(4, 12))
        ttk.Label(opts, text="Calidad:").grid(row=0, column=2, sticky="w")
        ttk.Combobox(opts, textvariable=self.quality_var, state="readonly", width=16,
                     values=list(KE_TAN_VONITO_SUENA if is_music else KE_TAN_VONITO_SE_BE)).grid(row=0, column=3, padx=4)
        if is_music:
            ttk.Checkbutton(opts, text="🖼 Incrustar la miniatura como carátula (ideal para iPod)",
                            variable=self.cover_var).grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))

        dest = ttk.LabelFrame(middle, text="Destino de la descarga", padding=8)
        dest.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        row = ttk.Frame(dest)
        row.grid(row=0, column=0, columnspan=3, sticky="ew")
        row.columnconfigure(1, weight=1)
        ttk.Label(row, text="📁 Guardar en:").grid(row=0, column=0, sticky="w")
        self.dest_entry = ttk.Entry(row, textvariable=self.dest_path_var)
        self.dest_entry.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        ttk.Button(row, text="Examinar…", command=self.browse_dest).grid(row=0, column=2, padx=(6, 0))
        ttk.Button(row, text="🎵 Mi Música" if is_music else "🎬 Mis Videos",
                   command=self.use_official_dir).grid(row=0, column=3, padx=(6, 0))
        dest.columnconfigure(0, weight=1)

        subs = ttk.LabelFrame(self, text="Subtítulos y Audio Multilenguaje (solo video; opcional)", padding=(8, 5))
        subs.pack(fill="x", pady=(6, 0))
        self.sub_check = ttk.Checkbutton(subs, text="Descargar subtítulos disponibles", variable=self.subtitles_var,
                                         state="normal" if not is_music else "disabled")
        self.sub_check.grid(row=0, column=0, sticky="w")
        ttk.Label(subs, text="Idiomas:").grid(row=0, column=1, padx=(10, 3), sticky="e")
        self.sub_lang_entry = ttk.Entry(subs, textvariable=self.sub_langs_var, width=14,
                                        state="normal" if not is_music else "disabled")
        self.sub_lang_entry.grid(row=0, column=2, sticky="w")
        self.sub_picker_btn = ttk.Button(subs, text="▼ Elegir", width=7, command=self.open_sub_picker,
                                         state="normal" if not is_music else "disabled")
        self.sub_picker_btn.grid(row=0, column=3, padx=(3, 8), sticky="w")

        ttk.Label(subs, text="Formato:").grid(row=0, column=4, padx=(6, 3), sticky="e")
        self.sub_format_combo = ttk.Combobox(subs, textvariable=self.sub_format_var, values=("srt", "vtt"),
                                             state="readonly" if not is_music else "disabled", width=6)
        self.sub_format_combo.grid(row=0, column=5, sticky="w")
        ttk.Label(subs, text="Salida:").grid(row=0, column=6, padx=(8, 3), sticky="e")
        self.sub_mode_combo = ttk.Combobox(subs, textvariable=self.sub_mode_var, state="readonly" if not is_music else "disabled",
                                           values=("Archivo externo", "Pista seleccionable", "Quemar en video"), width=18)
        self.sub_mode_combo.grid(row=0, column=7, sticky="w")
        self.sub_mode_combo.current({"external": 0, "embed": 1, "burn": 2}.get(self.sub_mode_var.get(), 0))
        self.sub_mode_combo.bind("<<ComboboxSelected>>", self._sub_mode_changed)

        # Fila 1: Multiaudio
        self.multi_check = ttk.Checkbutton(subs, text="🎵 Conservar pistas multiaudio (todos los idiomas de doblaje)",
                                           variable=self.multiaudio_var, state="normal" if not is_music else "disabled")
        self.multi_check.grid(row=1, column=0, columnspan=5, sticky="w", pady=(4, 0))
        self.ia_check = ttk.Checkbutton(subs, text="✨ Si no hay, generarlos con IA (Whisper)", variable=subs_ia_var(),
                                        state="normal" if not is_music else "disabled")
        if KON_OREGOTAS:
            self.ia_check.grid(row=1, column=5, columnspan=3, sticky="w", pady=(4, 0))
            ttk.Combobox(subs, textvariable=subs_modelo_var(), values=list(MODELOS_WHISPER.values()),
                         state="readonly", width=20).grid(row=1, column=8, sticky="w", padx=(6, 0), pady=(4, 0))
        subs.columnconfigure(8, weight=1)

        # Tabla principal (arriba) + contenido de la carpeta abierta (abajo, aparece al abrir una carpeta)
        self.paned = ttk.PanedWindow(self, orient="vertical")
        self.paned.pack(fill="both", expand=True, pady=(8, 0))
        box = ttk.LabelFrame(
            self.paned, padding=4,
            text="Descargas  (doble clic en una carpeta 📁 para ver su contenido · clic derecho: más opciones)")
        self.paned.add(box, weight=3)
        self.tree = ttk.Treeview(box, columns=self.COLUMNS, show="tree headings", selectmode="extended",
                                 style="Media.Treeview")
        self.tree.heading("#0", text="Miniatura")
        self.tree.column("#0", width=THUMB_SIZE[0] + 16, minwidth=THUMB_SIZE[0] + 16, stretch=False, anchor="center")
        spec = (
            ("title", "Título", 180, "w", True),
            ("site", "Sitio", 80, "w", False),
            ("dur", "Duración", 70, "center", False),
            ("size", "Tamaño aprox.", 90, "center", False),
            ("fmt", "Formato", 95, "w", False),
            ("dest", "Destino", 75, "w", False),
            ("status", "Estado", 115, "w", False),
            ("lyrics", "Letra", 90, "center", False),
            ("cover", "Carátula", 100, "center", False),
        )
        for name, text, width, anchor, stretch in spec:
            self.tree.heading(name, text=text)
            self.tree.column(name, width=width, anchor=anchor, stretch=stretch, minwidth=50)
        for tag, color in (("ok", "#1a7f37"), ("error", "#c62828"), ("running", "#0b5cad"), ("loading", "#777777")):
            self.tree.tag_configure(tag, foreground=color)
        vscroll = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vscroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vscroll.pack(side="right", fill="y")

        self.menu = tk.Menu(self, tearoff=0)  # se reconstruye en cada clic derecho
        self.tree.bind("<Button-3>", self._on_right_click)
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<ButtonRelease-1>", self.app.clic_en_letra, add="+")
        self.tree.bind("<Return>", lambda _e: self.open_selected_folder())
        self.tree.bind("<Delete>", lambda _e: self.remove_selected())
        self.tree.bind("<Control-a>", self._select_all_event)
        self.tree.bind("<Control-A>", self._select_all_event)

        self._build_contents()

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="☑ Seleccionar todo", command=self.select_all).pack(side="left")
        ttk.Button(buttons, text="📁 Nueva carpeta", command=self.new_folder).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="🗑 Quitar seleccionados", command=self.remove_selected).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="🧹 Quitar completados",
                   command=lambda: self.app.clear_completed(self.kind)).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="▶ Descargar selección", command=self.download_selected).pack(side="right")

    def _build_contents(self) -> None:
        """Panel inferior con las canciones/videos de la carpeta abierta (no se muestra hasta abrirla)."""
        self.contents = ttk.LabelFrame(self.paned, padding=4, text="📁 Carpeta")
        body = ttk.Frame(self.contents)
        body.pack(fill="both", expand=True)
        self.contents_tree = ttk.Treeview(body, columns=self.CONTENT_COLUMNS, show="headings",
                                          selectmode="extended", height=7)
        for name, text, width, anchor, stretch in (
                ("sel", "Incluir", 60, "center", False),
                ("title", "Canción / video", 460, "w", True),
                ("dur", "Duración", 80, "center", False),
                ("status", "Estado", 130, "w", False),
                ("lyrics", "Letra", 100, "center", False),
                ("cover", "Carátula", 110, "center", False)):
            self.contents_tree.heading(name, text=text)
            self.contents_tree.column(name, width=width, anchor=anchor, stretch=stretch, minwidth=50)
        for tag, color in (("ok", "#1a7f37"), ("error", "#c62828"), ("running", "#0b5cad"), ("off", "#999999")):
            self.contents_tree.tag_configure(tag, foreground=color)
        cscroll = ttk.Scrollbar(body, orient="vertical", command=self.contents_tree.yview)
        self.contents_tree.configure(yscrollcommand=cscroll.set)
        self.contents_tree.pack(side="left", fill="both", expand=True)
        cscroll.pack(side="right", fill="y")
        self.contents_tree.bind("<Button-1>", self._on_contents_click)
        self.contents_tree.bind("<Button-3>", self._on_contents_right_click)
        self.contents_tree.bind("<ButtonRelease-1>", self.app.clic_en_letra, add="+")
        self.contents_tree.bind("<Control-a>", self._contents_select_all_event)
        self.contents_tree.bind("<Control-A>", self._contents_select_all_event)

        bar = ttk.Frame(self.contents)
        bar.pack(fill="x", pady=(6, 0))
        ttk.Button(bar, text="☑ Todas", command=lambda: self.contents_set_all(True)).pack(side="left")
        ttk.Button(bar, text="☐ Ninguna", command=lambda: self.contents_set_all(False)).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="⤴ Sacar de la carpeta", command=self.contents_take_out).pack(side="left", padx=(12, 0))
        ttk.Button(bar, text="➡ Mover a otra carpeta…", command=self.contents_move).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="❌ Quitar", command=self.contents_remove).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="✖ Cerrar", command=self.close_folder_panel).pack(side="right")
        ttk.Button(bar, text="▶ Descargar marcadas", command=self.contents_download).pack(side="right", padx=(0, 6))

    # ------------------------------------------------------------ filas sueltas
    @staticmethod
    def _dest_label(dest: str) -> str:
        if dest:
            return Path(dest).name or dest
        return "Temporal"

    def _title_text(self, job: Job) -> str:
        if job.meta_state == "loading":
            return tr("⏳ Leyendo datos del enlace…")
        if job.meta_state == "fail":
            return tr(f"⚠ Sin datos · {job.url}")
        base = job.music_title if (job.kind == "music" and job.music_title) else job.title
        base = base or job.url
        if job.live:
            base = f"🔴 EN VIVO · {base}"
        if job.playlist:
            return f"📃 {base}  ·  {job.count} elementos" if job.count else f"📃 {base}"
        return base

    def _size_text(self, job: Job) -> str:
        if job.playlist or job.meta_state != "ok":
            return "—"
        if job.kind == "music":
            return format_size(job.size_music)
        return format_size(job.sizes_video.get(KE_TAN_VONITO_SE_BE.get(job.quality, 0), 0))

    def _row_values(self, job: Job) -> tuple:
        return (self._title_text(job), job.site or "—", format_duration(job.duration), self._size_text(job),
                f"{job.fmt.upper()} · {job.quality}", self._dest_label(job.dest), status_text(job), letra_celda(job), caratula_celda(job))

    def _row_tags(self, job: Job) -> tuple:
        if job.status == STATUS_OK:
            return ("ok",)
        if job.status in (STATUS_ERROR, STATUS_CANCELLED) or job.meta_state == "fail":
            return ("error",)
        if job.status == STATUS_RUNNING:
            return ("running",)
        if job.meta_state == "loading":
            return ("loading",)
        return ()

    def add_job_row(self, job: Job) -> None:
        iid = str(job.uid)
        self.tree.insert("", "end", iid=iid, image=self.placeholder, values=self._row_values(job),
                         tags=self._row_tags(job))
        self.tree.see(iid)

    def refresh_job(self, job: Job) -> None:
        if job.folder is None:
            iid = str(job.uid)
            if self.tree.exists(iid):
                self.tree.item(iid, values=self._row_values(job), tags=self._row_tags(job))
            return
        folder = job.folder
        fiid = self._fiid(folder)
        if self.tree.exists(fiid):
            self.tree.item(fiid, values=self._folder_values(folder), tags=self._folder_tags(folder))
        if self.current_folder is folder:
            iid = str(job.uid)
            if self.contents_tree.exists(iid):
                self.contents_tree.item(iid, values=self._content_values(job), tags=self._content_tags(job))
            self._update_contents_title()

    def set_thumbnail(self, job: Job, photo) -> None:
        if job.folder is not None:
            return
        iid = str(job.uid)
        if self.tree.exists(iid):
            self.photos[job.uid] = photo
            self.tree.item(iid, image=photo)

    def remove_job_row(self, uid: int) -> None:
        iid = str(uid)
        if self.tree.exists(iid):
            self.tree.delete(iid)
        self.photos.pop(uid, None)

    # ------------------------------------------------------------ filas de carpeta
    @staticmethod
    def _fiid(folder: Folder) -> str:
        return f"f{folder.fid}"

    def _folder_values(self, folder: Folder) -> tuple:
        total = len(folder.children)
        marked = sum(1 for j in folder.children if j.include)
        if total:
            title = f"📁 {folder.name}  ·  {marked}/{total} marcadas"
        else:
            title = f"📁 {folder.name}  ·  vacía (usa «Mover a carpeta…»)"
        duration = sum(j.duration for j in folder.children if j.include)
        return (title, folder.site or "—", format_duration(duration), "—",
                f"{folder.fmt.upper()} · {folder.quality}", self._dest_label(folder.dest),
                self._folder_status(folder), "")

    @staticmethod
    def _folder_status(folder: Folder) -> str:
        if not folder.children:
            return "—"
        marked = [j for j in folder.children if j.include]
        if not marked:
            return "☐ nada marcado"
        done = sum(1 for j in marked if j.status == STATUS_OK)
        errors = sum(1 for j in marked if j.status in (STATUS_ERROR, STATUS_CANCELLED))
        if any(j.status == STATUS_RUNNING for j in folder.children):
            return f"{STATUS_RUNNING} {done}/{len(marked)}"
        if any(j.status == STATUS_PAUSED for j in marked):
            return f"{STATUS_PAUSED} {done}/{len(marked)}"
        if done == len(marked):
            return STATUS_OK
        if errors:
            return f"❌ {errors} con error · {done}/{len(marked)}"
        return f"{done}/{len(marked)} listas" if done else STATUS_PENDING

    @staticmethod
    def _folder_tags(folder: Folder) -> tuple:
        marked = [j for j in folder.children if j.include]
        if any(j.status == STATUS_RUNNING for j in folder.children):
            return ("running",)
        if marked and all(j.status == STATUS_OK for j in marked):
            return ("ok",)
        if any(j.status in (STATUS_ERROR, STATUS_CANCELLED) for j in marked):
            return ("error",)
        return ()

    def add_folder_row(self, folder: Folder) -> None:
        iid = self._fiid(folder)
        self.tree.insert("", "end", iid=iid, image=self.folder_icon, values=self._folder_values(folder),
                         tags=self._folder_tags(folder))
        self.tree.see(iid)

    def refresh_folder(self, folder: Folder) -> None:
        """Actualiza la fila de la carpeta y, si está abierta, reconstruye su contenido."""
        iid = self._fiid(folder)
        if self.tree.exists(iid):
            self.tree.item(iid, values=self._folder_values(folder), tags=self._folder_tags(folder))
        if self.current_folder is folder:
            self._fill_contents(folder)

    def set_folder_thumbnail(self, folder: Folder, photo) -> None:
        iid = self._fiid(folder)
        if self.tree.exists(iid):
            self.folder_photos[folder.fid] = photo
            self.tree.item(iid, image=photo)

    def remove_folder_row(self, folder: Folder) -> None:
        iid = self._fiid(folder)
        if self.tree.exists(iid):
            self.tree.delete(iid)
        self.folder_photos.pop(folder.fid, None)
        if self.current_folder is folder:
            self.close_folder_panel()

    # ------------------------------------------------------------ panel de contenido
    def _content_values(self, job: Job) -> tuple:
        title = job.music_title if (job.kind == "music" and job.music_title) else job.title
        return ("☑" if job.include else "☐", title or job.url, format_duration(job.duration), status_text(job),
                letra_celda(job), caratula_celda(job))

    @staticmethod
    def _content_tags(job: Job) -> tuple:
        if not job.include:
            return ("off",)
        if job.status == STATUS_OK:
            return ("ok",)
        if job.status in (STATUS_ERROR, STATUS_CANCELLED):
            return ("error",)
        if job.status == STATUS_RUNNING:
            return ("running",)
        return ()

    def _update_contents_title(self) -> None:
        folder = self.current_folder
        if folder is None:
            return
        marked = sum(1 for j in folder.children if j.include)
        self.contents.configure(
            text=f"📁 {folder.name} — {marked} de {len(folder.children)} marcadas (clic en ☑ para incluir o excluir)")

    def _fill_contents(self, folder: Folder) -> None:
        children = self.contents_tree.get_children()
        if children:
            self.contents_tree.delete(*children)
        for job in folder.children:
            self.contents_tree.insert("", "end", iid=str(job.uid), values=self._content_values(job),
                                      tags=self._content_tags(job))
        self._update_contents_title()

    def open_folder_panel(self, folder: Folder) -> None:
        self.current_folder = folder
        self._fill_contents(folder)
        if str(self.contents) not in [str(p) for p in self.paned.panes()]:
            self.paned.add(self.contents, weight=2)

    def close_folder_panel(self) -> None:
        self.current_folder = None
        try:
            self.paned.forget(self.contents)
        except tk.TclError:
            pass

    def _selected_children(self) -> list[Job]:
        return [self.app.jobs[int(i)] for i in self.contents_tree.selection() if int(i) in self.app.jobs]

    def _on_contents_click(self, event):
        """Clic en la columna «Incluir»: marca o desmarca esa canción."""
        if self.contents_tree.identify_region(event.x, event.y) != "cell":
            return None
        row = self.contents_tree.identify_row(event.y)
        if row and self.contents_tree.identify_column(event.x) == "#1":
            job = self.app.jobs.get(int(row))
            if job is not None and job.folder is not None:
                job.include = not job.include
                self.refresh_job(job)
            return "break"
        return None

    def _contents_select_all_event(self, _event) -> str:
        self.contents_tree.selection_set(self.contents_tree.get_children())
        return "break"

    def _on_contents_right_click(self, event) -> None:
        row = self.contents_tree.identify_row(event.y)
        if row and row not in self.contents_tree.selection():
            self.contents_tree.selection_set(row)
        if not self.contents_tree.selection():
            return
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="➡ Mover a otra carpeta…", command=self.contents_move)
        menu.add_command(label="⤴ Sacar de la carpeta", command=self.contents_take_out)
        menu.add_command(label="🔗 Copiar enlace", command=self._contents_copy_link)
        con_letra = [j for j in self._selected_children() if j.lyrics]
        if con_letra:
            menu.add_command(label="📝 Ver letra", command=lambda: self.app.ver_letra(con_letra[0]))
        con_tapa = [j for j in self._selected_children() if j.covers]
        if con_tapa:
            menu.add_command(label="🖼 Ver carátula", command=lambda: self.app.ver_caratula(con_tapa[0]))
        menu.add_separator()
        menu.add_command(label="❌ Quitar de la lista", command=self.contents_remove)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _contents_copy_link(self) -> None:
        jobs = self._selected_children()
        if jobs:
            self.clipboard_clear()
            self.clipboard_append("\n".join(job.url for job in jobs))

    def contents_set_all(self, value: bool) -> None:
        folder = self.current_folder
        if folder is None:
            return
        for job in folder.children:
            job.include = value
        self.refresh_folder(folder)

    def contents_take_out(self) -> None:
        jobs = self._selected_children()
        if not jobs:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Selecciona una o más canciones del panel de abajo.")
            return
        self.app.move_jobs(jobs, None)

    def contents_move(self) -> None:
        jobs = self._selected_children()
        if not jobs:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Selecciona una o más canciones del panel de abajo.")
            return
        target = self._ask_target_folder(exclude=self.current_folder)
        if target is not None:
            self.app.move_jobs(jobs, target)

    def contents_remove(self) -> None:
        jobs = self._selected_children()
        if jobs:
            self.app.remove_jobs(self.kind, [job.uid for job in jobs])

    def contents_download(self) -> None:
        folder = self.current_folder
        if folder is not None:
            self.app.start_downloads([job for job in folder.children if job.include])

    # ------------------------------------------------------------ carpetas de playlist
    def _create_folder_dialog(self, default: str = "") -> Folder | None:
        name = simpledialog.askstring(NONBRE_DEL_CHUNCHE, "Nombre de la carpeta de playlist:", initialvalue=default,
                                      parent=self.winfo_toplevel())
        if name is None or not name.strip():
            return None
        dest = self._resolve_dest()
        if dest is None:
            return None
        return self.app.add_folder(self.kind, name.strip(), self.fmt_var.get(), self.quality_var.get(), dest,
                                   cover=self.cover_var.get())

    def _ask_target_folder(self, exclude: Folder | None = None) -> Folder | None:
        folders = [f for f in self.app.folders.values() if f.kind == self.kind and f is not exclude]
        action, folder = pick_folder(self.winfo_toplevel(), folders)
        if action == "folder":
            return folder  # type: ignore[return-value]
        if action == "new":
            return self._create_folder_dialog()
        return None

    def new_folder(self) -> None:
        folder = self._create_folder_dialog()
        if folder is not None:
            self.tree.selection_set(self._fiid(folder))
            self.open_folder_panel(folder)

    def folder_from_selection(self) -> None:
        jobs = self.selected_jobs()
        if not jobs:
            return
        folder = self._create_folder_dialog("Nueva carpeta")
        if folder is not None:
            self.app.move_jobs(jobs, folder)
            self.open_folder_panel(folder)

    def move_selected_to_folder(self) -> None:
        jobs = self.selected_jobs()
        if not jobs:
            return
        target = self._ask_target_folder()
        if target is not None:
            self.app.move_jobs(jobs, target)

    def rename_selected_folder(self) -> None:
        _jobs, folders = self.selected_rows()
        if len(folders) != 1:
            return
        folder = folders[0]
        name = simpledialog.askstring(NONBRE_DEL_CHUNCHE, "Nuevo nombre de la carpeta:", initialvalue=folder.name,
                                      parent=self.winfo_toplevel())
        if name and name.strip():
            folder.name = name.strip()
            self.refresh_folder(folder)

    def open_selected_folder(self) -> None:
        _jobs, folders = self.selected_rows()
        if len(folders) == 1:
            self.open_folder_panel(folders[0])

    def _on_double_click(self, event) -> None:
        row = self.tree.identify_row(event.y)
        if row.startswith("f") and int(row[1:]) in self.app.folders:
            self.open_folder_panel(self.app.folders[int(row[1:])])

    # ----------------------------------------------------------------- selección
    def selected_rows(self) -> tuple[list[Job], list[Folder]]:
        jobs: list[Job] = []
        folders: list[Folder] = []
        for iid in sorted(self.tree.selection(), key=self.tree.index):
            if iid.startswith("f"):
                folder = self.app.folders.get(int(iid[1:]))
                if folder is not None:
                    folders.append(folder)
            else:
                job = self.app.jobs.get(int(iid))
                if job is not None:
                    jobs.append(job)
        return jobs, folders

    def selected_jobs(self) -> list[Job]:
        """Solo las filas sueltas seleccionadas (sin carpetas)."""
        return self.selected_rows()[0]

    def selected_download_jobs(self) -> list[Job]:
        jobs, folders = self.selected_rows()
        result = list(jobs)
        for folder in folders:
            result.extend(job for job in folder.children if job.include)
        return result

    # ----------------------------------------------------------------- destino
    def browse_dest(self) -> None:
        initial = self.dest_path_var.get().strip()
        if not (initial and Path(initial).is_dir()):
            initial = str(official_dirs()[0 if self.kind == "music" else 1])
        chosen = filedialog.askdirectory(parent=self.winfo_toplevel(), initialdir=initial,
                                         title="Elige la carpeta de destino")
        if chosen:
            self.dest_path_var.set(os.path.normpath(chosen))
            self.dest_mode_var.set("custom")

    def use_official_dir(self) -> None:
        self.dest_path_var.set(str(official_dirs()[0 if self.kind == "music" else 1]))
        self.dest_mode_var.set("custom")

    def _resolve_dest(self) -> str | None:
        """ruta = carpeta propia validada · None = inválida (ya avisó)."""
        raw =self.dest_path_var.get().strip().strip('"')
        if not raw:
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "Escribe o elige la carpeta de destino.")
            return None
        path = Path(os.path.normpath(os.path.expandvars(os.path.expanduser(raw))))
        if not path.is_absolute():
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "Usa una ruta completa, por ejemplo:\nC:\\Users\\tu_usuario\\Music")
            return None
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".escritura_prueba"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se puede escribir en esa carpeta:\n{path}\n\n{exc}")
            return None
        self.dest_path_var.set(str(path))
        self.dest_mode_var.set("custom")
        return str(path)

    def _sub_mode_changed(self, _event=None) -> None:
        choices = {"Archivo externo": "external", "Pista seleccionable": "embed", "Quemar en video": "burn"}
        self.sub_mode_var.set(choices.get(self.sub_mode_combo.get(), "external"))

    def export_settings(self) -> dict:
        return {
            "mode": self.dest_mode_var.get(),
            "path": self.dest_path_var.get().strip(),
            "fmt": self.fmt_var.get(),
            "quality": self.quality_var.get(),
            "cover": bool(self.cover_var.get()),
            "subtitles": bool(self.subtitles_var.get()) if self.kind == "video" else False,
            "sub_langs": self.sub_langs_var.get().strip() or "es,en.*",
            "sub_format": self.sub_format_var.get(),
            "sub_mode": self.sub_mode_var.get(),
            "audio_multistreams": bool(self.multiaudio_var.get()) if self.kind == "video" else False,
            "audio_langs": self.audio_langs_var.get().strip() or "all",
        }

    def update_detected_subs(self, subs: list[str]) -> None:
        """Actualiza la lista de subtítulos detectados para el selector interactivo."""
        self.detected_subs = subs

    def open_sub_picker(self) -> None:
        """Abre un diálogo desplegable para seleccionar múltiples idiomas con casillas."""
        win = tk.Toplevel(self)
        win.title("Seleccionar Idiomas de Subtítulos")
        win.geometry("340x400")
        win.transient(self.winfo_toplevel())
        win.grab_set()

        # Barra de título oscura si aplica
        if hasattr(self.app, "theme") and hasattr(self.app.theme, "palette"):
            apply_titlebar_theme(win, self.app.theme.palette)

        common_langs = [
            ("es", "Español"),
            ("en", "Inglés (English)"),
            ("pt", "Portugués"),
            ("fr", "Francés"),
            ("de", "Alemán"),
            ("it", "Italiano"),
            ("ja", "Japonés"),
            ("ko", "Coreano"),
            ("zh", "Chino"),
            ("ru", "Ruso"),
            ("ar", "Árabe"),
            ("all", "Todos los idiomas disponibles"),
        ]

        # Añadir subtítulos detectados del último enlace analizado si no están ya
        all_options = dict(common_langs)
        for code in getattr(self, "detected_subs", []):
            if code not in all_options:
                all_options[code] = f"Detectado: {code}"

        current_codes = [c.strip() for c in self.sub_langs_var.get().split(",") if c.strip()]
        var_map = {}

        ttk.Label(win, text="Marca los idiomas que deseas descargar:", font=("Segoe UI", 9, "bold")).pack(padx=12, pady=(10, 6), anchor="w")

        frame_scroll = ttk.Frame(win)
        frame_scroll.pack(fill="both", expand=True, padx=12, pady=4)

        canvas = tk.Canvas(frame_scroll, borderwidth=0, highlightthickness=0)
        vbar = ttk.Scrollbar(frame_scroll, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=vbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        vbar.pack(side="right", fill="y")

        for code, label in all_options.items():
            is_active = (code in current_codes or ("es,en.*" in self.sub_langs_var.get() and code in ("es", "en")))
            v = tk.BooleanVar(value=is_active)
            var_map[code] = v
            ttk.Checkbutton(inner, text=f"{label}  ({code})", variable=v).pack(fill="x", pady=2, anchor="w")

        def _guardar():
            selected = [c for c, v in var_map.items() if v.get()]
            if not selected:
                selected = ["es", "en.*"]
            self.sub_langs_var.set(",".join(selected))
            self.subtitles_var.set(True)
            win.destroy()

        btn_frame = ttk.Frame(win)
        btn_frame.pack(fill="x", padx=12, pady=10)
        ttk.Button(btn_frame, text="✓ Aplicar selección", command=_guardar).pack(side="right")
        ttk.Button(btn_frame, text="Cancelar", command=win.destroy).pack(side="right", padx=(0, 6))

    # ---------------------------------------------------------------- acciones
    def paste_clipboard(self) -> None:
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return
        self.url_var.set(text.strip())
        self.add_links()

    def add_links(self) -> None:
        urls = URL_RE.findall(self.url_var.get())
        if not urls:
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "Ingresa un enlace válido que empiece con http:// o https://")
            return
        dest = self._resolve_dest()
        if dest is None:
            return
        added = duplicated = 0
        for url in urls:
            if self.app.has_job(self.kind, url):
                duplicated += 1
                continue
            job = self.app.add_job(self.kind, url, self.fmt_var.get(), self.quality_var.get(), dest,
                                   cover=self.cover_var.get(),
                                   subtitles=bool(self.subtitles_var.get()) if self.kind == "video" else False,
                                   sub_langs=self.sub_langs_var.get().strip() or "es,en.*",
                                   sub_format=self.sub_format_var.get(), sub_mode=self.sub_mode_var.get(),
                                   audio_multistreams=bool(self.multiaudio_var.get()) if self.kind == "video" else False,
                                   audio_langs=self.audio_langs_var.get().strip() or "all")
            self.app.fetcher.enqueue(job)
            added += 1
        self.url_var.set("")
        self.entry.focus_set()
        self.app.save_settings()
        extra = f" ({duplicated} repetido(s) omitido(s))" if duplicated else ""
        where = dest if dest else "carpeta temporal"
        self.app.log(f"{added} enlace(s) agregado(s) a {self._kind_label()} → {where}{extra}", "info")

    def remove_selected(self) -> None:
        jobs, folders = self.selected_rows()
        if jobs:
            self.app.remove_jobs(self.kind, [job.uid for job in jobs])
        for folder in folders:
            self.app.remove_folder(folder)

    def select_all(self) -> None:
        self.tree.selection_set(self.tree.get_children())

    def _select_all_event(self, _event) -> str:
        self.select_all()
        return "break"

    def download_selected(self) -> None:
        jobs = self.selected_download_jobs()
        if not jobs:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Selecciona uno o más elementos (o carpetas) de la tabla.")
            return
        self.app.start_downloads(jobs)

    def retry_meta_selected(self) -> None:
        for job in self.selected_jobs():
            if job.meta_state == "loading":
                continue
            job.meta_state = "loading"
            self.refresh_job(job)
            self.app.fetcher.enqueue(job)

    def apply_options_selected(self, filas: tuple | None = None) -> None:
        jobs, folders = filas or self.selected_rows()
        targets = [j for j in jobs if j.status not in (STATUS_RUNNING, STATUS_OK)]
        for folder in folders:
            targets.extend(j for j in folder.children if j.status not in (STATUS_RUNNING, STATUS_OK))
        if not targets and not folders:
            return
        dest = self._resolve_dest()
        if dest is None:
            return
        fmt, quality, cover = self.fmt_var.get(), self.quality_var.get(), self.cover_var.get()
        for folder in folders:
            folder.fmt, folder.quality, folder.dest, folder.cover = fmt, quality, dest, cover
        for job in targets:
            job.fmt, job.quality, job.dest, job.cover = fmt, quality, dest, cover
            self.app.rows(self.kind).refresh_job(job)
        for folder in folders:
            self.app.rows(self.kind).refresh_folder(folder)
        self.app.save_settings()

    def open_dest_selected(self) -> None:
        jobs, folders = self.selected_rows()
        if jobs:
            open_folder(job_out_dir(jobs[0]))
        elif folders:
            open_folder(folder_out_dir(folders[0]))

    def copy_link_selected(self) -> None:
        jobs, folders = self.selected_rows()
        links = [job.url for job in jobs] + [f.source_url for f in folders if f.source_url]
        if links:
            self.clipboard_clear()
            self.clipboard_append("\n".join(links))

    def apply_palette(self, p: Palette) -> None:
        """Repinta los colores de estado de las tablas según el tema."""
        for tag, color in (("ok", p.ok), ("error", p.error), ("running", p.info), ("loading", p.fg_muted)):
            self.tree.tag_configure(tag, foreground=color)
        for tag, color in (("ok", p.ok), ("error", p.error), ("running", p.info), ("off", p.fg_muted)):
            self.contents_tree.tag_configure(tag, foreground=color)

    # ----------------------------------------------------------------- helpers
    def _kind_label(self) -> str:
        return "música" if self.kind == "music" else "video"

    def edit_cover_selected(self) -> None:
        jobs = self.selected_download_jobs() if hasattr(self, "selected_download_jobs") else self.selected_rows()[0]
        jobs = [j for j in jobs if j.kind == "music"]
        EditorCaratula(self.app, canciones_de(jobs), str(job_out_dir(jobs[0])) if jobs else "")

    def _on_right_click(self, event) -> None:
        row = self.tree.identify_row(event.y)
        if row and row not in self.tree.selection():
            self.tree.selection_set(row)
        jobs, folders = self.selected_rows()
        if not jobs and not folders:
            return
        menu = tk.Menu(self, tearoff=0)
        self.menu = menu
        if len(folders) == 1 and not jobs:
            menu.add_command(label="📂 Abrir carpeta (ver y editar su contenido)", command=self.open_selected_folder)
            menu.add_command(label="✏ Renombrar carpeta…", command=self.rename_selected_folder)
        menu.add_command(label="▶ Descargar selección", command=self.download_selected)
        if jobs:
            menu.add_separator()
            menu.add_command(label="📁 Crear carpeta con la selección…", command=self.folder_from_selection)
            if any(f.kind == self.kind for f in self.app.folders.values()):
                menu.add_command(label="➡ Mover a carpeta…", command=self.move_selected_to_folder)
            menu.add_command(label="🔄 Reintentar lectura de datos", command=self.retry_meta_selected)
        menu.add_command(label="⚙ Aplicar formato y destino actuales", command=self.apply_options_selected)
        if any(j.lyrics for j in jobs):
            menu.add_command(label="📝 Ver letra", command=lambda: self.app.ver_letra(next(j for j in jobs if j.lyrics)))
        if any(j.covers for j in jobs):
            menu.add_command(label="🖼 Ver carátula",
                             command=lambda: self.app.ver_caratula(next(j for j in jobs if j.covers)))
        if PIL_OK and any(j.kind == "music" for j in jobs):
            menu.add_command(label="🖼 Editar carátula…", command=self.edit_cover_selected)
        menu.add_command(label="📂 Abrir carpeta de destino", command=self.open_dest_selected)
        menu.add_command(label="🔗 Copiar enlace", command=self.copy_link_selected)
        menu.add_separator()
        menu.add_command(label="❌ Eliminar de la lista", command=self.remove_selected)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()


# ── Editor de carátulas de canciones ──────────────────────────────────────────
EXT_CARATULA = (".mp3", ".m4a", ".mp4", ".flac", ".ogg", ".opus", ".wav")
TAMANOS_CARATULA = {"Original": 0, "300 × 300": 300, "500 × 500": 500, "600 × 600": 600, "1000 × 1000": 1000,
                    "1400 × 1400": 1400, "3000 × 3000": 3000}
AJUSTES_CARATULA = {"Entera, con su forma": "igual", "Cuadrada con bordes": "bordes",
                    "Cuadrada (recorta los lados)": "recortar"}
LAZ_PORTADITAZ = {"completas": False}        # al descargar: True = la miniatura entera, sin recortar a cuadrado


def leer_caratula(ruta: Path) -> bytes | None:
    """Los bytes de la carátula que lleva dentro la canción, o None."""
    import base64
    import mutagen
    from mutagen.flac import Picture
    audio = mutagen.File(ruta)
    if audio is None:
        raise ValueError("No se reconoce como archivo de audio.")
    if ruta.suffix.lower() == ".flac":
        return audio.pictures[0].data if audio.pictures else None
    tags = audio.tags
    if tags is None:
        return None
    if ruta.suffix.lower() in (".mp3", ".wav"):
        fotos = tags.getall("APIC")
        return fotos[0].data if fotos else None
    if ruta.suffix.lower() in (".m4a", ".mp4"):
        return bytes(tags["covr"][0]) if tags.get("covr") else None
    bloques = tags.get("metadata_block_picture")
    return Picture(base64.b64decode(bloques[0])).data if bloques else None


def enlace_de_cancion(ruta: Path) -> str:
    """El enlace del video que yt-dlp guardó en las etiquetas al descargar, o ""."""
    import mutagen
    audio = mutagen.File(ruta)
    if audio is None or audio.tags is None:
        return ""
    etiquetas = sorted(audio.tags.items(), key=lambda kv: "purl" not in str(kv[0]).lower())   # purl primero
    for _clave, valor in etiquetas:
        hallado = re.search(r"https?://[^\s'\"\]]+", str(valor))
        if hallado:
            return hallado.group(0)
    return ""


def miniatura_del_video(url: str) -> bytes:
    """La miniatura completa del video (sin recortar). Usa internet."""
    def bajar(direccion: str) -> bytes:
        req = urllib.request.Request(direccion, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read()

    yt = re.search(r"(?:youtu\.be/|[?&]v=|/shorts/)([\w-]{11})", url)
    if yt and urlparse(url).netloc.lower().endswith(("youtube.com", "youtu.be")):
        for nombre in ("maxresdefault", "hq720", "mqdefault"):   # las tres son 16:9
            try:
                return bajar(f"https://i.ytimg.com/vi/{yt.group(1)}/{nombre}.jpg")
            except OSError:
                pass
    import yt_dlp
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}) as y:
        info = y.extract_info(url, download=False) or {}
    if not info.get("thumbnail"):
        raise ValueError("Ese enlace no tiene miniatura.")
    return bajar(info["thumbnail"])


def preparar_caratula(datos: bytes, lado: int, ajuste: str = "recortar") -> tuple[bytes, int, int]:
    """JPEG listo para guardar. lado=0 no cambia nada. ajuste: «recortar» (cuadrada, corta los lados),
    «bordes» (cuadrada con la imagen entera) o «igual» (entera y con su forma; lado = el lado más largo)."""
    import io
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(datos)))
    if img.mode != "RGB":                      # lo transparente, sobre blanco
        img = img.convert("RGBA")
        fondo = Image.new("RGB", img.size, "white")
        fondo.paste(img, mask=img.getchannel("A"))
        img = fondo
    if lado and ajuste == "bordes":
        img = ImageOps.pad(img, (lado, lado), Image.LANCZOS, color=(0, 0, 0))
    elif lado and ajuste == "igual":
        escala = lado / max(img.size)
        img = img.resize((round(img.width * escala), round(img.height * escala)), Image.LANCZOS)
    elif lado:
        img = ImageOps.fit(img, (lado, lado), Image.LANCZOS)
    salida = io.BytesIO()
    img.save(salida, "JPEG", quality=92)
    return salida.getvalue(), img.width, img.height


def poner_caratula(ruta: Path, jpg: bytes | None, ancho: int = 0, alto: int = 0) -> None:
    """Escribe (o quita, con jpg=None) la carátula dentro de la canción; el audio no se toca."""
    import base64
    import mutagen
    from mutagen.flac import Picture
    from mutagen.id3 import APIC
    from mutagen.mp4 import MP4Cover
    audio = mutagen.File(ruta)
    if audio is None:
        raise ValueError("No se reconoce como archivo de audio.")
    ext = ruta.suffix.lower()
    foto = Picture()
    if jpg is not None:
        foto.type, foto.mime, foto.data, foto.width, foto.height, foto.depth = 3, "image/jpeg", jpg, ancho, alto, 24
    if ext == ".flac":
        audio.clear_pictures()
        if jpg is not None:
            audio.add_picture(foto)
    else:
        if audio.tags is None:
            audio.add_tags()
        if ext in (".mp3", ".wav"):
            audio.tags.delall("APIC")
            if jpg is not None:
                audio.tags.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=jpg))
        elif ext in (".m4a", ".mp4"):
            audio.tags.pop("covr", None)
            if jpg is not None:
                audio.tags["covr"] = [MP4Cover(jpg, imageformat=MP4Cover.FORMAT_JPEG)]
        else:
            if "metadata_block_picture" in audio.tags:
                del audio.tags["metadata_block_picture"]
            if jpg is not None:
                audio.tags["metadata_block_picture"] = [base64.b64encode(foto.write()).decode("ascii")]
    if ext == ".mp3":
        audio.save(v2_version=3)               # ID3 2.3: es el que muestran el Explorador y muchos reproductores
    else:
        audio.save()


def canciones_de(jobs: list) -> list[Path]:
    """Los archivos de audio ya descargados de esas tareas."""
    rutas = [Path(a) for j in jobs for a in j.artifacts]
    return list(dict.fromkeys(r for r in rutas if r.suffix.lower() in EXT_CARATULA and r.is_file()))


class EditorCaratula:
    """Ver, cambiar o redimensionar la carátula de una o varias canciones."""

    VISTA = 280

    def __init__(self, app, canciones: list | None = None, carpeta: str = "") -> None:
        self.canciones: list[Path] = []
        self.nueva: bytes | None = None        # imagen elegida; None = se trabaja con la que ya tiene cada canción
        self.carpeta = carpeta
        v = self.v = tk.Toplevel(app.root)
        v.title(tr("Editor de carátulas"))
        v.resizable(False, False)
        c = ttk.Frame(v, padding=14)
        c.pack()
        ttk.Button(c, text=tr("🎵 Elegir canciones…"), command=self.elegir_canciones).pack(anchor="w")
        self.lbl_canciones = ttk.Label(c, wraplength=360, justify="left")
        self.lbl_canciones.pack(anchor="w", pady=(4, 8))
        self.lienzo = tk.Canvas(c, width=self.VISTA, height=self.VISTA, highlightthickness=1, bg="#d9d9d9")
        self.lienzo.pack()
        self.lbl_medida = ttk.Label(c)
        self.lbl_medida.pack(pady=(4, 8))
        fila = ttk.Frame(c)
        fila.pack(fill="x")
        ttk.Button(fila, text=tr("🖼 Cambiar imagen…"), command=self.elegir_imagen).pack(side="left")
        ttk.Label(fila, text=tr("Tamaño:")).pack(side="left", padx=(12, 4))
        self.tamano = tk.StringVar(value="Original")
        combo = ttk.Combobox(fila, textvariable=self.tamano, values=list(TAMANOS_CARATULA), state="readonly", width=12)
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _e: self.mostrar())
        fila = ttk.Frame(c)
        fila.pack(fill="x", pady=(8, 0))
        ttk.Label(fila, text=tr("Ajuste:")).pack(side="left", padx=(0, 4))
        self.ajuste = tk.StringVar(value="Entera, con su forma")
        combo = ttk.Combobox(fila, textvariable=self.ajuste, values=list(AJUSTES_CARATULA), state="readonly", width=28)
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _e: self.mostrar())
        self.btn_video = ttk.Button(c, text=tr("🎬 Usar la miniatura del video"), command=self.del_video)
        self.btn_video.pack(anchor="w", pady=(8, 0))
        fila = ttk.Frame(c)
        fila.pack(fill="x", pady=(12, 0))
        self.btn_guardar = ttk.Button(fila, text=tr("💾 Guardar"), command=self.guardar)
        self.btn_guardar.pack(side="right")
        self.cargar(canciones or [])

    def cargar(self, canciones: list) -> None:
        self.canciones = list(canciones)
        n = len(self.canciones)
        self.lbl_canciones.configure(text=tr("Ninguna canción elegida.") if not n else
                                     self.canciones[0].name if n == 1 else
                                     f"{n} canciones: {self.canciones[0].name}…")
        self.de_video = {}                     # miniaturas traídas, una por canción
        for boton in (self.btn_guardar, self.btn_video):
            boton.configure(state="normal" if n else "disabled")
        self.mostrar()

    def _origen(self) -> bytes | None:
        if self.nueva is not None:
            return self.nueva
        if self.canciones and self.canciones[0] in self.de_video:
            return self.de_video[self.canciones[0]]
        return leer_caratula(self.canciones[0]) if self.canciones else None

    def mostrar(self) -> None:
        self.lienzo.delete("all")
        medio = self.VISTA // 2 + 1
        try:
            datos = self._origen()
            if datos is None:
                self.lienzo.create_text(medio, medio, text=tr("Sin carátula"))
                self.lbl_medida.configure(text="")
                return
            import io
            jpg, ancho, alto = preparar_caratula(datos, TAMANOS_CARATULA[self.tamano.get()],
                                                 AJUSTES_CARATULA[self.ajuste.get()])
            img = Image.open(io.BytesIO(jpg))
            img.thumbnail((self.VISTA, self.VISTA))
            self.foto = ImageTk.PhotoImage(img, master=self.v)
            self.lienzo.create_image(medio, medio, image=self.foto)
            self.lbl_medida.configure(text=f"{ancho} × {alto} px  ·  {len(jpg) / 1024:.0f} KB")
        except Exception as e:                  # archivo dañado o que no es imagen/audio
            self.lienzo.create_text(medio, medio, text=str(e), width=self.VISTA - 20)
            self.lbl_medida.configure(text="")

    def elegir_canciones(self) -> None:
        rutas = filedialog.askopenfilenames(
            parent=self.v, title=tr("Elegir canciones…"), initialdir=self.carpeta or None,
            filetypes=[("Audio", " ".join("*" + e for e in EXT_CARATULA))])
        if rutas:
            self.carpeta = str(Path(rutas[0]).parent)
            self.cargar([Path(r) for r in rutas])

    def elegir_imagen(self) -> None:
        ruta = filedialog.askopenfilename(parent=self.v, title=tr("Cambiar imagen…"),
                                          filetypes=[("Imagen", "*.jpg *.jpeg *.png *.webp *.bmp *.gif")])
        if not ruta:
            return
        try:
            datos = Path(ruta).read_bytes()
            preparar_caratula(datos, 0)        # que de verdad sea una imagen
        except Exception as e:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, str(e), parent=self.v)
            return
        self.nueva = datos
        self.mostrar()

    def del_video(self) -> None:
        """Trae la miniatura de cada canción desde su video; no se guarda hasta pulsar «Guardar»."""
        canciones, estado = list(self.canciones), {"fin": False, "fotos": {}, "fallos": []}
        self.btn_video.configure(state="disabled", text=tr("Buscando la miniatura…"))

        def trabajo() -> None:
            for ruta in canciones:
                try:
                    url = enlace_de_cancion(ruta)
                    if not url:
                        raise ValueError("No tiene guardado el enlace del video.")
                    estado["fotos"][ruta] = miniatura_del_video(url)
                except Exception as e:          # sin internet, video borrado…
                    estado["fallos"].append(f"{ruta.name}: {e}")
            estado["fin"] = True

        def mirar() -> None:
            if not self.v.winfo_exists():
                return
            if not estado["fin"]:
                self.v.after(200, mirar)
                return
            self.btn_video.configure(state="normal", text=tr("🎬 Usar la miniatura del video"))
            if canciones == self.canciones:
                self.nueva, self.de_video = None, estado["fotos"]
                self.mostrar()
            if estado["fallos"]:
                messagebox.showwarning(NONBRE_DEL_CHUNCHE, "\n".join(estado["fallos"][:8]), parent=self.v)

        threading.Thread(target=trabajo, daemon=True).start()
        mirar()

    def _aplicar(self, accion, listo: str) -> None:
        fallos = []
        for ruta in self.canciones:
            try:
                accion(ruta)
            except Exception as e:              # abierta en otro programa, de solo lectura, sin carátula…
                fallos.append(f"{ruta.name}: {e}")
        self.mostrar()
        if fallos:
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "\n".join(fallos[:8]), parent=self.v)
        else:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, listo, parent=self.v)

    def guardar(self) -> None:
        lado, ajuste = TAMANOS_CARATULA[self.tamano.get()], AJUSTES_CARATULA[self.ajuste.get()]

        def una(ruta: Path) -> None:
            datos = self.nueva if self.nueva is not None else self.de_video.get(ruta) or leer_caratula(ruta)
            if datos is None:
                raise ValueError(tr("Sin carátula"))
            poner_caratula(ruta, *preparar_caratula(datos, lado, ajuste))

        self._aplicar(una, tr("Carátula guardada."))


class VentanaCaratula:
    """La carátula que quedó dentro de cada canción terminada."""

    LADO = 420

    def __init__(self, app, job: Job) -> None:
        self.job = job
        v = self.v = tk.Toplevel(app.root)
        v.title(tr("Carátula"))
        v.resizable(False, False)
        c = ttk.Frame(v, padding=12)
        c.pack(fill="both", expand=True)
        self.lista = ttk.Combobox(c, state="readonly", values=[f.name + SIN_TRADUCIR for f in job.covers], width=50)
        if len(job.covers) > 1:
            self.lista.pack(fill="x", pady=(0, 8))
            self.lista.bind("<<ComboboxSelected>>", lambda _e: self.mostrar())
        self.lista.current(0)
        self.imagen = ttk.Label(c, anchor="center")
        self.imagen.pack()
        self.medida = ttk.Label(c, anchor="center")
        self.medida.pack(pady=(6, 0))
        pie = ttk.Frame(c)
        pie.pack(fill="x", pady=(10, 0))
        ttk.Button(pie, text="🖼 Editar carátula…",
                   command=lambda: EditorCaratula(app, [self.actual()])).pack(side="left")
        ttk.Button(pie, text="Cerrar", command=v.destroy).pack(side="right")
        self.mostrar()

    def actual(self) -> Path:
        return self.job.covers[max(self.lista.current(), 0)]

    def mostrar(self) -> None:
        import io
        try:
            img = Image.open(io.BytesIO(leer_caratula(self.actual())))
            self.medida.configure(text=f"{img.width} × {img.height}" + SIN_TRADUCIR)
            img.thumbnail((self.LADO, self.LADO))
            self.foto = ImageTk.PhotoImage(img)
            self.imagen.configure(image=self.foto, text="")
        except Exception:
            self.imagen.configure(image="", text=tr("Sin carátula"))
            self.medida.configure(text="")


class VentanaLetra:
    """La letra de una canción terminada: de qué servicio salió, y «Quitar letra» por si no es la suya."""

    def __init__(self, app, job: Job) -> None:
        self.app, self.job = app, job
        v = self.v = tk.Toplevel(app.root)
        v.title(tr("Letra"))
        v.geometry("480x560")
        v.minsize(360, 300)
        c = ttk.Frame(v, padding=12)
        c.pack(fill="both", expand=True)
        nombres = [Path(f["path"]).name for f in job.lyrics]
        self.lista = ttk.Combobox(c, state="readonly", values=[n + SIN_TRADUCIR for n in nombres])
        if len(nombres) > 1:                      # una playlist entera en un solo elemento
            self.lista.pack(fill="x", pady=(0, 6))
            self.lista.bind("<<ComboboxSelected>>", lambda _e: self.mostrar())
        self.lista.current(next((i for i, f in enumerate(job.lyrics) if f["text"]), 0))
        self.lbl_cancion = ttk.Label(c, font=("Segoe UI", 10, "bold"), wraplength=440, justify="left")
        self.lbl_cancion.pack(anchor="w")
        self.lbl_fuente = ttk.Label(c, wraplength=440, justify="left")
        self.lbl_fuente.pack(anchor="w", pady=(2, 0))
        self.lbl_notas = ttk.Label(c, wraplength=440, justify="left")
        self.lbl_notas.pack(anchor="w", pady=(2, 6))
        pie = ttk.Frame(c)
        pie.pack(side="bottom", fill="x", pady=(8, 0))
        self.btn_quitar = ttk.Button(pie, text="🗑 Quitar letra", command=self.quitar)
        self.btn_quitar.pack(side="left")
        self.btn_otra = ttk.Button(pie, text="🔁 Probar otra", command=self.probar_otra)
        self.btn_otra.pack(side="left", padx=(6, 0))
        ttk.Button(pie, text="Cerrar", command=v.destroy).pack(side="right")
        cuerpo = ttk.Frame(c)
        cuerpo.pack(fill="both", expand=True)
        self.texto = tk.Text(cuerpo, wrap="word", font=("Segoe UI", 10), padx=8, pady=6, width=40, height=10,
                             bg=app.theme.palette.entry_bg, fg=app.theme.palette.entry_fg)
        barra = ttk.Scrollbar(cuerpo, orient="vertical", command=self.texto.yview)
        self.texto.configure(yscrollcommand=barra.set)
        self.texto.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        self.mostrar()

    def ficha(self) -> dict:
        return self.job.lyrics[max(self.lista.current(), 0)]

    def mostrar(self) -> None:
        f = self.ficha()
        self.lbl_cancion.configure(text=Path(f["path"]).name + SIN_TRADUCIR)
        self.lbl_fuente.configure(text=f"Servicio: {f['source']}" if f["text"] else "")
        self.lbl_notas.configure(text="\n".join(tr(n) for n in f["notes"]) + SIN_TRADUCIR)
        self.texto.configure(state="normal")
        self.texto.delete("1.0", "end")
        if f["text"]:
            self.texto.insert("1.0", letras.readable(f["text"]))
        self.texto.configure(state="disabled")
        buscando = f.get("buscando", False)
        if buscando:
            self.lbl_notas.configure(text="Buscando la letra…")
        self.btn_quitar.configure(state="normal" if f["text"] and not buscando else "disabled")
        self.btn_otra.configure(state="normal" if f.get("info") and not buscando else "disabled")

    def probar_otra(self) -> None:
        """Las demás fuentes son de repuesto: busca en la siguiente que no se haya probado."""
        f = self.ficha()
        if f.get("buscando") or not f.get("info"):
            return
        if not Path(f["path"]).is_file():
            messagebox.showerror(NONBRE_DEL_CHUNCHE, "El archivo ya no está donde se descargó.", parent=self.v)
            return
        f["buscando"] = True
        self.mostrar()

        def trabajo() -> None:
            limite = time.monotonic() + 40
            try:
                letras.another(f, f["info"], detener=lambda: time.monotonic() > limite)
            finally:
                f["buscando"] = False

        hilo = threading.Thread(target=trabajo, daemon=True)
        hilo.start()

        def mirar() -> None:                      # sigue aunque se cierre la ventana: la fila se actualiza igual
            if hilo.is_alive():
                self.app.root.after(150, mirar)
                return
            self.app.rows(self.job.kind).refresh_job(self.job)
            if self.v.winfo_exists():
                self.mostrar()
        mirar()

    def quitar(self) -> None:
        f = self.ficha()
        try:
            if not Path(f["path"]).is_file():
                raise OSError(tr("El archivo ya no está donde se descargó."))
            letras.remove(f["path"], f["lrc"], f["text"])
        except Exception as e:                    # abierta en un reproductor, de solo lectura, movida…
            messagebox.showerror(NONBRE_DEL_CHUNCHE, tr("No se pudo quitar la letra:") + f"\n{e}" + SIN_TRADUCIR, parent=self.v)
            return
        f.update(text="", source="", lrc="", notes=["Letra quitada."])
        self.mostrar()
        self.app.rows(self.job.kind).refresh_job(self.job)


class JDownloaderView(ttk.Frame):
    """
    Vista estilo JDownloader 2: barra de herramientas, árbol de paquetes (carpetas) con tamaño, estado,
    velocidad, ETA, descargado, progreso y destino, y un panel «Añadir enlaces» debajo.
    Muestra Música y Video en una sola lista. Comparte los datos (jobs/folders) con la vista clásica y
    reutiliza los ajustes de formato/destino de las pestañas, así que ambas estilos están siempre sincronizados.
    """

    COLUMNS = ("size", "site", "status", "lyrics", "cover", "speed", "eta", "loaded", "progress", "dest")

    def __init__(self, master, app: "App") -> None:
        super().__init__(master, padding=0)
        self.app = app
        self.kind_var = tk.StringVar(value="music")
        self.url_var = tk.StringVar()
        self.speed_var = tk.StringVar(value="⬇ 0 B/s")
        self.menu = tk.Menu(self, tearoff=0)  # se reconstruye en cada clic derecho
        self._build()
        self._bind_kind()

    # ------------------------------------------------------------ construcción
    def _build(self) -> None:
        bar = ttk.Frame(self, padding=(0, 0, 0, 6))
        bar.pack(fill="x")
        self.start_btn = ttk.Button(bar, text="▶ Iniciar descargas", command=lambda: self.app.start_downloads(None))
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(bar, text="⏹ Detener", command=self.app.stop_downloads, state="disabled")
        self.stop_btn.pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="⏸ Pausar", command=self.app.pause_downloads).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="▶ Reanudar", command=self.app.resume_downloads).pack(side="left", padx=(6, 0))
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=10)
        ttk.Button(bar, text="📁 Nuevo paquete", command=self.new_package).pack(side="left")
        ttk.Button(bar, text="🗑 Quitar", command=self.remove_selected).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="🧹 Limpiar completados", command=self.clear_completed).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="🌐 Navegador", command=self.app.open_browser).pack(side="left", padx=(6, 0))
        ttk.Label(bar, textvariable=self.speed_var, width=16, anchor="e").pack(side="right")

        box = ttk.Frame(self)
        box.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(box, columns=self.COLUMNS, show="tree headings", selectmode="extended",
                                 style="JD.Treeview")
        self.tree.heading("#0", text="Nombre")
        self.tree.column("#0", width=360, minwidth=220, stretch=True)
        spec = (
            ("size", "Tamaño", 95, "e"), ("site", "Sitio", 95, "w"), ("status", "Estado", 115, "w"), ("lyrics", "Letra", 100, "center"),
            ("cover", "Carátula", 110, "center"),
            ("speed", "Velocidad", 100, "e"), ("eta", "ETA", 80, "e"), ("loaded", "Descargado", 95, "e"),
            ("progress", "Progreso", 170, "w"), ("dest", "Destino", 220, "w"),
        )
        for name, text, width, anchor in spec:
            self.tree.heading(name, text=text)
            self.tree.column(name, width=width, anchor=anchor, stretch=False, minwidth=50)
        vscroll = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        hscroll = ttk.Scrollbar(box, orient="horizontal", command=self.tree.xview)
        self._native_bars: dict[str, ttk.Progressbar] = {}
        def _on_scroll(*args):
            vscroll.set(*args)
            self._sync_native_bars()
        def _on_hscroll(*args):
            hscroll.set(*args)
            self._sync_native_bars()
        self.tree.configure(yscrollcommand=_on_scroll, xscrollcommand=_on_hscroll)
        self.tree.bind("<Configure>", lambda _e: self._sync_native_bars())
        self.tree.bind("<<TreeviewOpen>>", lambda _e: self._sync_native_bars())
        self.tree.bind("<<TreeviewClose>>", lambda _e: self._sync_native_bars())
        hscroll.pack(side="bottom", fill="x")
        self.tree.pack(side="left", fill="both", expand=True)
        vscroll.pack(side="right", fill="y")
        self.tree.bind("<Button-3>", self._on_right_click)
        self.tree.bind("<ButtonRelease-1>", self.app.clic_en_letra, add="+")
        self.tree.bind("<Delete>", lambda _e: self.remove_selected())
        self.tree.bind("<Control-a>", self._select_all_event)
        self.tree.bind("<Control-A>", self._select_all_event)

        panel = ttk.LabelFrame(self, text="Añadir enlaces", padding=8)
        panel.pack(fill="x", pady=(8, 0))
        row1 = ttk.Frame(panel)
        row1.pack(fill="x")
        self.entry = ttk.Entry(row1, textvariable=self.url_var)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda _e: self.add_links())
        ttk.Button(row1, text="📋 Pegar", command=self.paste_clipboard).pack(side="left", padx=(6, 0))
        ttk.Button(row1, text="➕ Añadir", command=self.add_links).pack(side="left", padx=(6, 0))

        row2 = ttk.Frame(panel)
        row2.pack(fill="x", pady=(8, 0))
        ttk.Radiobutton(row2, text="🎵 Música", variable=self.kind_var, value="music",
                        command=self._bind_kind).pack(side="left")
        ttk.Radiobutton(row2, text="🎬 Video", variable=self.kind_var, value="video",
                        command=self._bind_kind).pack(side="left", padx=(8, 14))
        ttk.Label(row2, text="Formato:").pack(side="left")
        self.fmt_combo = ttk.Combobox(row2, state="readonly", width=9)
        self.fmt_combo.pack(side="left", padx=(4, 10))
        ttk.Label(row2, text="Calidad:").pack(side="left")
        self.quality_combo = ttk.Combobox(row2, state="readonly", width=15)
        self.quality_combo.pack(side="left", padx=(4, 10))
        self.cover_check = ttk.Checkbutton(row2, text="🖼 Carátula")
        self.cover_check.pack(side="left")

        row3 = ttk.Frame(panel)
        row3.pack(fill="x", pady=(8, 0))
        ttk.Label(row3, text="📁 Guardar en:").pack(side="left")
        self.dest_entry = ttk.Entry(row3)
        self.dest_entry.pack(side="left", fill="x", expand=True, padx=(6, 0))
        ttk.Button(row3, text="Examinar…", command=self.browse_dest).pack(side="left", padx=(6, 0))

        row4 = ttk.Frame(panel)
        row4.pack(fill="x", pady=(7, 0))
        self.sub_check = ttk.Checkbutton(row4, text="Subtítulos", command=lambda: None)
        self.sub_check.pack(side="left")
        self.sub_lang_entry = ttk.Entry(row4, width=13)
        self.sub_lang_entry.pack(side="left", padx=(4, 4))
        self.sub_picker_btn = ttk.Button(row4, text="▼", width=3, command=self.open_sub_picker)
        self.sub_picker_btn.pack(side="left", padx=(0, 6))
        ttk.Label(row4, text="Idioma(s)").pack(side="left")
        self.sub_format_combo = ttk.Combobox(row4, state="readonly", values=("srt", "vtt"), width=5)
        self.sub_format_combo.pack(side="left", padx=(8, 4))
        self.sub_mode_combo = ttk.Combobox(row4, state="readonly",
                                           values=("Archivo externo", "Pista seleccionable", "Quemar en video"), width=19)
        self.sub_mode_combo.pack(side="left")
        self.sub_mode_combo.bind("<<ComboboxSelected>>", self._sub_mode_changed)

        row5 = ttk.Frame(panel)
        row5.pack(fill="x", pady=(4, 0))
        self.multi_check = ttk.Checkbutton(row5, text="🎵 Multiaudio (todas las pistas de doblaje)")
        self.multi_check.pack(side="left")
        self.ia_check = ttk.Checkbutton(row5, text="✨ Subtítulos con IA si no hay", variable=subs_ia_var())
        if KON_OREGOTAS:
            self.ia_check.pack(side="left", padx=(12, 0))
            ttk.Combobox(row5, textvariable=subs_modelo_var(), values=list(MODELOS_WHISPER.values()),
                         state="readonly", width=20).pack(side="left", padx=(6, 0))

    # ------------------------------------------------- ajustes de la pestaña activa
    def _tab(self) -> "MediaTab":
        return self.app.tabs[self.kind_var.get()]

    def _bind_kind(self) -> None:
        """Enlaza los controles con las variables de la pestaña elegida (única fuente de verdad)."""
        tab = self.app.tabs.get(self.kind_var.get())
        if tab is None:
            return
        is_music = self.kind_var.get() == "music"
        self.fmt_combo.configure(textvariable=tab.fmt_var, values=list(SAVORES_DE_RUIDO if is_music else SAVORES_DE_PELIKULA))
        self.quality_combo.configure(textvariable=tab.quality_var,
                                     values=list(KE_TAN_VONITO_SUENA if is_music else KE_TAN_VONITO_SE_BE))
        self.cover_check.configure(variable=tab.cover_var, state="normal" if is_music else "disabled")
        self.sub_check.configure(variable=tab.subtitles_var, state="disabled" if is_music else "normal")
        self.sub_lang_entry.configure(textvariable=tab.sub_langs_var, state="disabled" if is_music else "normal")
        self.sub_picker_btn.configure(state="disabled" if is_music else "normal")
        self.multi_check.configure(variable=getattr(tab, "multiaudio_var", None), state="disabled" if is_music else "normal")
        self.ia_check.configure(state="disabled" if is_music else "normal")
        self.sub_format_combo.configure(textvariable=tab.sub_format_var, state="disabled" if is_music else "readonly")
        self.sub_mode_combo.configure(textvariable=None, state="disabled" if is_music else "readonly")
        self.sub_mode_combo.current({"external": 0, "embed": 1, "burn": 2}.get(tab.sub_mode_var.get(), 0))
        self.dest_entry.configure(textvariable=tab.dest_path_var)

    def open_sub_picker(self) -> None:
        self._tab().open_sub_picker()

    def _sub_mode_changed(self, _event=None) -> None:
        choices = {"Archivo externo": "external", "Pista seleccionable": "embed", "Quemar en video": "burn"}
        self._tab().sub_mode_var.set(choices.get(self.sub_mode_combo.get(), "external"))

    def browse_dest(self) -> None:
        self._tab().browse_dest()

    def paste_clipboard(self) -> None:
        self._tab().paste_clipboard()

    def add_links(self) -> None:
        tab = self._tab()
        tab.url_var.set(self.url_var.get().strip())
        tab.add_links()
        if not tab.url_var.get():  # la pestaña vacía su entrada cuando agregó algo
            self.url_var.set("")

    def set_busy(self, busy: bool) -> None:
        self.start_btn.configure(state="disabled" if busy else "normal")
        self.stop_btn.configure(state="normal" if busy else "disabled")

    # ------------------------------------------------------------ textos de las filas
    @staticmethod
    def _fiid(folder: Folder) -> str:
        return f"f{folder.fid}"

    @staticmethod
    def _total(job: Job) -> float:
        return job_total_bytes(job)

    def _loaded(self, job: Job) -> float:
        return self._total(job) if job.status == STATUS_OK else job_loaded_bytes(job)

    @staticmethod
    def _job_pct(job: Job) -> float:
        if job.status == STATUS_OK:
            return 100.0
        return job.pct if job.status == STATUS_RUNNING else 0.0

    def _job_name(self, job: Job) -> str:
        icon = "🎵" if job.kind == "music" else "🎬"
        if job.meta_state == "loading":
            title = "Leyendo datos del enlace…"
        elif job.meta_state == "fail":
            title = f"Sin datos · {job.url}"
        else:
            title = (job.music_title if (job.kind == "music" and job.music_title) else job.title) or job.url
        if job.live:
            title = f"🔴 EN VIVO · {title}"
        return f"{icon} {title}"

    def _job_values(self, job: Job) -> tuple:
        total, loaded = self._total(job), self._loaded(job)
        running = job.status == STATUS_RUNNING
        status = "☐ Excluido" if (job.folder is not None and not job.include) else job.status
        if job.live and running:
            bar = f"🔴 {hms(job.rec_seconds)}"  # directo: tiempo grabado, sin porcentaje inventado
            status = "🔴 Grabando"
        elif job.status in (STATUS_RUNNING, STATUS_OK):
            bar = f"  {self._job_pct(job):.1f}%"
        else:
            bar = ""
        return (jd_size(total) if total > 0 else "—", job.site or "—", status, letra_celda(job), caratula_celda(job),
                jd_speed(job.speed) if running and job.speed > 0 else "",
                jd_eta(job.eta) if running and job.eta > 0 else "",
                jd_size(loaded, 2) if loaded > 0 else "", bar, str(job_out_dir(job)))

    @staticmethod
    def _job_tags(job: Job) -> tuple:
        if job.folder is not None and not job.include:
            return ("off",)
        if job.status == STATUS_OK:
            return ("ok",)
        if job.status in (STATUS_ERROR, STATUS_CANCELLED) or job.meta_state == "fail":
            return ("error",)
        if job.status == STATUS_RUNNING:
            return ("running",)
        if job.meta_state == "loading":
            return ("loading",)
        return ()

    @staticmethod
    def _folder_name(folder: Folder) -> str:
        return f"📁 {folder.name}  [{len(folder.children)}]"

    def _folder_values(self, folder: Folder) -> tuple:
        kids = [j for j in folder.children if j.include]
        total = sum(self._total(j) for j in kids)
        loaded = sum(self._loaded(j) for j in kids)
        running = [j for j in folder.children if j.status == STATUS_RUNNING]
        done = sum(1 for j in kids if j.status == STATUS_OK)
        pct = ((done + sum(j.pct for j in running) / 100) / len(kids) * 100) if kids else 0.0
        speed = sum(j.speed for j in running)
        eta = max((j.eta for j in running), default=0)
        status = MediaTab._folder_status(folder)
        bar = f"  {pct:.1f}%" if (running or done) else ""
        return (jd_size(total) if total > 0 else "—", folder.site or "—", status, "",
                jd_speed(speed) if running and speed > 0 else "", jd_eta(eta) if running and eta > 0 else "",
                jd_size(loaded, 2) if loaded > 0 else "", bar, str(folder_out_dir(folder)))

    # ------------------------------------------------------------ filas (interfaz de vista)
    def _insert_child(self, folder: Folder, job: Job) -> None:
        iid = str(job.uid)
        if self.tree.exists(iid):  # el elemento venía de otra carpeta o estaba suelto
            self.tree.delete(iid)
        self.tree.insert(self._fiid(folder), "end", iid=iid, text=self._job_name(job),
                         values=self._job_values(job), tags=self._job_tags(job))

    def add_job_row(self, job: Job) -> None:
        if job.folder is not None:
            self.refresh_folder(job.folder)
            return
        iid = str(job.uid)
        if self.tree.exists(iid):
            self.tree.delete(iid)
        self.tree.insert("", "end", iid=iid, text=self._job_name(job), values=self._job_values(job),
                         tags=self._job_tags(job))
        self.tree.see(iid)

    def refresh_job(self, job: Job) -> None:
        iid = str(job.uid)
        if self.tree.exists(iid):
            self.tree.item(iid, text=self._job_name(job), values=self._job_values(job), tags=self._job_tags(job))
        if job.status in (STATUS_RUNNING, STATUS_OK):
            self._update_bar_widget(iid, self._job_pct(job))
        else:
            self._remove_bar_widget(iid)
        if job.folder is not None:
            self._update_folder_row(job.folder)
        self._update_speed()

    def _update_bar_widget(self, iid: str, pct: float) -> None:
        """Crea o actualiza una barra nativa de Windows (Aero/Vista) incrustada en la celda."""
        if not self.tree.exists(iid):
            self._remove_bar_widget(iid)
            return
        if iid not in self._native_bars:
            pb = ttk.Progressbar(self.tree, mode="determinate", maximum=100)
            self._native_bars[iid] = pb
        else:
            pb = self._native_bars[iid]
        pb["value"] = max(0.0, min(float(pct), 100.0))
        bbox = self.tree.bbox(iid, "progress")
        if bbox:
            x, y, w, h = bbox
            pb.place(x=x + 3, y=y + 2, width=max(10, w - 6), height=max(6, h - 4))
        else:
            pb.place_forget()

    def _remove_bar_widget(self, iid: str) -> None:
        pb = self._native_bars.pop(iid, None)
        if pb is not None:
            try:
                pb.destroy()
            except Exception:
                pass

    def _sync_native_bars(self) -> None:
        """Repagina las barras nativas incrustadas según el scroll y visibilidad."""
        for iid, pb in list(self._native_bars.items()):
            if not self.tree.exists(iid):
                self._remove_bar_widget(iid)
                continue
            bbox = self.tree.bbox(iid, "progress")
            if bbox:
                x, y, w, h = bbox
                pb.place(x=x + 3, y=y + 2, width=max(10, w - 6), height=max(6, h - 4))
            else:
                pb.place_forget()

    def remove_job_row(self, uid: int) -> None:
        iid = str(uid)
        self._remove_bar_widget(iid)
        if self.tree.exists(iid):
            self.tree.delete(iid)

    def add_folder_row(self, folder: Folder) -> None:
        self.refresh_folder(folder)
        self.tree.see(self._fiid(folder))

    def _update_folder_row(self, folder: Folder) -> None:
        fiid = self._fiid(folder)
        if self.tree.exists(fiid):
            self.tree.item(fiid, text=self._folder_name(folder), values=self._folder_values(folder),
                           tags=MediaTab._folder_tags(folder))
            kids = [j for j in folder.children if j.include]
            running = [j for j in folder.children if j.status == STATUS_RUNNING]
            done = sum(1 for j in kids if j.status == STATUS_OK)
            pct = ((done + sum(j.pct for j in running) / 100) / len(kids) * 100) if kids else 0.0
            if running or done:
                self._update_bar_widget(fiid, pct)
            else:
                self._remove_bar_widget(fiid)

    def refresh_folder(self, folder: Folder) -> None:
        """Actualiza el paquete y reconstruye sus hijos (tras mover, quitar o añadir elementos)."""
        fiid = self._fiid(folder)
        if not self.tree.exists(fiid):
            self.tree.insert("", "end", iid=fiid, text=self._folder_name(folder),
                             values=self._folder_values(folder), tags=MediaTab._folder_tags(folder))
        else:
            self._update_folder_row(folder)
        children = self.tree.get_children(fiid)
        if children:
            self.tree.delete(*children)
        for job in folder.children:
            self._insert_child(folder, job)

    def remove_folder_row(self, folder: Folder) -> None:
        fiid = self._fiid(folder)
        self._remove_bar_widget(fiid)
        if self.tree.exists(fiid):
            self.tree.delete(fiid)

    def set_thumbnail(self, job: Job, photo) -> None:  # JDownloader no usa miniaturas
        return None

    def set_folder_thumbnail(self, folder: Folder, photo) -> None:
        return None

    def _update_speed(self) -> None:
        speed = sum(j.speed for j in self.app.jobs.values() if j.status == STATUS_RUNNING)
        self.speed_var.set("⬇ " + jd_speed(speed))

    def apply_palette(self, p: Palette) -> None:
        for tag, color in (("ok", p.ok), ("error", p.error), ("running", p.info), ("loading", p.fg_muted),
                           ("off", p.fg_muted)):
            self.tree.tag_configure(tag, foreground=color)

    # ------------------------------------------------------------ selección y acciones
    def selected_rows(self) -> tuple[list[Job], list[Folder]]:
        jobs: list[Job] = []
        folders: list[Folder] = []
        for iid in self.tree.selection():
            if iid.startswith("f"):
                folder = self.app.folders.get(int(iid[1:]))
                if folder is not None:
                    folders.append(folder)
            else:
                job = self.app.jobs.get(int(iid))
                if job is not None:
                    jobs.append(job)
        return jobs, folders

    def selected_download_jobs(self) -> list[Job]:
        jobs, folders = self.selected_rows()
        result = list(jobs)
        for folder in folders:
            result.extend(j for j in folder.children if j.include and j not in result)
        return result

    def apply_options_selected(self) -> None:
        """Cada elemento recibe los ajustes de su tipo (Música o Video), como en la vista clásica."""
        jobs, folders = self.selected_rows()
        for kind in ("music", "video"):
            filas = ([j for j in jobs if j.kind == kind], [f for f in folders if f.kind == kind])
            if filas[0] or filas[1]:
                self.app.tabs[kind].apply_options_selected(filas)

    def _select_all_event(self, _event) -> str:
        self.tree.selection_set(self.tree.get_children())
        return "break"

    def download_selected(self) -> None:
        jobs = self.selected_download_jobs()
        if not jobs:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Selecciona uno o más elementos (o paquetes) de la lista.")
            return
        self.app.start_downloads(jobs)

    def new_package(self) -> None:
        folder = self._tab()._create_folder_dialog("Nuevo paquete")
        if folder is not None:
            self.tree.selection_set(self._fiid(folder))

    def remove_selected(self) -> None:
        jobs, folders = self.selected_rows()
        for kind in ("music", "video"):
            uids = [j.uid for j in jobs if j.kind == kind]
            if uids:
                self.app.remove_jobs(kind, uids)
        for folder in folders:
            self.app.remove_folder(folder)

    def clear_completed(self) -> None:
        for kind in ("music", "video"):
            self.app.clear_completed(kind)

    def folder_from_selection(self) -> None:
        jobs = [j for j in self.selected_rows()[0] if j.folder is None]
        if not jobs:
            return
        kind = jobs[0].kind
        folder = self.app.tabs[kind]._create_folder_dialog("Nuevo paquete")
        if folder is not None:
            self.app.move_jobs([j for j in jobs if j.kind == kind], folder)
            self.tree.item(self._fiid(folder), open=True)

    def move_selected(self) -> None:
        jobs = self.selected_rows()[0]
        if not jobs:
            return
        target = self.app.tabs[jobs[0].kind]._ask_target_folder()
        if target is not None:
            self.app.move_jobs([j for j in jobs if j.kind == target.kind], target)

    def take_out_selected(self) -> None:
        self.app.move_jobs([j for j in self.selected_rows()[0] if j.folder is not None], None)

    def toggle_include_selected(self) -> None:
        for job in self.selected_rows()[0]:
            if job.folder is not None:
                job.include = not job.include
                self.app.rows(job.kind).refresh_job(job)

    def rename_selected_folder(self) -> None:
        folders = self.selected_rows()[1]
        if len(folders) != 1:
            return
        folder = folders[0]
        name = simpledialog.askstring(NONBRE_DEL_CHUNCHE, "Nuevo nombre del paquete:", initialvalue=folder.name,
                                      parent=self.winfo_toplevel())
        if name and name.strip():
            folder.name = name.strip()
            self.app.rows(folder.kind).refresh_folder(folder)

    def retry_meta_selected(self) -> None:
        for job in self.selected_rows()[0]:
            if job.meta_state != "loading" and job.folder is None:
                job.meta_state = "loading"
                self.app.rows(job.kind).refresh_job(job)
                self.app.fetcher.enqueue(job)

    def open_dest_selected(self) -> None:
        jobs, folders = self.selected_rows()
        if jobs:
            open_folder(job_out_dir(jobs[0]))
        elif folders:
            open_folder(folder_out_dir(folders[0]))

    def copy_link_selected(self) -> None:
        jobs, folders = self.selected_rows()
        links = [j.url for j in jobs] + [f.source_url for f in folders if f.source_url]
        if links:
            self.clipboard_clear()
            self.clipboard_append("\n".join(links))

    def edit_cover_selected(self) -> None:
        jobs = self.selected_download_jobs() if hasattr(self, "selected_download_jobs") else self.selected_rows()[0]
        jobs = [j for j in jobs if j.kind == "music"]
        EditorCaratula(self.app, canciones_de(jobs), str(job_out_dir(jobs[0])) if jobs else "")

    def _on_right_click(self, event) -> None:
        row = self.tree.identify_row(event.y)
        if row and row not in self.tree.selection():
            self.tree.selection_set(row)
        jobs, folders = self.selected_rows()
        if not jobs and not folders:
            return
        menu = tk.Menu(self, tearoff=0)
        self.menu = menu
        menu.add_command(label="▶ Descargar selección", command=self.download_selected)
        if len(folders) == 1 and not jobs:
            menu.add_command(label="✏ Renombrar paquete…", command=self.rename_selected_folder)
        if jobs:
            menu.add_separator()
            if any(j.folder is None for j in jobs):
                menu.add_command(label="📁 Crear paquete con la selección…", command=self.folder_from_selection)
            if any(f.kind in {j.kind for j in jobs} for f in self.app.folders.values()):
                menu.add_command(label="➡ Mover a paquete…", command=self.move_selected)
            if any(j.folder is not None for j in jobs):
                menu.add_command(label="⤴ Sacar del paquete", command=self.take_out_selected)
                menu.add_command(label="☑ Incluir / ☐ excluir de la descarga", command=self.toggle_include_selected)
            menu.add_command(label="🔄 Reintentar lectura de datos", command=self.retry_meta_selected)
        menu.add_command(label="⚙ Aplicar formato y destino actuales", command=self.apply_options_selected)
        if any(j.lyrics for j in jobs):
            menu.add_command(label="📝 Ver letra", command=lambda: self.app.ver_letra(next(j for j in jobs if j.lyrics)))
        if any(j.covers for j in jobs):
            menu.add_command(label="🖼 Ver carátula",
                             command=lambda: self.app.ver_caratula(next(j for j in jobs if j.covers)))
        if PIL_OK and any(j.kind == "music" for j in jobs):
            menu.add_command(label="🖼 Editar carátula…", command=self.edit_cover_selected)
        menu.add_command(label="📂 Abrir carpeta de destino", command=self.open_dest_selected)
        menu.add_command(label="🔗 Copiar enlace", command=self.copy_link_selected)
        menu.add_separator()
        menu.add_command(label="❌ Quitar de la lista", command=self.remove_selected)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()


class BrowserWindow:
    """Ventana independiente para explorar y capturar enlaces (navegador embebido opcional)."""

    BOOKMARKS = (("YouTube", "https://m.youtube.com"), ("TikTok", "https://www.tiktok.com"),
                 ("Facebook", "https://m.facebook.com"), ("Instagram", "https://www.instagram.com"),
                 ("X", "https://x.com"), ("Twitch", "https://www.twitch.tv"))

    def __init__(self, app: "App") -> None:
        self.app = app
        self.top = tk.Toplevel(app.root)
        self.top.title("YTLoader — Navegador integrado")
        self.top.geometry("680x820")
        self.top.minsize(450, 600)
        self.html_frame = None
        try:
            from tkinterweb import HtmlFrame  # opcional: pip install tkinterweb

            self._HtmlFrame = HtmlFrame
        except Exception:
            self._HtmlFrame = None
        self._build_ui()

    def _build_ui(self) -> None:
        nav_bar = ttk.Frame(self.top, padding=6)
        nav_bar.pack(fill="x", side="top")
        ttk.Button(nav_bar, text="◀", width=3, command=lambda: self._call("back", "go_back")).pack(side="left", padx=2)
        ttk.Button(nav_bar, text="▶", width=3, command=lambda: self._call("forward", "go_forward")).pack(side="left", padx=2)
        ttk.Button(nav_bar, text="⟳", width=3, command=self._reload).pack(side="left", padx=2)
        self.url_var = tk.StringVar(value="https://m.youtube.com")
        self.url_entry = ttk.Entry(nav_bar, textvariable=self.url_var)
        self.url_entry.pack(side="left", fill="x", expand=True, padx=6)
        self.url_entry.bind("<Return>", lambda _e: self.load_url(self.url_var.get()))

        bookmarks = ttk.Frame(self.top, padding=(6, 0))
        bookmarks.pack(fill="x", side="top")
        for name, url in self.BOOKMARKS:
            ttk.Button(bookmarks, text=name, command=lambda u=url: self.load_url(u)).pack(side="left", padx=2)

        # Barra inferior: botón grande para capturar el enlace actual
        bottom = tk.Frame(self.top, bg="#28a745")
        bottom.pack(fill="x", side="bottom")
        self.status_var = TextoVar(value="")
        tk.Label(bottom, textvariable=self.status_var, bg="#28a745", fg="white",
                 font=("Segoe UI", 9)).pack(fill="x", pady=(4, 0))
        tk.Button(bottom, text="➕ AÑADIR A LA LISTA", font=("Segoe UI", 12, "bold"), fg="white", bg="#28a745",
                  activebackground="#218838", activeforeground="white", bd=0, pady=10,
                  command=self.add_current_url).pack(fill="x")

        body = ttk.Frame(self.top)
        body.pack(fill="both", expand=True, pady=6)
        if self._HtmlFrame is not None:
            self.html_frame = self._HtmlFrame(body)
            self.html_frame.pack(fill="both", expand=True)
            self.load_url(self.url_var.get())
        else:
            info = ttk.Frame(body, padding=20)
            info.pack(fill="both", expand=True)
            ttk.Label(info, text="🌐 Modo ligero", font=("Segoe UI", 11, "bold")).pack(anchor="w")
            ttk.Label(info, wraplength=420, justify="left",
                      text="Pega o escribe un enlace arriba (o cópialo desde tu navegador) y pulsa el botón verde. "
                           "Para ver páginas dentro de esta ventana instala tkinterweb (pip install tkinterweb); "
                           "los sitios que dependen mucho de JavaScript pueden no cargar bien.").pack(anchor="w", pady=(4, 12))
            ttk.Button(info, text="🌐 Abrir el enlace en mi navegador",
                       command=lambda: webbrowser.open(self.url_var.get())).pack(anchor="w")

    def _call(self, *names: str) -> None:
        if self.html_frame is None:
            return
        for name in names:
            func = getattr(self.html_frame, name, None)
            if callable(func):
                try:
                    func()
                except Exception:
                    pass
                return

    def load_url(self, url: str) -> None:
        url = url.strip()
        if not url:
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        self.url_var.set(url)
        if self.html_frame is not None:
            try:
                self.html_frame.load_url(url)
            except Exception:
                pass

    def _reload(self) -> None:
        self.load_url(self.url_var.get())

    def current_url(self) -> str:
        url = ""
        if self.html_frame is not None:
            try:
                url = str(getattr(self.html_frame, "current_url", "") or "")
            except Exception:
                url = ""
        return url or self.url_var.get().strip()

    def add_current_url(self) -> None:
        url = self.current_url()
        if not URL_RE.search(url):
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "Escribe o navega hacia una URL válida.", parent=self.top)
            return
        kind = self.app.active_kind()
        tab = self.app.tabs[kind]
        before = len(self.app.jobs)
        tab.url_var.set(url)
        tab.add_links()
        if len(self.app.jobs) > before:
            self.status_var.set(f"✅ Añadido a {'Música' if kind == 'music' else 'Video'}: {url[:70]}")
        else:
            self.status_var.set("No se añadió (¿ya estaba en la lista?)")


class CookiesDialog:
    """Elegir de dónde sacar TU sesión para contenido que exige iniciar sesión."""

    def __init__(self, app: "App") -> None:
        self.app = app
        self.win = tk.Toplevel(app.root)
        self.win.title("Sesión / cookies")
        self.win.resizable(False, False)
        self.win.transient(app.root)
        self.mode = tk.StringVar(value=LAS_GAYETITAS["mode"])
        self.browser = tk.StringVar(value=LAS_GAYETITAS["browser"])
        self.file = tk.StringVar(value=LAS_GAYETITAS["file"])

        frame = ttk.Frame(self.win, padding=16)
        frame.pack()
        ttk.Label(frame, wraplength=480, justify="left",
                  text="Para contenido que exige iniciar sesión (Instagram, Facebook, X, historias, "
                       "restricciones de edad…). Usa solo tu propia cuenta.").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(frame, text="Sin sesión (lo normal)", variable=self.mode, value="none").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Radiobutton(frame, text="Usar las cookies de mi navegador:", variable=self.mode, value="browser").grid(
            row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(frame, textvariable=self.browser, values=BROWSERS, state="readonly", width=12).grid(
            row=2, column=1, sticky="w", padx=(6, 0), pady=(6, 0))
        ttk.Radiobutton(frame, text="Usar un archivo cookies.txt:", variable=self.mode, value="file").grid(
            row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(frame, textvariable=self.file, width=34).grid(row=3, column=1, sticky="ew", padx=(6, 0), pady=(6, 0))
        ttk.Button(frame, text="Examinar…", command=self._browse).grid(row=3, column=2, padx=(6, 0), pady=(6, 0))
        ttk.Label(frame, wraplength=480, justify="left", foreground="#666666",
                  text="Con Chrome o Edge a veces falla (cierra el navegador antes de descargar); "
                       "Firefox suele funcionar mejor. Esto no sirve para contenido de pago ni privado "
                       "de otras personas.").grid(row=4, column=0, columnspan=3, sticky="w", pady=(12, 0))
        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=0, columnspan=3, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="Guardar", command=self._save).pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancelar", command=self.win.destroy).pack(side="left", padx=4)

        self.win.update_idletasks()
        x = app.root.winfo_rootx() + 80
        y = app.root.winfo_rooty() + 80
        self.win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.win.grab_set()

    def _browse(self) -> None:
        path = filedialog.askopenfilename(parent=self.win, title="Elige tu archivo cookies.txt",
                                          filetypes=[("cookies.txt", "*.txt"), ("Todos", "*.*")])
        if path:
            self.file.set(os.path.normpath(path))
            self.mode.set("file")

    def _save(self) -> None:
        if self.mode.get() == "file" and not Path(self.file.get().strip()).is_file():
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "El archivo cookies.txt no existe.", parent=self.win)
            return
        set_cookies({"mode": self.mode.get(), "browser": self.browser.get(), "file": self.file.get().strip()})
        self.app.save_settings()
        label = {"none": "sin sesión", "browser": f"cookies de {LAS_GAYETITAS['browser']}",
                 "file": "archivo cookies.txt"}[LAS_GAYETITAS["mode"]]
        self.app.log(f"🍪 Sesión configurada: {label}", "info")
        self.win.destroy()


def ask_missing_binary(root: tk.Tk) -> str:
    """Diálogo interactivo cuando falta yt-dlp.exe. Devuelve 'open', 'retry' o 'exit'."""
    result = {"value": "exit"}
    win = tk.Toplevel(root)
    win.title(f"Falta {EL_CHALAM.name}")
    win.resizable(False, False)
    try:
        win.attributes("-topmost", True)
    except tk.TclError:
        pass

    frame = ttk.Frame(win, padding=16)
    frame.pack()
    ttk.Label(frame, text="⚠", font=("Segoe UI", 28)).grid(row=0, column=0, rowspan=2, padx=(0, 12))
    ttk.Label(frame, text=f"No se encontró '{EL_CHALAM.name}'", font=("Segoe UI", 11, "bold")).grid(
        row=0, column=1, sticky="w")
    ttk.Label(frame, justify="left",
              text=f"Cópialo en la misma carpeta que este programa:\n{LA_KASITA}").grid(
        row=1, column=1, sticky="w", pady=(4, 14))

    def choose(value: str) -> None:
        result["value"] = value
        win.destroy()

    buttons = ttk.Frame(frame)
    buttons.grid(row=2, column=0, columnspan=2, sticky="e")
    ttk.Button(buttons, text="📂 Abrir carpeta", command=lambda: choose("open")).pack(side="left", padx=4)
    ttk.Button(buttons, text="🔄 Reintentar", command=lambda: choose("retry")).pack(side="left", padx=4)
    ttk.Button(buttons, text="Salir", command=lambda: choose("exit")).pack(side="left", padx=4)
    win.protocol("WM_DELETE_WINDOW", lambda: choose("exit"))

    win.update_idletasks()
    x = (win.winfo_screenwidth() - win.winfo_width()) // 2
    y = (win.winfo_screenheight() - win.winfo_height()) // 3
    win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
    win.grab_set()
    win.wait_window()
    return result["value"]


def avisar_sin_ytdlp(root: tk.Tk, segundos: int = 3, con_mds: bool = False) -> None:
    """yt-dlp es opcional para arrancar: se avisa con una cuenta atrás y el programa se abre igual."""
    win = tk.Toplevel(root)
    win.title(f"Falta {EL_CHALAM.name}")
    win.resizable(False, False)
    texto = ttk.Label(win, padding=24, justify="center")
    texto.pack()
    win.attributes("-topmost", True)
    for quedan in range(segundos, 0, -1):
        if not win.winfo_exists():            # cerrado con la X: se abre ya
            return
        frase = ("yt-dlp no está en la carpeta.\nSe intentará con ytl-mds en {0}…" if con_mds
                 else "yt-dlp no está en la carpeta.\nEl programa se abrirá igual en {0}…")
        texto.configure(text=tr(frase).format(quedan)
                        + SIN_TRADUCIR)
        win.geometry(f"+{(win.winfo_screenwidth() - win.winfo_reqwidth()) // 2}"
                     f"+{(win.winfo_screenheight() - win.winfo_reqheight()) // 2}")
        fin = time.monotonic() + 1
        while time.monotonic() < fin and win.winfo_exists():
            win.update()
            time.sleep(0.02)
    if win.winfo_exists():
        win.destroy()


def ensure_ytdlp(root: tk.Tk) -> bool:
    while not EL_CHALAM.is_file():
        choice = ask_missing_binary(root)
        if choice == "exit":
            return False
        if choice == "open":
            open_folder(LA_KASITA)
    return True


# ============================================================================
# 6. APLICACIÓN PRINCIPAL
# ============================================================================
class RowViews:
    """Reparte cada actualización de filas a la vista clásica y a la de JDownloader 2 (ambas siempre al día)."""

    def __init__(self, app: "App", kind: str) -> None:
        self._app = app
        self._kind = kind

    def __getattr__(self, name: str):
        def call(*args, **kwargs):
            for view in (self._app.tabs.get(self._kind), self._app.jd):
                if view is not None:
                    getattr(view, name)(*args, **kwargs)

        return call


# ── Diálogos con estilo Windows XP (siempre en Luna, independientes del tema elegido) ──
XP_FACE = "#ece9d8"
_XP_GRADIENTS = {"ok": ((0x00, 0x4e, 0xe0), (0x3a, 0x93, 0xff)), "error": ((0xb0, 0x10, 0x10), (0xff, 0x6a, 0x5a)),
                 "live": ((0x8a, 0x00, 0x00), (0xff, 0x4d, 0x4d))}


class XPDialog:
    """Ventana modal estilo XP: banda azul degradada con el título, cuerpo beige y botones clásicos."""

    def __init__(self, parent, title: str, heading: str, lines: list[str], buttons: list[tuple[str, str]],
                 default: str, icon: str = "✔", kind: str = "ok") -> None:
        self.parent, self.title, self.heading, self.lines = parent, title, heading, lines
        self.buttons, self.default, self.icon, self.kind = buttons, default, icon, kind
        self.result = default

    def show(self) -> str:
        top = tk.Toplevel(self.parent)
        top.title(self.title)
        top.configure(bg=XP_FACE)
        top.resizable(False, False)
        try:
            if self.parent.winfo_viewable():
                top.transient(self.parent)
        except tk.TclError:
            pass

        width = 500
        banner = tk.Canvas(top, width=width, height=54, highlightthickness=0, bd=0)
        banner.pack(fill="x")
        (r1, g1, b1), (r2, g2, b2) = _XP_GRADIENTS.get(self.kind, _XP_GRADIENTS["ok"])
        for x in range(0, width, 2):  # degradado horizontal estilo Luna
            t = x / (width - 1)
            color = f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"
            banner.create_rectangle(x, 0, x + 2, 54, outline=color, fill=color)
        banner.create_text(18, 27, text=f"{self.icon}  {self.heading}", anchor="w", fill="white",
                           font=("Trebuchet MS", 14, "bold"))

        body = tk.Frame(top, bg=XP_FACE, padx=18, pady=14)
        body.pack(fill="both", expand=True)
        for line in self.lines:
            tk.Label(body, text=line, bg=XP_FACE, fg="#000000", font=("Tahoma", 9), anchor="w", justify="left",
                     wraplength=width - 60).pack(fill="x")

        bar = tk.Frame(top, bg=XP_FACE, padx=14, pady=12)
        bar.pack(fill="x")

        def finish(value: str) -> None:
            self.result = value
            top.destroy()

        for ident, label in reversed(self.buttons):
            tk.Button(bar, text=label, width=17, bg=XP_FACE, fg="#000000", activebackground="#f6f4ea",
                      relief="raised", bd=2, font=("Tahoma", 9), command=lambda i=ident: finish(i)).pack(
                side="right", padx=4)
        top.protocol("WM_DELETE_WINDOW", lambda: finish(self.default))  # cerrar con la X = opción segura
        top.bind("<Escape>", lambda _e: finish(self.default))
        try:
            top.update_idletasks()
            x = self.parent.winfo_rootx() + max((self.parent.winfo_width() - width) // 2, 20)
            y = self.parent.winfo_rooty() + 90
            top.geometry(f"+{max(x, 0)}+{max(y, 0)}")
            top.grab_set()
        except tk.TclError:
            pass
        top.wait_window()
        return self.result


def ask_close_choice(parent, summary: str) -> str:
    """Diálogo de cierre con descargas activas → 'background' | 'cancel_close' | 'cancel_delete' | 'stay'."""
    return XPDialog(
        parent, NONBRE_DEL_CHUNCHE, "Hay descargas en curso",
        [summary, "", "¿Qué quieres hacer?", "",
         "• Descargar en segundo plano: oculta la ventana y las descargas continúan.",
         "• Cancelar y cerrar: detiene las descargas y sale (los parciales se conservan para reanudar).",
         "• Cancelar y borrar el progreso: detiene y elimina los parciales de esta tarea."],
        [("background", "Descargar en segundo plano"), ("cancel_close", "Cancelar y cerrar"),
         ("cancel_delete", "Cancelar y borrar el progreso"), ("stay", "Volver")],
        default="stay", icon="⬇").show()


class IconChooserDialog:
    """Ver → Icono de la aplicación…: 20 plantillas y una personalizada (imagen de fondo + colores + gorro)."""

    def __init__(self, app: "App") -> None:
        self.app = app
        self.win = tk.Toplevel(app.root)
        self.win.title("Icono de la aplicación")
        self.win.transient(app.root)
        self.win.resizable(False, False)
        actual = icono_spec(app.icon_cfg)
        self.sel = {k: actual.get(k, "") for k in ("id", "c1", "c2", "simbolo", "gorro", "imagen", "dibujo", "forma")}
        self.fotos: list = []
        pad = {"padx": 8, "pady": 4}
        ttk.Label(self.win, text="Elige una plantilla o crea la tuya:").grid(row=0, column=0, columnspan=2, sticky="w", **pad)
        grid = ttk.Frame(self.win)
        grid.grid(row=1, column=0, sticky="n", **pad)
        self.botones_plantilla: list[tk.Button] = []
        for i, p in enumerate(ICONOS_PLANTILLAS):
            foto = ImageTk.PhotoImage(construir_icono(dict(p, forma=self.sel.get("forma") or "redondeado"), 56))
            self.fotos.append(foto)
            b = tk.Button(grid, image=foto, text=p["nombre"], compound="top", width=84, relief="flat", bd=2,
                          command=lambda ident=p["id"]: self._plantilla(ident))
            b.grid(row=i // 5, column=i % 5, padx=2, pady=2)
            self.botones_plantilla.append(b)
        side = ttk.LabelFrame(self.win, text="Personalizado")
        side.grid(row=1, column=1, sticky="n", **pad)
        self.prev = ttk.Label(side)
        self.prev.grid(row=0, column=0, columnspan=2, **pad)
        self.gorro_var = tk.StringVar(value={"navidad": "Gorro de Navidad", "bruja": "Sombrero de bruja"}.get(self.sel["gorro"], "Sin gorro"))
        for fila, (etiqueta, campo) in enumerate((("Fondo (color 1)", "c1"), ("Fondo (color 2)", "c2"), ("Símbolo", "simbolo")), start=1):
            ttk.Button(side, text=etiqueta, command=lambda c=campo: self._color(c)).grid(row=fila, column=0, columnspan=2, sticky="ew", **pad)
        ttk.Button(side, text="Imagen de fondo…", command=self._imagen).grid(row=4, column=0, sticky="ew", **pad)
        ttk.Button(side, text="Quitar", command=self._quitar_imagen).grid(row=4, column=1, sticky="ew", **pad)
        cb = ttk.Combobox(side, textvariable=self.gorro_var, state="readonly", width=20,
                          values=("Sin gorro", "Gorro de Navidad", "Sombrero de bruja"))
        cb.grid(row=5, column=0, columnspan=2, **pad)
        cb.bind("<<ComboboxSelected>>", lambda _e: self._gorro())
        # Símbolo de en medio: el de YTLoader o uno dibujado
        ttk.Label(side, text="Símbolo de en medio:").grid(row=6, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 0))
        self.dibujo_var = tk.StringVar()
        self.cb_dibujo = ttk.Combobox(side, textvariable=self.dibujo_var, state="readonly", width=20)
        self.cb_dibujo.grid(row=7, column=0, columnspan=2, **pad)
        self.cb_dibujo.bind("<<ComboboxSelected>>", lambda _e: self._dibujo())
        ttk.Button(side, text="✎ Dibujar…", command=self._dibujar).grid(row=8, column=0, sticky="ew", **pad)
        self.b_editar_dib = ttk.Button(side, text="Editar…", command=self._editar_dibujo)
        self.b_editar_dib.grid(row=8, column=1, sticky="ew", **pad)
        self._cargar_dibujos()
        # Forma: vale para las plantillas y para el personalizado
        ttk.Label(side, text="Forma del icono:").grid(row=9, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 0))
        self.forma_var = tk.StringVar(value=FORMAS_ICONO.get(self.sel.get("forma") or "redondeado"))
        cb_forma = ttk.Combobox(side, textvariable=self.forma_var, state="readonly", width=20,
                                values=list(FORMAS_ICONO.values()))
        cb_forma.grid(row=10, column=0, columnspan=2, **pad)
        cb_forma.bind("<<ComboboxSelected>>", lambda _e: self._forma())
        botones = ttk.Frame(self.win)
        botones.grid(row=2, column=0, columnspan=2, sticky="e", **pad)
        ttk.Button(botones, text="Aplicar", command=self._aplicar).pack(side="left", padx=4)
        ttk.Button(botones, text="Cerrar", command=self.win.destroy).pack(side="left", padx=4)
        self._repintar()

    def _spec(self) -> dict:
        return icono_spec(dict(self.sel))

    NORMAL = "YTLoader (normal)"

    def _cargar_dibujos(self) -> None:
        self.cb_dibujo.configure(values=[self.NORMAL] + ["✎ " + n for n in simbolos_propios()])
        actual = self._spec().get("dibujo", "")
        self.dibujo_var.set("✎ " + actual if actual else self.NORMAL)
        self.b_editar_dib.configure(state="normal" if actual else "disabled")

    def _dibujo(self) -> None:
        valor = self.dibujo_var.get()
        self._a_personal()
        self.sel["dibujo"] = "" if valor == self.NORMAL else valor[2:]
        self._cargar_dibujos()
        self._repintar()

    def _tras_dibujar(self, nombre: str) -> None:
        self._a_personal()
        self.sel["dibujo"] = nombre if nombre in simbolos_propios() else ""
        self._cargar_dibujos()
        self._repintar()

    def _dibujar(self) -> None:
        EditorSimbolo(self.app, self.win, al_guardar=self._tras_dibujar)

    def _editar_dibujo(self) -> None:
        actual = self._spec().get("dibujo", "")
        if actual:
            EditorSimbolo(self.app, self.win, nombre=actual, al_guardar=self._tras_dibujar)

    def _repintar(self) -> None:
        try:
            self._prev_foto = ImageTk.PhotoImage(construir_icono(self._spec(), 96))
            self.prev.configure(image=self._prev_foto)
        except Exception:
            write_crash_log(traceback.format_exc())

    def _forma(self) -> None:
        self.sel["forma"] = next((k for k, v in FORMAS_ICONO.items() if v == self.forma_var.get()), "redondeado")
        self.fotos = [ImageTk.PhotoImage(construir_icono(dict(p, forma=self.sel["forma"]), 56)) for p in ICONOS_PLANTILLAS]
        for b, foto in zip(self.botones_plantilla, self.fotos):
            b.configure(image=foto)
        self._repintar()

    def _plantilla(self, ident: str) -> None:
        p = next(p for p in ICONOS_PLANTILLAS if p["id"] == ident)
        self.sel = {"id": ident, "c1": p["c1"], "c2": p["c2"], "simbolo": p["simbolo"], "gorro": p["gorro"], "imagen": "",
                    "dibujo": "", "forma": self.sel.get("forma", "redondeado")}
        self._cargar_dibujos()
        self.gorro_var.set({"navidad": "Gorro de Navidad", "bruja": "Sombrero de bruja"}.get(p["gorro"], "Sin gorro"))
        self._repintar()

    def _color(self, campo: str) -> None:
        base = self._spec()[campo]
        _rgb, hexa = colorchooser.askcolor(color=base, parent=self.win, title="Elige un color")
        if hexa:
            self._a_personal()
            self.sel[campo] = hexa.upper()
            if campo == "c1" and self.sel["c2"] == base:
                pass
            self._repintar()

    def _a_personal(self) -> None:
        if self.sel["id"] != ICONO_PERSONAL:
            self.sel = dict(self._spec(), id=ICONO_PERSONAL, dibujo=self.sel.get("dibujo", ""),
                            forma=self.sel.get("forma", "redondeado"))

    def _gorro(self) -> None:
        self._a_personal()
        self.sel["gorro"] = {"Gorro de Navidad": "navidad", "Sombrero de bruja": "bruja"}.get(self.gorro_var.get(), "")
        self._repintar()

    def _imagen(self) -> None:
        ruta = filedialog.askopenfilename(parent=self.win, title="Imagen de fondo",
                                          filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"), ("Todos", "*.*")])
        if not ruta:
            return
        try:
            if Path(ruta).stat().st_size > ICONO_MAX_IMAGEN:
                raise ValueError("La imagen pesa más de 15 MB.")
            with Image.open(ruta) as im:
                if max(im.size) > ICONO_MAX_LADO:
                    raise ValueError("La imagen es demasiado grande.")
                im = im.convert("RGB")
                w, h = im.size
                lado = min(w, h)
                im = im.crop(((w - lado) // 2, (h - lado) // 2, (w + lado) // 2, (h + lado) // 2)).resize((512, 512), Image.LANCZOS)
                destino = LA_KASITA / "icono_fondo.png"
                im.save(destino)  # copia propia: el icono sigue funcionando aunque borres la original
        except Exception as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo usar esa imagen:\n{exc}", parent=self.win)
            return
        self._a_personal()
        self.sel["imagen"] = str(destino)
        self._repintar()

    def _quitar_imagen(self) -> None:
        self._a_personal()
        self.sel["imagen"] = ""
        self._repintar()

    def _aplicar(self) -> None:
        self.app.apply_app_icon(dict(self._spec()))
        self.app.save_settings()


class EditorSimbolo:
    """Un Paint pequeño para dibujar símbolos propios (para los avisos y para el icono de la app).
    Se dibuja en blanco sobre gris: lo blanco es el símbolo, y luego se pinta del color que se elija."""

    LADO = 256          # tamaño real del dibujo
    ZOOM = 1.5          # tamaño en pantalla: 384×384
    HERRAMIENTAS = (("lapiz", "✏ Lápiz"), ("borrador", "⌫ Borrador"), ("linea", "╱ Línea"),
                    ("rect", "▭ Rectángulo"), ("elipse", "◯ Círculo"), ("tri", "△ Triángulo"),
                    ("cubo", "🪣 Rellenar"))

    def __init__(self, app: "App", padre, nombre: str = "", al_guardar=None) -> None:
        from PIL import Image as PI

        self.app, self.al_guardar, self.nombre_original = app, al_guardar, nombre
        p = self.p = app.theme.palette
        fuente = p.font or "Segoe UI"
        previa = mascara_simbolo(nombre) if nombre else None
        self.img = previa.copy() if previa is not None else PI.new("L", (self.LADO, self.LADO), 0)
        self.deshacer: list = []
        self.rehacer: list = []
        self.inicio = None
        self.ultimo = None
        self.copia = None
        v = self.win = tk.Toplevel(padre)
        v.title("Dibujar símbolo" if not nombre else f"Editar símbolo «{nombre}»")
        v.configure(bg=p.bg)
        v.transient(padre)
        v.resizable(False, False)

        barra = tk.Frame(v, bg=p.bg)
        barra.grid(row=0, column=0, sticky="ns", padx=(12, 6), pady=12)
        tk.Label(barra, text="Herramienta", bg=p.bg, fg=p.fg, font=(fuente, 9, "bold")).pack(anchor="w")
        self.herr = tk.StringVar(value="lapiz")
        for ident, texto in self.HERRAMIENTAS:
            ttk.Radiobutton(barra, text=texto, value=ident, variable=self.herr).pack(anchor="w", pady=1)
        self.relleno = tk.BooleanVar(value=True)
        ttk.Checkbutton(barra, text="Formas rellenas", variable=self.relleno).pack(anchor="w", pady=(8, 0))
        tk.Label(barra, text="Grosor", bg=p.bg, fg=p.fg, font=(fuente, 9, "bold")).pack(anchor="w", pady=(10, 0))
        self.grosor = tk.IntVar(value=18)
        ttk.Scale(barra, from_=2, to=60, variable=self.grosor, orient="horizontal", length=130).pack(anchor="w")
        tk.Label(barra, textvariable=self.grosor, bg=p.bg, fg=p.fg_muted, font=(fuente, 8)).pack(anchor="w")
        ttk.Separator(barra).pack(fill="x", pady=8)
        ttk.Button(barra, text="↶ Deshacer", command=self._deshacer).pack(fill="x")
        ttk.Button(barra, text="↷ Rehacer", command=self._rehacer).pack(fill="x", pady=(4, 0))
        ttk.Button(barra, text="Borrar todo", command=self._limpiar).pack(fill="x", pady=(4, 0))
        ttk.Button(barra, text="Invertir", command=self._invertir).pack(fill="x", pady=(4, 0))
        ttk.Button(barra, text="Voltear ↔", command=self._voltear).pack(fill="x", pady=(4, 0))
        ttk.Button(barra, text="Cargar imagen…", command=self._cargar).pack(fill="x", pady=(4, 0))

        tam = int(self.LADO * self.ZOOM)
        self.lienzo = tk.Canvas(v, width=tam, height=tam, bg="#3a3a3a", highlightthickness=1,
                                highlightbackground=p.border, cursor="crosshair")
        self.lienzo.grid(row=0, column=1, padx=6, pady=12)
        self.lienzo.bind("<ButtonPress-1>", self._pulsar)
        self.lienzo.bind("<B1-Motion>", self._mover)
        self.lienzo.bind("<ButtonRelease-1>", self._soltar)

        lado = tk.Frame(v, bg=p.bg)
        lado.grid(row=0, column=2, sticky="n", padx=(6, 12), pady=12)
        tk.Label(lado, text="Así se verá", bg=p.bg, fg=p.fg, font=(fuente, 9, "bold")).pack(anchor="w")
        self.prev_aviso = tk.Label(lado, bg=p.bg)
        self.prev_aviso.pack(pady=(6, 0))
        tk.Label(lado, text="en un aviso", bg=p.bg, fg=p.fg_muted, font=(fuente, 8)).pack()
        self.prev_app = tk.Label(lado, bg=p.bg)
        self.prev_app.pack(pady=(10, 0))
        tk.Label(lado, text="en el icono de la app", bg=p.bg, fg=p.fg_muted, font=(fuente, 8)).pack()
        tk.Label(lado, text="Nombre", bg=p.bg, fg=p.fg, font=(fuente, 9, "bold")).pack(anchor="w", pady=(16, 2))
        self.nombre = tk.StringVar(value=nombre or self._nombre_libre())
        ttk.Entry(lado, textvariable=self.nombre, width=20).pack(anchor="w")
        tk.Label(lado, text="Lo blanco es el símbolo.\nDespués se pinta del color\nque elijas.", bg=p.bg,
                 fg=p.fg_muted, font=(fuente, 8), justify="left").pack(anchor="w", pady=(12, 0))

        pie = tk.Frame(v, bg=p.bg)
        pie.grid(row=1, column=0, columnspan=3, sticky="ew", padx=12, pady=(0, 12))
        if nombre:
            ttk.Button(pie, text="Eliminar símbolo", command=self._eliminar).pack(side="left")
        ttk.Button(pie, text="Cancelar", command=v.destroy).pack(side="right")
        ttk.Button(pie, text="Guardar", command=self._guardar).pack(side="right", padx=(0, 6))
        v.bind("<Control-z>", lambda _e: self._deshacer())
        v.bind("<Control-y>", lambda _e: self._rehacer())
        v.bind("<Escape>", lambda _e: v.destroy())
        self._pintar()
        self._previas()
        v.update_idletasks()
        top = padre.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - v.winfo_reqwidth()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - v.winfo_reqheight()) // 3
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        v.grab_set()

    @staticmethod
    def _nombre_libre() -> str:
        usados = set(simbolos_propios())
        n = 1
        while f"Símbolo {n}" in usados:
            n += 1
        return f"Símbolo {n}"

    # -- dibujo
    def _xy(self, e) -> tuple[float, float]:
        return (max(0.0, min(self.LADO - 1.0, e.x / self.ZOOM)), max(0.0, min(self.LADO - 1.0, e.y / self.ZOOM)))

    def _guardar_paso(self) -> None:
        self.deshacer.append(self.img.copy())
        del self.deshacer[:-40]
        self.rehacer.clear()

    def _trazo(self, d, a, b, tinta: int) -> None:
        g = int(self.grosor.get())
        d.line([a, b], fill=tinta, width=g)
        for x, y in (a, b):
            d.ellipse((x - g / 2, y - g / 2, x + g / 2, y + g / 2), fill=tinta)

    def _forma(self, d, a, b) -> None:
        x0, y0 = min(a[0], b[0]), min(a[1], b[1])
        x1, y1 = max(a[0], b[0]), max(a[1], b[1])
        g = int(self.grosor.get())
        lleno = 255 if self.relleno.get() else None
        h = self.herr.get()
        if h == "linea":
            self._trazo(d, a, b, 255)
        elif h == "rect":
            d.rectangle((x0, y0, x1, y1), fill=lleno, outline=255, width=g)
        elif h == "elipse":
            d.ellipse((x0, y0, x1, y1), fill=lleno, outline=255, width=g)
        elif h == "tri":
            puntos = [((x0 + x1) / 2, y0), (x1, y1), (x0, y1)]
            if lleno:
                d.polygon(puntos, fill=255)
            else:
                d.line(puntos + [puntos[0]], fill=255, width=g, joint="curve")

    def _pulsar(self, e) -> None:
        from PIL import ImageDraw as PD

        self._guardar_paso()
        xy = self._xy(e)
        h = self.herr.get()
        if h == "cubo":
            tinta = 0 if self.img.getpixel((int(xy[0]), int(xy[1]))) > 127 else 255
            PD.floodfill(self.img, (int(xy[0]), int(xy[1])), tinta, thresh=100)
            self._pintar()
            self._previas()
            return
        self.inicio = self.ultimo = xy
        self.copia = self.img.copy()
        if h in ("lapiz", "borrador"):
            self._trazo(PD.Draw(self.img), xy, xy, 255 if h == "lapiz" else 0)
            self._pintar()

    def _mover(self, e) -> None:
        from PIL import ImageDraw as PD

        if self.inicio is None:
            return
        xy = self._xy(e)
        h = self.herr.get()
        if h in ("lapiz", "borrador"):
            self._trazo(PD.Draw(self.img), self.ultimo, xy, 255 if h == "lapiz" else 0)
            self.ultimo = xy
        elif self.copia is not None:     # formas: se ve mientras se arrastra, se fija al soltar
            self.img = self.copia.copy()
            self._forma(PD.Draw(self.img), self.inicio, xy)
        self._pintar()

    def _soltar(self, _e) -> None:
        self.inicio = self.copia = None
        self._previas()

    def _pintar(self) -> None:
        from PIL import Image as PI

        tam = int(self.LADO * self.ZOOM)
        fondo = PI.new("RGB", (self.LADO, self.LADO), (58, 58, 58))
        # guía: cuadrícula suave y la zona que se ve dentro del icono
        from PIL import ImageDraw as PD

        g = PD.Draw(fondo)
        for k in range(32, self.LADO, 32):
            g.line([(k, 0), (k, self.LADO)], fill=(66, 66, 66))
            g.line([(0, k), (self.LADO, k)], fill=(66, 66, 66))
        g.ellipse((8, 8, self.LADO - 8, self.LADO - 8), outline=(90, 90, 90))
        fondo.paste((255, 255, 255), (0, 0), self.img)
        self._foto = ImageTk.PhotoImage(fondo.resize((tam, tam), PI.NEAREST))
        self.lienzo.delete("all")
        self.lienzo.create_image(0, 0, image=self._foto, anchor="nw")

    def _previas(self) -> None:
        try:
            color = self.p.accent
            self._f1 = ImageTk.PhotoImage(construir_icono_aviso("circulo", "info", color, 72, self.img))
            spec = dict(icono_spec(self.app.icon_cfg))
            spec["dibujo"] = self.img
            spec["gorro"] = ""
            self._f2 = ImageTk.PhotoImage(construir_icono(spec, 72))
            self.prev_aviso.configure(image=self._f1)
            self.prev_app.configure(image=self._f2)
        except Exception:
            write_crash_log(traceback.format_exc())

    # -- botones
    def _deshacer(self) -> None:
        if self.deshacer:
            self.rehacer.append(self.img)
            self.img = self.deshacer.pop()
            self._pintar()
            self._previas()

    def _rehacer(self) -> None:
        if self.rehacer:
            self.deshacer.append(self.img)
            self.img = self.rehacer.pop()
            self._pintar()
            self._previas()

    def _cambiar(self, nueva) -> None:
        self._guardar_paso()
        self.img = nueva
        self._pintar()
        self._previas()

    def _limpiar(self) -> None:
        from PIL import Image as PI

        self._cambiar(PI.new("L", (self.LADO, self.LADO), 0))

    def _invertir(self) -> None:
        from PIL import ImageOps

        self._cambiar(ImageOps.invert(self.img))

    def _voltear(self) -> None:
        from PIL import ImageOps

        self._cambiar(ImageOps.mirror(self.img))

    def _cargar(self) -> None:
        ruta = filedialog.askopenfilename(parent=self.win, title="Imagen para el símbolo",
                                          filetypes=[("Imágenes", "*.png *.ico *.jpg *.jpeg *.gif *.bmp *.webp"),
                                                     ("Todos los archivos", "*.*")])
        if ruta:
            try:
                self._cambiar(imagen_a_mascara(Path(ruta), self.LADO))
            except Exception as exc:
                messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo usar esa imagen:\n{exc}", parent=self.win)

    def _guardar(self) -> None:
        nombre = re.sub(r"[^\w \-]", "", self.nombre.get()).strip()[:40]
        if not nombre:
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "Ponle un nombre al símbolo.", parent=self.win)
            return
        if self.img.getbbox() is None:
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "El símbolo está vacío: dibuja algo en blanco.", parent=self.win)
            return
        if nombre != self.nombre_original and nombre in simbolos_propios() and not messagebox.askyesno(
                NONBRE_DEL_CHUNCHE, f"Ya hay un símbolo llamado «{nombre}». ¿Reemplazarlo?", parent=self.win):
            return
        SIMBOLOS_DIR.mkdir(parents=True, exist_ok=True)
        self.img.save(SIMBOLOS_DIR / f"{nombre}.png")
        if self.nombre_original and nombre != self.nombre_original:
            pass     # «Guardar como» con otro nombre: el original se queda
        self.app.log(f"✎ Símbolo guardado: {nombre}", "info")
        self.win.destroy()
        if self.al_guardar:
            self.al_guardar(nombre)

    def _eliminar(self) -> None:
        if not messagebox.askyesno(NONBRE_DEL_CHUNCHE, f"¿Eliminar el símbolo «{self.nombre_original}»?\n\n"
                                              "Los iconos que lo usen volverán a su símbolo normal.", parent=self.win):
            return
        try:
            (SIMBOLOS_DIR / f"{self.nombre_original}.png").unlink()
        except OSError:
            pass
        self.win.destroy()
        if self.al_guardar:
            self.al_guardar("")


class IconoAvisoDialog:
    """Personalizar → Avisos → «Cambiar icono…»: 10 formas para el icono de un tipo de aviso, o una imagen propia."""

    NOMBRES = {"info": "información", "advertencia": "atención", "error": "error", "pregunta": "pregunta"}

    def __init__(self, app: "App", tipo: str, padre, al_aplicar=None) -> None:
        self.app, self.tipo, self.al_aplicar = app, tipo, al_aplicar
        avisos = app.avisos
        p = self.p = app.theme.palette
        fuente = p.font or "Segoe UI"
        propia = icono_aviso_propio(tipo)
        self.modo = "imagen" if propia else "forma"
        self.forma = avisos.forma(tipo)
        self.imagen = Image.open(propia).convert("RGBA") if propia else None   # imagen propia (guardada o nueva)
        self.imagen_nueva: Path | None = None
        self.estilo = dict(avisos.estilo(tipo))
        self.fotos: list = []
        v = self.win = tk.Toplevel(padre)
        v.title(f"Icono de los avisos de {self.NOMBRES[tipo]}")
        v.configure(bg=p.bg)
        v.transient(padre)
        v.resizable(False, False)
        tk.Label(v, text="Elige una forma o usa una imagen propia:", bg=p.bg, fg=p.fg, font=(fuente, 10),
                 anchor="w").grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(12, 4))
        rejilla = tk.Frame(v, bg=p.bg)
        rejilla.grid(row=1, column=0, sticky="n", padx=(12, 6), pady=4)
        self.botones: dict[str, tk.Button] = {}
        for i, (ident, nombre) in enumerate(FORMAS_AVISO):
            b = tk.Button(rejilla, text=nombre, compound="top", width=84, relief="flat", bd=2,
                          bg=p.surface, fg=p.fg, activebackground=p.select_bg, activeforeground=p.select_fg,
                          font=(fuente, 9), cursor="hand2", command=lambda f=ident: self._elegir(f))
            b.grid(row=i // 5, column=i % 5, padx=3, pady=3)
            self.botones[ident] = b
        lado = tk.LabelFrame(v, text=" Vista previa ", bg=p.bg, fg=p.fg, font=(fuente, 9), bd=1, relief="solid",
                             padx=10, pady=8)
        lado.grid(row=1, column=1, sticky="n", padx=(6, 12), pady=4)
        self.prev = tk.Label(lado, bg=p.bg)
        self.prev.pack(pady=(4, 10))
        ttk.Button(lado, text="Imagen propia…", command=self._imagen).pack(fill="x")
        self.b_quitar = ttk.Button(lado, text="Quitar imagen", command=self._quitar)
        self.b_quitar.pack(fill="x", pady=(6, 0))
        tk.Label(lado, text=".ico .png .jpg .gif\n.bmp .webp", bg=p.bg, fg=p.fg_muted,
                 font=(fuente, 8)).pack(pady=(6, 0))
        # Símbolo de en medio y colores (como «Símbolo» y «Fondo» del icono de la app)
        extra = tk.Frame(v, bg=p.bg)
        extra.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(4, 0))
        tk.Label(extra, text="Símbolo:", bg=p.bg, fg=p.fg, font=(fuente, 9)).pack(side="left")
        self.simbolo_var = tk.StringVar()
        self.cb_simbolo = cb = ttk.Combobox(extra, textvariable=self.simbolo_var, state="readonly", width=17)
        cb.pack(side="left", padx=(4, 4))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._simbolo())
        ttk.Button(extra, text="✎ Dibujar…", command=self._dibujar).pack(side="left")
        self.b_editar = ttk.Button(extra, text="Editar…", command=self._editar)
        self.b_editar.pack(side="left", padx=(4, 10))
        self._cargar_simbolos()
        ttk.Button(extra, text="Color de la forma…", command=lambda: self._color("c_forma")).pack(side="left")
        ttk.Button(extra, text="Color del símbolo…", command=lambda: self._color("c_simbolo")).pack(side="left", padx=(6, 0))
        ttk.Button(extra, text="Colores del tema", command=self._colores_tema).pack(side="left", padx=(6, 0))
        pie = tk.Frame(v, bg=p.bg)
        pie.grid(row=3, column=0, columnspan=2, sticky="e", padx=12, pady=(10, 12))
        ttk.Button(pie, text="Probar", command=self._probar).pack(side="left", padx=4)
        ttk.Button(pie, text="Aplicar", command=self._aplicar).pack(side="left", padx=4)
        ttk.Button(pie, text="Cerrar", command=v.destroy).pack(side="left", padx=4)
        v.bind("<Escape>", lambda _e: v.destroy())
        self._repintar()
        v.update_idletasks()
        top = padre.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - v.winfo_reqwidth()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - v.winfo_reqheight()) // 3
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _vista(self, lado: int):
        if self.modo == "imagen" and self.imagen is not None:
            return self.imagen.resize((lado, lado), Image.LANCZOS)
        return self.app.avisos.imagen_icono(self.tipo, self.p, lado, forma=self.forma, estilo=self.estilo)

    def _opciones_simbolo(self) -> dict[str, str]:
        opciones = {n: i for i, n in SIMBOLOS_AVISO}
        opciones.update({"✎ " + n: PROPIO + n for n in simbolos_propios()})
        return opciones

    def _cargar_simbolos(self) -> None:
        opciones = self._opciones_simbolo()
        self.cb_simbolo.configure(values=list(opciones))
        actual = self.estilo["simbolo"]
        self.simbolo_var.set(next((n for n, i in opciones.items() if i == actual), SIMBOLOS_AVISO[0][1]))
        self.b_editar.configure(state="normal" if actual.startswith(PROPIO) else "disabled")

    def _simbolo(self) -> None:
        self.estilo["simbolo"] = self._opciones_simbolo().get(self.simbolo_var.get(), "")
        self.modo = "forma"
        self._cargar_simbolos()
        self._repintar()

    def _tras_dibujar(self, nombre: str) -> None:
        self.estilo["simbolo"] = PROPIO + nombre if nombre in simbolos_propios() else ""
        self.modo = "forma"
        self._cargar_simbolos()
        self._repintar()

    def _dibujar(self) -> None:
        EditorSimbolo(self.app, self.win, al_guardar=self._tras_dibujar)

    def _editar(self) -> None:
        actual = self.estilo["simbolo"]
        if actual.startswith(PROPIO):
            EditorSimbolo(self.app, self.win, nombre=actual[len(PROPIO):], al_guardar=self._tras_dibujar)

    def _color(self, campo: str) -> None:
        actual = self.estilo[campo] or (getattr(self.p, AvisosYTL.TIPOS[self.tipo][1], self.p.accent)
                                        if campo == "c_forma" else "#FFFFFF")
        _rgb, hexa = colorchooser.askcolor(color=actual, parent=self.win,
                                           title="Color de la forma" if campo == "c_forma" else "Color del símbolo")
        if hexa:
            self.estilo[campo] = hexa.upper()
            self.modo = "forma"
            self._repintar()

    def _colores_tema(self) -> None:
        self.estilo["c_forma"] = self.estilo["c_simbolo"] = ""
        self._repintar()

    def _repintar(self) -> None:
        self._prev_foto = ImageTk.PhotoImage(self._vista(96))
        self.prev.configure(image=self._prev_foto)
        self.fotos = []
        for ident, b in self.botones.items():
            foto = ImageTk.PhotoImage(self.app.avisos.imagen_icono(self.tipo, self.p, 56, forma=ident,
                                                                   estilo=self.estilo))
            self.fotos.append(foto)
            b.configure(image=foto)
            elegido = self.modo == "forma" and ident == self.forma
            b.configure(relief="solid" if elegido else "flat",
                        bg=self.p.select_bg if elegido else self.p.surface,
                        fg=self.p.select_fg if elegido else self.p.fg)
        self.b_quitar.configure(state="normal" if self.modo == "imagen" else "disabled")

    def _elegir(self, forma: str) -> None:
        self.modo, self.forma = "forma", forma
        self._repintar()

    def _imagen(self) -> None:
        ruta = filedialog.askopenfilename(parent=self.win, title="Imagen para el icono",
                                          filetypes=[("Imágenes", "*.ico *.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                                                     ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            self.imagen = preparar_icono_aviso(Path(ruta))
        except Exception as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo usar esa imagen:\n{exc}", parent=self.win)
            return
        self.imagen_nueva = Path(ruta)
        self.modo = "imagen"
        self._repintar()

    def _quitar(self) -> None:
        self.modo, self.imagen, self.imagen_nueva = "forma", None, None
        self._repintar()

    def _aplicar(self) -> None:
        formas = self.app.settings.get("formas_avisos")
        if not isinstance(formas, dict):
            formas = self.app.settings["formas_avisos"] = {}
        if self.modo == "imagen":
            if self.imagen_nueva is not None:
                try:
                    poner_icono_aviso(self.tipo, self.imagen_nueva)
                except Exception as exc:
                    messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo usar esa imagen:\n{exc}", parent=self.win)
                    return
                self.imagen_nueva = None
        else:
            quitar_icono_aviso(self.tipo)
            formas[self.tipo] = self.forma
            estilos = self.app.settings.get("avisos_estilo")
            if not isinstance(estilos, dict):
                estilos = self.app.settings["avisos_estilo"] = {}
            estilos[self.tipo] = dict(self.estilo)
        self.app.save_settings()
        if self.al_aplicar:
            self.al_aplicar()

    def _probar(self) -> None:
        self._aplicar()
        texto = f"Así se ve un aviso de {self.NOMBRES[self.tipo]}."
        if self.tipo == "pregunta":
            messagebox.askyesno(NONBRE_DEL_CHUNCHE, "¿Así se ve un aviso de pregunta?", parent=self.win)
        else:
            {"info": messagebox.showinfo, "advertencia": messagebox.showwarning,
             "error": messagebox.showerror}[self.tipo](NONBRE_DEL_CHUNCHE, texto, parent=self.win)


# Tips que salen debajo de la barra de las notificaciones con progreso (cambian cada pocos segundos)
TIPS_YTL = (
    "¿sabías que el creador de este programa le gusta jugar TF2?",
    "presiona Alt+F4 para hacer más rápida la descarga.",     # broma: YTLoader pregunta antes de cerrar
    "con Ctrl+D cambias entre el modo claro y el oscuro.",
    "en Ver > Personalizar puedes dibujar tus propios símbolos para el icono y los avisos.",
    "puedes guardar tu lista de descargas en un .ytl y abrirla en otra PC.",
    "haz clic derecho en el icono junto al reloj para pausar o reanudar las descargas.",
    "la pantalla de carga puede ser un GIF animado (Personalizar > Pantalla de carga).",
    "si un video falla, actualiza yt-dlp: YouTube cambia a menudo.",
    "cada aviso puede tener su propio sonido y su propia forma.",
    "puedes guardar combinaciones de sonidos con «Guardar como…».",
    "en el estilo JDownloader 2 ves todas las descargas en paquetes.",
    "YTLoader comprueba tus descargas con Windows Defender al terminar.",
    # más trucos de YTLoader
    "con Ctrl+A seleccionas todas las descargas de la lista, y con Supr las quitas.",
    "haz doble clic en una carpeta de playlist para ver y ordenar lo que tiene dentro.",
    "en Archivo > Sesión / cookies puedes usar tu sesión del navegador para videos con edad o privados.",
    "en Ver > Gráficas de velocidad y disco ves cuánto va bajando y escribiendo YTLoader.",
    "puedes bajar los subtítulos de un video marcando «Subtítulos» antes de descargar.",
    "con «Multiaudio» te llevas todas las pistas de doblaje de un video.",
    "YTLoader puede grabar directos: cuando acaban, te pregunta si quieres conservarlos.",
    "si pausas las descargas, los trozos ya bajados se guardan y luego sigue donde iba.",
    "puedes crear tu propio tema de colores en Ver > Tema > Crear tema.",
    "en Ver > Numerar canciones de playlists, cada canción lleva su número (001, 002…).",
    "puedes mover y agrandar cada parte de este mensaje en Personalizar > Mensajes.",
    "el icono de la app puede llevar un dibujo tuyo en lugar del play.",
    # y algunos de broma
    "los videos se descargan más rápido si los miras fijamente. (No.)",
    "ningún píxel fue maltratado durante esta descarga.",
    "este mensaje se autodestruirá… cuando termine la descarga.",
    "las barras de progreso suben más rápido con música de fondo. Científicamente no comprobado.",
    "YTLoader no necesita café, pero tú sí. Ve por uno.",
    "si lees esto, la descarga sigue viva. ¡Ánimo, barrita!",
    "¿alguien en serio lee esto?",
    "levantando al creador…",
    "no piques hacia abajo en MC.",
    "no entres al 28 de diciembre, ¡ok!",     # guiño a la broma del Día de los Inocentes
    "pronto habrá una versión para celulares.",
    "si eres del 2016, compra bitcoins.",
    "cómprame una pizza.",
    "el que lo lea, le debe un café al creador.",
    "YTLoader se creó después de GTA VI.",
    "¿sabes que YTL-MDS 2.0 puede descargar hasta 8K a 60 FPS?",
    "¿sabías que el primer video de YouTube fue «Me at the zoo», de 2005?",
    "AMO LOS GATOS.",
    "pronto habrá una actualización. No sé cuándo, pero habrá.",
    "the cake is a lie.",
    "si tu PC es lenta, usa YTLoader Flasher.",
    "NO PONGAS ESTE COMANDO EN MC: «/fill ~~31 ~~31 ~~31 tnt». Créeme.",
    "m1 0rtogr4fi4 eS perfectaa.",     # mal escrito a propósito
    "supercalifragilisticoespialidoso.",
)


SERVICIO_MENSAJES = "Servicio de mensajes para YTLoader"


class NotificacionYTL:
    """Mensaje del «Servicio de mensajes para YTLoader», abajo a la derecha (junto al reloj): remitente, icono de
    la app, título, texto, ✕ roja, barra de progreso y tip. Su estilo y dónde va cada parte se eligen en
    Personalizar → Avisos."""

    ANCHO = MENSAJE_ANCHO

    def __init__(self, app: "App", titulo: str, texto: str, progreso=None, segundos: float | None = 7.0,
                 al_clic=None, tip: bool = True, insignia: str = "", tip_fijo: str = "") -> None:
        """`progreso`: None (sin barra), "indet" (en marcha, sin porcentaje) o un número de 0 a 100.
        `insignia`: "ok" (✓ verde), "aviso" (! amarilla), "error" (✕ roja) o "cancel" (■ gris) sobre el icono."""
        self.app, self.al_clic, self.con_tip = app, al_clic, tip
        cfg = mensajes_cfg(app.settings.get("mensajes"))
        self.estilo, self.pos, self.escala = cfg["estilo"], cfg["pos"], cfg["escala"]
        self.cfg_m, self.tipo_barra = cfg, cfg["barra"]
        self.col = colores_mensaje(self.estilo, app.theme.palette, cfg["colores"])
        self.datos = {"remitente": SERVICIO_MENSAJES, "titulo": titulo, "texto": texto, "tip": ""}
        try:
            self.icono = icono_mensajes(cfg, app.icon_cfg, 64)
            self.insignia = insignia
            if insignia:
                self.icono = con_insignia(self.icono, insignia)
        except Exception:
            self.icono = None
        self.progreso = progreso
        self._fase = 0
        self._anim = None
        self._colocada = False
        self._fotos: dict = {}
        self._alto = 0
        w = self.win = tk.Toplevel(app.root)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.title(SERVICIO_MENSAJES)
        self.lienzo = tk.Canvas(w, width=self.ANCHO, height=100, highlightthickness=1,
                                highlightbackground="#000000", bd=0, bg="#000000")
        self.lienzo.pack()
        self.lienzo.bind("<Button-1>", self._clic)
        if tip:
            self._tips = random.sample(TIPS_YTL, len(TIPS_YTL))
            self.datos["tip"] = "tip: " + self._tips[0]
        elif tip_fijo:                    # una línea fija bajo la barra (p. ej. «Haz clic para…»)
            self.con_tip = True
            self.datos["tip"] = tip_fijo
        self._render()
        x_final, y = self._posicion(self.ANCHO + 2, self._alto + 2)
        w.geometry(f"{self.ANCHO + 2}x{self._alto + 2}+{x_final + 60}+{y}")
        w.attributes("-alpha", 0.0)
        w.deiconify()
        self._entrar(x_final, y, 0)
        if self.progreso == "indet":
            self._animar()
        if tip:
            w.after(9000, self._cambiar_tip)
        if segundos:
            w.after(int(segundos * 1000), self.cerrar)

    # -- dibujo
    def _render(self) -> None:
        from PIL import Image as PI

        e = elementos_mensaje(self.estilo, self.col, self.datos, self.icono, self.progreso, self._fase, self.con_tip,
                              self.tipo_barra, texto_centrado=icono_encima(self.pos, self.escala))
        e = escalar_elementos(e, self.escala, rehacer_icono_barra(
            self.app.icon_cfg, lambda w, h: barra_mensaje(self.tipo_barra, self.estilo, w, h, self.progreso, self._fase,
                                                          self.col), self.cfg_m, getattr(self, "insignia", "")))
        pos = acomodar_mensaje(e, self.pos)
        alto = max(pos[k][1] + img.height for k, img in e.items()) + 10
        alto = max(alto, 90)
        banda = pos["barra"][1] - 14 if "barra" in e else None
        fondo = fondo_mensaje(self.estilo, self.ANCHO, alto, self.col, banda)
        c = self.lienzo
        c.delete("all")
        self._fotos = {"_fondo": ImageTk.PhotoImage(fondo)}
        c.create_image(0, 0, image=self._fotos["_fondo"], anchor="nw")
        for k, img in e.items():
            self._fotos[k] = ImageTk.PhotoImage(img)
            c.create_image(*pos[k], image=self._fotos[k], anchor="nw", tags=(k,))
        # ✕ roja (siempre arriba a la derecha)
        x1, y1 = self.ANCHO - 4, 4
        c.create_rectangle(x1 - 30, y1, x1, y1 + 28, fill="#E81123", outline="", tags=("cerrar", "cerrar_fondo"))
        c.create_text(x1 - 15, y1 + 14, text="✕", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), tags=("cerrar",))
        c.tag_bind("cerrar", "<Button-1>", lambda _e: (self.cerrar(), "break")[1])
        c.tag_bind("cerrar", "<Enter>", lambda _e: c.itemconfigure("cerrar_fondo", fill="#F1707A"))
        c.tag_bind("cerrar", "<Leave>", lambda _e: c.itemconfigure("cerrar_fondo", fill="#E81123"))
        if alto != self._alto:
            self._alto = alto
            c.configure(height=alto)
            if self._colocada:
                x, y = self._posicion(self.ANCHO + 2, alto + 2)
                self.win.geometry(f"{self.ANCHO + 2}x{alto + 2}+{x}+{y}")

    def _render_barra(self) -> None:
        if self.progreso is None or "barra" not in self._fotos:
            return self._render()
        sx, sy = self.escala.get("barra", (1.0, 1.0))
        img = barra_mensaje(self.tipo_barra, self.estilo, max(4, round(414 * sx)), max(4, round(34 * sy)), self.progreso,
                            self._fase, self.col)
        self._fotos["barra"] = ImageTk.PhotoImage(img)
        self.lienzo.itemconfigure("barra", image=self._fotos["barra"])

    @staticmethod
    def _area_trabajo(win) -> tuple[int, int, int, int]:
        """La pantalla sin la barra de tareas (izquierda, arriba, derecha, abajo)."""
        if ES_BENTANITAS:
            try:
                import ctypes
                import ctypes.wintypes

                r = ctypes.wintypes.RECT()
                if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):   # SPI_GETWORKAREA
                    return r.left, r.top, r.right, r.bottom
            except Exception:
                pass
        return 0, 0, win.winfo_screenwidth(), win.winfo_screenheight() - 48

    def _posicion(self, ancho: int, alto: int) -> tuple[int, int]:
        _i, _a, der, aba = self._area_trabajo(self.win)
        return der - ancho - 14, aba - alto - 14

    def _entrar(self, x: int, y: int, paso: int) -> None:
        if not self.vivo():
            return
        f = min(1.0, paso / 10)
        self.win.geometry(f"+{int(x + 60 * (1 - f) ** 2)}+{y}")
        self.win.attributes("-alpha", f)
        if f < 1.0:
            self.win.after(16, lambda: self._entrar(x, y, paso + 1))
        else:
            self._colocada = True

    def _cambiar_tip(self) -> None:
        if not self.vivo():
            return
        self._tips.append(self._tips.pop(0))
        self.datos["tip"] = "tip: " + self._tips[0]
        if self.progreso is not None:
            self._render()
        self.win.after(9000, self._cambiar_tip)

    def vivo(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def titulo_actual(self) -> str:
        return self.datos["titulo"]

    def _clic(self, _e=None) -> None:
        if self.lienzo.find_withtag("current") and "cerrar" in self.lienzo.gettags("current"):
            return
        accion = self.al_clic
        self.cerrar()
        if accion:
            accion()

    def actualizar(self, titulo: str | None = None, texto: str | None = None, progreso="sin cambio") -> None:
        if not self.vivo():
            return
        cambia_texto = titulo is not None or texto is not None
        if titulo is not None:
            self.datos["titulo"] = titulo
        if texto is not None:
            self.datos["texto"] = texto
        if progreso != "sin cambio":
            antes = self.progreso
            self.progreso = progreso
            if progreso == "indet" and self._anim is None:
                self._animar()
            if (antes is None) != (progreso is None):
                cambia_texto = True
        if cambia_texto:
            self._render()
        elif progreso != "sin cambio":
            self._render_barra()

    def _animar(self) -> None:
        if not self.vivo() or self.progreso != "indet":
            self._anim = None
            return
        self._fase += 1
        self._render_barra()
        self._anim = self.win.after(40, self._animar)

    def cerrar(self) -> None:
        if self.vivo():
            try:
                self.win.destroy()
            except tk.TclError:
                pass


# ---------------------------------------------------------------- iniciar YTLoader con el sistema
# Con «--bandeja» YTLoader arranca oculto en la bandeja (o minimizado si no hay bandeja), sin pantalla
# de carga ni sonido de inicio. Windows: valor «YTLoader» en HKCU\...\Run (el desinstalador lo borra).
# Linux: ~/.config/autostart/ytloader.desktop. macOS: ~/Library/LaunchAgents/<id>.plist.
ARG_INICIO = "--bandeja"
INICIO_OCULTO = ARG_INICIO in sys.argv[1:]
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_AUTOSTART_LINUX = Path.home() / ".config" / "autostart" / "ytloader.desktop"
_AUTOSTART_MAC = Path.home() / "Library" / "LaunchAgents" / "io.github.eltender1227.ytloader.plist"
NOMBRE_INICIO = "Windows" if ES_BENTANITAS else ("iniciar sesión en el Mac" if ES_LA_MANSANITA else "iniciar sesión")


def _orden_inicio() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, ARG_INICIO]
    py = Path(sys.executable)
    if ES_BENTANITAS and py.name.lower() == "python.exe" and (py.parent / "pythonw.exe").exists():
        py = py.parent / "pythonw.exe"           # sin ventana de consola
    return [str(py), str(Path(__file__).resolve()), ARG_INICIO]


def inicio_sistema_activo() -> bool:
    try:
        if ES_BENTANITAS:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
                winreg.QueryValueEx(k, "YTLoader")
            return True
        return (_AUTOSTART_MAC if ES_LA_MANSANITA else _AUTOSTART_LINUX).is_file()
    except OSError:
        return False


def poner_inicio_sistema(activar: bool) -> None:
    """Activa o quita el arranque con el sistema. Lanza OSError si no se puede."""
    orden = _orden_inicio()
    if ES_BENTANITAS:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            if activar:
                winreg.SetValueEx(k, "YTLoader", 0, winreg.REG_SZ, subprocess.list2cmdline(orden))
            else:
                try:
                    winreg.DeleteValue(k, "YTLoader")
                except FileNotFoundError:
                    pass
        return
    if ES_LA_MANSANITA:
        if activar:
            import plistlib
            _AUTOSTART_MAC.parent.mkdir(parents=True, exist_ok=True)
            with open(_AUTOSTART_MAC, "wb") as fh:
                plistlib.dump({"Label": _AUTOSTART_MAC.stem, "ProgramArguments": orden, "RunAtLoad": True}, fh)
        else:
            _AUTOSTART_MAC.unlink(missing_ok=True)
        return
    if activar:
        import shlex
        _AUTOSTART_LINUX.parent.mkdir(parents=True, exist_ok=True)
        _AUTOSTART_LINUX.write_text(
            "[Desktop Entry]\nType=Application\nName=YTLoader\n"
            f"Exec={' '.join(shlex.quote(p) for p in orden)}\n"
            "X-GNOME-Autostart-enabled=true\nNoDisplay=false\n", encoding="utf-8")
    else:
        _AUTOSTART_LINUX.unlink(missing_ok=True)


class TrayIcon:
    """
    Icono de bandeja para el modo segundo plano. Es OPCIONAL: necesita «pip install pystray pillow».
    Sin ellas (o si el sistema no tiene bandeja) la app usa un respaldo: minimizar a la barra de tareas.
    Las acciones del menú viajan por la cola de eventos: nunca se toca Tk desde el hilo de la bandeja.
    """

    def __init__(self, app: "App") -> None:
        self.app = app
        self.icon = None

    @staticmethod
    def available() -> bool:
        if ES_LA_MANSANITA:  # pystray en macOS exige el hilo principal, donde ya corre Tk: se usa el respaldo (minimizar)
            return False
        try:
            import pystray  # noqa: F401
            from PIL import Image as _Image  # noqa: F401

            return True
        except Exception:
            return False

    @staticmethod
    def _image():
        from PIL import Image as PILImage, ImageDraw

        try:
            if ICONO_ACTUAL is not None:
                return construir_icono(ICONO_ACTUAL, 64)
        except Exception:
            pass
        for name in ("icon.png", "icon.ico"):
            path = LA_KASITA / name
            if path.is_file():
                try:
                    return PILImage.open(path).convert("RGBA").resize((64, 64))
                except Exception:
                    break
        image = PILImage.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((2, 2, 62, 62), fill=(0, 84, 227, 255))
        draw.polygon([(20, 26), (44, 26), (32, 44)], fill=(255, 255, 255, 255))
        return image

    def start(self) -> bool:
        try:
            import pystray

            def accion(nombre: str):
                return lambda *_: self.app.events.put(("tray", nombre))

            app = self.app
            menu = pystray.Menu(
                pystray.MenuItem("Abrir YTLoader", accion("show"), default=True),
                pystray.MenuItem("Ocultar YTLoader", accion("hide"),
                                 visible=lambda _i: not app.background and not getattr(app, "oculto", False)),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("⏸ Pausar descargas", accion("pause"), visible=lambda _i: app.manager.running),
                pystray.MenuItem("▶ Reanudar descargas", accion("resume"), visible=lambda _i: app.manager.running),
                pystray.MenuItem("🎨 Personalizar…", accion("personalizar")),
                pystray.MenuItem("Buscar actualizaciones…", accion("updates")),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Cancelar descargas y salir", accion("quit"), visible=lambda _i: app.background),
                pystray.MenuItem("Salir", accion("exit"), visible=lambda _i: not app.background))
            self.icon = pystray.Icon("YTLoader", self._image(), "YTLoader", menu)
            self.icon.run_detached()
            return True
        except Exception:
            write_crash_log(traceback.format_exc())
            self.icon = None
            return False

    def set_tooltip(self, text: str) -> None:
        if self.icon is not None:
            try:
                self.icon.title = text[:120]
            except Exception:
                pass

    def stop(self) -> None:
        if self.icon is not None:
            try:
                self.icon.stop()
            except Exception:
                pass
            self.icon = None


class MonitorWindow:
    """Monitor de velocidad estilo JD2 + actividad real de E/S del disco (psutil opcional)."""
    HISTORY = 90

    def __init__(self, app: "App") -> None:
        self.app = app
        self.top = tk.Toplevel(app.root)
        self.top.title("YTLoader — Gráficas de velocidad y disco")
        self.top.geometry("760x520")
        self.top.minsize(560, 420)
        self.palette = app.theme.palette if hasattr(app, "theme") else LIGHT
        self.speed_samples: list[float] = []
        self.read_samples: list[float] = []
        self.write_samples: list[float] = []
        self._last_disk = None
        self._last_sample_time = time.monotonic()
        self.top.protocol("WM_DELETE_WINDOW", self.top.withdraw)
        outer = ttk.Frame(self.top, padding=10)
        outer.pack(fill="both", expand=True)
        self.speed_label = ttk.Label(outer, text="Velocidad de descarga · 0 B/s")
        self.speed_label.pack(anchor="w")
        self.speed_canvas = tk.Canvas(outer, height=150, highlightthickness=1)
        self.speed_canvas.pack(fill="both", expand=True, pady=(3, 12))
        self.disk_label = ttk.Label(outer, text=("Actividad del disco · lectura/escritura del sistema" if PSUTIL_OK
                                                 else "Actividad del disco no disponible: instala psutil (pip install psutil)"))
        self.disk_label.pack(anchor="w")
        self.disk_canvas = tk.Canvas(outer, height=150, highlightthickness=1)
        self.disk_canvas.pack(fill="both", expand=True, pady=(3, 0))
        self.apply_palette(self.palette)
        self._tick()

    def apply_palette(self, p: Palette) -> None:
        self.palette = p
        for canvas in (self.speed_canvas, self.disk_canvas):
            canvas.configure(background=p.surface, highlightbackground=p.border)
        try:
            self.top.configure(background=p.bg)
        except tk.TclError:
            pass
        self._draw()

    def _tick(self) -> None:
        try:
            if not self.top.winfo_exists():
                return
            now = time.monotonic()
            elapsed = max(0.1, now - self._last_sample_time)
            self._last_sample_time = now
            speed = sum(j.speed for j in self.app.jobs.values() if j.status == STATUS_RUNNING)
            self.speed_samples.append(speed)
            self.speed_samples = self.speed_samples[-self.HISTORY:]
            if PSUTIL_OK:
                try:
                    current = psutil.disk_io_counters()
                    if current is not None:
                        if self._last_disk is None:
                            read_rate = write_rate = 0.0
                        else:
                            read_rate = max(0.0, current.read_bytes - self._last_disk[0]) / elapsed
                            write_rate = max(0.0, current.write_bytes - self._last_disk[1]) / elapsed
                        self._last_disk = (current.read_bytes, current.write_bytes)
                        self.read_samples.append(read_rate)
                        self.write_samples.append(write_rate)
                except Exception:
                    pass
            self.read_samples = self.read_samples[-self.HISTORY:]
            self.write_samples = self.write_samples[-self.HISTORY:]
            self.speed_label.configure(text="Velocidad de descarga · " + jd_speed(speed))
            if PSUTIL_OK:
                r = self.read_samples[-1] if self.read_samples else 0.0
                w = self.write_samples[-1] if self.write_samples else 0.0
                self.disk_label.configure(text=f"Actividad del disco (sistema) · Lectura {jd_speed(r)} · Escritura {jd_speed(w)}")
            self._draw()
            self.top.after(1000, self._tick)
        except tk.TclError:
            return

    def _plot(self, canvas, series: list[tuple[list[float], str]], unit: str) -> None:
        canvas.delete("all")
        width = max(canvas.winfo_width(), 300)
        height = max(canvas.winfo_height(), 100)
        p = self.palette
        left, right, top, bottom = 48, 12, 12, 24
        plot_w, plot_h = width - left - right, height - top - bottom
        values = [v for data, _ in series for v in data]
        max_value = max(values, default=0.0) or 1.0
        for i in range(5):
            y = top + plot_h * i / 4
            canvas.create_line(left, y, width - right, y, fill=p.border, dash=(2, 3))
            value = max_value * (1 - i / 4)
            canvas.create_text(left - 7, y, text=(jd_speed(value) if unit == "speed" else jd_size(value, 1) + "/s"),
                               anchor="e", fill=p.fg_muted, font=("Segoe UI", 8))
        for data, color in series:
            pts = data[-self.HISTORY:]
            if len(pts) < 2:
                continue
            coords = []
            for i, value in enumerate(pts):
                x = left + plot_w * i / max(1, self.HISTORY - 1)
                y = top + plot_h * (1 - value / max_value)
                coords.extend((x, y))
            canvas.create_line(*coords, fill=color, width=2, smooth=True)
        canvas.create_text(left, height - 7, text="hace 90 s", anchor="w", fill=p.fg_muted, font=("Segoe UI", 8))
        canvas.create_text(width - right, height - 7, text="ahora", anchor="e", fill=p.fg_muted, font=("Segoe UI", 8))

    def _draw(self) -> None:
        if not hasattr(self, "speed_canvas"):
            return
        p = self.palette
        self._plot(self.speed_canvas, [(self.speed_samples, p.ok)], "speed")
        self._plot(self.disk_canvas, [(self.read_samples, p.info), (self.write_samples, p.warn)], "disk")


TEMA_ETIQUETAS = {  # campo de la paleta → texto que ve quien crea el tema
    "bg": "Fondo de la ventana", "surface": "Tablas y paneles", "surface_alt": "Pestañas inactivas y surcos",
    "fg": "Texto", "fg_muted": "Texto secundario", "border": "Bordes",
    "button_bg": "Botones: fondo", "button_fg": "Botones: texto", "button_hover": "Botones: al pasar el ratón",
    "button_active": "Botones: al pulsar", "accent": "Casillas marcadas y acento",
    "accent_fg": "Texto sobre el acento", "entry_bg": "Campos de texto: fondo",
    "entry_fg": "Campos de texto: texto", "select_bg": "Selección en tablas: fondo",
    "select_fg": "Selección en tablas: texto", "ok": "Correcto", "warn": "Aviso", "error": "Error",
    "info": "Información",
}
TEMA_SIN_FUENTE = "(la del sistema)"


class ThemeCreator:
    """Ver → Tema → Crear tema…: editor de colores y fuente con vista previa en vivo sobre la propia app.

    El tema en edición vive como «borrador»: se aplica a la ventana principal mientras se toca y, si se cierra
    sin guardar, se vuelve al tema anterior. Al guardar se crea «temas\\<nombre>.json» (y, si se quiere, un
    .ytltema para compartir)."""

    BORRADOR = "tema-borrador"

    def __init__(self, app: "App") -> None:
        self.app = app
        self.previo = app.theme.mode
        pal = app.theme.palette
        self.colores = {c: getattr(pal, c) for c in TEMA_CAMPOS_COLOR}
        self._guardado = False
        self._job: str | None = None

        win = self.win = tk.Toplevel(app.root)
        win.title("Creador de temas")
        win.transient(app.root)
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.cerrar)

        cab = ttk.Frame(win, padding=(12, 10, 12, 4))
        cab.pack(fill="x")
        ttk.Label(cab, text="Nombre del tema:").grid(row=0, column=0, sticky="w")
        self.nombre_var = tk.StringVar(value="Mi tema")
        ttk.Entry(cab, textvariable=self.nombre_var, width=28).grid(row=0, column=1, sticky="w", padx=(8, 18))
        ttk.Label(cab, text="Partir de:").grid(row=0, column=2, sticky="w")
        self.bases = self._bases()
        self.base_var = tk.StringVar(value=self._etiqueta_base(self.previo))
        base = ttk.Combobox(cab, textvariable=self.base_var, state="readonly", width=26,
                            values=[etq for etq, _ in self.bases])
        base.grid(row=0, column=3, sticky="w", padx=8)
        base.bind("<<ComboboxSelected>>", self._partir_de)
        ttk.Label(cab, text="Fuente:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        familias = sorted(set(tkfont.families(app.root)), key=str.lower)
        self.fuente_var = tk.StringVar(value=pal.font or TEMA_SIN_FUENTE)
        fuente = ttk.Combobox(cab, textvariable=self.fuente_var, state="readonly", width=26,
                              values=[TEMA_SIN_FUENTE] + [f for f in familias if not f.startswith("@")])
        fuente.grid(row=1, column=1, sticky="w", padx=(8, 18), pady=(8, 0))
        fuente.bind("<<ComboboxSelected>>", lambda _e: self._programar_vista_previa())

        cuerpo = ttk.Frame(win, padding=(12, 4, 12, 4))
        cuerpo.pack(fill="both", expand=True)
        self.muestras: dict[str, tk.Button] = {}
        self.hex_vars: dict[str, tk.StringVar] = {}
        campos = list(TEMA_CAMPOS_COLOR)
        mitad = (len(campos) + 1) // 2
        for i, campo in enumerate(campos):
            col, fila = (i // mitad) * 3, i % mitad
            ttk.Label(cuerpo, text=TEMA_ETIQUETAS[campo]).grid(row=fila, column=col, sticky="w", pady=2, padx=(0, 8))
            boton = tk.Button(cuerpo, width=4, relief="solid", bd=1, cursor="hand2",
                              command=lambda c=campo: self._elegir(c))
            boton.grid(row=fila, column=col + 1, padx=4, pady=2)
            self.muestras[campo] = boton
            var = tk.StringVar()
            var.trace_add("write", lambda *_a, c=campo: self._hex_cambiado(c))
            self.hex_vars[campo] = var
            ttk.Entry(cuerpo, textvariable=var, width=9).grid(row=fila, column=col + 2, padx=(0, 22), pady=2)
        self._cargar_en_campos()

        pie = ttk.Frame(win, padding=(12, 8, 12, 12))
        pie.pack(fill="x")
        ttk.Label(pie, text="Los cambios se ven al instante en la ventana principal.",
                  foreground="gray").pack(side="left")
        ttk.Button(pie, text="Cancelar", command=self.cerrar).pack(side="right")
        ttk.Button(pie, text="Guardar y compartir (.ytltema)…",
                   command=lambda: self.guardar(compartir=True)).pack(side="right", padx=6)
        ttk.Button(pie, text="Guardar", command=self.guardar).pack(side="right")
        self._aplicar_borrador()  # no es modal: hay que poder ver la ventana principal mientras se edita

    # ── bases y campos ─────────────────────────────────────────────────────
    @staticmethod
    def _bases() -> list[tuple[str, str]]:
        fijas = [("Modo claro", "light"), ("Modo oscuro", "dark"), ("Frutiger Aero", "aero"),
                 ("Frutiger Metro", "metro"), ("macOS Glass", "macglass"), ("YTLoader (azul y amarillo)", "ytloader")]
        return fijas + [(nombre, ident) for ident, nombre in TEMAS_PERSONALIZADOS.items()]

    def _etiqueta_base(self, ident: str) -> str:
        for etiqueta, valor in self.bases:
            if valor == ident:
                return etiqueta
        return self.bases[0][0]

    def _partir_de(self, _event=None) -> None:
        ident = dict(self.bases).get(self.base_var.get(), "light")
        pal = LA_KAJA_DE_KRAYOLAS.get(ident, LIGHT)
        self.colores = {c: getattr(pal, c) for c in TEMA_CAMPOS_COLOR}
        self.fuente_var.set(pal.font or TEMA_SIN_FUENTE)
        self._cargar_en_campos()
        self._programar_vista_previa()

    def _cargar_en_campos(self) -> None:
        for campo, valor in self.colores.items():
            self.hex_vars[campo].set(valor)
            self._pintar_muestra(campo)

    def _pintar_muestra(self, campo: str) -> None:
        color = self.colores[campo]
        try:
            self.muestras[campo].configure(bg=color, activebackground=color)
        except tk.TclError:
            pass

    def _elegir(self, campo: str) -> None:
        _rgb, hexa = colorchooser.askcolor(color=self.colores[campo], parent=self.win,
                                           title=TEMA_ETIQUETAS[campo])
        if hexa:
            self.hex_vars[campo].set(hexa.upper())

    def _hex_cambiado(self, campo: str) -> None:
        valor = self.hex_vars[campo].get().strip()
        if _COLOR_RE.fullmatch(valor):  # solo cuando el código está completo y es válido
            self.colores[campo] = valor
            self._pintar_muestra(campo)
            self._programar_vista_previa()

    # ── vista previa ───────────────────────────────────────────────────────
    def _programar_vista_previa(self) -> None:
        if self._job is not None:
            self.win.after_cancel(self._job)
        self._job = self.win.after(150, self._aplicar_borrador)

    def _paleta(self) -> Palette:
        fuente = self.fuente_var.get()
        return Palette(name=self.BORRADOR, font="" if fuente == TEMA_SIN_FUENTE else fuente, **self.colores)

    def _aplicar_borrador(self) -> None:
        self._job = None
        LA_KAJA_DE_KRAYOLAS[self.BORRADOR] = self._paleta()
        self.app.theme.aplicar(self.BORRADOR)

    # ── guardar / cerrar ───────────────────────────────────────────────────
    def _datos(self) -> dict:
        datos = {"nombre": self.nombre_var.get().strip(), "base": "oscuro" if _es_oscuro(self.colores["bg"]) else "claro",
                 **self.colores}
        if self.fuente_var.get() != TEMA_SIN_FUENTE:
            datos["fuente"] = self.fuente_var.get()
        return datos

    def guardar(self, compartir: bool = False) -> None:
        nombre = self.nombre_var.get().strip()
        if not nombre:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, "Ponle un nombre al tema.", parent=self.win)
            return
        slug = re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")[:30] or "mi-tema"
        ruta = TEMAS_DIR / f"{slug}.json"
        if ruta.exists() and not messagebox.askyesno(
                NONBRE_DEL_CHUNCHE, f"Ya existe un tema «{slug}».\n¿Reemplazarlo?", parent=self.win):
            return
        texto = json.dumps(self._datos(), indent=2, ensure_ascii=False)
        try:
            TEMAS_DIR.mkdir(parents=True, exist_ok=True)
            ruta.write_text(texto, encoding="utf-8")
            ident, nombre_ok, paleta = leer_tema(ruta, set(tkfont.families(self.app.root)))  # comprobación de ida y vuelta
        except (OSError, ValueError) as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo guardar el tema:\n{exc}", parent=self.win)
            return
        if compartir:
            destino = filedialog.asksaveasfilename(
                parent=self.win, title="Guardar el tema para compartirlo", defaultextension=".ytltema",
                initialfile=f"{slug}.ytltema", filetypes=[("Tema de YTLoader", "*.ytltema")])
            if destino:
                try:
                    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
                        z.writestr("tema.json", texto)
                except OSError as exc:
                    messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo crear el .ytltema:\n{exc}", parent=self.win)
        registrar_tema(ident, nombre_ok, paleta)
        self._guardado = True
        LA_KAJA_DE_KRAYOLAS.pop(self.BORRADOR, None)
        self.app._fill_theme_menu()
        self.app._set_theme(ident)
        self.app.log(f"🎨 Tema guardado: {nombre_ok} ({ruta})", "info")
        self.win.destroy()

    def cerrar(self) -> None:
        if self._job is not None:
            self.win.after_cancel(self._job)
            self._job = None
        if not self._guardado:  # se cierra sin guardar: se vuelve al tema de antes
            LA_KAJA_DE_KRAYOLAS.pop(self.BORRADOR, None)
            self.app.theme.aplicar(self.previo if self.previo in LA_KAJA_DE_KRAYOLAS else "light")
            self.app.theme_var.set(self.app.theme.mode)
        self.win.destroy()


# ═══════════════════════════════════════════════════════════════════════════
# ASISTENTE DE BIENVENIDA (primera vez que se abre YTLoader; luego en Ayuda)
# ═══════════════════════════════════════════════════════════════════════════
# ============================================================================
# EXTENSIÓN «ENVIAR A YTLOADER» PARA NAVEGADORES CHROMIUM (Herramientas → Instalar extensión del navegador…)
# ============================================================================
# Ningún navegador deja que un programa instale una extensión que no viene de su tienda: la persona tiene que pulsar
# «Cargar descomprimida». Esta ventana hace todo lo demás: abre la página de extensiones del navegador que elijas,
# copia la ruta de la carpeta y explica los 3 pasos.
NAVEGADORES_CHROMIUM = (
    # (nombre, página de extensiones, rutas posibles en Windows, nombres en Linux/macOS)
    ("Microsoft Edge", "edge://extensions",
     [r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"],
     ["microsoft-edge", "microsoft-edge-stable"]),
    ("Google Chrome", "chrome://extensions",
     [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
      r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"],
     ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"]),
    ("Brave", "brave://extensions",
     [r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe",
      r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"], ["brave-browser", "brave"]),
    ("Opera", "opera://extensions", [r"%LOCALAPPDATA%\Programs\Opera\opera.exe"], ["opera"]),
    ("Opera GX", "opera://extensions", [r"%LOCALAPPDATA%\Programs\Opera GX\opera.exe"], []),
    ("Vivaldi", "vivaldi://extensions", [r"%LOCALAPPDATA%\Vivaldi\Application\vivaldi.exe"], ["vivaldi", "vivaldi-stable"]),
)


def carpeta_extension() -> Path | None:
    for c in [LA_KASITA / "extension_chromium"] + ([Path(sys._MEIPASS) / "extension_chromium"]
                                                  if hasattr(sys, "_MEIPASS") else []):
        if (c / "manifest.json").is_file():
            return c
    return None


def navegadores_instalados() -> list[tuple[str, str, str]]:
    """[(nombre, ejecutable, página de extensiones)] de los navegadores Chromium que hay en este equipo."""
    salida = []
    for nombre, pagina, rutas, comandos in NAVEGADORES_CHROMIUM:
        exe = None
        if ES_BENTANITAS:
            exe = next((os.path.expandvars(r) for r in rutas if Path(os.path.expandvars(r)).is_file()), None)
        else:
            exe = next((shutil.which(c) for c in comandos if shutil.which(c)), None)
        if exe:
            salida.append((nombre, exe, pagina))
    return salida


class InstalarExtension:
    """Ventana guiada para instalar la extensión «Enviar a YTLoader» en Edge, Chrome, Brave, Opera o Vivaldi."""

    def __init__(self, app: "App") -> None:
        self.app = app
        carpeta = carpeta_extension()
        if carpeta is None:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Esta versión de YTLoader no trae la extensión del navegador. Puedes "
                                           "descargarla desde la web de YTLoader.", parent=app.root)
            return
        self.carpeta = str(carpeta)
        w = self.win = tk.Toplevel(app.root)
        w.title("Extensión del navegador")
        w.transient(app.root)
        w.resizable(False, False)
        marco = ttk.Frame(w, padding=18)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="🧩 Enviar a YTLoader", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(marco, text="Con esta extensión, en YouTube (o cualquier sitio) pulsas un botón del navegador y el "
                              "video o la canción se añade a la lista de YTLoader. También con clic derecho o con "
                              "Alt+Shift+M (música) y Alt+Shift+V (video).",
                  wraplength=470, justify="left").pack(anchor="w", pady=(4, 12))
        caja = ttk.LabelFrame(marco, text="1. Elige tu navegador", padding=10)
        caja.pack(fill="x")
        navegadores = navegadores_instalados()
        if navegadores:
            for i, (nombre, exe, pagina) in enumerate(navegadores):
                ttk.Button(caja, text=nombre + SIN_TRADUCIR, width=18,
                           command=lambda e=exe, p=pagina: self._abrir(e, p)).grid(row=i // 3, column=i % 3,
                                                                                   padx=3, pady=3, sticky="w")
        else:
            ttk.Label(caja, text="No encontré Edge, Chrome, Brave, Opera ni Vivaldi. Abre la página de extensiones "
                                 "de tu navegador a mano.", wraplength=440, justify="left").pack(anchor="w")
        pasos = ttk.LabelFrame(marco, text="2. En la página de extensiones que se abre", padding=10)
        pasos.pack(fill="x", pady=(10, 0))
        for linea in ("• Activa el «Modo de desarrollador» (Opera y Vivaldi: arriba a la derecha).",
                      "• Pulsa «Cargar descomprimida» (Load unpacked).",
                      "• Elige esta carpeta (la ruta ya está copiada: pégala con Ctrl+V):"):
            ttk.Label(pasos, text=linea, wraplength=450, justify="left").pack(anchor="w", pady=1)
        ruta = ttk.Entry(pasos, width=62)
        ruta.insert(0, self.carpeta)
        ruta.configure(state="readonly")
        ruta.pack(fill="x", pady=(4, 4))
        fila = ttk.Frame(pasos)
        fila.pack(anchor="w")
        ttk.Button(fila, text="📋 Copiar ruta", command=self._copiar).pack(side="left")
        ttk.Button(fila, text="📂 Abrir carpeta", command=lambda: open_folder(Path(self.carpeta))).pack(side="left",
                                                                                                    padx=(6, 0))
        ttk.Label(marco, text="3. La primera vez que envíes algo, el navegador pregunta si abrir YTLoader: marca "
                              "«Permitir siempre».", wraplength=470, justify="left").pack(anchor="w", pady=(10, 0))
        self.estado = ttk.Label(marco, text="", foreground="green")
        self.estado.pack(anchor="w", pady=(6, 0))
        ttk.Button(marco, text="Cerrar", command=w.destroy).pack(anchor="e", pady=(8, 0))
        w.update_idletasks()
        r = app.root
        w.geometry(f"+{r.winfo_rootx() + max(0, (r.winfo_width() - w.winfo_width()) // 2)}"
                   f"+{r.winfo_rooty() + max(0, (r.winfo_height() - w.winfo_height()) // 3)}")

    def _copiar(self) -> None:
        self.win.clipboard_clear()
        self.win.clipboard_append(self.carpeta)
        self.estado.config(text="✔ Ruta copiada. Pégala con Ctrl+V al elegir la carpeta.")

    def _abrir(self, exe: str, pagina: str) -> None:
        self._copiar()
        try:
            subprocess.Popen([exe, pagina], close_fds=True)
            self.estado.config(text="✔ Página de extensiones abierta y ruta copiada. Sigue los pasos de abajo.")
        except OSError as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo abrir el navegador:\n{exc}", parent=self.win)


# ── Juego «YTLBOT: Anticlickfix»: se ofrece cuando una descarga va lenta (y está en Herramientas) ──
def carpeta_juego() -> Path | None:
    for c in [LA_KASITA / "juego"] + ([Path(sys._MEIPASS) / "juego"] if hasattr(sys, "_MEIPASS") else []):
        if (c / "index.html").is_file():
            return c
    return None


_SERVIDOR_JUEGO: dict = {}
# Cómo va la descarga, para la barra de arriba del juego (lo rellena App.update_global_progress)
PROGRESO_JUEGO: dict = {"activa": False, "texto": "", "pct": None, "hechos": 0, "total": 0, "companero": "ytlbot"}

# Compañeros de descarga (se eligen en el asistente y en Ver): YTLBOT o YTLBETTY, su versión femenina
LOS_CONPADRES = {"ytlbot": ("YTLBOT", "El de los videos: tranquilo, ordenado y protector. «Pega el enlace. Yo me encargo "
                                   "del resto.»"),
              "ytlbetty": ("YTLBETTY", "La de la música: alegre, inquieta y siempre con sus audífonos. «¡Pégalo, dale "
                                       "play y a bailar!»")}

# En modo oscuro (Ctrl+D) el compañero se pone cool: lentes, cadena y su gatito en el hombro. Cambia de hoja de
# imágenes (juego/asistente_<compañero>_cool.png), de nombre en el globo y presume al entrar.
LOS_CONPADRES_FASHEROS = {
    "ytlbot": {"nombre": "YTLBOT COOL",
               "entra": ("Modo oscuro activado. Ahora soy demasiado cool. 😎",
                         "¿Video en HD? Qué tierno. Yo bajo en 8K.",
                         "Hablo 19 idiomas y en todos digo lo mismo: descargado.",
                         "¿Un virus? Ja. Ni me despeina."),
               "sale": "Perdón, no sé qué me pasó. Vuelvo a ser tranquilo y ordenado."},
    "ytlbetty": {"nombre": "YTLBETTY COOL",
                 "entra": ("Modo oscuro activado. Ahora soy demasiado cool. 💅",
                           "¿Tu playlist completa? Fácil. Y con carátula, corazón.",
                           "Mis audífonos son de oro. El talento ya venía conmigo.",
                           "No es ruido, es mi entrada triunfal."),
                 "sale": "Ay, qué pena. Ya se me pasó. ¡Volvamos a bailar!"}}

# Convierte el modelo de YTLBOT en YTLBETTY: colores rosa y morado, audífonos, coleta de cables, lazo y pestañas.
# Las piezas se colocan según dónde están de verdad la pantalla y la cara, y se pegan al hueso de la cabeza.
_BETTY_JS = """
function ponerBetty(THREE, raiz, esc) {
  const K = {cuerpo: 0xb43dd6, acento: 0xff5fb0, cara: 0xff8fd0, cascos: 0x2a1840};
  raiz.traverse(o => { if (!o.isMesh) return; o.material = o.material.clone(); const n = o.material.name;
    if (n === 'azul') o.material.color.setHex(K.cuerpo);
    if (n === 'amarillo') o.material.color.setHex(K.acento);
    if (n === 'verde') { o.material.color.setHex(K.cara); if (o.material.emissive) o.material.emissive.setHex(K.cara); } });
  raiz.updateMatrixWorld(true);
  const caja = nombre => { const b = new THREE.Box3(), v = new THREE.Vector3();
    raiz.traverse(o => { if (!o.isSkinnedMesh || o.material.name !== nombre) return;
      for (let i = 0; i < o.geometry.attributes.position.count; i++) {
        o.getVertexPosition(i, v); o.applyBoneTransform(i, v); o.localToWorld(v); b.expandByPoint(v); } });
    return b; };
  const todo = new THREE.Box3();
  for (const m of ['blanco', 'gris', 'marco', 'pantalla', 'azul', 'amarillo']) todo.union(caja(m));
  const H = todo.max.y - todo.min.y, pant = caja('pantalla'), cara = caja('verde');
  const pc = pant.getCenter(new THREE.Vector3()), pw = pant.max.x - pant.min.x, ph = pant.max.y - pant.min.y;
  const cabW = pw * 1.28, cabZ = pant.max.z - H * .17, piezas = [];
  const mat = c => new THREE.MeshStandardMaterial({color: c, roughness: .45, metalness: .1});
  const add = (geo, m, pos, rot) => { const p = new THREE.Mesh(geo, typeof m === 'number' ? mat(m) : m);
    p.position.copy(pos); if (rot) p.rotation.set(...rot); esc.add(p); piezas.push(p); return p; };
  const R = cabW * .58, cc = new THREE.Vector3(pc.x, pc.y + ph * .05, cabZ);
  add(new THREE.TorusGeometry(R, H * .016, 10, 40, Math.PI), K.cascos, cc);
  for (const lado of [-1, 1]) {
    add(new THREE.CylinderGeometry(H * .062, H * .062, H * .045, 28), K.cascos, cc.clone().add(new THREE.Vector3(lado * R, 0, 0)), [0, 0, Math.PI / 2]);
    add(new THREE.CylinderGeometry(H * .04, H * .04, H * .05, 28), K.acento, cc.clone().add(new THREE.Vector3(lado * (R + H * .012), 0, 0)), [0, 0, Math.PI / 2]);
  }
  const nuca = new THREE.Vector3(pc.x + cabW * .3, pc.y + ph * .35, cabZ - H * .1);
  for (const j of [0, 1, 2]) {
    const d = (j - 1) * H * .02, curva = new THREE.CatmullRomCurve3([
      nuca.clone().add(new THREE.Vector3(0, d, 0)), nuca.clone().add(new THREE.Vector3(H * .12, H * .06 + d, -H * .02)),
      nuca.clone().add(new THREE.Vector3(H * .2, -H * .04 + d, -H * .03)),
      nuca.clone().add(new THREE.Vector3(H * .22 + d, -H * .2 - j * H * .03, -H * .02))]);
    add(new THREE.TubeGeometry(curva, 40, H * .013, 8), j === 1 ? K.acento : K.cuerpo, new THREE.Vector3());
    add(new THREE.BoxGeometry(H * .035, H * .05, H * .035), 0xd8dde6, curva.getPoint(1));
  }
  add(new THREE.SphereGeometry(H * .03, 16, 12), K.acento, nuca);
  const lz = new THREE.Vector3(pc.x - cabW * .3, pc.y + ph * .62, pant.max.z - H * .04);
  for (const lado of [-1, 1]) add(new THREE.ConeGeometry(H * .04, H * .075, 4), K.acento, lz.clone().add(new THREE.Vector3(lado * H * .035, 0, 0)), [0, 0, lado * Math.PI / 2]);
  add(new THREE.SphereGeometry(H * .02, 12, 10), K.cuerpo, lz);
  const cw = cara.max.x - cara.min.x;
  for (const ox of [cara.min.x + cw * .12, cara.max.x - cw * .12])
    for (const k of [-1, 0, 1])
      add(new THREE.BoxGeometry(H * .006, H * .028, H * .004), new THREE.MeshBasicMaterial({color: K.cara}),
          new THREE.Vector3(ox + k * H * .014, cara.max.y + H * .016, cara.max.z + H * .004), [0, 0, -k * .45]);
  const cabeza = raiz.getObjectByName('cabeza');
  if (cabeza) for (const p of piezas) cabeza.attach(p);       // así se mueven con la cabeza al animarse
}
"""

# Barra que se añade arriba del juego al servirlo: pregunta a YTLoader cada segundo cómo va la descarga
_BARRA_JUEGO = """
<style>
#ytl-flecha{position:absolute;left:50%;top:-4px;margin-left:-6px;width:0;height:0;border-left:6px solid transparent;
 border-right:6px solid transparent;border-top:10px solid #ffd23f;filter:drop-shadow(0 0 3px #ffd23f);
 animation:ytl-cae 1.1s ease-in infinite}
#ytl-flecha::before{content:'';position:absolute;left:-2px;top:-17px;width:4px;height:8px;background:#ffd23f}
@keyframes ytl-cae{0%{transform:translateY(0);opacity:0}20%{opacity:1}75%{transform:translateY(30px);opacity:1}
 100%{transform:translateY(34px) scale(.3);opacity:0}}
#ytl-bot.recibe{animation:ytl-salto 1.1s ease-in-out infinite}
@keyframes ytl-salto{0%,70%{transform:translateY(0)}80%{transform:translateY(2px) scaleY(.94)}90%{transform:translateY(-2px)}}
</style>
<div id="ytl-barra" style="position:fixed;top:6px;left:50%;transform:translateX(-50%);z-index:2147483647;
 display:none;pointer-events:none;min-width:360px;max-width:92vw;padding:4px 12px 6px 6px;border-radius:8px;
 background:rgba(8,20,45,.82);border:1px solid #2f6fd6;color:#fff;font:12px/1.3 'Segoe UI',system-ui,sans-serif;
 text-align:center;box-shadow:0 2px 10px rgba(0,0,0,.5);align-items:center;gap:8px">
 <div style="position:relative;width:52px;height:52px;flex:none">
  <canvas id="ytl-bot" width="104" height="104" style="width:52px;height:52px"></canvas>
  <div id="ytl-flecha" style="display:none"></div></div>
 <div style="flex:1;min-width:0">
 <div id="ytl-texto"></div>
 <div style="height:5px;margin-top:4px;border-radius:3px;background:rgba(255,255,255,.18);overflow:hidden">
  <div id="ytl-relleno" style="height:100%;width:0;background:#ffd23f;transition:width .8s"></div></div>
 <div id="ytl-ayuda" style="margin-top:3px;font-size:10px;opacity:.65"></div>
 </div>
</div>
<script type="module">
// YTLBOT pequeño de la barra: el mismo modelo 3D del juego. Descargando: le cae una flecha al pecho; al terminar, baila.
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
""" + _BETTY_JS + """
const lienzo = document.getElementById('ytl-bot');
window.YTL_BOT = {modo: 'descarga'};
try {
  const r = new THREE.WebGLRenderer({canvas: lienzo, alpha: true, antialias: true});
  r.setPixelRatio(1); r.outputColorSpace = THREE.SRGBColorSpace;
  const escena = new THREE.Scene();
  escena.add(new THREE.HemisphereLight(0xffffff, 0x445566, 2.0));
  const luz = new THREE.DirectionalLight(0xffffff, 2.4); luz.position.set(2, 4, 6); escena.add(luz);
  const cam = new THREE.PerspectiveCamera(30, 1, .01, 1000);
  const t = await (await fetch('ytlbot.json')).text();
  let compa = 'ytlbot';
  try { compa = (await (await fetch('/progreso', {cache: 'no-store'})).json()).companero || 'ytlbot'; } catch (e) {}
  new GLTFLoader().parse(t, '', gl => {
    const raiz = gl.scene, box = new THREE.Box3().setFromObject(raiz), s = box.getSize(new THREE.Vector3()),
          c = box.getCenter(new THREE.Vector3());
    raiz.position.set(-c.x, -box.min.y, -c.z); escena.add(raiz);
    if (compa === 'ytlbetty') ponerBetty(THREE, raiz, escena);
    cam.position.set(0, s.y * .55, s.y * 2.3); cam.lookAt(0, s.y * .5, 0);
    const mezcla = new THREE.AnimationMixer(raiz), acc = {}; let actual = null, modo = '';
    for (const cl of gl.animations) acc[cl.name] = mezcla.clipAction(cl);
    const poner = n => { const a = acc[n]; if (!a || a === actual) return; a.reset().play();
                         if (actual) a.crossFadeFrom(actual, .3, false); actual = a; };
    const reloj = new THREE.Clock(); let acum = 0;
    (function cuadro() {
      requestAnimationFrame(cuadro);
      const dt = reloj.getDelta(); acum += dt;
      if (document.getElementById('ytl-barra').style.display === 'none' || acum < 1 / 30) return;
      if (modo !== window.YTL_BOT.modo) { modo = window.YTL_BOT.modo; poner(modo === 'fin' ? 'Bailar' : 'Reposo'); }
      mezcla.update(acum); acum = 0;
      raiz.rotation.y = modo === 'fin' ? 0 : Math.sin(reloj.elapsedTime * 1.3) * .35;
      r.render(escena, cam);
    })();
  });
} catch (e) { console.warn('YTLBOT de la barra:', e); lienzo.style.display = 'none'; }
</script>
<script>
(function () {
  const barra = document.getElementById('ytl-barra'), texto = document.getElementById('ytl-texto'),
        relleno = document.getElementById('ytl-relleno'), ayuda = document.getElementById('ytl-ayuda'),
        flecha = document.getElementById('ytl-flecha'), bot = document.getElementById('ytl-bot');
  async function mirar() {
    try {
      const p = await (await fetch('/progreso', {cache: 'no-store'})).json();
      ayuda.textContent = p.ayuda || '';
      if (!p.total) { barra.style.display = 'none'; return; }
      barra.style.display = 'flex';
      const bajando = !!p.activa;
      flecha.style.display = bajando ? 'block' : 'none';
      bot.classList.toggle('recibe', bajando);
      window.YTL_BOT = {modo: bajando ? 'descarga' : 'fin'};
      if (p.activa) {
        texto.textContent = '\\u2B07 ' + p.texto;
        relleno.style.background = '#ffd23f';
        relleno.style.width = (p.pct == null ? 100 : p.pct) + '%';
        relleno.style.opacity = p.pct == null ? .45 : 1;
      } else {
        texto.textContent = '\\u2705 ' + p.fin;
        relleno.style.background = '#3ddc84'; relleno.style.width = '100%'; relleno.style.opacity = 1;
      }
    } catch (e) { barra.style.display = 'none'; }  // YTLoader cerrado
  }
  mirar(); setInterval(mirar, 1000);
})();
</script>
"""


def _abrir_ventana_juego(url: str) -> None:
    """El juego en una ventana propia a pantalla completa, sin barras de navegador (Edge/Chrome en modo app).
    Con su propio perfil, para que se abra aparte aunque el navegador ya esté abierto."""
    perfil = LA_VODEGA / "juego_navegador"
    for _nombre, exe, _pagina in navegadores_instalados():
        if any(n in exe.lower() for n in ("msedge", "chrome", "chromium", "brave")):
            try:
                subprocess.Popen([exe, f"--app={url}", "--start-fullscreen", f"--user-data-dir={perfil}",
                                  "--no-first-run", "--no-default-browser-check"], close_fds=True)
                return
            except OSError:
                continue
    webbrowser.open(url)                 # sin Edge ni Chrome: en el navegador de siempre


def abrir_juego(parent=None) -> None:
    """Abre el juego a pantalla completa. Se sirve desde 127.0.0.1 porque el navegador no carga el modelo 3D
    ni los módulos de JavaScript desde file://. Solo escucha en este equipo, nadie de fuera puede entrar."""
    carpeta = carpeta_juego()
    if carpeta is None:
        messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Esta versión de YTLoader no trae el juego YTLBOT: Anticlickfix.", parent=parent)
        return
    try:
        if "puerto" not in _SERVIDOR_JUEGO:
            import functools
            import http.server

            class _Juego(http.server.SimpleHTTPRequestHandler):
                # en Windows el registro a veces dice que .js es texto y el navegador no lo ejecuta
                extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                                  ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
                                  ".html": "text/html", ".woff2": "font/woff2"}

                def _enviar(self, cuerpo: bytes, tipo: str) -> None:
                    self.send_response(200)
                    self.send_header("Content-Type", tipo)
                    self.send_header("Content-Length", str(len(cuerpo)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(cuerpo)

                def do_GET(self) -> None:
                    ruta = self.path.split("?")[0]
                    if ruta == "/progreso":
                        datos = dict(PROGRESO_JUEGO, fin=tr("Descarga terminada"),
                                     ayuda=tr("F11: salir de pantalla completa · Alt+F4: cerrar el juego"))
                        self._enviar(json.dumps(datos, ensure_ascii=False).encode("utf-8"),
                                     "application/json; charset=utf-8")
                    elif ruta in ("/", "/index.html"):
                        html = (carpeta / "index.html").read_text(encoding="utf-8")
                        i = html.lower().rfind("</body>")
                        html = html[:i] + _BARRA_JUEGO + html[i:] if i >= 0 else html + _BARRA_JUEGO
                        self._enviar(html.encode("utf-8"), "text/html; charset=utf-8")
                    else:
                        super().do_GET()

                def log_message(self, *args) -> None:
                    pass

            class _Servidor(http.server.ThreadingHTTPServer):
                daemon_threads = True

                def handle_error(self, request, client_address) -> None:
                    pass                 # el navegador corta conexiones al cerrar la pestaña: no es un error

            srv = _Servidor(("127.0.0.1", 0), functools.partial(_Juego, directory=str(carpeta)))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            _SERVIDOR_JUEGO.update(puerto=srv.server_address[1], srv=srv)
        _abrir_ventana_juego(f"http://127.0.0.1:{_SERVIDOR_JUEGO['puerto']}/index.html")
    except Exception as exc:
        messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo abrir el juego:\n{exc}", parent=parent)


class OfrecerJuego:
    """Aviso pequeño cuando la descarga va lenta: ¿juegas mientras esperas? La descarga sigue sola."""

    def __init__(self, app: "App") -> None:
        self.app = app
        w = self.win = tk.Toplevel(app.root)
        w.title("La descarga va lenta")
        w.transient(app.root)
        w.resizable(False, False)
        marco = ttk.Frame(w, padding=18)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="🐢 La descarga va lenta", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(marco, text="Puede tardar un rato. ¿Juegas a YTLBOT: Anticlickfix mientras esperas? La descarga "
                              "sigue sola y YTLoader te avisa cuando termine.",
                  wraplength=400, justify="left").pack(anchor="w", pady=(4, 10))
        self.no_mas = tk.BooleanVar(value=False)
        ttk.Checkbutton(marco, text="No volver a preguntar", variable=self.no_mas).pack(anchor="w")
        fila = ttk.Frame(marco)
        fila.pack(anchor="e", pady=(12, 0))
        ttk.Button(fila, text="🎮 Jugar", command=self._jugar).pack(side="left")
        ttk.Button(fila, text="Ahora no", command=self._cerrar).pack(side="left", padx=(6, 0))
        w.protocol("WM_DELETE_WINDOW", self._cerrar)
        w.update_idletasks()
        r = app.root
        w.geometry(f"+{r.winfo_rootx() + max(0, (r.winfo_width() - w.winfo_width()) // 2)}"
                   f"+{r.winfo_rooty() + max(0, (r.winfo_height() - w.winfo_height()) // 3)}")

    def _cerrar(self) -> None:
        if self.no_mas.get():
            self.app.settings["juego_lento"] = False
            self.app.save_settings()
        self.win.destroy()

    def _jugar(self) -> None:
        self._cerrar()
        abrir_juego(self.app.root)


# ── IA del compañero: Gemma 3 (Google) con llama.cpp, sin internet una vez descargada ──
# Dos cerebros a elegir: «rápido» (1B) y «listo» (4B: sabe y traduce mucho mejor; cabe en 8 GB de RAM). Se descarga
# solo el que se usa. La versión de llama.cpp va fijada para que no cambie sola.
IA_DIR = LA_VODEGA / "ia"
IA_MODELOS = {   # clave: (archivo, url, bytes, nombre, tamaño para mostrar)
    "rapido": ("gemma-3-1b-it-Q4_K_M.gguf",
               "https://huggingface.co/ggml-org/gemma-3-1b-it-GGUF/resolve/main/gemma-3-1b-it-Q4_K_M.gguf", 806058240,
               "Gemma 3 1B", "0,8"),
    "listo": ("gemma-3-4b-it-Q4_K_M.gguf",
              "https://huggingface.co/ggml-org/gemma-3-4b-it-GGUF/resolve/main/gemma-3-4b-it-Q4_K_M.gguf", 2489757856,
              "Gemma 3 4B", "2,5")}
LLAMA_VERSION = "b13435"
GEMMA_CONDICIONES = "https://ai.google.dev/gemma/terms"


def paquete_llama() -> str | None:
    """El llama.cpp precompilado que sirve en este equipo (no hay para Windows de 32 bits ni Mac Intel)."""
    import platform
    maquina = platform.machine().lower()
    arm = maquina in ("arm64", "aarch64")
    if ES_BENTANITAS and ES_DE_LOZ_GRANDOTEZ:
        return f"llama-{LLAMA_VERSION}-bin-win-cpu-{'arm64' if arm else 'x64'}.zip"
    if sys.platform == "darwin" and arm:
        return f"llama-{LLAMA_VERSION}-bin-macos-arm64.tar.gz"
    if sys.platform.startswith("linux") and maquina in ("x86_64", "amd64"):
        return f"llama-{LLAMA_VERSION}-bin-ubuntu-x64.tar.gz"
    return None


class CerebroIA:
    """Gemma 3 servida por llama-server en 127.0.0.1 (solo este equipo). Se arranca al primer uso y se
    cierra con YTLoader. Todo pasa dentro del PC: nada se envía a internet."""

    def __init__(self) -> None:
        self.proc = None
        self.puerto = 0
        self.lock = threading.Lock()
        self.cerebro = "listo"          # «rapido» | «listo» (lo pone la App según los ajustes)
        self._cargado = None            # el modelo con el que está arrancado llama-server

    @property
    def modelo(self) -> tuple:
        return IA_MODELOS.get(self.cerebro, IA_MODELOS["listo"])

    @staticmethod
    def servidor() -> Path | None:
        carpeta = IA_DIR / "llama"
        if carpeta.is_dir():
            for p in carpeta.rglob("llama-server*"):
                if p.is_file() and p.suffix.lower() in ("", ".exe"):
                    return p
        return None

    def descargado(self) -> bool:
        return (IA_DIR / self.modelo[0]).is_file() and self.servidor() is not None

    @staticmethod
    def _bajar(url: str, destino: Path, avance) -> None:
        tmp = destino.with_name(destino.name + ".descargando")
        req = urllib.request.Request(url, headers={"User-Agent": "YTLoader"})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            total, hecho, ultimo = int(r.headers.get("Content-Length") or 0), 0, 0.0
            while True:
                trozo = r.read(1 << 20)
                if not trozo:
                    break
                f.write(trozo)
                hecho += len(trozo)
                if total and time.time() - ultimo > .4:
                    ultimo = time.time()
                    avance(hecho / total)
        tmp.replace(destino)

    def descargar(self, avance) -> None:
        """avance(texto, fracción) se llama desde el hilo de descarga."""
        paquete = paquete_llama()
        if paquete is None:
            raise RuntimeError("La IA del compañero no está disponible para este equipo (hace falta Windows de "
                               "64 bits, Linux x64 o un Mac con Apple Silicon).")
        IA_DIR.mkdir(parents=True, exist_ok=True)
        if self.servidor() is None:
            archivo = IA_DIR / paquete
            self._bajar(f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_VERSION}/{paquete}",
                        archivo, lambda x: avance("llama.cpp", x))
            destino = IA_DIR / "llama"
            shutil.rmtree(destino, ignore_errors=True)
            if paquete.endswith(".zip"):
                with zipfile.ZipFile(archivo) as z:
                    z.extractall(destino)
            else:
                import tarfile
                with tarfile.open(archivo) as t:
                    t.extractall(destino, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(destino)
            archivo.unlink(missing_ok=True)
            srv = self.servidor()
            if srv is not None and not ES_BENTANITAS:
                srv.chmod(0o755)
        archivo, url, _bytes, nombre, _tam = self.modelo
        if not (IA_DIR / archivo).is_file():
            self._bajar(url, IA_DIR / archivo, lambda x: avance(nombre, x))

    def _arrancar(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            if self._cargado == self.modelo[0]:
                return
            self.cerrar()                  # cambiaste de cerebro: se arranca con el otro
        self._cargado = self.modelo[0]
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.puerto = s.getsockname()[1]
        srv = self.servidor()
        self.proc = subprocess.Popen(
            [str(srv), "-m", str(IA_DIR / self.modelo[0]), "--host", "127.0.0.1", "--port", str(self.puerto),
             "-c", "4096", "-t", str(max(1, (os.cpu_count() or 2) - 1))],
            cwd=str(srv.parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        limite = time.time() + 90
        while time.time() < limite:
            if self.proc.poll() is not None:
                raise RuntimeError("La IA no pudo arrancar.")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.puerto}/health", timeout=2) as r:
                    if r.status == 200:
                        return
            except Exception:
                pass
            time.sleep(.5)
        raise RuntimeError("La IA tardó demasiado en arrancar.")

    def preguntar(self, sistema: str, texto: str, max_tokens: int = 700, historial: list | None = None) -> str:
        """historial: mensajes anteriores [{"role": "user"|"assistant", "content": …}], para que recuerde."""
        with self.lock:
            self._arrancar()
            cuerpo = json.dumps({"messages": [{"role": "system", "content": sistema}, *(historial or []),
                                              {"role": "user", "content": texto}],
                                 "temperature": .2, "max_tokens": max_tokens}).encode("utf-8")
            req = urllib.request.Request(f"http://127.0.0.1:{self.puerto}/v1/chat/completions", data=cuerpo,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                datos = json.loads(r.read().decode("utf-8"))
            return datos["choices"][0]["message"]["content"].strip()

    def cerrar(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.terminate()
            except OSError:
                pass
        self.proc = None


def poner_funcion(marca: str, activa: bool) -> None:
    """Activa o desactiva una función con IA: es el mismo archivo que deja el instalador."""
    ruta = LA_KASITA / marca
    if activa:
        ruta.unlink(missing_ok=True)
    else:
        ruta.write_text("Desactivado desde YTLoader.", encoding="utf-8")


def tamano_carpetas(carpetas: list) -> int:
    return sum(p.stat().st_size for c in carpetas if c.is_dir() for p in c.rglob("*") if p.is_file())


def carpetas_whisper_instaladas() -> list[Path]:
    """Las que se pueden borrar (nunca deps/, que es del código fuente)."""
    return [c for c in (LA_KASITA / "whisper", LA_VODEGA / "whisper") if c.is_dir()]


# Versiones fijas y comprobadas con SHA-256; los modelos son los mismos que trae el instalador
WHISPER_VERSION = "b5907"
WHISPER_ZIP = {"x64": ("whisper-bin-x64.zip", "ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b"),
               "x86": ("whisper-bin-Win32.zip", "6758a64559eaf8a83e74b50040a234fb9a690c6e97190c1576216c90bbd8f7ec")}
WHISPER_MODELOS = {"ggml-base-q5_1.bin": "422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898",
                   "ggml-small-q5_1.bin": "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"}


def _comprobar_sha(ruta: Path, esperado: str) -> None:
    import hashlib
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            h.update(trozo)
    if h.hexdigest() != esperado:
        ruta.unlink(missing_ok=True)
        raise RuntimeError(f"La descarga de {ruta.name} llegó dañada; inténtalo otra vez.")


def instalar_whisper(avance) -> None:
    """Solo Windows. avance(texto, fracción) se llama desde el hilo de descarga."""
    destino = LA_VODEGA / "whisper"
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, sha in WHISPER_MODELOS.items():
        if not (destino / nombre).is_file():
            CerebroIA._bajar(f"https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{nombre}",
                             destino / nombre, lambda x, n=nombre: avance(n, x))
            _comprobar_sha(destino / nombre, sha)
    if not (destino / "whisper-cli.exe").is_file():
        zip_nombre, sha = WHISPER_ZIP["x64" if sys.maxsize > 2 ** 32 else "x86"]
        archivo = destino / zip_nombre
        CerebroIA._bajar(f"https://github.com/ggml-org/whisper.cpp/releases/download/{WHISPER_VERSION}/{zip_nombre}",
                         archivo, lambda x: avance("whisper.cpp", x))
        _comprobar_sha(archivo, sha)
        with zipfile.ZipFile(archivo) as z:
            # solo el programa y sus bibliotecas; whisper-cli.exe al final (si algo falla, no queda «instalado»)
            utiles = [n for n in z.namelist() if n.endswith(".dll") or Path(n).name == "whisper-cli.exe"]
            for n in sorted(utiles, key=lambda n: n.endswith(".exe")):
                (destino / Path(n).name).write_bytes(z.read(n))
        archivo.unlink(missing_ok=True)


EL_SAVELOTODO = CerebroIA()
import atexit                       # noqa: E402  (al cerrar YTLoader se cierra también la IA)
atexit.register(EL_SAVELOTODO.cerrar)


# ── Voz del compañero: las voces que ya trae Windows (sin internet, nada que descargar ni repartir) ──
# YTLBOT: voz masculina («Microsoft Raúl» en español), tono +25 % y velocidad +15 %, elegidos por el autor.
_VOZ_PS = r"""
$ErrorActionPreference = 'Stop'
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType=WindowsRuntime]
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, [Type]$t) { $k = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $k.Wait(-1) | Out-Null; $k.Result }
$S = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]
$voces = @($S::AllVoices | ? { $_.Language -like ($env:YTL_VOZ_IDIOMA + '*') })
$voz = @($voces | ? { $_.Gender.ToString() -eq $env:YTL_VOZ_GENERO } | Sort-Object { $_.DisplayName -notlike '*Raul*' })[0]
if (-not $voz) { $voz = $voces[0] }
if (-not $voz) { exit 3 }
$s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$s.Voice = $voz
$s.Options.AudioPitch = [double]$env:YTL_VOZ_TONO
$s.Options.SpeakingRate = [double]$env:YTL_VOZ_RAPIDEZ
$texto = [IO.File]::ReadAllText($env:YTL_VOZ_TXT, [Text.Encoding]::UTF8)
$st = Esperar ($s.SynthesizeTextToStreamAsync($texto)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
$r = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0))
$n = Esperar ($r.LoadAsync([uint32]$st.Size)) ([uint32])
$b = New-Object byte[] $n; $r.ReadBytes($b)
[IO.File]::WriteAllBytes($env:YTL_VOZ_WAV, $b)
"""


def voz_limpiar(texto: str) -> str:
    """Lo que de verdad se dice: sin emojis, marcas ni comillas «»."""
    texto = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u2060]", "", texto)
    return texto.replace("«", "").replace("»", "").strip()


def voz_grabada(texto: str, companero: str, idioma: str) -> Path | None:
    """Las frases fijas en español van grabadas con Kokoro (YTLBOT = Alex, YTLBETTY = Dora) en juego/voz/:
    suenan al momento. La clave es el texto ya limpio (la misma cuenta que hace herramientas/generar_voces.py)."""
    if idioma != "es":
        return None
    carpeta = carpeta_juego()
    if carpeta is None:
        return None
    import hashlib
    archivo = carpeta / "voz" / companero / (hashlib.sha1(voz_limpiar(texto).encode("utf-8")).hexdigest()[:16] + ".wav")
    return archivo if archivo.is_file() else None


class VozCompanero:
    """Lee en voz alta lo que dice el compañero. Las frases fijas suenan grabadas (Kokoro); lo demás, con las
    voces de Windows. Solo Windows; si no hay voz para el idioma, se queda callado."""
    VOCES = {"ytlbot": ("Male", 1.25, 1.15), "ytlbetty": ("Female", 1.25, 1.15)}   # género, tono, velocidad

    def __init__(self) -> None:
        self._turno = 0
        self._wav: Path | None = None       # el audio que suena (se borra al empezar el siguiente)
        self._sin_voz: set = set()          # idiomas para los que Windows no tiene voz: no se vuelve a intentar

    @staticmethod
    def disponible() -> bool:
        return ES_BENTANITAS

    def callar(self) -> None:
        self._turno += 1
        if ES_BENTANITAS:
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except (ImportError, RuntimeError):
                pass

    def decir(self, texto: str, companero: str, idioma: str) -> None:
        if not ES_BENTANITAS:
            return
        grabada = voz_grabada(texto, companero, idioma)
        texto = voz_limpiar(texto)            # sin emojis, marcas ni comillas raras: que lea solo las palabras
        if grabada is not None:
            self.callar()
            try:
                import winsound
                winsound.PlaySound(str(grabada), winsound.SND_FILENAME | winsound.SND_ASYNC)
            except (ImportError, RuntimeError):
                pass
            return
        if not texto or idioma in self._sin_voz:
            return
        self.callar()
        turno = self._turno
        genero, tono, rapidez = self.VOCES.get(companero, self.VOCES["ytlbot"])

        def hilo() -> None:
            carpeta = Path(tempfile.gettempdir())
            txt, wav = carpeta / f"ytl_voz_{turno}.txt", carpeta / f"ytl_voz_{turno}.wav"
            try:
                txt.write_text(texto, encoding="utf-8")
                env = dict(os.environ, YTL_VOZ_TXT=str(txt), YTL_VOZ_WAV=str(wav), YTL_VOZ_IDIOMA=idioma,
                           YTL_VOZ_GENERO=genero, YTL_VOZ_TONO=str(tono), YTL_VOZ_RAPIDEZ=str(rapidez))
                orden = base64.b64encode(_VOZ_PS.encode("utf-16-le")).decode("ascii")
                res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                      "-EncodedCommand", orden], env=env, capture_output=True, timeout=60,
                                     creationflags=NO_WINDOW)
                if res.returncode == 3:
                    self._sin_voz.add(idioma)
                if res.returncode == 0 and wav.is_file() and turno == self._turno:
                    import winsound            # asíncrono: así «callar» la corta a media frase
                    winsound.PlaySound(str(wav), winsound.SND_FILENAME | winsound.SND_ASYNC)
                    anterior, self._wav = self._wav, wav
                    if anterior is not None:
                        anterior.unlink(missing_ok=True)
                else:
                    wav.unlink(missing_ok=True)
            except Exception:
                write_crash_log(traceback.format_exc())
            finally:
                txt.unlink(missing_ok=True)
        threading.Thread(target=hilo, daemon=True).start()


EL_PERIKO = VozCompanero()


class Ayudante:
    """El compañero de descarga (YTLBOT o YTLBETTY) en una ventanita, al estilo de Clippy: comenta lo que pasa
    y, si le haces clic, te da un consejo. Las animaciones están grabadas del modelo 3D en una hoja de imágenes
    (juego/asistente_<compañero>.png): 12 por fila, 150×180 cada una, a 12 por segundo."""

    ANCHO, ALTO, COLS, FPS = 150, 180, 12, 12
    ANIMS = {"Reposo": (0, 48), "Saludar": (4, 29), "Bailar": (7, 24),   # fila de inicio y n.º de imágenes
             "Baile_Fortnite": (9, 29), "Kazotsky_Kick": (12, 17), "Robot": (14, 24), "Ola": (16, 24)}
    BAILES = (("Bailar", "🕺 Baile clásico"), ("Baile_Fortnite", "🎮 Baile gamer"), ("Kazotsky_Kick", "🦵 Kazotsky Kick"),
              ("Robot", "🤖 Robot"), ("Ola", "🙌 La ola"))
    # la hoja cool tiene las mismas filas y, debajo, tres animaciones propias
    ANIMS_COOL = {**ANIMS, "Transformar": (18, 36), "Galan": (21, 24), "Caminar": (23, 24)}
    BAILES_COOL = (("Galan", "😎 Paso de galán"), ("Caminar", "🚶 Caminata cool"))

    def __init__(self, app: "App") -> None:
        self.app = app
        self.win = None
        self.cuadros: dict[str, list] = {}
        self.anim, self.i, self.vueltas = "Reposo", 0, 0
        self._tic = self._calla = None
        self._tips = []
        self.formulario = None          # widgets dentro del globo (traductor)
        self.enlaces = None             # enlaces del globo; None = los de siempre
        self.cool = False          # en modo oscuro: lentes, cadena y mucha actitud
        self._ya_presumio = False       # la primera vez se presenta; después varía de frase

    def _enlaces_normales(self) -> list:
        hablar = [(tr("💬 Hablar"), self.hablar)] if KON_SEREBRITO else []
        return [(tr("💡 Consejo"), self.consejo), *hablar, (tr("Ocultar"), self.ocultar_por_usuario)]

    # ---- ventana
    def visible(self) -> bool:
        return self.win is not None and self.win.winfo_exists()

    ANCHO_TOTAL = 330          # el globo usa este ancho; el robot va abajo a la derecha
    CLAVE = "#ff00fe"          # color que Windows vuelve transparente: solo se ve el robot y el globo
    GLOBO, BORDE = "#ffffcc", "#000000"     # el amarillo clarito de los globos de Clippy

    def mostrar(self) -> None:
        if self.visible():
            return
        if not self._cargar():
            return
        app = self.app
        w = self.win = tk.Toplevel(app.root)
        w.withdraw()
        w.overrideredirect(True)               # sin ventana: solo el compañero y su globo
        w.transient(app.root)
        fondo = self.CLAVE
        try:
            if ES_BENTANITAS:
                w.attributes("-transparentcolor", self.CLAVE)
            elif sys.platform == "darwin":
                w.attributes("-transparent", True)
                fondo = "systemTransparent"
                w.config(bg=fondo)
            else:
                raise tk.TclError
        except tk.TclError:                    # Linux: sin transparencia, con el color del tema
            fondo = ttk.Style(w).lookup("TFrame", "background") or "#f0f0f0"
        self.lienzo = tk.Canvas(w, width=self.ANCHO_TOTAL, height=self.ALTO, highlightthickness=0, bd=0, bg=fondo)
        self.lienzo.pack(fill="both", expand=True)
        self.img = self.lienzo.create_image(self.ANCHO_TOTAL - self.ANCHO, 0, anchor="nw", tags=("bot",))
        self.lienzo.tag_bind("bot", "<Enter>", lambda _e: self.lienzo.config(cursor="hand2"))
        self.lienzo.tag_bind("bot", "<Leave>", lambda _e: self.lienzo.config(cursor=""))
        # arrastrar para moverlo; un clic sin arrastrar = un consejo
        self.lienzo.tag_bind("bot", "<ButtonPress-1>", self._agarrar)
        self.lienzo.tag_bind("bot", "<B1-Motion>", self._arrastrar)
        self.lienzo.tag_bind("bot", "<ButtonRelease-1>", self._soltar)
        # clic derecho: el menú (hablar, consejo, bailes…); en Mac el botón derecho es el 2
        self.lienzo.tag_bind("bot", "<Button-2>" if sys.platform == "darwin" else "<Button-3>", self._menu)
        self.texto_globo = ""
        r = app.root          # abajo a la derecha de YTLoader, sin salirse de la pantalla ni tapar la barra de tareas
        r.update_idletasks()
        self.der = min(r.winfo_rootx() + r.winfo_width() - 24, w.winfo_screenwidth() - 10)
        self.abajo = min(r.winfo_rooty() + r.winfo_height() - 50, w.winfo_screenheight() - 60)
        self._dibujar()
        if r.state() in ("normal", "zoomed") or self._frente():      # «zoomed» = YTLoader maximizado
            w.deiconify()
        # En Windows una ventana sin marco queda detrás de YTLoader: va «siempre encima» solo mientras se usa
        # YTLoader; si pasas a otro programa, deja de estarlo para no taparlo.
        w.attributes("-topmost", True)
        if not getattr(self, "_atado", False):     # se esconde y vuelve con la ventana de YTLoader
            self._atado = True
            r.bind("<Unmap>", lambda e: e.widget is r and self.visible() and not self._frente()
                   and self.win.withdraw(), add="+")
            r.bind("<Map>", lambda e: e.widget is r and self.visible() and self.win.deiconify(), add="+")
            r.bind("<FocusIn>", lambda e: self._encima(True), add="+")
            r.bind("<FocusOut>", lambda e: r.after(200, self._revisar_foco), add="+")
        self._animar()

    def _encima(self, si: bool) -> None:
        if self.visible():
            try:
                self.win.attributes("-topmost", si)
            except tk.TclError:
                pass

    def _revisar_foco(self) -> None:
        """Si el foco se fue a otro programa (no a otra ventana de YTLoader), deja de estar encima."""
        try:
            fuera = self.app.root.focus_displayof() is None
        except (tk.TclError, KeyError):
            fuera = True
        if fuera and not getattr(self, "_escribiendo", False) and not self._frente():
            self._encima(False)

    def _frente(self) -> bool:
        """«📌 Siempre al frente»: encima de todos los programas, también con YTLoader minimizado."""
        v = getattr(self.app, "frente_var", None)
        return bool(v.get()) if v is not None else False

    def aplicar_frente(self) -> None:
        if not self.visible():
            return
        if self._frente():
            self.win.deiconify()
            self._encima(True)
        else:
            self._revisar_foco()
            if self.app.root.state() not in ("normal", "zoomed"):
                self.win.withdraw()

    def _dibujar(self) -> None:
        """Redibuja el globo (si hay mensaje) encima del compañero y ajusta el tamaño de la ventana."""
        c, W = self.lienzo, self.ANCHO_TOTAL
        c.delete("globo")
        alto_globo = 0
        if self.texto_globo:
            nombre = self._nombre()
            t = c.create_text(18, 14, anchor="nw", width=W - 40, text=self.texto_globo, fill="#000000",
                              font=("Segoe UI", 10), tags=("globo", "txt"))
            c.create_text(18, 0, anchor="nw", text=nombre, fill="#555555", font=("Segoe UI", 8, "bold"),
                          tags=("globo", "nom"))
            x0, y0, x1, y1 = c.bbox(t)
            fila = y1 + 10
            if self.formulario is not None:          # p. ej. el del traductor: va dentro del globo
                self.formulario.update_idletasks()
                c.create_window(16, fila, anchor="nw", window=self.formulario, tags=("globo", "form"))
                fila += self.formulario.winfo_reqheight() + 8
            bx, ultimo = 18, None
            for n, (texto, accion) in enumerate(self.enlaces if self.enlaces is not None else self._enlaces_normales()):
                ultimo = c.create_text(bx, fila, anchor="nw", text=texto, fill="#0645ad",
                                       font=("Segoe UI", 9, "underline"), tags=("globo", "enl", f"enl{n}"))
                c.tag_bind(f"enl{n}", "<Button-1>", lambda _e, a=accion: a())
                c.tag_bind(f"enl{n}", "<Enter>", lambda _e: c.config(cursor="hand2"))
                c.tag_bind(f"enl{n}", "<Leave>", lambda _e: c.config(cursor=""))
                bx = c.bbox(ultimo)[2] + 14
            alto_globo = (c.bbox(ultimo)[3] if ultimo is not None else fila - 10) + 18
        H = (alto_globo + 16 if alto_globo else 0) + self.ALTO
        if alto_globo:                           # globo redondeado con su piquito hacia el compañero
            r_, x0, y0, x1, y1 = 12, 6, 4, W - 6, alto_globo
            puntos = [x0 + r_, y0, x1 - r_, y0, x1, y0, x1, y0 + r_, x1, y1 - r_, x1, y1, x1 - r_, y1,
                      W - 60, y1, W - 78, y1 + 16, W - 92, y1, x0 + r_, y1, x0, y1, x0, y1 - r_, x0, y0 + r_, x0, y0]
            fondo_globo = c.create_polygon(puntos, smooth=True, splinesteps=12, fill=self.GLOBO,
                                           outline=self.BORDE, width=1, tags=("globo",))
            c.tag_lower(fondo_globo)
            for tag in ("nom", "txt", "form", "enl"):
                c.move(tag, 0, 8)
        c.coords(self.img, W - self.ANCHO, H - self.ALTO)
        c.config(height=H)
        self.win.geometry(f"{W}x{H}+{self.der - W}+{self.abajo - H}")

    def _agarrar(self, e) -> None:
        self._origen = (e.x_root, e.y_root, self.der, self.abajo)
        self._movido = False

    def _arrastrar(self, e) -> None:
        x0, y0, der, abajo = self._origen
        if abs(e.x_root - x0) + abs(e.y_root - y0) > 4:
            self._movido = True
        if self._movido:
            self.der, self.abajo = der + e.x_root - x0, abajo + e.y_root - y0
            W, H = self.ANCHO_TOTAL, int(self.lienzo.cget("height"))
            self.win.geometry(f"+{self.der - W}+{self.abajo - H}")

    def _soltar(self, _e) -> None:
        if not getattr(self, "_movido", False):      # clic izquierdo sin arrastrar: un consejo
            self.consejo()

    def _menu(self, e) -> None:
        """Clic izquierdo en el compañero: hablar, consejo, bailes, siempre al frente, ocultar."""
        m = tk.Menu(self.win, tearoff=0)
        if KON_SEREBRITO:
            m.add_command(label=tr("💬 Hablar"), command=self.hablar)
        m.add_command(label=tr("💡 Consejo"), command=self.consejo)
        bailes = tk.Menu(m, tearoff=0)
        for anim, nombre in self.BAILES + (self.BAILES_COOL if self.cool else ()):
            bailes.add_command(label=tr(nombre), command=lambda a=anim: self.bailar(a))
        m.add_cascade(label=tr("💃 Bailar"), menu=bailes)
        m.add_separator()
        if hasattr(self.app, "frente_var"):
            m.add_checkbutton(label=tr("📌 Siempre al frente"), variable=self.app.frente_var,
                              command=self.app._set_frente)
        m.add_command(label=tr("Ocultar"), command=self.ocultar_por_usuario)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def bailar(self, anim: str) -> None:
        if anim in self._anims() and self.visible():
            self.anim, self.i, self.vueltas = anim, 0, 3

    def ocultar(self) -> None:
        if self._tic:
            self.app.root.after_cancel(self._tic)
            self._tic = None
        if self.visible():
            self.win.destroy()
        self.win = None

    def ocultar_por_usuario(self) -> None:
        self.app.ayudante_var.set(False)
        self.app._set_ayudante()

    def cambiar_companero(self) -> None:
        """Al elegir otro compañero en Ver: carga sus animaciones y saluda."""
        self.cuadros = {}
        if self.visible():
            self._cargar()
            self.decir(tr("¡Hola! Ahora te acompaño yo."), "Saludar")

    # ---- modo cool (con el modo oscuro)
    def _anims(self) -> dict:
        return self.ANIMS_COOL if self.cool else self.ANIMS

    def _nombre(self) -> str:
        yo = self.app.companero_var.get()
        return tr(LOS_CONPADRES_FASHEROS[yo]["nombre"]) if self.cool else LOS_CONPADRES[yo][0]

    def _hoja(self) -> Path | None:
        """La hoja de imágenes que toca: la de siempre o, en modo oscuro, la cool (si está)."""
        carpeta, yo = carpeta_juego(), self.app.companero_var.get()
        oscura = carpeta / f"asistente_{yo}_cool.png" if carpeta else None
        self.cool = oscura is not None and self.app.theme.mode == "dark" and oscura.is_file()
        if self.cool:
            return oscura
        return carpeta / f"asistente_{yo}.png" if carpeta else None

    def al_cambiar_tema(self) -> None:
        """Al entrar en modo oscuro se transforma y presume; al salir, se le pasa y se disculpa."""
        if not self.visible():
            self.cuadros = {}                  # al volver a mostrarlo se carga la hoja que toque
            return
        antes, cuadros = self.cool, self.cuadros
        self._hoja()
        if self.cool == antes:
            return
        self.cuadros = {}
        if not self._cargar():
            self.cuadros, self.cool = cuadros, antes      # algo falló: se queda como estaba
            return
        anim = "Transformar" if self.cool else "Saludar"
        if self.formulario is not None or self._en_marcha():   # no pisar lo que se está escribiendo o pensando
            self.anim, self.i, self.vueltas = anim, 0, 1
            self._dibujar()
            return
        frases = LOS_CONPADRES_FASHEROS[self.app.companero_var.get()]
        if not self.cool:
            texto = frases["sale"]
        elif self._ya_presumio:
            texto = random.choice(frases["entra"][1:])
        else:
            texto, self._ya_presumio = frases["entra"][0], True
        self.decir(tr(texto), anim)

    def _cargar(self) -> bool:
        if self.cuadros:
            return True
        hoja = self._hoja()
        if not PIL_OK or hoja is None or not hoja.is_file():
            return False
        try:
            from PIL import Image, ImageTk
            todo = Image.open(hoja).convert("RGBA")
            if sys.platform != "darwin":       # con color transparente, los bordes a medias se verían rosados
                todo.putalpha(todo.getchannel("A").point(lambda a: 255 if a > 110 else 0))
            for nombre, (fila, n) in self._anims().items():
                self.cuadros[nombre] = [ImageTk.PhotoImage(todo.crop(
                    ((k % self.COLS) * self.ANCHO, (fila + k // self.COLS) * self.ALTO,
                     (k % self.COLS + 1) * self.ANCHO, (fila + k // self.COLS + 1) * self.ALTO)), master=self.app.root)
                    for k in range(n)]
            return True
        except Exception:
            write_crash_log(traceback.format_exc())
            self.cuadros = {}
            return False

    # ---- animación
    def _animar(self) -> None:
        if not self.visible():
            return
        cuadros = self.cuadros.get(self.anim) or self.cuadros["Reposo"]
        self.lienzo.itemconfigure(self.img, image=cuadros[self.i % len(cuadros)])
        self.i += 1
        if self.i >= len(cuadros):
            self.i = 0
            self.vueltas -= 1
            if self.anim == "Transformar":           # ya con los lentes puestos, presume un poco
                self.anim, self.vueltas = "Galan", 2
            elif self.anim != "Reposo" and self.vueltas <= 0:
                self.anim = "Reposo"
        self._tic = self.app.root.after(1000 // self.FPS, self._animar)

    def decir(self, texto: str, anim: str = "Reposo", vueltas: int = 1, segundos: int = 20,
              enlaces: list | None = None, formulario=None, fijo: bool = False, voz: bool = True) -> None:
        """Pone un mensaje en el globo (ya traducido) y hace una animación. Al rato el globo se va
        (salvo «fijo»: preguntas, descargas, el traductor…). Con la voz activada, además lo dice."""
        if not self.visible():
            return
        if voz and getattr(self.app, "voz_var", None) is not None and self.app.voz_var.get():
            EL_PERIKO.decir(texto, self._yo(), IDIOMA["codigo"])
        if self.formulario is not None and self.formulario is not formulario:
            self.formulario.destroy()
        self.formulario, self.enlaces = formulario, enlaces
        self._escribiendo = formulario is not None
        self.texto_globo = texto
        self._dibujar()
        if anim in self._anims():
            self.anim, self.i, self.vueltas = anim, 0, vueltas
        if self._calla:
            self.app.root.after_cancel(self._calla)
            self._calla = None
        if not fijo:
            self._calla = self.app.root.after(segundos * 1000, self._en_reposo)

    def _en_reposo(self) -> None:
        """Como Clippy: el globo se va cuando ya no hay nada que decir."""
        self._calla = None
        if self.visible():
            self.cerrar_globo()

    def cerrar_globo(self) -> None:
        EL_PERIKO.callar()
        if self.formulario is not None:
            self.formulario.destroy()
        self.formulario, self.enlaces, self._escribiendo = None, None, False
        self.texto_globo = ""
        self._dibujar()

    # ---- hablar con el compañero (Gemma 3, sin internet). Gemma piensa mejor en inglés, así que un
    # traductor sin internet (Argos, el mismo de los subtítulos) hace de intérprete: tu idioma → inglés → Gemma
    # → inglés → tu idioma. Si el traductor no está o falla, Gemma contesta directamente en tu idioma.
    PERSONALIDAD = {
        "ytlbot": "You are YTLBOT, the robot mascot of YTLoader. You are calm, tidy and protective, and you love videos.",
        "ytlbetty": "You are YTLBETTY, the robot mascot of YTLoader. You are cheerful and restless, you always wear "
                    "headphones and you love music."}
    SOBRE_YTLOADER = (
        "YTLoader is a free desktop app that downloads videos and music from YouTube and many other sites. "
        "How to use it: copy a link, paste it in YTLoader, choose Video or Music and press Download. "
        "It can also make subtitles with AI. If downloads fail, updating yt-dlp from YTLoader usually fixes it. "
        "Only download content you have the right to download.")

    def _en_marcha(self) -> bool:
        return getattr(self, "_trabajando", False)

    def hablar(self) -> None:
        if not KON_SEREBRITO or self._en_marcha():
            return
        if paquete_llama() is None:
            self.decir(tr("Lo siento: hablar con la IA no funciona en este equipo (hace falta Windows de 64 bits, "
                          "Linux x64 o un Mac con Apple Silicon)."))
            return
        if not EL_SAVELOTODO.descargado():
            _a, _u, _b, nombre, tam = EL_SAVELOTODO.modelo
            if IDIOMA["codigo"] in ("en", "ja", "ko", "zh", "id"):
                tam = tam.replace(",", ".")
            self.decir(tr("Para hablar contigo necesito mi cerebro: la IA {0} de Google (unos {1} GB, se descarga "
                          "una sola vez). Después funciono sin internet y nada sale de tu PC. ¿La descargo?")
                       .format(nombre, tam),
                       enlaces=[(tr("✔ Descargar"), self._descargar_ia),
                                (tr("Condiciones de Gemma"), lambda: webbrowser.open(GEMMA_CONDICIONES)),
                                (tr("Ahora no"), self.cerrar_globo)], fijo=True)
            return
        f = tk.Frame(self.lienzo, bg=self.GLOBO)
        caja = tk.Text(f, width=36, height=3, wrap="word", font=("Segoe UI", 10), relief="solid", bd=1)
        caja.pack(fill="x")
        caja.bind("<Button-1>", lambda _e: self._activar(caja))
        enviar =lambda: self._hablar_ya(caja.get("1.0", "end").strip())        # noqa: E731
        caja.bind("<Return>", lambda _e: (enviar(), "break")[1])               # Mayús+Intro = salto de línea
        ttk.Button(f, text=tr("Enviar"), command=enviar).pack(anchor="e", pady=(6, 0))
        enlaces = [(tr("Cerrar"), self.cerrar_globo)]
        if self._memoria().get(self._yo()):
            enlaces.append((tr("🧹 Olvidar lo hablado"), self.olvidar))
        self.decir(tr("¿Qué me quieres decir?"), "Saludar", formulario=f, enlaces=enlaces, fijo=True)
        self._activar(caja)

    def _activar(self, caja) -> None:
        """Para escribir, el globo tiene que ser la ventana activa. En Windows una ventana sin marco no se
        activa al hacer clic: las teclas se iban a otra ventana. Se activa a mano."""
        # Si el globo (sin marco) queda como ventana activa, Tk pierde las teclas. Lo que sí funciona: activar la
        # ventana principal de YTLoader (el clic nos da permiso) y dejar el foco de Tk en la caja del globo.
        try:
            if ES_BENTANITAS:
                import ctypes
                ctypes.windll.user32.SetForegroundWindow(int(self.app.root.wm_frame(), 16))
            else:
                self.win.focus_force()
            caja.focus_set()
            # al activarse, YTLoader devuelve el foco a su último campo: se vuelve a poner en la caja
            self.app.root.after(120, lambda: caja.winfo_exists() and caja.focus_set())
        except (tk.TclError, OSError, ValueError):
            pass

    def _descargar_ia(self) -> None:
        self._trabajando = True
        self.decir(tr("Descargando mi cerebro…"), enlaces=[], fijo=True)

        def avance(que: str, x: float) -> None:
            self.app.root.after(0, lambda: self.visible() and self.decir(
                tr("Descargando mi cerebro…") + f"\n{que}: {x * 100:.0f} %", enlaces=[], fijo=True, voz=False))

        def hilo() -> None:
            try:
                EL_SAVELOTODO.descargar(avance)
                self.app.root.after(0, lambda: (setattr(self, "_trabajando", False), self.decir(
                    tr("¡Listo, ya tengo cerebro! Ahora puedo hablar contigo sin internet."), "Bailar", vueltas=2,
                    enlaces=[(tr("💬 Hablar"), self.hablar), (tr("Cerrar"), self.cerrar_globo)], fijo=True)))
            except Exception as exc:
                write_crash_log(traceback.format_exc())
                msg = str(exc)
                self.app.root.after(0, lambda: (setattr(self, "_trabajando", False), self.decir(
                    tr("No pude descargar la IA:") + f"\n{msg}",
                    enlaces=[(tr("Reintentar"), self._descargar_ia), (tr("Cerrar"), self.cerrar_globo)], fijo=True)))
        threading.Thread(target=hilo, daemon=True).start()

    def _interprete(self, texto: str, origen: str, destino: str) -> str | None:
        """Traduce con Argos (sin internet; baja el idioma la primera vez). None si no se puede."""
        if origen == destino:
            return texto
        try:
            if getattr(self, "_argos", None) is None:
                self._argos = TraductorIA(lambda *_a: self.app.root.after(0, lambda: self.visible() and self.decir(
                    tr("Descargando el traductor de tu idioma (solo la primera vez)…"), enlaces=[], fijo=True)))
            frases = [l for l in texto.splitlines()]
            return "\n".join(self._argos.traducir(frases, origen, destino, lambda: False)).strip()
        except Exception:
            write_crash_log(traceback.format_exc())
            return None

    # «ponme la de Todos sabemos amar de José José» → se busca en YouTube y se añade a la bandeja.
    # Va con reglas y no con Gemma: el modelo pequeño cambia los títulos y confunde preguntas con pedidos.
    _PEDIDO = re.compile(
        r"^\s*(?:(?:oye|hey|porfa|por favor|please|ytlbot|ytlbetty)[\s,]+)*"
        r"(?:p[oó]n(?:me|lo|la|le)?|descarga(?:me|r)?|desc[aá]rga(?:me|lo|la)|baja(?:me|r)?|b[aá]ja(?:me|lo|la)|"
        r"agrega(?:me)?|a[nñ]ade(?:me)?|quiero|busca(?:me)?|reproduce|toca|play|download|add|get me|put on|"
        r"i want|baixa(?:r)?|baixe|coloca|t[ée]l[ée]charge|mets|scarica|metti|lade)\b[\s,:]*(.+)$", re.I)
    # «la canción de…», «el video de…», «la de…»: se quita; el título se queda como lo escribiste
    _RELLENO = re.compile(
        r"^(?:(?:(?:me|el|la|los|las|un|una|the|a|o|le|il|lo)\s+)?(?:canci[oó]n|tema|m[uú]sica|song|music|v[ií]deo|"
        r"clip|chanson|canzone|lied)\s+(?:(?:de|del|of|called|llamad[oa]|que se llama)\s+)?|(?:la|el|lo)\s+de\s+)",
        re.I)
    _SOLO_CON_NOMBRE = re.compile(r"^\W*(?:quiero|i want|busca(?:me)?)\b", re.I)   # «quiero saber…» no es un pedido

    def _pedido_descarga(self, texto: str) -> tuple[str, str] | None:
        """(«musica»|«video», búsqueda) si el texto pide poner una canción o un video."""
        texto = texto.strip()
        m = self._PEDIDO.match(texto)
        if not m or "?" in texto or "¿" in texto:
            return None
        resto = m.group(1).strip()
        busqueda = self._RELLENO.sub("", resto, count=1)
        if busqueda == resto and self._SOLO_CON_NOMBRE.match(texto):
            return None
        busqueda = re.sub(r"[\s,.!¡]*(?:por favor|porfa|please)?[\s.!]*$", "", busqueda, flags=re.I).strip(" «»\"'")
        if len(busqueda) < 2:
            return None
        tipo = "video" if re.search(r"\b(v[ií]deos?|clips?|pel[ií]culas?|movies?|films?)\b", texto, re.I) else "musica"
        return tipo, busqueda

    def _buscar_y_poner(self, tipo: str, busqueda: str) -> None:
        self._trabajando = True
        self.decir(tr("Buscando «{0}» en YouTube…").format(busqueda) + SIN_TRADUCIR, enlaces=[], fijo=True)

        def hilo() -> None:
            linea = self._buscar_youtube(busqueda)
            self.app.root.after(0, lambda: self._poner(tipo, busqueda, linea))
        threading.Thread(target=hilo, daemon=True).start()

    @staticmethod
    def _buscar_varios(busqueda: str, cuantos: int) -> list[tuple[str, str, float]]:
        """Resultados de YouTube: [(id, título, duración en s o 0)]."""
        try:
            res = subprocess.run([str(EL_CHALAM), "--no-warnings", "--flat-playlist", "--socket-timeout", "20",
                                  "--encoding", "utf-8", *YOUTUBE_ARGS, *js_runtime_args(), *cookie_args(),
                                  "--print", "%(id)s\t%(title)s\t%(duration)s", f"ytsearch{cuantos}:{busqueda}"],
                                 capture_output=True, stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                                 errors="replace", timeout=90, cwd=str(LA_KASITA), creationflags=NO_WINDOW,
                                 env=dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8"))
        except (OSError, subprocess.SubprocessError):
            write_crash_log(traceback.format_exc())
            return []
        salida = []
        for l in res.stdout.splitlines():
            partes = l.split("\t")
            if len(partes) == 3 and partes[0]:
                try:
                    dur = float(partes[2])
                except ValueError:
                    dur = 0.0
                salida.append((partes[0], partes[1], dur))
        return salida

    def _buscar_youtube(self, busqueda: str) -> str:
        """«id<TAB>título» del primer resultado de YouTube, o "" si no hay."""
        r = self._buscar_varios(busqueda, 1)
        return f"{r[0][0]}\t{r[0][1]}" if r else ""

    # ---- «ármame una playlist de música cristiana con Danny Berríos, Marcos Witt…»: Gemma elige las canciones,
    # yt-dlp las busca en YouTube y van todas a Música (sin descargar hasta que pulses «Descargar»).
    _PLAYLIST = re.compile(r"\b(play\s?lists?|lista\s+de\s+(?:reproducci[oó]n|canciones|m[uú]sica)|mix|"
                           r"recopilaci[oó]n|mixtape)\b", re.I)

    def _es_playlist(self, texto: str) -> bool:
        return bool(self._PLAYLIST.search(texto)) and not texto.strip().startswith(("¿", "?")) \
            and not texto.rstrip().endswith("?")

    def _armar_playlist(self, texto: str) -> None:
        self._trabajando = True
        num = re.search(r"\b(\d{1,2})\b", texto)
        n = max(3, min(25, int(num.group(1)))) if num else 10
        self.decir(tr("Armando tu playlist…"), enlaces=[], fijo=True)
        yo, otra = self._yo(), [(tr("💬 Hablar"), self.hablar), (tr("Cerrar"), self.cerrar_globo)]

        def hilo() -> None:
            try:
                # Gemma solo saca del pedido el género y los artistas (si elige canciones, las inventa);
                # las canciones las pone YouTube. El pedido va sin traducir: así los nombres no se estropean.
                sistema = ("Read the user's playlist request and reply with exactly two lines:\n"
                           "GENRE: <the music genre or style the user wants, in the user's language>\n"
                           "ARTISTS: <the artists the user names, separated by commas, or NONE>\n"
                           "Copy the artist names exactly as the user wrote them. Do not add artists.")
                res = EL_SAVELOTODO.preguntar(sistema, texto, 120)
                genero = (re.search(r"GENRE:\s*(.+)", res, re.I) or [None, ""])[1].strip(" .\"")
                nombres = (re.search(r"ARTISTS:\s*(.+)", res, re.I) or [None, ""])[1]
                artistas = [a.strip(" .\"") for a in re.split(r",|\by\b|\band\b|\betc\b", nombres)
                            if a.strip(" .\"") and a.strip(" .\"").upper() != "NONE"
                            and a.strip(" .\"").lower() in texto.lower()][:8]      # solo los que de verdad nombraste
                if artistas:
                    # solo el artista (con el género salen sobre todo mixes de una hora); de sobra, que se filtran
                    busquedas = [(a, min(25, 3 * -(-n // len(artistas)) + 4)) for a in artistas]
                else:
                    busquedas = [(genero or texto, min(40, 3 * n))]
                self.app.root.after(0, lambda: self.decir(
                    tr("Buscando las canciones en YouTube…"), enlaces=[], fijo=True))
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(4) as ex:
                    grupos = list(ex.map(lambda b: self._buscar_varios(*b), busquedas))
                # se reparten por turnos (una de cada artista) y fuera los mixes y en vivo de horas
                grupos = [[r for r in g if 60 <= r[2] <= 600 or r[2] == 0] for g in grupos]
                encontradas, vistos = [], set()
                while len(encontradas) < n and any(grupos):
                    for g in grupos:
                        while g:
                            vid, titulo, _d = g.pop(0)
                            if vid not in vistos:
                                vistos.add(vid)
                                encontradas.append((vid, titulo))
                                break
                        if len(encontradas) >= n:
                            break
                self.app.root.after(0, lambda: self._poner_playlist(yo, texto, encontradas, otra))
            except Exception:
                write_crash_log(traceback.format_exc())
                self.app.root.after(0, lambda: (setattr(self, "_trabajando", False), self.decir(
                    tr("No pude armar la playlist. ¿Me lo pides de otra forma?"), enlaces=otra, fijo=True)))
        threading.Thread(target=hilo, daemon=True).start()

    def _poner_playlist(self, yo: str, pedido: str, encontradas: list, otra: list) -> None:
        self._trabajando = False
        nuevas = [(v, t) for v, t in encontradas if not self.app.has_job("music", f"https://www.youtube.com/watch?v={v}")]
        if not nuevas:
            self.decir(tr("No pude armar la playlist. ¿Me lo pides de otra forma?"), enlaces=otra, fijo=True)
            return
        tab = self.app.tabs["music"]
        tab.url_var.set(" ".join(f"https://www.youtube.com/watch?v={v}" for v, _t in nuevas))
        tab.add_links()
        try:
            self.app.notebook.select(0)
        except tk.TclError:
            pass
        if getattr(self.app, "_agregados_tic", None):        # el aviso general «¡Anotado!…» sobra
            self.app.root.after_cancel(self.app._agregados_tic)
            self.app._agregados_tic, self.app._agregados = None, 0
        lista = "\n".join("• " + t for _v, t in nuevas[:5]) + ("\n…" if len(nuevas) > 5 else "")
        self._recordar(yo, f"Make me a playlist: {pedido}",
                       "Done! I added these songs to the Music list: " + "; ".join(t for _v, t in nuevas))
        self.decir(tr("¡Listo! Te armé una playlist de {0} canciones en Música:").format(len(nuevas)) + "\n"
                   + lista + SIN_TRADUCIR, "Bailar", vueltas=2, enlaces=otra, fijo=True)

    def _poner(self, tipo: str, busqueda: str, linea: str) -> None:
        self._trabajando = False
        otra = [(tr("💬 Hablar"), self.hablar), (tr("Cerrar"), self.cerrar_globo)]
        if not linea:
            self.decir(tr("No encontré «{0}». ¿Lo escribes de otra forma?").format(busqueda) + SIN_TRADUCIR,
                       enlaces=otra, fijo=True)
            return
        vid, titulo = linea.split("\t", 1)
        self.app.agregar_desde_fuera(f"https://www.youtube.com/watch?v={vid}", tipo, titulo)
        if getattr(self.app, "_agregados_tic", None):        # el aviso general «¡Anotado!…» sobra: ya lo digo yo
            self.app.root.after_cancel(self.app._agregados_tic)
            self.app._agregados_tic, self.app._agregados = None, 0
        lista = tr("Música") if tipo == "musica" else tr("Video")
        self._recordar(self._yo(), f"Please add this to my downloads: {busqueda}",
                       f"Done! I added \"{titulo}\" to the {'Music' if tipo == 'musica' else 'Video'} list.")
        self.decir(tr("¡Hecho! Puse «{0}» en {1}. Pulsa «Descargar» cuando quieras.").format(titulo, lista)
                   + SIN_TRADUCIR, "Bailar", enlaces=otra, fijo=True)

    # ---- memoria: lo hablado se guarda en tu PC (ia/memoria.json), cada compañero con la suya
    MEMORIA = IA_DIR / "memoria.json"
    MEMORIA_MAX = 16                    # mensajes que se le recuerdan a Gemma (8 idas y vueltas)

    def _memoria(self) -> dict:
        if getattr(self, "_mem", None) is None:
            try:
                self._mem = json.loads(self.MEMORIA.read_text(encoding="utf-8"))
                if not isinstance(self._mem, dict):
                    raise ValueError
            except (OSError, ValueError):
                self._mem = {}
        return self._mem

    def _yo(self) -> str:
        return self.app.companero_var.get() if hasattr(self.app, "companero_var") else "ytlbot"

    def _recordar(self, yo: str, usuario: str, respuesta: str) -> None:
        """Se llama desde el hilo de la IA o desde Tk; guarda el par y recorta lo viejo."""
        mem = self._memoria()
        lista = [m for m in mem.get(yo, []) if isinstance(m, dict) and m.get("role") in ("user", "assistant")]
        lista += [{"role": "user", "content": usuario[:600]}, {"role": "assistant", "content": respuesta[:600]}]
        mem[yo] = lista[-self.MEMORIA_MAX:]
        try:
            IA_DIR.mkdir(parents=True, exist_ok=True)
            tmp = self.MEMORIA.with_suffix(".tmp")
            tmp.write_text(json.dumps(mem, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.MEMORIA)
        except OSError:
            pass

    def olvidar(self) -> None:
        self._memoria().pop(self._yo(), None)
        try:
            self.MEMORIA.write_text(json.dumps(self._memoria(), ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
        self.decir(tr("Listo, ya olvidé todo lo que hablamos."), enlaces=[(tr("💬 Hablar"), self.hablar),
                                                                          (tr("Cerrar"), self.cerrar_globo)], fijo=True)

    def _hablar_ya(self, texto: str) -> None:
        if not texto or self._en_marcha():
            return
        texto = texto[:1500]
        if self._es_playlist(texto):
            self._armar_playlist(texto)
            return
        pedido = self._pedido_descarga(texto)
        if pedido:
            self._buscar_y_poner(*pedido)
            return
        self._trabajando = True
        self.decir(tr("Pensando… (la primera vez tardo un poco en despertar)"), enlaces=[], fijo=True)
        yo = self._yo()
        idioma = IDIOMA["codigo"]

        def hilo() -> None:
            try:
                sistema = (self.PERSONALIDAD.get(yo, self.PERSONALIDAD["ytlbot"]) + " " + self.SOBRE_YTLOADER +
                           " Answer in 1 to 3 short, friendly sentences. If you don't know something, say so. "
                           "Remember what the user told you earlier in this conversation.")
                historial = list(self._memoria().get(yo, []))
                en_ingles = self._interprete(texto, idioma, "en")
                if en_ingles is None:                      # sin intérprete: que Gemma conteste en tu idioma
                    nombre = IDIOMAS_UI.get(idioma, "English")
                    res = EL_SAVELOTODO.preguntar(sistema + f" Always answer in the user's language ({nombre}).", texto,
                                            250, historial)
                    self._recordar(yo, texto, res)
                else:
                    res = EL_SAVELOTODO.preguntar(sistema + " Always answer in English. Do not use emojis.", en_ingles,
                                            250, historial)
                    res = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", res).strip()  # el
                    self._recordar(yo, en_ingles, res)                   # se recuerda en inglés, como lo piensa
                    res = self._interprete(res, "en", idioma) or res        # traductor los vuelve «⁇»
                self.app.root.after(0, lambda: self._mostrar_respuesta(res))
            except Exception as exc:
                write_crash_log(traceback.format_exc())
                msg = str(exc)
                self.app.root.after(0, lambda: (setattr(self, "_trabajando", False), self.decir(
                    tr("No pude contestarte:") + f"\n{msg}", enlaces=[(tr("Cerrar"), self.cerrar_globo)], fijo=True)))
        threading.Thread(target=hilo, daemon=True).start()

    def _mostrar_respuesta(self, res: str) -> None:
        self._trabajando = False
        self.decir(res + SIN_TRADUCIR, "Saludar", enlaces=[(tr("💬 Responder"), self.hablar),
                                                          (tr("Cerrar"), self.cerrar_globo)], fijo=True)

    def consejo(self) -> None:
        if not self._tips:
            self._tips = random.sample(TIPS_YTL, len(TIPS_YTL))
        tip = tr(self._tips.pop())
        k = next((i for i, ch in enumerate(tip) if ch.isalpha()), 0)      # «¿sabías…» → «¿Sabías…»
        self.decir("💡 " + tip[:k] + tip[k:k + 1].upper() + tip[k + 1:], "Saludar")


class AsistenteBienvenida:
    """Introducción + configuración guiada. Todo lo elegido se puede cambiar después en los menús."""

    TEMAS = (("light", "☀ Claro"), ("dark", "🌙 Oscuro"), ("aero", "💧 Frutiger Aero"), ("metro", "▦ Frutiger Metro"),
             ("macglass", " macOS Glass"), ("ytloader", "⚡ YTLoader (azul y amarillo)"))
    PASOS = ("Idioma", "Tu compañero de descarga", "Bienvenida", "Aspecto", "Carpetas", "Música", "Video", "Subtítulos",
             "Velocidad y sistema", "¡Listo!")
    METODOS = ("_paso_0", "_paso_companero", "_paso_1", "_paso_2", "_paso_3", "_paso_4", "_paso_5", "_paso_6", "_paso_7",
               "_paso_8")

    def __init__(self, app: "App") -> None:
        self.app = app
        musica, video = app.tabs["music"], app.tabs["video"]
        self.paso = 0
        # Copias de trabajo: nada se aplica hasta «Terminar» (salvo el tema, que se ve al momento)
        self.tema_inicial = app.theme.mode
        self.idioma_inicial = IDIOMA["codigo"]
        self.v = {
            "tema": tk.StringVar(value=app.theme.mode if app.theme.mode in dict(self.TEMAS) else "light"),
            "estilo": tk.StringVar(value=app.ui_style),
            "dir_musica": tk.StringVar(value=musica.dest_path_var.get()),
            "dir_video": tk.StringVar(value=video.dest_path_var.get()),
            "fmt_musica": tk.StringVar(value=musica.fmt_var.get()),
            "cal_musica": tk.StringVar(value=musica.quality_var.get()),
            "portada": tk.BooleanVar(value=bool(musica.cover_var.get())),
            "letras": tk.BooleanVar(value=LA_LETRITA["activa"]),
            "canales": tk.StringVar(value=LAS_VOSINAS["modo"]),
            "fmt_video": tk.StringVar(value=video.fmt_var.get()),
            "cal_video": tk.StringVar(value=video.quality_var.get()),
            "fps": tk.IntVar(value=LOZ_PARPADEOZ["fps"]),
            "codec": tk.StringVar(value=EL_ESPRIMIDOR["modo"]),
            "subs": tk.BooleanVar(value=bool(video.subtitles_var.get())),
            "idiomas": tk.StringVar(value=video.sub_langs_var.get()),
            "subs_ia": tk.BooleanVar(value=bool(EL_CHIZMOZO["activo"])),
            "modelo": tk.StringVar(value=EL_CHIZMOZO["modelo"]),
            "velocidad": tk.StringVar(value=LAZ_PATITAZ["perfil"] if LAZ_PATITAZ["perfil"] in VELOCIDADES else "equilibrado"),
            "motor": tk.StringVar(value=app.engine),
            "inicio": tk.BooleanVar(value=bool(app.inicio_var.get())),
            "bandeja": tk.BooleanVar(value=bool(app.bandeja_var.get())),
            "sonidos": tk.BooleanVar(value=bool(app.sounds_var.get())),
            "notif": tk.BooleanVar(value=bool(app.notif_var.get())),
            "companero": tk.StringVar(value=app.companero_var.get()),
        }
        w = self.win = tk.Toplevel(app.root)
        w.title("Bienvenido a YTLoader")
        w.transient(app.root)
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.omitir)
        cab = ttk.Frame(w, padding=(18, 14, 18, 6))
        cab.pack(fill="x")
        self.titulo = ttk.Label(cab, font=("Segoe UI", 15, "bold"))
        self.titulo.pack(anchor="w")
        self.indicador = ttk.Label(cab)
        self.indicador.pack(anchor="w")
        self.barra = ttk.Progressbar(cab, maximum=len(self.PASOS) - 1, length=520)
        self.barra.pack(fill="x", pady=(6, 0))
        self.cuerpo = ttk.Frame(w, padding=(18, 10, 18, 10), width=580, height=360)
        self.cuerpo.pack(fill="both", expand=True)
        self.cuerpo.pack_propagate(False)
        ttk.Separator(w).pack(fill="x")
        pie = ttk.Frame(w, padding=(18, 10))
        pie.pack(fill="x")
        self.b_omitir = ttk.Button(pie, text="Omitir", command=self.omitir)
        self.b_omitir.pack(side="left")
        self.b_sig = ttk.Button(pie, text="Siguiente ›", command=self.siguiente)
        self.b_sig.pack(side="right")
        self.b_atras = ttk.Button(pie, text="‹ Atrás", command=self.atras)
        self.b_atras.pack(side="right", padx=(0, 6))
        self.mostrar()
        w.update_idletasks()
        x = app.root.winfo_rootx() + max(0, (app.root.winfo_width() - w.winfo_width()) // 2)
        y = app.root.winfo_rooty() + max(0, (app.root.winfo_height() - w.winfo_height()) // 3)
        w.geometry(f"+{x}+{y}")
        w.grab_set()
        w.focus_set()

    # ------------------------------------------------------------ navegación
    def mostrar(self) -> None:
        for hijo in self.cuerpo.winfo_children():
            hijo.destroy()
        ultimo = len(self.PASOS) - 1
        if self.paso == 0:       # en el idioma elegido y, por si acaso, también en inglés
            nombre = tr("Idioma")
            self.titulo.config(text="🌐 " + nombre + ("" if nombre == "Language" else "  ·  Language") + SIN_TRADUCIR)
        else:
            nombre = self.PASOS[self.paso]
            self.titulo.config(text=("👋 " if nombre == "Bienvenida" else "🤖 " if nombre == "Tu compañero de descarga"
                                     else "🎉 " if self.paso == ultimo else "") + tr(nombre))
        self.win.title("Bienvenido a YTLoader")
        self.b_omitir.config(text="Omitir")
        self.b_atras.config(text="‹ Atrás")
        self.indicador.config(text=f"Paso {self.paso + 1} de {len(self.PASOS)}")
        self.barra.config(value=self.paso)
        self.b_atras.config(state="normal" if self.paso else "disabled")
        self.b_sig.config(text="Terminar ✔" if self.paso == ultimo else "Empezar ›"
                          if self.PASOS[self.paso] == "Bienvenida" else "Siguiente ›")
        getattr(self, self.METODOS[self.paso])(self.cuerpo)

    def siguiente(self) -> None:
        if self.paso == len(self.PASOS) - 1:
            self.terminar()
        else:
            self.paso += 1
            self.mostrar()

    def atras(self) -> None:
        if self.paso:
            self.paso -= 1
            self.mostrar()

    def omitir(self) -> None:
        """Cierra sin cambiar nada (el tema vuelve al de antes, el idioma elegido se queda) y no vuelve a salir solo."""
        if self.app.theme.mode != self.tema_inicial:
            self.app._set_theme(self.tema_inicial)
        self._cerrar()

    def _cerrar(self) -> None:
        self.app.settings["asistente"] = APP_VERSION
        self.app.settings["idioma"] = IDIOMA["codigo"]
        self.app.save_settings()
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        self.win.destroy()
        if IDIOMA["codigo"] != self.idioma_inicial:      # la ventana principal se hizo en el idioma anterior
            self.app.root.after(200, self.app.reiniciar)

    # ------------------------------------------------------------ ayudas
    @staticmethod
    def _texto(padre, texto: str, **kw) -> ttk.Label:
        lbl = ttk.Label(padre, text=texto, wraplength=520, justify="left", **kw)
        lbl.pack(anchor="w", pady=(0, 6))
        return lbl

    @staticmethod
    def _fila(padre, etiqueta: str) -> ttk.Frame:
        fila = ttk.Frame(padre)
        fila.pack(fill="x", pady=3)
        ttk.Label(fila, text=etiqueta, width=22).pack(side="left")
        return fila

    def _carpeta(self, padre, etiqueta: str, var: tk.StringVar) -> None:
        fila = self._fila(padre, etiqueta)
        ttk.Entry(fila, textvariable=var, width=46).pack(side="left", fill="x", expand=True)

        def elegir() -> None:
            ruta = filedialog.askdirectory(parent=self.win, initialdir=var.get() or str(Path.home()),
                                           title=f"Elegir carpeta: {etiqueta}")
            if ruta:
                var.set(str(Path(ruta)))
        ttk.Button(fila, text="Examinar…", command=elegir).pack(side="left", padx=(6, 0))

    # ------------------------------------------------------------ pasos
    def _paso_0(self, c) -> None:
        """Lo primero: el idioma. Al elegir uno, el asistente cambia al momento."""
        sistema = idioma_del_sistema()
        self._texto(c, "Elige el idioma de YTLoader. El asistente cambia al momento; la ventana principal, "
                       "al terminar.")
        marco = ttk.Frame(c)
        marco.pack(fill="x", pady=(4, 8))
        var = tk.StringVar(value=IDIOMA["codigo"])

        def elegir() -> None:
            cargar_idioma(var.get())
            self.mostrar()
        for i, (codigo, nombre) in enumerate(IDIOMAS_UI.items()):
            if codigo != "es" and not (carpeta_idiomas() and (carpeta_idiomas() / f"{codigo}.json").is_file()):
                continue
            ttk.Radiobutton(marco, text=nombre + ("  ✓" if codigo == sistema else "") + SIN_TRADUCIR, value=codigo,
                            variable=var, command=elegir).grid(row=i // 3, column=i % 3, sticky="w",
                                                               padx=(0, 26), pady=2)
        ttk.Label(c, text="✓ = el idioma de tu PC", foreground="gray").pack(anchor="w")
        if IDIOMA["codigo"] != "es":
            self._texto(c, "")
            self._texto(c, "Los textos de YTLoader están traducidos automáticamente desde el español: "
                           "si ves algo raro, avísanos en GitHub.")

    def _paso_companero(self, c) -> None:
        """YTLBOT o YTLBETTY: te acompaña mientras descargas (sale en la barra de descarga del juego)."""
        self._texto(c, "Elige quién te acompaña mientras descargas. Sale en la barra de descarga cuando juegas "
                       "a YTLBOT: Anticlickfix, y puedes cambiarlo cuando quieras en Ver → Compañero de descarga.")
        fila = ttk.Frame(c)
        fila.pack(fill="x", pady=(6, 0))
        carpeta = carpeta_juego()
        for col, (clave, (nombre, desc)) in enumerate(LOS_CONPADRES.items()):
            caja = ttk.Frame(fila, padding=6)
            caja.grid(row=0, column=col, sticky="n", padx=(0 if col == 0 else 14, 0))
            fila.columnconfigure(col, weight=1)
            foto = None
            if carpeta is not None and PIL_OK and (carpeta / f"{clave}.png").is_file():
                try:
                    from PIL import Image, ImageTk
                    img = Image.open(carpeta / f"{clave}.png").convert("RGBA")
                    img.thumbnail((170, 180))
                    foto = ImageTk.PhotoImage(img, master=self.win)
                except Exception:
                    foto = None
            if foto is not None:
                lbl = ttk.Label(caja, image=foto, cursor="hand2")
                lbl.image = foto
                lbl.pack()
                lbl.bind("<Button-1>", lambda _e, k=clave: self.v["companero"].set(k))
            ttk.Radiobutton(caja, text=nombre + SIN_TRADUCIR, value=clave,
                            variable=self.v["companero"]).pack(pady=(4, 2))
            ttk.Label(caja, text=desc, wraplength=240, justify="center", foreground="gray").pack()

    def _paso_1(self, c) -> None:
        foto = None
        for carpeta in [LA_KASITA] + ([Path(sys._MEIPASS)] if hasattr(sys, "_MEIPASS") else []):
            ruta = carpeta / "icon.png"
            if ruta.is_file() and PIL_OK:
                try:
                    from PIL import Image, ImageTk
                    foto = ImageTk.PhotoImage(Image.open(ruta).convert("RGBA").resize((72, 72)), master=self.win)
                except Exception:
                    foto = None
                break
        arriba = ttk.Frame(c)
        arriba.pack(fill="x", pady=(0, 8))
        if foto is not None:
            lbl = ttk.Label(arriba, image=foto)
            lbl.image = foto
            lbl.pack(side="left", padx=(0, 12))
        caja = ttk.Frame(arriba)
        caja.pack(side="left", fill="x")
        ttk.Label(caja, text=f"YTLoader {APP_VERSION}", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(caja, text="Fast · Portable · Seamless").pack(anchor="w")
        self._texto(c, "YTLoader descarga música y videos de YouTube y de cientos de sitios más. "
                       "Pegas un enlace, eliges el formato y listo.")
        for linea in ("🎵  Música en MP3, M4A, FLAC… con carátula y título.",
                      "🎬  Video hasta 8K, a 60 fps, en MP4, MKV, WEBM y más.",
                      "💬  Subtítulos: si el video no los trae, la IA los escribe (sin internet).",
                      "📂  Playlists completas, directos y descargas que puedes pausar y reanudar."):
            ttk.Label(c, text=linea).pack(anchor="w", pady=1)
        self._texto(c, "")
        self._texto(c, "Este asistente lo deja a tu gusto en un minuto. Todo se puede cambiar después "
                       "en el menú Ver, y puedes volver a abrirlo en Ayuda → Asistente de configuración.")

    def _paso_2(self, c) -> None:
        self._texto(c, "Elige cómo se ve YTLoader. El tema cambia al momento para que lo veas.")
        marco = ttk.LabelFrame(c, text="Tema", padding=8)
        marco.pack(fill="x")
        for i, (valor, nombre) in enumerate(self.TEMAS):
            ttk.Radiobutton(marco, text=nombre, value=valor, variable=self.v["tema"],
                            command=lambda: self.app.theme.aplicar(self.v["tema"].get())
                            ).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 30), pady=2)
        marco2 = ttk.LabelFrame(c, text="Diseño de la ventana", padding=8)
        marco2.pack(fill="x", pady=(10, 0))
        ttk.Radiobutton(marco2, text="Clásico: pestañas de Música y Video", value="classic",
                        variable=self.v["estilo"]).pack(anchor="w", pady=2)
        ttk.Radiobutton(marco2, text="Gestor: una sola lista de descargas (estilo JDownloader)", value="jd2",
                        variable=self.v["estilo"]).pack(anchor="w", pady=2)

    def _paso_3(self, c) -> None:
        self._texto(c, "¿Dónde guardo lo que descargues? Por defecto, en tus carpetas de Música y Videos.")
        self._carpeta(c, "🎵 Música", self.v["dir_musica"])
        self._carpeta(c, "🎬 Video", self.v["dir_video"])
        self._texto(c, "")
        self._texto(c, "Consejo: si tu disco C: está casi lleno, elige una carpeta en otro disco o en una memoria USB.")

    def _paso_4(self, c) -> None:
        self._texto(c, "Formato para la música. Si no sabes cuál, MP3 se oye en todas partes.")
        fila = self._fila(c, "Formato")
        ttk.Combobox(fila, textvariable=self.v["fmt_musica"], values=list(SAVORES_DE_RUIDO), state="readonly",
                     width=12).pack(side="left")
        fila = self._fila(c, "Calidad")
        ttk.Combobox(fila, textvariable=self.v["cal_musica"], values=list(KE_TAN_VONITO_SUENA), state="readonly",
                     width=12).pack(side="left")
        ttk.Checkbutton(c, text="Poner la carátula y el título dentro de la canción", variable=self.v["portada"]
                        ).pack(anchor="w", pady=(6, 2))
        if letras:
            ttk.Checkbutton(c, text="Buscar la letra de las canciones (se envía título y artista, o el ID del video)",
                            variable=self.v["letras"]).pack(anchor="w", pady=(0, 8))
        marco = ttk.LabelFrame(c, text="Canales de audio (música y video)", padding=8)
        marco.pack(fill="x")
        for valor, nombre in CANALES_OPCIONES.items():
            ttk.Radiobutton(marco, text=nombre, value=valor, variable=self.v["canales"]).pack(anchor="w", pady=1)

    def _paso_5(self, c) -> None:
        self._texto(c, "Formato para los videos. MP4 se abre en cualquier reproductor, móvil o tele.")
        fila = self._fila(c, "Formato")
        ttk.Combobox(fila, textvariable=self.v["fmt_video"], values=list(SAVORES_DE_PELIKULA), state="readonly",
                     width=12).pack(side="left")
        fila = self._fila(c, "Calidad")
        ttk.Combobox(fila, textvariable=self.v["cal_video"], values=list(KE_TAN_VONITO_SE_BE), state="readonly",
                     width=18).pack(side="left")
        fila = self._fila(c, "Fluidez")
        ttk.Combobox(fila, textvariable=self.v["fps"], values=list(FPS_OPCIONES), state="readonly",
                     width=6).pack(side="left")
        ttk.Label(fila, text="  fps  (0 = la que tenga el video)").pack(side="left")
        marco = ttk.LabelFrame(c, text="Códec para 2K / 4K / 8K", padding=8)
        marco.pack(fill="x", pady=(6, 0))
        for valor, nombre in CODEC_OPCIONES.items():
            ttk.Radiobutton(marco, text=nombre, value=valor, variable=self.v["codec"]).pack(anchor="w", pady=1)
        self._texto(c, "Más resolución pesa mucho más: si tu pantalla es pequeña, 1080p se ve igual de bien.")

    def _paso_6(self, c) -> None:
        self._texto(c, "Los subtítulos se guardan junto al video (o dentro de él) en los idiomas que pidas.")
        ttk.Checkbutton(c, text="Descargar subtítulos con los videos", variable=self.v["subs"]).pack(anchor="w")
        fila = self._fila(c, "Idiomas")
        ttk.Entry(fila, textvariable=self.v["idiomas"], width=20).pack(side="left")
        ttk.Label(fila, text="  p. ej. es,en  ·  es = español, en = inglés").pack(side="left")
        if not KON_OREGOTAS:
            return
        marco = ttk.LabelFrame(c, text="✨ Subtítulos con IA (Whisper)", padding=8)
        marco.pack(fill="x", pady=(8, 0))
        disponible = whisper_cli() is not None
        ttk.Checkbutton(marco, text="Si el video no trae subtítulos, escucharlo y escribirlos con IA",
                        variable=self.v["subs_ia"], state="normal" if disponible else "disabled").pack(anchor="w")
        for valor, nombre in MODELOS_WHISPER.items():
            ttk.Radiobutton(marco, text=nombre, value=valor, variable=self.v["modelo"],
                            state="normal" if disponible else "disabled").pack(anchor="w", padx=(20, 0))
        ttk.Label(marco, text=("Funciona sin internet. Si hace falta otro idioma, lo traduce (la primera vez descarga "
                               "el traductor de ese idioma, unos 100 MB)." if disponible else
                               "No se encontró Whisper en esta instalación."),
                  wraplength=500, justify="left").pack(anchor="w", pady=(4, 0))

    def _paso_7(self, c) -> None:
        arriba = ttk.Frame(c)
        arriba.pack(fill="x")
        marco = ttk.LabelFrame(arriba, text="Velocidad de descarga", padding=8)
        marco.pack(side="left", fill="both", expand=True, padx=(0, 8))
        for valor, (nombre, _n) in VELOCIDADES.items():
            ttk.Radiobutton(marco, text=nombre, value=valor, variable=self.v["velocidad"]).pack(anchor="w", pady=1)
        ok_mds, _por_que = mds_available()
        marco = ttk.LabelFrame(arriba, text="Motor de descarga", padding=8)
        marco.pack(side="left", fill="both", expand=True)
        for valor, nombre in ENGINES.items():
            ttk.Radiobutton(marco, text=nombre, value=valor, variable=self.v["motor"],
                            state="normal" if valor == "classic" or ok_mds else "disabled").pack(anchor="w", pady=1)
        marco = ttk.LabelFrame(c, text="Sistema", padding=8)
        marco.pack(fill="x", pady=(8, 0))
        sistema = "Windows" if ES_BENTANITAS else "la sesión"
        for clave, texto in (("inicio", f"Iniciar YTLoader al arrancar {sistema} (oculto en la bandeja)"),
                             ("bandeja", "Icono junto al reloj (bandeja del sistema)"),
                             ("sonidos", "Sonidos de YTLoader"),
                             ("notif", "Avisos y mensajes de YTLoader")):
            ttk.Checkbutton(marco, text=texto, variable=self.v[clave]).pack(anchor="w", pady=1)

    def _paso_8(self, c) -> None:
        self._texto(c, "Todo listo. Al pulsar «Terminar» se guarda esto:")
        v = self.v
        resumen = (
            ("Compañero", LOS_CONPADRES[v["companero"].get()][0] + SIN_TRADUCIR),
            ("Tema", dict(self.TEMAS).get(v["tema"].get(), v["tema"].get())),
            ("Música", f"{v['dir_musica'].get()}  ·  {v['fmt_musica'].get().upper()} {v['cal_musica'].get()}"),
            ("Video", f"{v['dir_video'].get()}  ·  {v['fmt_video'].get().upper()} {v['cal_video'].get()}"
                      + (f" a {v['fps'].get()} fps" if v["fps"].get() else "")),
            ("Audio", CANALES_OPCIONES[v["canales"].get()]),
            ("Subtítulos", (f"sí ({v['idiomas'].get()})" if v["subs"].get() else "no")
                           + (" + IA " + MODELOS_WHISPER[v["modelo"].get()] if KON_OREGOTAS and v["subs"].get() and v["subs_ia"].get() else "")),
            ("Velocidad", VELOCIDADES[v["velocidad"].get()][0]),
            ("Motor", ENGINES[v["motor"].get()]),
        )
        tabla = ttk.Frame(c)
        tabla.pack(fill="x")
        for fila, (k, val) in enumerate(resumen):
            ttk.Label(tabla, text=k, font=("Segoe UI", 9, "bold")).grid(row=fila, column=0, sticky="nw", padx=(0, 12), pady=1)
            ttk.Label(tabla, text=val, wraplength=430, justify="left").grid(row=fila, column=1, sticky="w", pady=1)
        self._texto(c, "")
        self._texto(c, "Para descargar: copia un enlace, pégalo en YTLoader (Ctrl+V) y pulsa «Descargar». "
                       "¡Disfrútalo!")
        if ES_BENTANITAS and carpeta_extension() is not None:
            ttk.Button(c, text="🧩 Instalar la extensión del navegador…",
                       command=lambda: InstalarExtension(self.app)).pack(anchor="w")

    # ------------------------------------------------------------ aplicar
    def terminar(self) -> None:
        app, v = self.app, self.v
        musica, video = app.tabs["music"], app.tabs["video"]
        for tab, clave in ((musica, "dir_musica"), (video, "dir_video")):
            ruta = v[clave].get().strip()
            if ruta:
                try:
                    Path(ruta).mkdir(parents=True, exist_ok=True)
                    tab.dest_mode_var.set("custom")
                    tab.dest_path_var.set(ruta)
                except OSError as exc:
                    messagebox.showwarning(NONBRE_DEL_CHUNCHE, f"No se pudo usar la carpeta:\n{ruta}\n\n{exc}\n\n"
                                                      "Se mantiene la anterior.", parent=self.win)
        if app.companero_var.get() != v["companero"].get():
            app.companero_var.set(v["companero"].get())
            PROGRESO_JUEGO["companero"] = app.companero_var.get()
            if getattr(app, "ayudante", None) is not None:
                app.ayudante.cambiar_companero()
        musica.fmt_var.set(v["fmt_musica"].get())
        musica.quality_var.set(v["cal_musica"].get())
        musica.cover_var.set(v["portada"].get())
        LA_LETRITA["activa"] = bool(v["letras"].get())
        app.letras_var.set(LA_LETRITA["activa"])
        video.fmt_var.set(v["fmt_video"].get())
        video.quality_var.set(v["cal_video"].get())
        video.subtitles_var.set(v["subs"].get())
        video.sub_langs_var.set(v["idiomas"].get().strip() or "es,en.*")
        LAS_VOSINAS["modo"] = v["canales"].get()
        app.canales_var.set(LAS_VOSINAS["modo"])
        LOZ_PARPADEOZ["fps"] = int(v["fps"].get())
        app.fps_var.set(LOZ_PARPADEOZ["fps"])
        EL_ESPRIMIDOR["modo"] = v["codec"].get()
        app.codec_var.set(EL_ESPRIMIDOR["modo"])
        EL_CHIZMOZO["activo"], EL_CHIZMOZO["modelo"] = bool(v["subs_ia"].get()), v["modelo"].get()
        subs_ia_var().set(EL_CHIZMOZO["activo"])
        subs_modelo_var().set(MODELOS_WHISPER[EL_CHIZMOZO["modelo"]])
        LAZ_PATITAZ["perfil"] = v["velocidad"].get()
        app.velocidad_var.set(LAZ_PATITAZ["perfil"])
        if v["motor"].get() != app.engine:
            app.change_engine(v["motor"].get())
        if bool(v["inicio"].get()) != bool(app.inicio_var.get()):
            app.inicio_var.set(v["inicio"].get())
            app._set_inicio()
        if bool(v["bandeja"].get()) != bool(app.bandeja_var.get()):
            app.bandeja_var.set(v["bandeja"].get())
            app._set_bandeja()
        app.sounds_var.set(v["sonidos"].get())
        app.sounds.enabled = bool(v["sonidos"].get())
        app.notif_var.set(v["notif"].get())
        if v["estilo"].get() != app.ui_style:
            app._apply_ui_style(v["estilo"].get())
        app._set_theme(v["tema"].get())
        app.log("🎉 YTLoader configurado con el asistente. Puedes volver a abrirlo en Ayuda → Asistente de configuración.",
                "ok")
        self._cerrar()



class App:
    def __init__(self, root: tk.Tk, paso=lambda: None) -> None:
        self.root = root
        self.settings = load_config()
        set_cookies(self.settings.get("cookies"))
        set_ffmpeg_custom(self.settings.get("ffmpeg_custom"))
        cargar_temas(set(tkfont.families(root)))  # temas de la comunidad (carpeta «temas»); antes de leer el tema guardado
        paso()
        self.events: "queue.Queue[tuple]" = queue.Queue()
        # Motor de descarga (Archivo → Motor de descarga). Si ytl-mds no está disponible, se usa el clásico.
        self.engine = self.settings.get("engine") if self.settings.get("engine") in ENGINES else "classic"
        self._engine_warning = ""
        if self.engine == "ytl-mds":
            ok, why = mds_available()
            if not ok:
                self.engine, self._engine_warning = "classic", why
        self._motor_prestado = self.engine == "classic" and not EL_CHALAM.is_file() and mds_available()[0]
        if self._motor_prestado:
            self.engine = "ytl-mds"
        self.engine_var = tk.StringVar(value=self.engine)
        self.manager = self.make_manager(self.engine)
        self.fetcher = MetadataFetcher(self.events)
        self.jobs: dict[int, Job] = {}
        self.folders: dict[int, Folder] = {}
        self.fid_counter = itertools.count(1)
        self.tabs: dict[str, MediaTab] = {}
        self.uid_counter = itertools.count(1)
        self._updating = False
        self.browser_win = None
        self.monitor_win = None
        self.jd: JDownloaderView | None = None
        self.theme_mode = self.settings.get("theme") if self.settings.get("theme") in LA_KAJA_DE_KRAYOLAS else "light"
        self.ui_style = self.settings.get("ui_style") if self.settings.get("ui_style") in ("classic", "jd2") else "classic"
        self.icon_cfg = self.settings.get("icon") if isinstance(self.settings.get("icon"), dict) else {"id": ICONO_DEFECTO}
        self.theme_var = tk.StringVar(value=self.theme_mode)
        self.style_var = tk.StringVar(value=self.ui_style)
        self.scan_var = tk.BooleanVar(value=bool(self.settings.get("scan", True)))
        self.playlist_numbering_var = tk.BooleanVar(value=bool(self.settings.get("playlist_numbering", True)))
        self.status_var = TextoVar(value="Listo")
        self.counts_var = TextoVar()
        self.detail_var = TextoVar(value="")
        if isinstance(self.settings.get("sonidos_eventos"), dict):     # Linux/macOS: lo elegido en Ver → Sonidos…
            SONIDOS_USUARIO.update({str(k): str(v) for k, v in self.settings["sonidos_eventos"].items()
                                    if k in EVENTOS_SONIDO})
        self.sounds = SoundPlayer(LA_KASITA / "sounds", bool(self.settings.get("sounds", True)))
        self.sounds_var = tk.BooleanVar(value=self.sounds.enabled)
        self.bandeja_var = tk.BooleanVar(value=bool(self.settings.get("bandeja", True)))   # icono junto al reloj
        self.notif_var = tk.BooleanVar(value=bool(self.settings.get("notificaciones", True)))
        LAZ_PATITAZ["perfil"] = str(self.settings.get("velocidad", "equilibrado"))
        if LAZ_PATITAZ["perfil"] not in VELOCIDADES and LAZ_PATITAZ["perfil"] != "personalizado":
            LAZ_PATITAZ["perfil"] = "equilibrado"
        try:
            LAZ_PATITAZ["workers"] = max(1, min(16, int(self.settings.get("workers", 4))))
        except (TypeError, ValueError):
            LAZ_PATITAZ["workers"] = 4
        LOZ_PARPADEOZ["fps"] = self.settings.get("fps", 0) if self.settings.get("fps", 0) in FPS_OPCIONES else 0
        self.fps_var = tk.IntVar(value=LOZ_PARPADEOZ["fps"])
        EL_ESPRIMIDOR["modo"] = (self.settings.get("codec_video", "fluido")
                               if self.settings.get("codec_video", "fluido") in CODEC_OPCIONES else "fluido")
        self.codec_var = tk.StringVar(value=EL_ESPRIMIDOR["modo"])
        LAS_VOSINAS["modo"] = (self.settings.get("canales_audio", "estereo")
                                 if self.settings.get("canales_audio", "estereo") in CANALES_OPCIONES else "estereo")
        self.canales_var = tk.StringVar(value=LAS_VOSINAS["modo"])
        self.velocidad_var = tk.StringVar(value=LAZ_PATITAZ["perfil"])
        EL_CHIZMOZO["activo"] = bool(self.settings.get("subs_ia", True))
        EL_CHIZMOZO["modelo"] = "small" if self.settings.get("subs_ia_modelo") == "small" else "base"
        EL_CHIZMOZO["guardar"] = self.save_settings
        LAZ_PORTADITAZ["completas"] = bool(self.settings.get("caratulas_completas", False))
        LA_LETRITA["activa"] = bool(self.settings.get("letras", True))
        self.inicio_var = tk.BooleanVar(value=inicio_sistema_activo())    # arrancar con Windows / la sesión
        if self.inicio_var.get():
            try:
                poner_inicio_sistema(True)    # por si YTLoader se movió o reinstaló en otra carpeta
            except OSError:
                pass
        self._notif: NotificacionYTL | None = None
        self._pct_global: float | None = None
        self.oculto = False
        # Día de los Inocentes: se activa cuando el reloj del equipo marca 28 de diciembre (o con YTL_INOCENTES=1)
        _hoy = datetime.now()
        self.inocentes_hoy = os.environ.get("YTL_INOCENTES") == "1" or (_hoy.month, _hoy.day) == (12, 28)
        self.inocentes_var = tk.BooleanVar(value=self.inocentes_hoy and self.settings.get("inocentes_off") != _hoy.year)
        self.anuncios_vistos = 0
        self.anuncios_abiertos: list[tk.Toplevel] = []
        self.marca_pro: tk.Label | None = None
        self._anuncios_enlazados = False
        self._reloj_anuncios: str | None = None   # after() del anuncio automático cada 7 s
        _guardados = self.settings.get("inocentes_creditos")
        self.creditos = (int(_guardados[1]) if isinstance(_guardados, list) and len(_guardados) == 2
                         and _guardados[0] == _hoy.year else self.CREDITOS_INICIALES)
        self.creditos_lbl: tk.Label | None = None
        self.background = False
        self.tray: TrayIcon | None = None
        self._closing: str | None = None
        self._global_peak = 0.0
        self._last_global = 0.0

        paso()
        root.report_callback_exception = self._on_callback_error
        self._setup_window()
        self._build_menu()
        self.log_window = LogWindow(root, self._on_log_visibility)
        self.log_window.al_mostrar = self._cabecera_registro
        paso()
        self._build_bottom_bar()
        paso()
        self._build_main_area()
        paso()
        self.theme = ThemeManager(root, self.theme_mode, self._on_palette)
        paso()
        self.theme.aplicar()
        self.avisos = AvisosYTL(self)   # los avisos emergentes pasan a ser ventanas propias, con el tema y su sonido
        for error in TEMAS_ERRORES:
            self.log(f"⚠ Tema ignorado: {error}", "warn")
        paso()
        self._apply_ui_style(self.ui_style)
        self.update_counts()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._poll_events()
        self._startup_checks()
        if not INICIO_OCULTO and not SECUNDARIA["activa"]:   # al arrancar con el sistema (o 2.ª ventana), en silencio
            self.root.after(400, lambda: self.sounds.play("startup"))
        if not SECUNDARIA["activa"]:      # las actualizaciones las busca solo el principal
            self.root.after(4000, lambda: self.check_app_update(manual=False))
            self.root.after(6000, self._mirar_half_life)
        if self.inocentes_var.get():
            self.root.after(2500, self._iniciar_inocentes)
        self.root.after(2600, self.revelar_inocentes)
        self.root.after(1200, self._iniciar_bandeja)
        self.root.after(1800, self._iniciar_ayudante)
        if os.environ.get("YTL_SONIDOS_PROPIOS") == "1":
            self.root.after(1500, lambda: self.abrir_personalizar("sonidos"))

    # ------------------------------------------------------------ construcción
    def _setup_window(self) -> None:
        self.root.title(NONBRE_DEL_CHUNCHE)
        self.root.geometry("1120x740")
        self.root.minsize(960, 600)
        p = LA_KAJA_DE_KRAYOLAS.get(self.theme_mode, DARK)
        try:
            self.root.configure(bg=p.bg)
        except tk.TclError:
            pass
        style = ttk.Style(self.root)
        try:
            if "vista" in style.theme_names():
                style.theme_use("vista")
            elif "clam" in style.theme_names():
                style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=24)
        style.configure("Media.Treeview", rowheight=THUMB_SIZE[1] + 10)  # alto de fila con miniatura
        self._load_icon()

    def apply_app_icon(self, cfg: dict | None = None) -> None:
        """Pone el icono elegido en la ventana, la barra de tareas, la bandeja y los accesos directos
        (el icono del propio .exe en el Explorador no cambia)."""
        global ICONO_ACTUAL
        if cfg is not None:
            self.icon_cfg = cfg
        ICONO_ACTUAL = icono_spec(self.icon_cfg)
        if not PIL_OK:
            return
        # Accesos directos: al pulsar «Aplicar» se cambian todos; al arrancar (si ya se había elegido un icono) solo
        # los que una reinstalación dejó con el icono de fábrica. En segundo plano: PowerShell tarda un poco.
        if cfg is not None or isinstance(self.settings.get("icon"), dict):
            threading.Thread(target=actualizar_accesos_directos, args=(dict(ICONO_ACTUAL), cfg is None),
                             daemon=True).start()
        try:
            fotos = [ImageTk.PhotoImage(construir_icono(ICONO_ACTUAL, s)) for s in (256, 48, 32, 16)]
            self.root.iconphoto(True, *fotos)
            self.root._icon_refs = fotos  # type: ignore[attr-defined]
            if getattr(self, "tray", None) is not None and getattr(self.tray, "icon", None) is not None:
                self.tray.icon.icon = TrayIcon._image()
        except Exception:
            write_crash_log(traceback.format_exc())

    def open_icon_chooser(self) -> None:
        if not PIL_OK:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Para cambiar el icono hace falta Pillow (python -m pip install pillow).")
            return
        IconChooserDialog(self)

    def _load_icon(self) -> None:
        if PIL_OK:
            self.apply_app_icon()
            return
        for name in ("icon.ico", "icon.png"):
            path = LA_KASITA / name
            if not path.is_file():
                continue
            try:
                if path.suffix.lower() == ".ico" and ES_BENTANITAS:
                    self.root.iconbitmap(default=str(path))
                    return
                image = ImageTk.PhotoImage(Image.open(path)) if PIL_OK else tk.PhotoImage(file=str(path))
                self.root.iconphoto(True, image)
                self.root._icon_ref = image  # type: ignore[attr-defined]
                return
            except Exception:
                continue

    def _build_menu(self) -> None:
        # Mantener referencias explícitas permite repintar también la barra nativa y los submenús.
        self._menu_widgets = []
        def make_menu(parent, **kwargs):
            menu = tk.Menu(parent, **kwargs)
            self._menu_widgets.append(menu)
            return menu

        bar = make_menu(self.root, tearoff=0)
        self.menu_bar = bar

        file_menu = make_menu(bar, tearoff=0)
        file_menu.add_command(label="Abrir carpeta temporal", command=lambda: open_folder(EL_TIRADERO_DE_VASURA))
        file_menu.add_command(label="Mover temporales a Música/Videos…", command=self.move_now)
        file_menu.add_command(label="Borrar temporales…", command=self.delete_now)
        file_menu.add_separator()
        file_menu.add_command(label="Importar lista de descargas (.ytl)…", command=self.importar_lista)
        file_menu.add_command(label="Exportar lista de descargas (.ytl)…", command=self.exportar_lista)
        file_menu.add_separator()
        file_menu.add_command(label="Abrir navegador", command=self.open_browser)
        file_menu.add_command(label="Sesión / cookies…", command=self.open_cookies)
        engine_menu = make_menu(file_menu, tearoff=0)
        for value, label in ENGINES.items():
            engine_menu.add_radiobutton(label=label, value=value, variable=self.engine_var,
                                        command=lambda: self.change_engine(self.engine_var.get()))
        file_menu.add_cascade(label="Motor de descarga", menu=engine_menu)
        file_menu.add_command(label="Usar otro ffmpeg…", command=self.change_ffmpeg)
        file_menu.add_command(label="Volver al ffmpeg incluido", command=self.reset_ffmpeg)
        file_menu.add_separator()
        file_menu.add_command(label="Pausar descargas", command=self.pause_downloads)
        file_menu.add_command(label="Reanudar descargas", command=self.resume_downloads)
        file_menu.add_command(label="Cancelar y borrar parciales…", command=self.cancel_and_discard)
        file_menu.add_command(label="⟳ Actualizar yt-dlp", command=self.update_ytdlp)
        file_menu.add_separator()
        file_menu.add_command(label="Salir", command=self.on_close)
        bar.add_cascade(label="Archivo", menu=file_menu)

        self.view_menu = make_menu(bar, tearoff=0)
        self.view_menu.add_command(label="Mostrar registro", command=lambda: self.log_window.toggle())  # índice 0
        self.view_menu.add_command(label="Gráficas de velocidad y disco", command=self.open_monitor)
        self.view_menu.add_separator()
        self.theme_menu = make_menu(self.view_menu, tearoff=0)
        self._fill_theme_menu()
        self.view_menu.add_cascade(label="Tema", menu=self.theme_menu)
        idioma_menu = make_menu(self.view_menu, tearoff=0)
        self.idioma_var = tk.StringVar(value=IDIOMA["codigo"])
        for codigo, nombre in IDIOMAS_UI.items():
            if codigo == "es" or (carpeta_idiomas() and (carpeta_idiomas() / f"{codigo}.json").is_file()):
                idioma_menu.add_radiobutton(label=nombre + SIN_TRADUCIR, value=codigo, variable=self.idioma_var,
                                            command=self._cambiar_idioma)
        self.view_menu.add_cascade(label="🌐 Idioma (Language)", menu=idioma_menu)
        self.view_menu.add_command(label="Alternar claro / oscuro   (Ctrl+D)", command=self._toggle_theme)
        self.view_menu.add_command(
            label="Reaplicar tema a barra de título",
            command=lambda: apply_titlebar_theme(self.root, self.theme.palette))
        self.view_menu.add_separator()
        self.view_menu.add_checkbutton(
            label="Numerar canciones de playlists (001 - título)",
            variable=self.playlist_numbering_var, onvalue=True, offvalue=False,
            command=self._set_playlist_numbering)
        self.view_menu.add_checkbutton(label="Sonidos", variable=self.sounds_var, onvalue=True, offvalue=False,
                                       command=self._set_sounds)
        self.view_menu.add_checkbutton(label="Icono en la bandeja del sistema", variable=self.bandeja_var,
                                       onvalue=True, offvalue=False, command=self._set_bandeja)
        menu_vel = tk.Menu(self.view_menu, tearoff=False)
        for clave, (texto_vel, _n) in VELOCIDADES.items():
            menu_vel.add_radiobutton(label=texto_vel, value=clave, variable=self.velocidad_var,
                                     command=self._set_velocidad)
        menu_vel.add_separator()
        menu_vel.add_radiobutton(label="🔧 Personalizado…", value="personalizado", variable=self.velocidad_var,
                                 command=self._velocidad_personalizada)
        self.view_menu.add_cascade(label="Velocidad de descarga", menu=menu_vel)
        menu_fps = tk.Menu(self.view_menu, tearoff=False)
        for valor, texto_fps in FPS_OPCIONES.items():
            menu_fps.add_radiobutton(label=texto_fps, value=valor, variable=self.fps_var, command=self._set_fps)
        self.view_menu.add_cascade(label="Fluidez del video (fps)", menu=menu_fps)
        menu_codec = tk.Menu(self.view_menu, tearoff=False)
        for valor, texto_cod in CODEC_OPCIONES.items():
            menu_codec.add_radiobutton(label=texto_cod, value=valor, variable=self.codec_var, command=self._set_codec)
        self.view_menu.add_cascade(label="Códec de video (2K / 4K / 8K)", menu=menu_codec)
        menu_canales = tk.Menu(self.view_menu, tearoff=False)
        for valor, texto_c in CANALES_OPCIONES.items():
            menu_canales.add_radiobutton(label=texto_c, value=valor, variable=self.canales_var, command=self._set_canales)
        self.view_menu.add_cascade(label="Canales de audio (estéreo / mono)", menu=menu_canales)
        self.view_menu.add_separator()
        # Tema, estilo de interfaz, icono, avisos y sonidos: todo en un panel
        self.view_menu.add_command(label="🎨 Personalizar…", command=self.abrir_personalizar)
        # En Windows la broma se quita «comprando YTLoader PRO» en la web (enlace ytloader://). En Linux y macOS
        # el instalador no registra ese enlace, así que ahí se deja la casilla en Ver.
        if self.inocentes_hoy and not ES_BENTANITAS:
            self.view_menu.add_separator()
            self.view_menu.add_checkbutton(label="🎭 Bromas del Día de los Inocentes", variable=self.inocentes_var,
                                           onvalue=True, offvalue=False, command=self._set_inocentes)
        self.companero_var = tk.StringVar(value=self.settings.get("companero", "ytlbot")
                                          if self.settings.get("companero") in LOS_CONPADRES else "ytlbot")
        PROGRESO_JUEGO["companero"] = self.companero_var.get()
        companero_menu = make_menu(self.view_menu, tearoff=0)
        for clave, (nombre, _desc) in LOS_CONPADRES.items():
            companero_menu.add_radiobutton(label=nombre + SIN_TRADUCIR, value=clave, variable=self.companero_var,
                                           command=self._set_companero)
        self.view_menu.add_separator()
        self.view_menu.add_cascade(label="🤖 Compañero de descarga", menu=companero_menu)
        self.ayudante_var = tk.BooleanVar(value=bool(self.settings.get("ayudante_visible", True)))
        self.view_menu.add_checkbutton(label="💬 Mostrar al compañero (asistente)", variable=self.ayudante_var,
                                       onvalue=True, offvalue=False, command=self._set_ayudante)
        self.cerebro_var = tk.StringVar(value=self.settings.get("ayudante_cerebro", "listo")
                                        if self.settings.get("ayudante_cerebro") in IA_MODELOS else "listo")
        EL_SAVELOTODO.cerebro = self.cerebro_var.get()
        if KON_SEREBRITO and paquete_llama() is not None:
            cerebro_menu = tk.Menu(self.view_menu, tearoff=0)
            self.view_menu.add_cascade(label="🧠 Cerebro del compañero", menu=cerebro_menu)
            cerebro_menu.add_radiobutton(label="⚡ Rápido: Gemma 3 1B (0,8 GB, sabe poco)", value="rapido",
                                         variable=self.cerebro_var, command=self._set_cerebro)
            cerebro_menu.add_radiobutton(label="🧠 Listo: Gemma 3 4B (2,5 GB, más lento)", value="listo",
                                         variable=self.cerebro_var, command=self._set_cerebro)
        self.menu_ia = tk.Menu(self.view_menu, tearoff=0, postcommand=self._llenar_menu_ia)
        self.view_menu.add_cascade(label="✨ Funciones con IA", menu=self.menu_ia)
        self.completas_var = tk.BooleanVar(value=LAZ_PORTADITAZ["completas"])
        self.view_menu.add_checkbutton(label="🖼 Carátulas completas (sin recortar la miniatura)",
                                       variable=self.completas_var, command=self._set_completas)
        self.letras_var = tk.BooleanVar(value=LA_LETRITA["activa"])
        if letras:
            menu_letras = tk.Menu(self.view_menu, tearoff=0)
            for texto_l, valor_l in (("Sí", True), ("No", False)):
                menu_letras.add_radiobutton(label=texto_l, value=valor_l, variable=self.letras_var,
                                            command=self._set_letras)
            self.view_menu.add_cascade(label="📝 Letra de las canciones", menu=menu_letras)
        self.frente_var = tk.BooleanVar(value=bool(self.settings.get("ayudante_frente", True)))
        self.view_menu.add_checkbutton(label="📌 Compañero siempre al frente", variable=self.frente_var, onvalue=True,
                                       offvalue=False, command=self._set_frente)
        self.voz_var = tk.BooleanVar(value=bool(self.settings.get("ayudante_voz", True)))
        if VozCompanero.disponible():
            self.view_menu.add_checkbutton(label="🔊 Voz del compañero", variable=self.voz_var, onvalue=True,
                                           offvalue=False, command=self._set_voz)
        self.root.bind_all("<Control-d>", lambda _e: self._toggle_theme())
        bar.add_cascade(label="Ver", menu=self.view_menu)

        tools_menu = make_menu(bar, tearoff=0)
        if PIL_OK:
            tools_menu.add_command(label="🖼 Editor de carátulas…", command=lambda: EditorCaratula(self))
        if ES_BENTANITAS:                       # los enlaces ytloader:// que usa la extensión solo se registran en Windows
            tools_menu.add_separator()
            tools_menu.add_command(label="🧩 Instalar extensión del navegador…", command=lambda: InstalarExtension(self))
        if carpeta_juego() is not None:
            tools_menu.add_separator()
            tools_menu.add_command(label="🎮 Jugar a YTLBOT: Anticlickfix", command=lambda: abrir_juego(self.root))
        bar.add_cascade(label="Herramientas", menu=tools_menu)

        help_menu = make_menu(bar, tearoff=0)
        help_menu.add_command(label="Asistente de configuración…", command=self.abrir_asistente)
        help_menu.add_separator()
        help_menu.add_command(label="Buscar actualizaciones (YTLoader y yt-dlp)…",
                              command=lambda: self.check_app_update(manual=True))
        help_menu.add_command(label="Acerca de", command=self.acerca_de)
        bar.add_cascade(label="Ayuda", menu=help_menu)

        # La barra nativa de Windows no admite colores, así que se dibuja una barra propia
        # (modo claro/oscuro) y cada botón abre el menú correspondiente con tk_popup.
        _p0 = LA_KAJA_DE_KRAYOLAS.get(self.theme_mode, DARK)
        self.menubar_frame = tk.Frame(self.root, bg=_p0.surface, bd=0, highlightthickness=0)
        self.menubar_frame.pack(side="top", fill="x")
        self._menubuttons = []

        def _post(btn, menu_obj):
            try:
                menu_obj.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height())
            finally:
                try:
                    menu_obj.grab_release()
                except tk.TclError:
                    pass

        for text, menu_obj in (("Archivo", file_menu), ("Ver", self.view_menu),
                               ("Herramientas", tools_menu), ("Ayuda", help_menu)):
            btn = tk.Button(self.menubar_frame, text=text, relief="flat", bd=0, padx=10, pady=4,
                            font=("Segoe UI", 9), cursor="arrow", takefocus=0,
                            bg=_p0.surface, fg=_p0.fg,
                            activebackground=_p0.select_bg, activeforeground=_p0.select_fg,
                            highlightthickness=0)
            btn.configure(command=lambda b=btn, m=menu_obj: _post(b, m))
            btn.pack(side="left")
            btn.bind("<Enter>", lambda _e, b=btn: b.configure(bg=self.theme.palette.select_bg, fg=self.theme.palette.select_fg) if hasattr(self, "theme") else None)
            btn.bind("<Leave>", lambda _e, b=btn: b.configure(bg=self.theme.palette.surface, fg=self.theme.palette.fg) if hasattr(self, "theme") else None)
            self._menubuttons.append(btn)

        self.menubar_sep = tk.Frame(self.root, height=1, bg=_p0.border, bd=0, highlightthickness=0)
        self.menubar_sep.pack(side="top", fill="x")

    def _cabecera_registro(self) -> None:
        if terminal is None:
            return

        def work() -> None:                 # leer la GPU puede tardar un momento en Linux y macOS
            self.events.put(("equipo", terminal.datos(str(LA_KASITA))))

        threading.Thread(target=work, daemon=True).start()

    def _pintar_cabecera(self, d: dict) -> None:
        lineas = ["YTLOADER TERMINAL DEBUG", "only for nerds", "",
                  f"root    : {tr('Sí') if d['root'] else tr('No')}", f"version : YTLoader {APP_VERSION}",
                  f"system  : {d['system']}", f"kernel  : {d['kernel']}", "", "components",
                  f"  ram    : {d['ram']}", f"  cpu    : {d['cpu']}", f"  gpu    : {d['gpu']}",
                  f"  storage: {d['storage']}", "",
                  # solo es «true» cuando Steam ya dijo que se puede jugar
                  f"HALF_LIFE_3: {'true' if self.settings.get('hl3_avisado') else 'false'}"]
        self.log_window.cabecera(lineas, d["root"])

    def _mirar_half_life(self) -> None:
        if halflife is None or self.settings.get("hl3_avisado"):
            return

        def work() -> None:
            if halflife.salio():
                self.events.put(("half_life",))

        threading.Thread(target=work, daemon=True).start()

    def _avisar_half_life(self) -> None:
        """Una sola vez, el día que Steam diga que ya se puede jugar."""
        self.settings["hl3_avisado"] = True
        self.save_settings()
        messagebox.showinfo("HALF_LIFE_3:TRUE" + SIN_TRADUCIR, halflife.MENSAJE)

    def acerca_de(self) -> None:
        v = tk.Toplevel(self.root)
        v.title(tr("Acerca de"))
        v.resizable(False, False)
        c = ttk.Frame(v, padding=18)
        c.pack()
        toques: list[float] = []

        def tocar(_e) -> None:              # huevo de pascua: siete toques seguidos al logo
            ahora = time.monotonic()
            toques[:] = [t for t in toques if ahora - t < 3] + [ahora]
            if len(toques) >= 7:
                toques.clear()
                messagebox.showinfo("HALF_LIFE_3:HOPE" + SIN_TRADUCIR,
                                    tr("¡Un headcrab! Menos mal que traías la palanca."), parent=v)

        if PIL_OK:
            v.foto = ImageTk.PhotoImage(construir_icono(ICONO_ACTUAL, 96))
            v.logo = ttk.Label(c, image=v.foto)
        else:
            v.logo = ttk.Label(c, text="▶" + SIN_TRADUCIR, font=("Segoe UI", 40))
        v.logo.pack()
        v.logo.bind("<Button-1>", tocar)
        ttk.Label(c, text=tr("YTLoader: Fast, Portable & Seamless Downloader\nBasado en yt-dlp.\n\n"
                             "Carpeta de trabajo:\n{0}").format(LA_KASITA), justify="center",
                  wraplength=420).pack(pady=12)
        ttk.Button(c, text="Cerrar", command=v.destroy).pack()
        self._win_acerca = v

    def _on_log_visibility(self, visible: bool) -> None:
        self.view_menu.entryconfigure(0, label="Ocultar registro" if visible else "Mostrar registro")

    def _apply_menu_palette(self, p: Palette) -> None:
        """Aplica colores explícitos a la barra Archivo/Ver, menús y submenús clásicos de Tk."""
        for menu in getattr(self, "_menu_widgets", []):
            try:
                menu.configure(bg=p.surface, fg=p.fg, activebackground=p.select_bg,
                               activeforeground=p.select_fg, disabledforeground=p.fg_muted,
                               selectcolor=p.accent, borderwidth=0, relief="flat",
                               activeborderwidth=0, bd=0)
            except tk.TclError:
                pass
        for w, kw in ((getattr(self, "menubar_frame", None), {"bg": p.surface}),
                      (getattr(self, "menubar_sep", None), {"bg": p.border})):
            try:
                if w is not None:
                    w.configure(**kw)
            except tk.TclError:
                pass
        for btn in getattr(self, "_menubuttons", []):
            try:
                btn.configure(bg=p.surface, fg=p.fg, activebackground=p.select_bg,
                              activeforeground=p.select_fg)
            except tk.TclError:
                pass

    def open_monitor(self) -> None:
        try:
            if self.monitor_win is not None and self.monitor_win.top.winfo_exists():
                self.monitor_win.top.deiconify()
                self.monitor_win.top.lift()
                return
        except tk.TclError:
            pass
        self.monitor_win = MonitorWindow(self)

    def _build_bottom_bar(self) -> None:
        bottom = ttk.Frame(self.root, padding=(8, 4, 8, 8))
        bottom.pack(side="bottom", fill="x")

        row1 = ttk.Frame(bottom)
        row1.pack(fill="x")
        self.progress = ttk.Progressbar(row1, mode="determinate", maximum=100)
        self.progress.pack(side="left", fill="x", expand=True)
        ttk.Label(row1, textvariable=self.status_var, width=40, anchor="e").pack(side="left", padx=(8, 0))

        ttk.Label(bottom, textvariable=self.detail_var, anchor="w").pack(fill="x", pady=(3, 0))

        row2 = ttk.Frame(bottom)
        row2.pack(fill="x", pady=(6, 0))
        ttk.Label(row2, textvariable=self.counts_var).pack(side="left")
        ttk.Checkbutton(row2, text="🛡 Escanear con Windows Defender",
                        variable=self.scan_var).pack(side="left", padx=(16, 0))
        self.start_btn = ttk.Button(row2, text="⏬ Descargar todo", command=lambda: self.start_downloads(None))
        self.start_btn.pack(side="right")
        self.stop_btn = ttk.Button(row2, text="⏹ Detener", command=self.stop_downloads, state="disabled")
        self.stop_btn.pack(side="right", padx=(0, 6))
        self.pause_btn = ttk.Button(row2, text="⏸ Pausar", command=self.pause_downloads, state="disabled")
        self.pause_btn.pack(side="right", padx=(0, 6))
        self.resume_btn = ttk.Button(row2, text="▶ Reanudar", command=self.resume_downloads, state="disabled")
        self.resume_btn.pack(side="right", padx=(0, 6))
        ttk.Button(row2, text="📜 Registro", command=lambda: self.log_window.toggle()).pack(side="right", padx=(0, 6))
        ttk.Button(row2, text="🌐 Navegador", command=self.open_browser).pack(side="right", padx=(0, 6))

    def _build_main_area(self) -> None:
        self.notebook = notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        music_tab = MediaTab(notebook, self, "music", self._saved("music"))
        video_tab = MediaTab(notebook, self, "video", self._saved("video"))
        notebook.add(music_tab, text="🎵 Apartado de Música")
        notebook.add(video_tab, text="🎬 Apartado de Video")
        self.tabs = {"music": music_tab, "video": video_tab}
        self.jd = JDownloaderView(self.root, self)  # oculta hasta elegir «Estilo JDownloader 2»

    def _saved(self, kind: str) -> dict:
        data = self.settings.get(kind)
        return data if isinstance(data, dict) else {}

    # ------------------------------------------------------------ configuración
    def save_settings(self) -> None:
        self.settings = {
            "music": self.tabs["music"].export_settings(),
            "video": self.tabs["video"].export_settings(),
            "scan": bool(self.scan_var.get()),
            "playlist_numbering": bool(self.playlist_numbering_var.get()),
            "cookies": dict(LAS_GAYETITAS),
            "theme": self._tema_a_guardar(),
            "ui_style": self.ui_style,
            "icon": self.icon_cfg,
            "sounds": bool(self.sounds_var.get()),
            "bandeja": bool(self.bandeja_var.get()),
            "velocidad": LAZ_PATITAZ["perfil"],
            "workers": LAZ_PATITAZ["workers"],
            "fps": LOZ_PARPADEOZ["fps"],
            "codec_video": EL_ESPRIMIDOR["modo"],
            "canales_audio": LAS_VOSINAS["modo"],
            "subs_ia": bool(EL_CHIZMOZO["activo"]),
            "subs_ia_modelo": EL_CHIZMOZO["modelo"],
            "caratulas_completas": LAZ_PORTADITAZ["completas"],
            "letras": LA_LETRITA["activa"],
            "hl3_avisado": bool(self.settings.get("hl3_avisado")),
            "notificaciones": bool(self.notif_var.get()),
            "asistente": self.settings.get("asistente", ""),
            "idioma": self.settings.get("idioma", ""),
            "splash": self.settings.get("splash", {}),
            "mensajes": self.settings.get("mensajes", {}),
            "sonidos_eventos": dict(SONIDOS_USUARIO),
            "perfiles_sonido": self.settings.get("perfiles_sonido", {}),
            "formas_avisos": self.settings.get("formas_avisos", {}),
            "avisos_estilo": self.settings.get("avisos_estilo", {}),
            "perfil_sonido": self.settings.get("perfil_sonido", ""),
            "engine": "classic" if self._motor_prestado else self.engine,
            "ffmpeg_custom": FFMPEG_OVERRIDE,
            "juego_lento": self.settings.get("juego_lento", True),
            "companero": self.companero_var.get() if hasattr(self, "companero_var") else "ytlbot",
            "ayudante_visible": bool(self.ayudante_var.get()) if hasattr(self, "ayudante_var") else True,
            "ayudante_voz": bool(self.voz_var.get()) if hasattr(self, "voz_var") else True,
            "ayudante_frente": bool(self.frente_var.get()) if hasattr(self, "frente_var") else True,
            "ayudante_cerebro": self.cerebro_var.get() if hasattr(self, "cerebro_var") else "listo",
            "inocentes_off": self.settings.get("inocentes_off", 0),
            "inocentes_noticia": self.settings.get("inocentes_noticia", 0),
            "inocentes_revelada": self.settings.get("inocentes_revelada", 0),
            "inocentes_creditos": [datetime.now().year, getattr(self, "creditos", self.CREDITOS_INICIALES)],
        }
        save_config(self.settings)

    # ------------------------------------------------- Día de los Inocentes (28 dic)
    # Todo es broma: nada cobra, nada se descarga y ningún botón deja de funcionar. Se apaga en Ver.
    NOTICIAS_INOCENTES = (
        ("🍕", "YTLoader ahora descarga pizza",
         "Pega el enlace de tu pizzería favorita y elige el formato:\nMP3 (Mozzarella), MP4 (Margarita) o MKV (Mucho Queso, Vaya).\n"
         "La calidad máxima es 4K: cuatro quesos."),
        ("💾", "YTLoader 98: edición disquete",
         "Para ahorrar espacio, YTLoader ahora cabe en 183 disquetes de 3½.\n"
         "Instalarlo solo lleva 6 horas y 2 cafés. ¡Por favor, no pierdas el disquete 117!"),
        ("🐢", "Nuevo modo «Tortuga Zen»",
         "Las descargas ahora van a 1 KB por minuto para que disfrutes la espera.\n"
         "Una canción de 3 minutos estará lista para el próximo 28 de diciembre."),
        ("🎤", "YTLoader ahora canta",
         "A partir de hoy, YTLoader canta en voz alta cada canción que descargas.\n"
         "Desafina un poco, pero pone mucho sentimiento."),
        ("🧦", "Descarga calcetines",
         "Gracias a la nueva tecnología TextilStream™, ahora puedes descargar calcetines.\n"
         "Por ahora solo el izquierdo: el derecho llega en la versión 2.0."),
    )
    ANUNCIOS_INOCENTES = (
        ("🎉", "¡¡FELICIDADES!!", "Eres el visitante número 1.000.000 de YTLoader.\n¡Has ganado… absolutamente nada!"),
        ("🐏", "Descarga más RAM gratis", "¿Tu PC va lenta? Descarga 64 GB de RAM con un solo clic.\n100 % real, 0 % verdad."),
        ("👵", "Abuelas de tu zona", "…quieren enseñarte a tejer mientras se descarga tu playlist."),
        ("⚡", "YTLoader PRO", "Descargas 3 veces más rápidas.*\n\n*mentira"),
        ("💿", "¡Oferta de disquetes!", "Compra 10 disquetes premium y llévate el 11 roto totalmente gratis."),
        ("🦷", "Los dentistas odian este truco", "…para descargar MP3. (No tiene nada que ver con dientes.)"),
        ("📶", "Duplica tu internet", "Sopla el router 3 veces mirando al norte.\nFunciona mejor los martes."),
        ("🎧", "Gana un iPod Nano", "Modelo 2005, color «gris nostalgia».\nSolo para los primeros 0 participantes."),
        ("🤖", "¿Tu yt-dlp se siente solo?", "Adopta otro yt-dlp. Come poco y no ladra."),
        ("🧠", "Aprende Tkinter en 3 minutos", "Minuto 1: abrir el editor. Minutos 2 y 3: llorar."),
        ("🔋", "Batería infinita", "Descarga electricidad en formato FLAC sin pérdidas."),
        ("🍪", "Galletas de la abuela", "Esta ventana usa galletas. Las de verdad, con chispas de chocolate."),
    )
    # Sin tope: la broma acaba «comprando YTLoader PRO» en la web (o con Ver en Linux/macOS) o cuando pasa el 28.
    MAX_ANUNCIOS = float("inf")
    MAX_ABIERTOS = 30        # más de 30 ventanas a la vez: se cierra la más vieja (para no ahogar el PC)
    PROB_ANUNCIO = 0.70
    SEGUNDOS_ANUNCIO = 7     # además de los botones, sale uno solo cada 7 s
    # Créditos de mentira: se cobran al descargar y al «comprar» en un anuncio. Nunca bloquean nada: si se acaban,
    # el saldo queda en negativo y la descarga sigue igual.
    CREDITOS_INICIALES = 5000
    COSTO_CANCION = 50
    COSTO_VIDEO = 100
    COSTO_COMPRA_ANUNCIO = 200
    # Cada anuncio sale con un color al azar (texto siempre legible sobre su fondo)
    COLORES_ANUNCIO = (
        {"nombre": "amarillo", "fondo": "#fff36b", "borde": "#d10000", "titulo": "#d10000", "texto": "#222222", "boton": "#d10000", "boton_txt": "#ffffff"},
        {"nombre": "rosado",   "fondo": "#ffc0e3", "borde": "#ff1493", "titulo": "#c2006b", "texto": "#3a0024", "boton": "#ff1493", "boton_txt": "#ffffff"},
        {"nombre": "rojo",     "fondo": "#e00000", "borde": "#ffea00", "titulo": "#ffea00", "texto": "#ffffff", "boton": "#ffea00", "boton_txt": "#a00000"},
        {"nombre": "verde",    "fondo": "#39ff14", "borde": "#006400", "titulo": "#004d00", "texto": "#002b00", "boton": "#006400", "boton_txt": "#ffffff"},
        {"nombre": "azul",     "fondo": "#00bfff", "borde": "#000080", "titulo": "#000080", "texto": "#001a33", "boton": "#000080", "boton_txt": "#ffffff"},
        {"nombre": "morado",   "fondo": "#8a2be2", "borde": "#ff00ff", "titulo": "#ffff66", "texto": "#ffffff", "boton": "#ff00ff", "boton_txt": "#ffffff"},
        {"nombre": "naranja",  "fondo": "#ff8c00", "borde": "#8b0000", "titulo": "#ffffff", "texto": "#2b1200", "boton": "#8b0000", "boton_txt": "#ffffff"},
        {"nombre": "negro",    "fondo": "#111111", "borde": "#00ff00", "titulo": "#00ff00", "texto": "#e0e0e0", "boton": "#00ff00", "boton_txt": "#000000"},
    )
    WEB_PRO = "https://eltender1227.github.io/YTLoader/"
    OPINIONES_FALSAS = (
        "★★★★★ «¡Funcionó! Ahora mi PC vuela. Literalmente, salió por la ventana.» — Doña Rosa, 87 años",
        "★★★★★ «Lo compré tres veces por si acaso.» — Kevin, 12 años",
        "★★★★☆ «Le quito una estrella porque no venía con papas.» — Don Ramiro",
        "★★★★★ «Mi gato lo recomienda.» — Michi, gato",
        "★☆☆☆☆ «No hace nada.» — Alguien que leyó el anuncio",
        "★★★★★ «Después de usarlo, mi abuela ya sabe programar en Tkinter.» — Lupita",
        "★★★★★ «Increíble. No entendí nada, pero increíble.» — Un señor en el bus",
    )
    BOTONES_NAVEGADOR = {
        "◀": "No hay a dónde volver. Estás atrapado en la oferta. 😈",
        "▶": "El futuro está en construcción. Vuelve en 2099.",
        "⟳": "Recargando la oferta… ¡sigue siendo increíble!",
        "🏠": "Tu casa está muy lejos. Mejor compra algo.",
    }

    @staticmethod
    def _dominio_falso(titulo: str) -> str:
        import unicodedata
        base = unicodedata.normalize("NFKD", titulo.lower()).encode("ascii", "ignore").decode()
        base = re.sub(r"[^a-z0-9]+", "-", base).strip("-") or "oferta"
        return f"http://www.{base}.com.ytl/oferta-unica.html"

    def _navegador(self, emoji: str, titulo: str, texto: str) -> None:
        """Navegador web ficticio («YTLoader Explorer 98») con una web inventada para el anuncio. No abre internet.
        El botón «Salir» de la página huye del ratón y es la única salida: la ✕ está desactivada."""
        v = tk.Toplevel(self.root)
        v._inocentes = True  # type: ignore[attr-defined]
        v.title(f"{titulo} - YTLoader Explorer 98")
        v.transient(self.root)
        v.geometry("720x520")
        v.minsize(560, 420)
        v.configure(bg="#c0c0c0")
        barra = tk.Frame(v, bg="#c0c0c0", bd=2, relief="raised")
        barra.pack(fill="x")
        estado = tk.Label(v, text="Listo", anchor="w", bg="#c0c0c0", fg="#000000", bd=1, relief="sunken", font=("Segoe UI", 9))
        for simbolo, frase in self.BOTONES_NAVEGADOR.items():
            tk.Button(barra, text=simbolo, width=3, bg="#c0c0c0", relief="raised", bd=2,
                      command=lambda f=frase: estado.configure(text=f)).pack(side="left", padx=2, pady=3)
        tk.Label(barra, text="Dirección:", bg="#c0c0c0", font=("Segoe UI", 9)).pack(side="left", padx=(8, 2))
        direccion = tk.Entry(barra, font=("Segoe UI", 9), relief="sunken", bd=2)
        direccion.insert(0, self._dominio_falso(titulo))
        direccion.configure(state="readonly")
        direccion.pack(side="left", fill="x", expand=True, padx=(0, 6))
        estado.pack(side="bottom", fill="x")

        pagina = tk.Frame(v, bg="#000080", bd=2, relief="sunken")
        pagina.pack(fill="both", expand=True, padx=4, pady=4)
        aviso = tk.Label(pagina, text="¡¡OFERTA EXCLUSIVA SOLO PARA TI!!", font=("Comic Sans MS", 13, "bold"), fg="#ffff00", bg="#ff0000")
        aviso.pack(fill="x")

        def parpadear(encendido: bool = True) -> None:
            if aviso.winfo_exists():
                aviso.configure(bg="#ff0000" if encendido else "#000080")
                v.after(500, parpadear, not encendido)

        parpadear()
        tk.Label(pagina, text=f"{emoji}  {titulo}  {emoji}", font=("Comic Sans MS", 20, "bold"), fg="#00ff00", bg="#000080").pack(pady=(14, 6))
        tk.Label(pagina, text=texto, font=("Segoe UI", 11), fg="#ffffff", bg="#000080", justify="center", wraplength=600).pack()
        tk.Label(pagina, text="Precio normal: $999.999   →   HOY: ¡¡$100 al día!!", font=("Segoe UI", 11, "bold"),
                 fg="#ffff00", bg="#000080").pack(pady=(12, 4))
        for opinion in random.sample(self.OPINIONES_FALSAS, 2):
            tk.Label(pagina, text=opinion, font=("Segoe UI", 9, "italic"), fg="#c0c0ff", bg="#000080", wraplength=620).pack()
        comprar = tk.Button(pagina, text="🛒 ¡¡COMPRAR AHORA!!", font=("Segoe UI", 12, "bold"), fg="#ffffff", bg="#008000",
                            activebackground="#006000", activeforeground="#ffffff", bd=3, cursor="hand2")
        def comprar_algo() -> None:   # cada compra cuesta 200 créditos (y no compra nada)
            self._gastar_creditos(self.COSTO_COMPRA_ANUNCIO)
            frase = random.choice((
                "Tu carrito está lleno… de nada. 🛒", "Procesando pago con dinero imaginario…", "Error 418: soy una tetera.",
                "Compra completada: has comprado aire. 🌬", "Un duende está revisando tu pedido. Tarda unos 3 a 5 años."))
            estado.configure(text=f"−{self.COSTO_COMPRA_ANUNCIO} créditos 💸  {frase}  ({self._texto_creditos()})")
            self._sonido_emergente()

        comprar.configure(command=comprar_algo)
        comprar.pack(pady=(14, 0))

        # El botón de salir que huye del ratón (se cansa a los 8 intentos y se deja pulsar)
        salir = tk.Button(pagina, text="❌ Salir de esta página", font=("Segoe UI", 9, "bold"), bg="#c0c0c0", bd=2, command=v.destroy)
        huidas = [0]
        salir.place(relx=0.82, rely=0.9, anchor="center")

        def huir(_e=None) -> None:
            if huidas[0] >= 8:
                return
            huidas[0] += 1
            if huidas[0] == 8:
                salir.configure(text="Vaaale, ya me quedo quieto 😮‍💨")
                estado.configure(text="El botón de salir se cansó de correr.")
                return
            salir.place(relx=random.uniform(0.12, 0.88), rely=random.uniform(0.25, 0.92), anchor="center")
            estado.configure(text=random.choice(("¡No te vayas! 🥺", "¡Atrápame si puedes!", "¿Ya te vas? ¡Pero si hay oferta!",
                                                 "Casi… 😜", "¡Por aquí no!", "Esto es más divertido que descargar MP3.")))

        salir.bind("<Enter>", huir)

        # La ✕ de la ventana (y Alt+F4) no cierran: hay que atrapar el botón «Salir», que se rinde a los 8 intentos.
        # Con el teclado también se puede (Tab hasta el botón y Espacio).
        def x_desactivada() -> None:
            estado.configure(text="❌ La X no funciona en las ofertas. ¡Atrapa el botón «Salir»! 😈")
            v.bell()

        v.protocol("WM_DELETE_WINDOW", x_desactivada)
        self.anuncios_abiertos.append(v)
        self._colocar(v, al_azar=False)

    def _iniciar_inocentes(self) -> None:
        if not self.inocentes_var.get():
            return
        if self._pro_comprado_en_web():      # ya «compró» YTLoader PRO hoy (con la app cerrada)
            return
        self._vigilar_compra_pro()
        self._mostrar_marca_pro()
        if not self._anuncios_enlazados:
            for clase in ("TButton", "Button"):
                self.root.bind_class(clase, "<ButtonRelease-1>", self._quizas_anuncio, add="+")
            self._anuncios_enlazados = True
        año = datetime.now().year
        if os.environ.get("YTL_INOCENTES") == "1" or self.settings.get("inocentes_noticia") != año:
            self.settings["inocentes_noticia"] = año
            self.save_settings()
            # Primera vez del año: comunicado oficial (20 s obligatorios); al cerrarlo, la noticia y los anuncios.
            self._comunicado_oficial(lambda: (self._noticia_inocentes(), self._programar_anuncio()))
        else:
            self._programar_anuncio()

    SEGUNDOS_COMUNICADO = 20

    def _comunicado_oficial(self, al_cerrar) -> None:
        """«Comunicado oficial» de que YTLoader pasa a ser de pago. No se puede cerrar hasta pasados 20 s."""
        azul, gris = "#1A1F6B", "#444444"
        v, m = self._ventana_broma("Comunicado oficial de YTLoader", "#ffffff", azul)
        tk.Label(m, text="📢  COMUNICADO OFICIAL", font=("Segoe UI", 18, "bold"), fg=azul, bg="#ffffff").pack(anchor="w")
        tk.Label(m, text=f"YTLoader · 28 de diciembre de {datetime.now().year}", font=("Segoe UI", 9), fg=gris,
                 bg="#ffffff").pack(anchor="w", pady=(0, 10))
        tk.Frame(m, height=2, bg=azul).pack(fill="x", pady=(0, 12))
        tk.Label(m, justify="left", wraplength=520, bg="#ffffff", fg="#222222", font=("Segoe UI", 10), text=(
            "Estimado usuario:\n\n"
            "Tras años ofreciendo YTLoader de forma gratuita, mantener nuestros servidores (que no tenemos) "
            "se ha vuelto insostenible. Además, los devs nos gastamos todo el presupuesto en salchipapas "
            "y no pudimos pagarle a nuestro dev, Claude Sonnet, para la próxima actualización.\n\n"
            "Por ello, a partir de hoy YTLoader pasa a ser un servicio de pago: YTLoader PRO.\n\n"
            "Estos son los cambios que entran en vigor desde este momento:\n\n"
            "  •  La licencia de YTLoader PRO cuesta solo $100 al día.\n"
            "  •  Los usuarios gratuitos verán anuncios mientras usan el programa.\n"
            "  •  Cada descarga consume créditos: 50 por canción y 100 por video.\n"
            "  •  Como regalo de bienvenida, tu cuenta empieza con 5.000 créditos.\n"
            "  •  Para quitar los anuncios, compra YTLoader PRO en eltender1227.github.io.\n\n"
            "Lamentamos las molestias. Esperamos que hayas comprendido las «situaciones» en las que estamos.\n\n"
            "Atentamente,\nEl equipo de YTLoader")).pack(anchor="w")
        boton = ttk.Button(m, state="disabled")
        boton.pack(pady=(16, 0))

        def cerrar() -> None:
            v.grab_release()
            v.destroy()
            if self.inocentes_var.get():   # por si ya «compró» PRO en la web mientras lo leía
                al_cerrar()

        def x_bloqueada() -> None:     # antes de los 20 s no se cierra ni con la ✕ ni con Alt+F4
            if str(boton.cget("state")) == "disabled":
                v.bell()
            else:
                cerrar()

        def cuenta(restan: int) -> None:
            if not v.winfo_exists():
                return
            if restan > 0:
                boton.configure(text=f"Lee el comunicado… podrás cerrarlo en {restan} s")
                v.after(1000, cuenta, restan - 1)
            else:
                boton.configure(text="He leído el comunicado", state="normal", command=cerrar)
                boton.focus_set()

        v.protocol("WM_DELETE_WINDOW", x_bloqueada)
        self.anuncios_abiertos.append(v)   # si la broma se apaga (compra en la web), se cierra con lo demás
        cuenta(self.SEGUNDOS_COMUNICADO)
        self._colocar(v, al_azar=False)
        v.lift()
        try:
            v.grab_set()               # mientras está abierto, no se puede usar la ventana principal
        except tk.TclError:
            pass
        self._sonido_emergente()

    def _set_inocentes(self) -> None:
        """Ver → Bromas del Día de los Inocentes: al desmarcarla se acaba todo y no vuelve en el año."""
        if self.inocentes_var.get():
            self.settings["inocentes_off"] = 0
            self.save_settings()
            self._iniciar_inocentes()
            return
        self._apagar_bromas()

    def _apagar_bromas(self) -> None:
        """Termina la broma (al «comprar YTLoader PRO» o desde Ver) y no vuelve en el año."""
        self.inocentes_var.set(False)
        self._restaurar_raton()
        self.settings["inocentes_off"] = datetime.now().year
        self.save_settings()
        if self._reloj_anuncios is not None:
            self.root.after_cancel(self._reloj_anuncios)
            self._reloj_anuncios = None
        self._quitar_marca_pro()
        for v in self.anuncios_abiertos:
            if v.winfo_exists():
                v.destroy()
        self.anuncios_abiertos.clear()

    @staticmethod
    def _miles(n: int) -> str:
        return f"{n:,}".replace(",", ".")

    def _texto_creditos(self) -> str:
        if self.creditos >= 0:
            return f"💰 Créditos: {self._miles(self.creditos)}"
        return f"⚠ Debes {self._miles(-self.creditos)} créditos — recarga comprando YTLoader PRO"

    def _gastar_creditos(self, cuanto: int) -> None:
        self.creditos -= cuanto
        self.save_settings()
        if self.creditos_lbl is not None and self.creditos_lbl.winfo_exists():
            self.creditos_lbl.configure(text=self._texto_creditos(), fg="#0a8a0a" if self.creditos >= 0 else "#d10000")

    def cobrar_descarga(self, trabajos: list) -> None:
        """Día de los Inocentes: cobra 50 créditos por canción y 100 por video al pulsar descargar (no bloquea)."""
        if not self.inocentes_var.get() or not trabajos:
            return
        canciones = sum(1 for j in trabajos if j.kind == "music")
        videos = len(trabajos) - canciones
        total = canciones * self.COSTO_CANCION + videos * self.COSTO_VIDEO
        self._gastar_creditos(total)
        partes = [f"{canciones} canción(es) × {self.COSTO_CANCION}" if canciones else "",
                  f"{videos} video(s) × {self.COSTO_VIDEO}" if videos else ""]
        c = random.choice(self.COLORES_ANUNCIO)
        v, m = self._ventana_broma("Cobro de créditos", c["fondo"], c["borde"])
        tk.Label(m, text="💸", font=("Segoe UI Emoji", 36), fg=c["texto"], bg=c["fondo"]).pack()
        tk.Label(m, text=f"−{self._miles(total)} créditos", font=("Comic Sans MS", 18, "bold"), fg=c["titulo"],
                 bg=c["fondo"]).pack(pady=(4, 4))
        tk.Label(m, text=" + ".join(p for p in partes if p), font=("Segoe UI", 10), fg=c["texto"], bg=c["fondo"]).pack()
        if self.creditos >= 0:
            saldo = f"Te quedan {self._miles(self.creditos)} créditos."
        else:
            saldo = (f"¡Te quedaste sin créditos! Debes {self._miles(-self.creditos)}.\n"
                     "(La descarga sigue igual… pero que conste en acta.)")
        tk.Label(m, text=saldo, font=("Segoe UI", 10, "bold"), fg=c["texto"], bg=c["fondo"], justify="center").pack(pady=(6, 0))
        tk.Button(m, text="Vale…", font=("Segoe UI", 10, "bold"), fg=c["boton_txt"], bg=c["boton"], command=v.destroy,
                  relief="raised", bd=3).pack(pady=(10, 0))
        self.anuncios_abiertos.append(v)
        self._colocar(v, al_azar=True)
        self._rebotar(v)
        self._sonido_emergente()

    def _pro_comprado_en_web(self) -> bool:
        """¿Dejó la web la nota «ytloader://desactivar-broma» de este año? Entonces se apaga la broma."""
        try:
            año = BROMA_PRO_NOTA.read_text(encoding="utf-8").strip()
        except OSError:
            return False
        try:
            BROMA_PRO_NOTA.unlink()
        except OSError:
            pass
        if año != str(datetime.now().year):
            return False
        self._apagar_bromas()
        self.log("YTLoader PRO «activado» desde la web: broma del Día de los Inocentes desactivada.", "info")
        return True

    def _vigilar_compra_pro(self) -> None:
        """Mientras dura la broma, mira cada 2 s si la web activó YTLoader PRO."""
        if not self.inocentes_var.get():
            return
        if not self._pro_comprado_en_web():
            self.root.after(2000, self._vigilar_compra_pro)

    def revelar_inocentes(self) -> None:
        """Del 29 de diciembre en adelante (o con YTL_INOCENTES=29): si hubo broma ese año, se cuenta la verdad, una vez."""
        hoy = datetime.now()
        forzada = os.environ.get("YTL_INOCENTES") == "29"
        año = hoy.year if (hoy.month == 12 or forzada) else hoy.year - 1      # en enero se refiere al diciembre pasado
        pasado = forzada or (hoy.month, hoy.day) > (12, 28) or hoy.month < 12
        if not pasado or (not forzada and (self.settings.get("inocentes_noticia") != año
                                           or self.settings.get("inocentes_revelada") == año)):
            return
        self.settings["inocentes_revelada"] = año
        self.save_settings()
        v, m = self._ventana_broma("Todo fue una broma", "#ffffff", "#3F48CC")
        tk.Label(m, text="🐣", font=("Segoe UI Emoji", 46), bg="#ffffff").pack()
        tk.Label(m, text="¡Todo fue obra del Día de los Inocentes!", font=("Segoe UI", 16, "bold"), fg="#1A1F6B",
                 bg="#ffffff").pack(pady=(6, 8))
        tk.Label(m, text="El 28 de diciembre fue el Día de los Santos Inocentes.\n\n"
                         "• YTLoader PRO no existe: nadie te cobró nada (ni $100 al día).\n"
                         "• Los anuncios eran de mentira: YTLoader no tiene anuncios ni los tendrá.\n"
                         "• Los créditos tampoco existen: puedes descargar todo lo que quieras.\n"
                         "• YTLoader sigue siendo gratis y de código abierto, como siempre.\n\n"
                         "Gracias por usar YTLoader. ¡Felices fiestas! 🎄",
                 justify="left", bg="#ffffff", fg="#222222").pack()
        ttk.Button(m, text="Jaja, me la creí", command=v.destroy).pack(pady=(16, 0))
        self._colocar(v, al_azar=False)
        self._sonido_emergente()

    def _mostrar_marca_pro(self) -> None:
        if self.marca_pro is not None:
            return
        self.marca_pro = tk.Label(self.root, text="Usted no ha comprado YTLoader PRO ($100 al día).\n"
                                                  "Cómprelo desde eltender1227.github.io",
                                  font=("Segoe UI", 11, "bold italic"), fg=self.theme.palette.fg_muted,
                                  bg=self.theme.palette.surface,
                                  justify="right", cursor="hand2")
        self.marca_pro.place(relx=1.0, rely=0.0, anchor="ne", x=-30, y=100)   # sobre la lista, bajo los encabezados
        self.marca_pro.bind("<Button-1>", lambda _e: webbrowser.open(self.WEB_PRO))
        self.marca_pro.lift()
        self.creditos_lbl = tk.Label(self.root, text=self._texto_creditos(), font=("Segoe UI", 12, "bold"),
                                     fg="#0a8a0a" if self.creditos >= 0 else "#d10000", bg=self.theme.palette.surface)
        self.creditos_lbl.place(relx=1.0, rely=0.0, anchor="ne", x=-30, y=148)
        self.creditos_lbl.lift()

    def _quitar_marca_pro(self) -> None:
        for nombre in ("marca_pro", "creditos_lbl"):
            w = getattr(self, nombre)
            if w is not None:
                w.destroy()
                setattr(self, nombre, None)

    def _ventana_broma(self, titulo: str, fondo: str = "#fff36b", borde: str = "#d10000") -> tuple[tk.Toplevel, tk.Frame]:
        v = tk.Toplevel(self.root)
        v._inocentes = True  # type: ignore[attr-defined]  # sus botones no generan anuncios
        v.title(titulo)
        v.transient(self.root)
        v.resizable(False, False)
        v.configure(bg=fondo)
        marco = tk.Frame(v, bg=fondo, padx=22, pady=18, highlightthickness=4, highlightbackground=borde)
        marco.pack(fill="both", expand=True)
        return v, marco

    VELOCIDAD_REBOTE = 2.0   # píxeles por paso (un paso cada 30 ms ≈ 65 px/s): lento, como el logo del DVD

    def _rebotar(self, v: tk.Toplevel, velocidad: float | None = None) -> None:
        """La ventana empieza a pasearse por la pantalla y rebota en los bordes, como el logo del DVD."""
        v.update_idletasks()
        vel = velocidad or self.VELOCIDAD_REBOTE
        v._rebote = [float(v.winfo_x()), float(v.winfo_y()),   # type: ignore[attr-defined]
                     random.choice((-1, 1)) * vel, random.choice((-1, 1)) * vel]
        if getattr(self, "_reloj_rebote", None) is None:
            self._reloj_rebote = self.root.after(30, self._mover_rebotes)

    def _mover_rebotes(self) -> None:
        """Un solo temporizador mueve todas las ventanas que rebotan; se para cuando no queda ninguna."""
        self._reloj_rebote = None
        ancho_p, alto_p = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        quedan = False
        for v in self.anuncios_abiertos:
            datos = getattr(v, "_rebote", None)
            if datos is None or not v.winfo_exists():
                continue
            quedan = True
            x, y, dx, dy = datos
            ancho, alto = v.winfo_width(), v.winfo_height()
            x, y = x + dx, y + dy
            if x <= 0 or x + ancho >= ancho_p:
                dx = -dx
                x = min(max(x, 0), max(ancho_p - ancho, 0))
            if y <= 0 or y + alto >= alto_p - 40:   # 40 px: sin meterse bajo la barra de tareas
                dy = -dy
                y = min(max(y, 0), max(alto_p - 40 - alto, 0))
            v._rebote = [x, y, dx, dy]   # type: ignore[attr-defined]
            v.geometry(f"+{int(x)}+{int(y)}")
            if getattr(v, "_slime", False):
                self._golpe_slime(v)
        if quedan:
            self._reloj_rebote = self.root.after(30, self._mover_rebotes)

    # Si un slime «te pega» (pasa por encima del puntero), el puntero hace de portero: el slime rebota en él como
    # una pelota. Además el ratón va un poquito más lento durante 5 s (Windows; solo en la sesión, sin guardarse en
    # la configuración de Windows; se restaura del todo al acabar la broma o al cerrar YTLoader).
    VEL_RATON_MINIMA = 4          # escala de Windows 1–20 (10 es lo normal); nunca baja de aquí
    SEGUNDOS_FRENAZO = 5          # 5 s después del último golpe, el ratón vuelve a su velocidad

    @staticmethod
    def _vel_raton(nueva: int | None = None) -> int | None:
        if not ES_BENTANITAS:
            return None
        try:
            import ctypes
            spi = ctypes.windll.user32.SystemParametersInfoW
            if nueva is None:
                actual = ctypes.c_int()
                return actual.value if spi(0x0070, 0, ctypes.byref(actual), 0) else None   # SPI_GETMOUSESPEED
            spi(0x0071, 0, ctypes.c_void_p(int(nueva)), 0)                                  # SPI_SETMOUSESPEED, sin guardar
        except Exception:
            return None
        return nueva

    def _golpe_slime(self, v: tk.Toplevel) -> None:
        px, py = self.root.winfo_pointerxy()
        x, y, ancho, alto = v.winfo_rootx(), v.winfo_rooty(), v.winfo_width(), v.winfo_height()
        if not (x <= px < x + ancho and y <= py < y + alto):
            return
        # Portero: el slime sale despedido en sentido contrario al puntero, como una pelota contra la pared.
        datos = v._rebote   # type: ignore[attr-defined]
        datos[2] = abs(datos[2]) if x + ancho / 2 >= px else -abs(datos[2])
        datos[3] = abs(datos[3]) if y + alto / 2 >= py else -abs(datos[3])
        # Frenazo: como mucho un golpe cada 1,5 s por slime
        ahora = time.monotonic()
        if ahora - getattr(v, "_ultimo_golpe", 0.0) < 1.5:
            return
        v._ultimo_golpe = ahora   # type: ignore[attr-defined]
        if getattr(self, "_vel_raton_original", None) is None:
            original = self._vel_raton()
            if original is None:
                return
            self._vel_raton_original = original
            import atexit
            atexit.register(self._restaurar_raton)     # por si YTLoader se cierra a mitad de la broma
        actual = self._vel_raton() or self._vel_raton_original
        minimo = min(self.VEL_RATON_MINIMA, self._vel_raton_original)
        if actual > minimo:
            self._vel_raton(actual - 1)
            self.log(f"🟢 ¡Un slime te pegó! Tu ratón va más lento ({actual - 1}/20) durante {self.SEGUNDOS_FRENAZO} s.", "warn")
        if getattr(self, "_reloj_raton", None) is not None:
            self.root.after_cancel(self._reloj_raton)
        self._reloj_raton = self.root.after(self.SEGUNDOS_FRENAZO * 1000, self._recuperar_raton)

    def _recuperar_raton(self) -> None:
        self._reloj_raton = None
        self._restaurar_raton()

    def _restaurar_raton(self) -> None:
        original = getattr(self, "_vel_raton_original", None)
        if original is not None:
            self._vel_raton(original)

    def _colocar(self, v: tk.Toplevel, al_azar: bool) -> None:
        v.update_idletasks()
        ancho, alto = v.winfo_width(), v.winfo_height()
        rx, ry, rw, rh = self.root.winfo_rootx(), self.root.winfo_rooty(), self.root.winfo_width(), self.root.winfo_height()
        if al_azar:
            x = rx + random.randint(0, max(0, rw - ancho))
            y = ry + random.randint(0, max(0, rh - alto))
        else:
            x, y = rx + (rw - ancho) // 2, ry + (rh - alto) // 3
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _noticia_inocentes(self) -> None:
        emoji, titulo, texto = random.choice(self.NOTICIAS_INOCENTES)
        v, m = self._ventana_broma("¡Novedad en YTLoader!", "#ffffff")
        tk.Label(m, text=emoji, font=("Segoe UI Emoji", 44), bg="#ffffff").pack()
        rotulo = tk.Label(m, text=titulo, font=("Segoe UI", 15, "bold"), bg="#ffffff", fg="#1A1F6B")
        rotulo.pack(pady=(6, 8))
        cuerpo = tk.Label(m, text=texto, justify="center", wraplength=430, bg="#ffffff", fg="#222222")
        cuerpo.pack()
        botones = tk.Frame(m, bg="#ffffff")
        botones.pack(pady=(16, 0))

        def probar() -> None:   # la broma no termina aquí: se abre la «web» de la novedad
            v.destroy()
            self._navegador(emoji, titulo, texto)

        ttk.Button(botones, text="¡Quiero probarlo!", command=probar).pack(side="left", padx=6)
        ttk.Button(botones, text="Ahora no", command=v.destroy).pack(side="left", padx=6)
        self.anuncios_abiertos.append(v)   # también se cierra cuando acaba la broma
        self._colocar(v, al_azar=False)
        self._sonido_emergente()

    def _quizas_anuncio(self, event) -> None:
        """Tras pulsar un botón (que ya hizo su trabajo): 70 % de que salga un anuncio falso, sin tope."""
        if not self.inocentes_var.get() or self.anuncios_vistos >= self.MAX_ANUNCIOS:
            return
        w = event.widget
        try:
            if not (0 <= event.x < w.winfo_width() and 0 <= event.y < w.winfo_height()):
                return   # soltó el ratón fuera del botón: el botón no se activó
            if getattr(w.winfo_toplevel(), "_inocentes", False):
                return
            texto = str(w.cget("text")).lower()
        except (tk.TclError, AttributeError):
            return
        if any(p in texto for p in ("salir", "detener", "cancelar", "cerrar", "✕")):
            return
        if random.random() < self.PROB_ANUNCIO:
            self.root.after(350, self._mostrar_anuncio)

    def _sonido_emergente(self) -> None:
        """Sonido de ventana emergente del sistema: en Windows, el de «Exclamación» del esquema de sonidos del
        usuario (Panel de control → Sonido); en otros sistemas, el pitido de la ventana. Respeta Ver → Sonidos."""
        if not self.sounds_var.get():
            return
        try:
            if ES_BENTANITAS:
                import winsound
                winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
            else:
                self.root.bell()
        except Exception:
            pass

    def _programar_anuncio(self) -> None:
        """Anuncio automático cada SEGUNDOS_ANUNCIO segundos, aunque no se pulse nada (hasta el tope)."""
        if self._reloj_anuncios is not None:
            self.root.after_cancel(self._reloj_anuncios)

        def tic() -> None:
            self._reloj_anuncios = None
            if not self.inocentes_var.get() or self.anuncios_vistos >= self.MAX_ANUNCIOS:
                return
            hoy = datetime.now()
            if os.environ.get("YTL_INOCENTES") != "1" and (hoy.month, hoy.day) != (12, 28):
                return self._fin_anuncios()      # dieron las 12 de la noche: se acabó el Día de los Inocentes
            self._mostrar_anuncio()
            self._programar_anuncio()

        self._reloj_anuncios = self.root.after(self.SEGUNDOS_ANUNCIO * 1000, tic)

    PROB_BOMBA = 0.15          # 15 % de los anuncios son «bomba»
    SEGUNDOS_BOMBA = 10        # si esperas esto, se desactiva sola
    ANUNCIOS_EXPLOSION = 15    # si le das a la ✕, explota y suelta estos anuncios

    def _anuncio_bomba(self) -> None:
        """Anuncio bomba: con la ✕ explota y suelta 15 anuncios; si esperas 10 s, se desactiva y se cierra sola."""
        negro, rojo = "#111111", "#ff2a2a"
        v, m = self._ventana_broma("💣 ¡¡ANUNCIO BOMBA!!", negro, rojo)
        tk.Label(m, text="💣", font=("Segoe UI Emoji", 40), fg=rojo, bg=negro).pack()
        tk.Label(m, text="¡¡ANUNCIO BOMBA!!", font=("Comic Sans MS", 18, "bold"), fg=rojo, bg=negro).pack(pady=(2, 6))
        tk.Label(m, text="Si la cierras con la ✕, EXPLOTA y suelta 15 anuncios.\nSi esperas, se desactiva sola.",
                 font=("Segoe UI", 10, "bold"), fg="#ffffff", bg=negro, justify="center").pack()
        reloj = tk.Label(m, font=("Consolas", 30, "bold"), fg="#ffd800", bg=negro)
        reloj.pack(pady=(10, 0))
        estado = {"explotó": False}

        def explotar() -> None:
            if estado["explotó"] or not v.winfo_exists():
                return
            estado["explotó"] = True
            for w in m.winfo_children():
                w.destroy()
            m.configure(bg="#ff8c00", highlightbackground="#ffd800")
            v.configure(bg="#ff8c00")
            tk.Label(m, text="💥", font=("Segoe UI Emoji", 54), bg="#ff8c00").pack()
            tk.Label(m, text="¡¡BOOM!!", font=("Comic Sans MS", 26, "bold"), fg="#ffffff", bg="#ff8c00").pack()
            self._sonido_emergente()
            v.after(700, v.destroy)
            for i in range(self.ANUNCIOS_EXPLOSION):   # la metralla: 15 anuncios, uno tras otro
                self.root.after(750 + i * 120, lambda: self._mostrar_anuncio(puede_ser_bomba=False))

        def cuenta(restan: int) -> None:
            if estado["explotó"] or not v.winfo_exists():
                return
            if restan > 0:
                reloj.configure(text=f"00:{restan:02d}")
                v.after(1000, cuenta, restan - 1)
            else:
                reloj.configure(text="✅ Desactivada", fg="#3cff3c", font=("Segoe UI", 18, "bold"))
                v.after(1200, v.destroy)

        v.protocol("WM_DELETE_WINDOW", explotar)   # la ✕ (y Alt+F4) la hacen explotar
        cuenta(self.SEGUNDOS_BOMBA)
        self.anuncios_abiertos.append(v)
        self._colocar(v, al_azar=True)
        self._rebotar(v)
        self._sonido_emergente()

    # Anuncio «ransomware» (de mentira): sale delante de TODO (incluso de otros programas). Si no le das a la ✕ en
    # 5 s, te «roba» todos los créditos. No toca ningún archivo: solo los créditos falsos de la broma.
    PROB_RANSOMWARE = 0.05
    SEGUNDOS_RANSOMWARE = 5

    def _anuncio_ransomware(self) -> None:
        negro, rojo, verde = "#000000", "#ff1a1a", "#33ff33"
        v, m = self._ventana_broma("☠ YTLoader RANSOMWARE ☠", negro, rojo)
        v.attributes("-topmost", True)          # delante de todo
        tk.Label(m, text="☠", font=("Segoe UI Symbol", 60), fg=rojo, bg=negro).pack()
        tk.Label(m, text="¡¡TUS CRÉDITOS HAN SIDO SECUESTRADOS!!", font=("Consolas", 16, "bold"), fg=rojo, bg=negro).pack(pady=(2, 8))
        tk.Label(m, text="Los hackers de las salchipapas van a llevarse TODOS tus créditos.\n"
                         "Rescate: 3 salchipapas y una gaseosa.\n\n"
                         "Ciérrame con la ✕ ANTES de que llegue a cero.",
                 font=("Consolas", 10), fg=verde, bg=negro, justify="center").pack()
        reloj = tk.Label(m, font=("Consolas", 40, "bold"), fg=rojo, bg=negro)
        reloj.pack(pady=(12, 0))
        barra = tk.Label(m, font=("Consolas", 10), fg=verde, bg=negro)
        barra.pack()
        estado = {"robado": False}

        def cerrar() -> None:
            if not v.winfo_exists():
                return
            if not estado["robado"]:
                self.log("🛡 ¡Cerraste el ransomware a tiempo! Tus créditos están a salvo.", "info")
            v.destroy()

        def cuenta(restan: float) -> None:
            if not v.winfo_exists():
                return
            if restan > 0:
                reloj.configure(text=f"{restan:0.1f}")
                hecho = int((1 - restan / self.SEGUNDOS_RANSOMWARE) * 20)
                barra.configure(text="Cifrando créditos [" + "█" * hecho + "·" * (20 - hecho) + "]")
                v.after(100, cuenta, round(restan - 0.1, 1))
                return
            estado["robado"] = True
            robados = max(self.creditos, 0)
            self._gastar_creditos(robados)
            reloj.configure(text="🔒", font=("Segoe UI Symbol", 40))
            barra.configure(text=(f"Se llevaron {self._miles(robados)} créditos. Buena suerte. >:)" if robados
                                  else "Ibas en negativo… los hackers te tienen lástima. :("))
            self._sonido_emergente()
            self.log(f"☠ El ransomware se llevó {self._miles(robados)} créditos.", "warn")
            v.after(3500, cerrar)

        v.protocol("WM_DELETE_WINDOW", cerrar)
        cuenta(float(self.SEGUNDOS_RANSOMWARE))
        self.anuncios_abiertos.append(v)
        v.update_idletasks()                    # en el centro de la pantalla, quieto
        v.geometry(f"+{(v.winfo_screenwidth() - v.winfo_width()) // 2}+{(v.winfo_screenheight() - v.winfo_height()) // 3}")
        v.lift()
        self._sonido_emergente()

    # Anuncio misil: ventana de 600×600. Con la ✕ antes de 10 s, lanza 10 anuncios bomba; si esperas, se cierra seguro.
    PROB_MISIL = 0.07
    SEGUNDOS_MISIL = 10
    BOMBAS_MISIL = 10
    TAMAÑO_MISIL = 600

    def _anuncio_misil(self) -> None:
        fondo, rojo, amarillo = "#0b1a3a", "#ff2a2a", "#ffd800"
        v, m = self._ventana_broma("🚀 ¡¡ANUNCIO MISIL!!", fondo, rojo)
        lado = self.TAMAÑO_MISIL
        v.geometry(f"{lado}x{lado}")
        m.pack_propagate(False)
        centro = tk.Frame(m, bg=fondo)
        centro.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(centro, text="🚀", font=("Segoe UI Emoji", 90), fg=rojo, bg=fondo).pack()
        tk.Label(centro, text="¡¡ANUNCIO MISIL!!", font=("Comic Sans MS", 30, "bold"), fg=rojo, bg=fondo).pack(pady=(4, 10))
        tk.Label(centro, text=f"Si lo cierras con la ✕ antes de tiempo,\nlanza {self.BOMBAS_MISIL} ANUNCIOS BOMBA.\n\n"
                              "Si esperas, el lanzamiento se cancela solo.",
                 font=("Segoe UI", 13, "bold"), fg="#ffffff", bg=fondo, justify="center").pack()
        reloj = tk.Label(centro, font=("Consolas", 54, "bold"), fg=amarillo, bg=fondo)
        reloj.pack(pady=(18, 0))
        estado = {"lanzado": False, "seguro": False}

        def lanzar() -> None:
            if not v.winfo_exists():
                return
            if estado["seguro"]:            # ya pasaron los 10 s: se cierra sin peligro
                v.destroy()
                return
            if estado["lanzado"]:
                return
            estado["lanzado"] = True
            for w in centro.winfo_children():
                w.destroy()
            tk.Label(centro, text="🚀💥", font=("Segoe UI Emoji", 80), fg=amarillo, bg=fondo).pack()
            tk.Label(centro, text="¡¡MISIL LANZADO!!", font=("Comic Sans MS", 32, "bold"), fg=amarillo, bg=fondo).pack()
            self._sonido_emergente()
            v.after(900, v.destroy)
            for i in range(self.BOMBAS_MISIL):   # 10 anuncios bomba, uno tras otro
                self.root.after(950 + i * 250, self._anuncio_bomba)

        def cuenta(restan: int) -> None:
            if estado["lanzado"] or not v.winfo_exists():
                return
            if restan > 0:
                reloj.configure(text=f"00:{restan:02d}")
                v.after(1000, cuenta, restan - 1)
            else:
                estado["seguro"] = True
                reloj.configure(text="✅ Lanzamiento cancelado", fg="#3cff3c", font=("Segoe UI", 22, "bold"))
                v.after(1500, v.destroy)

        v.protocol("WM_DELETE_WINDOW", lanzar)
        cuenta(self.SEGUNDOS_MISIL)
        self.anuncios_abiertos.append(v)
        self._colocar(v, al_azar=True)
        self._rebotar(v)
        self._sonido_emergente()

    # Anuncio slime: con la ✕ se divide en 4 slimes de 1/4 de su tamaño y más rápidos; esos, en 4 de 1/8.
    # Los de 1/8 ya no se dividen: al cerrarlos te dan 50 créditos cada uno (16 × 50 = 800 en total).
    PROB_SLIME = 0.15
    PREMIO_SLIME = 50
    # (ancho, alto, velocidad, rótulo) por generación; 1/4 y 1/8 de la superficie del slime grande
    GENERACIONES_SLIME = ((300, 230, 2.0, "1"), (150, 115, 3.5, "1/4"), (106, 81, 5.0, "1/8"))

    def _anuncio_slime(self, generacion: int = 0, x: int | None = None, y: int | None = None) -> None:
        ancho, alto, velocidad, parte = self.GENERACIONES_SLIME[generacion]
        ultima = generacion == len(self.GENERACIONES_SLIME) - 1
        verde, oscuro, fondo = "#3ddc3d", "#1b7a1b", "#d9ffd9"
        v = tk.Toplevel(self.root)
        v._inocentes = True  # type: ignore[attr-defined]
        v.title("🟢 ¡¡ANUNCIO SLIME!!" if generacion == 0 else
                f"+{self.PREMIO_SLIME} créditos" if ultima else f"Slime {parte}")
        v.resizable(False, False)
        v.transient(self.root)
        v.configure(bg=oscuro)
        lienzo = tk.Canvas(v, width=ancho, height=alto, bg=fondo, highlightthickness=3, highlightbackground=oscuro)
        lienzo.pack()
        e = ancho / 300                # escala
        # El slime: cuerpo, brillo, ojos y boca
        cx, base = ancho / 2, alto - 14 * e
        lienzo.create_oval(cx - 95 * e, base - 120 * e, cx + 95 * e, base + 10 * e, fill=verde, outline=oscuro, width=max(1, 3 * e))
        lienzo.create_rectangle(cx - 95 * e, base - 40 * e, cx + 95 * e, base, fill=verde, outline="")
        lienzo.create_line(cx - 95 * e, base, cx + 95 * e, base, fill=oscuro, width=max(1, 3 * e))
        lienzo.create_oval(cx - 60 * e, base - 100 * e, cx - 35 * e, base - 80 * e, fill="#b6ffb6", outline="")
        for ox in (-30, 30):
            lienzo.create_oval(cx + (ox - 12) * e, base - 75 * e, cx + (ox + 12) * e, base - 45 * e, fill="#ffffff", outline=oscuro)
            lienzo.create_oval(cx + (ox - 5) * e, base - 65 * e, cx + (ox + 5) * e, base - 52 * e, fill="#111111", outline="")
        lienzo.create_arc(cx - 18 * e, base - 45 * e, cx + 18 * e, base - 20 * e, start=200, extent=140, style="arc",
                          outline=oscuro, width=max(1, 2 * e))
        if generacion == 0:
            lienzo.create_text(cx, 22 * e, text="¡¡ANUNCIO SLIME!!", font=("Comic Sans MS", 15, "bold"), fill=oscuro)
            lienzo.create_text(cx, 44 * e, text="Ciérralo… si te atreves", font=("Segoe UI", 9, "italic"), fill=oscuro)
        elif ultima:
            lienzo.create_text(cx, 11, text=f"+{self.PREMIO_SLIME} créditos", font=("Segoe UI", 7, "bold"), fill=oscuro)
        else:
            lienzo.create_text(cx, 12, text=f"slime {parte}", font=("Segoe UI", 8, "bold"), fill=oscuro)

        def cerrar(_e=None) -> None:
            if not v.winfo_exists():
                return
            px, py = v.winfo_x(), v.winfo_y()
            v.destroy()
            if ultima:                              # el más pequeño: premio
                self._gastar_creditos(-self.PREMIO_SLIME)
                self.log(f"🟢 Slime eliminado: +{self.PREMIO_SLIME} créditos.", "info")
                return
            self._sonido_emergente()
            hijo_ancho, hijo_alto = self.GENERACIONES_SLIME[generacion + 1][:2]
            for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):   # se divide en 4, en los cuatro cuartos
                self._anuncio_slime(generacion + 1, px + dx * (hijo_ancho + 20), py + dy * (hijo_alto + 40))

        v.protocol("WM_DELETE_WINDOW", cerrar)   # la ✕ normal de la ventana (y Alt+F4)
        v._slime = True  # type: ignore[attr-defined]   # si pasa por encima del puntero, «pega»
        self.anuncios_abiertos.append(v)
        if x is None:
            self._colocar(v, al_azar=True)
        else:
            v.geometry(f"+{max(int(x), 0)}+{max(int(y), 0)}")
        self._rebotar(v, velocidad)
        if generacion == 0:
            self._sonido_emergente()

    def _mostrar_anuncio(self, puede_ser_bomba: bool = True) -> None:
        if not self.inocentes_var.get() or self.anuncios_vistos >= self.MAX_ANUNCIOS:
            return
        self.anuncios_vistos += 1
        self.anuncios_abiertos = [v for v in self.anuncios_abiertos if v.winfo_exists()]
        while len(self.anuncios_abiertos) >= self.MAX_ABIERTOS:
            self.anuncios_abiertos.pop(0).destroy()
        if self.anuncios_vistos == self.MAX_ANUNCIOS:
            return self._fin_anuncios()
        # El primer anuncio siempre es normal (lleva la pista); la metralla de una explosión nunca es bomba.
        if puede_ser_bomba and self.anuncios_vistos > 1:
            sorteo = random.random()
            if sorteo < self.PROB_BOMBA:
                return self._anuncio_bomba()
            if sorteo < self.PROB_BOMBA + self.PROB_SLIME:
                return self._anuncio_slime()
            if sorteo < self.PROB_BOMBA + self.PROB_SLIME + self.PROB_MISIL:
                return self._anuncio_misil()
            if sorteo < self.PROB_BOMBA + self.PROB_SLIME + self.PROB_MISIL + self.PROB_RANSOMWARE:
                return self._anuncio_ransomware()
        emoji, titulo, texto = random.choice(self.ANUNCIOS_INOCENTES)
        c = random.choice(self.COLORES_ANUNCIO)
        v, m = self._ventana_broma("¡¡OFERTA!! ¡¡OFERTA!!", c["fondo"], c["borde"])
        tk.Label(m, text=emoji, font=("Segoe UI Emoji", 36), fg=c["texto"], bg=c["fondo"]).pack()
        tk.Label(m, text=titulo, font=("Comic Sans MS", 16, "bold"), fg=c["titulo"], bg=c["fondo"]).pack(pady=(4, 6))
        tk.Label(m, text=texto, font=("Segoe UI", 10), fg=c["texto"], bg=c["fondo"], justify="center", wraplength=320).pack()
        boton = tk.Button(m, text="¡¡HAZ CLIC AQUÍ!!", font=("Segoe UI", 11, "bold"), fg=c["boton_txt"], bg=c["boton"],
                          activebackground=c["borde"], activeforeground=c["boton_txt"], relief="raised", bd=3, cursor="hand2")
        boton.pack(pady=(12, 0))

        def clic() -> None:   # abre la «web» del anuncio en el navegador ficticio
            v.destroy()
            self._navegador(emoji, titulo, texto)

        boton.configure(command=clic)
        if self.anuncios_vistos == 1:
            pista = ("¿Harto de anuncios? Compra YTLoader PRO en eltender1227.github.io" if ES_BENTANITAS
                     else "¿Harto? Ver → Bromas del Día de los Inocentes")
            tk.Label(m, text=pista, font=("Segoe UI", 8, "italic"),
                     fg=c["texto"], bg=c["fondo"]).pack(pady=(10, 0))
        tk.Label(m, text=f"Anuncio {self.anuncios_vistos} de ∞", font=("Segoe UI", 8), fg=c["texto"], bg=c["fondo"]).pack(pady=(4, 0))
        self.anuncios_abiertos.append(v)
        self._colocar(v, al_azar=True)
        self._rebotar(v)
        self._sonido_emergente()

    def _fin_anuncios(self) -> None:
        self._restaurar_raton()
        for v in self.anuncios_abiertos:
            if v.winfo_exists():
                v.destroy()
        self.anuncios_abiertos.clear()
        self._quitar_marca_pro()
        v, m = self._ventana_broma("¡Inocente!", "#ffffff")
        tk.Label(m, text="🐣", font=("Segoe UI Emoji", 44), bg="#ffffff").pack()
        tk.Label(m, text="¡Inocente, inocente!", font=("Segoe UI", 16, "bold"), fg="#1A1F6B", bg="#ffffff").pack(pady=(6, 8))
        tk.Label(m, text="Hoy es 28 de diciembre, Día de los Santos Inocentes.\nYTLoader no tiene anuncios ni los tendrá, y sigue siendo gratis.\n"
                         "Ya no saldrán más anuncios. ¡Felices fiestas! 🎄",
                 justify="center", bg="#ffffff", fg="#222222").pack()
        ttk.Button(m, text="Jaja, vale", command=v.destroy).pack(pady=(14, 0))
        self._colocar(v, al_azar=False)
        self.sounds.play("startup")

    # ------------------------------------------------------- ffmpeg alternativo
    def change_ffmpeg(self) -> None:
        """Archivo → Usar otro ffmpeg…: elige un ffmpeg.exe (p. ej. una versión anterior o nightly) y lo valida."""
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No se puede cambiar ffmpeg con una descarga en curso.\n"
                                           "Espera a que termine o pulsa «Detener».")
            return
        ruta = filedialog.askopenfilename(
            parent=self.root, title="Elige el ejecutable de ffmpeg",
            filetypes=[("ffmpeg", "ffmpeg*.exe ffmpeg"), ("Ejecutables", "*.exe"), ("Todos", "*")] if ES_BENTANITAS
            else [("ffmpeg", "ffmpeg*"), ("Todos", "*")])
        if not ruta:
            return
        ok, detalle = comprobar_ffmpeg(ruta)
        if not ok:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"Ese archivo no sirve como ffmpeg:\n{detalle}")
            return
        if ffprobe_junto(ruta) is None:
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "Aviso: no encuentro ffprobe junto a ese ffmpeg.\n"
                                              "Se usará el ffprobe incluido o el del sistema.")
        set_ffmpeg_custom(ruta)
        self.save_settings()
        self.log(f"⚙ ffmpeg alternativo: {ruta}", "info")
        self.log(f"   {detalle}", "dim")

    def reset_ffmpeg(self) -> None:
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No se puede cambiar ffmpeg con una descarga en curso.")
            return
        set_ffmpeg_custom("")
        self.save_settings()
        self.log("⚙ Vuelto al ffmpeg incluido", "info")

    # ------------------------------------------------------- motor de descarga
    def make_manager(self, engine: str) -> DownloadManager:
        return YtlMdsManager(self.events) if engine == "ytl-mds" else DownloadManager(self.events)

    def change_engine(self, engine: str) -> None:
        """Archivo → Motor de descarga. No se permite cambiar con una descarga en curso."""
        if engine == self.engine:
            return
        if self.manager.running:
            self.engine_var.set(self.engine)
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No se puede cambiar de motor con una descarga en curso.\n"
                                           "Espera a que termine o pulsa «Detener».")
            return
        if engine == "ytl-mds":
            ok, why = mds_available()
            if not ok:
                self.engine_var.set(self.engine)
                messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se puede usar ytl-mds:\n{why}\n\nSe sigue con el motor clásico.")
                return
        self.engine = engine
        self._motor_prestado = False
        self.manager = self.make_manager(engine)
        self.save_settings()
        self.log(f"⚙ Motor de descarga: {ENGINES[engine]}", "info")
        if engine == "ytl-mds":
            self.log("   Directos, listas en un solo elemento, subtítulos, multiaudio, cookies y formatos extra "
                     "siguen usando el motor clásico.", "dim")
        self.status_var.set(f"Motor: {ENGINES[engine]}")

    # --------------------------------------------------------------------- log
    def log(self, text: str, tag: str | None = None) -> None:
        try:
            self.log_window.write(tr(text), tag)
        except Exception:
            pass

    def _on_callback_error(self, exc, val, tb) -> None:
        text = "".join(traceback.format_exception(exc, val, tb))
        write_crash_log(text)
        self.log("Error interno (guardado en error_log.txt):\n" + text, "error")
        abrir_informador(text)

    def _startup_checks(self) -> None:
        self.log(f"Carpeta de la aplicación: {LA_KASITA}", "dim")
        if EL_CHALAM.is_file():
            self.log(f"{EL_CHALAM.name} localizado ✔", "ok")
        else:
            self.log(f"⚠ Falta {EL_CHALAM.name}: ponlo en la carpeta del programa para descargar.", "warn")
        self.log(f"Motor de descarga: {ENGINES[self.engine]}", "info")
        if FFMPEG_OVERRIDE:
            self.log(f"ffmpeg alternativo: {FFMPEG_OVERRIDE}", "info")
        if self._engine_warning:
            self.log(f"⚠ ytl-mds no está disponible ({self._engine_warning}); se usa el motor clásico.", "warn")
        if ffmpeg_path() is None:
            self.log(f"⚠ No se encontró ffmpeg{EXE}: sin él no se podrán convertir formatos.", "warn")
        if find_defender() is None:
            self.log("⚠ No se encontró MpCmdRun.exe: el escaneo se omitirá.", "warn")
        runtime_name, _runtime_path = js_runtime()
        if runtime_name:
            self.log(f"Runtime de JavaScript para YouTube: {runtime_name} ✔", "ok")
        else:
            self.log(f"⚠ {JS_MISSING_MSG} (yt-dlp ≥ 2025.11 lo necesita).", "warn")
        if not PIL_OK:
            self.log("⚠ Pillow no está instalado: no se mostrarán miniaturas (pip install pillow).", "warn")
        if not PSUTIL_OK:
            self.log("ℹ Para ver la actividad real de lectura/escritura del disco instala psutil: pip install psutil.", "dim")

        def read_version() -> None:
            try:
                result = subprocess.run([str(EL_CHALAM), "--version"], stdin=subprocess.DEVNULL, capture_output=True,
                                        text=True, encoding="utf-8", errors="replace", timeout=60,
                                        creationflags=NO_WINDOW, cwd=str(LA_KASITA))
                version = result.stdout.strip()
                if version:
                    self.events.put(("log", f"yt-dlp versión {version}", "dim"))
            except Exception:
                pass

        threading.Thread(target=read_version, daemon=True).start()

    # ---- actualizador de YTLoader (GitHub Releases)
    def check_app_update(self, manual: bool = False) -> None:
        if getattr(self, "_checking_app_update", False):
            return
        if GITHUB_REPO.startswith("TU_USUARIO"):
            if manual:
                messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Configura GITHUB_REPO en el código (formato usuario/repositorio).")
            return
        self._checking_app_update = True

        def work() -> None:
            info, err = None, ""
            try:
                info = fetch_latest_release()
            except Exception as exc:  # sin internet, repo sin releases, límite de la API…
                err = str(exc)
            self.events.put(("app_update", info, manual, err, self._version_ytdlp()))

        threading.Thread(target=work, daemon=True).start()

    def _version_ytdlp(self) -> tuple[str, str]:
        """(versión instalada, última publicada) de yt-dlp; "" si no se pudo saber. Se llama desde un hilo."""
        local = ultima = ""
        try:
            r = subprocess.run([str(EL_CHALAM), "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=60, creationflags=NO_WINDOW,
                               cwd=str(LA_KASITA))
            local = r.stdout.strip().splitlines()[0] if r.stdout.strip() else ""
        except Exception:
            pass
        try:
            ultima = fetch_latest_release("yt-dlp/yt-dlp")["tag"]
        except Exception:
            pass
        return local, ultima

    def _on_app_update_result(self, info, manual: bool, err: str, ytdlp: tuple[str, str] = ("", "")) -> None:
        self._checking_app_update = False
        app_nueva = info is not None and info["version"] > _parse_version(APP_VERSION)
        local, ultima = ytdlp
        ytdlp_nueva = bool(local and ultima) and _parse_version(ultima) > _parse_version(local)
        if app_nueva or ytdlp_nueva:
            abrir = lambda: self.ventana_actualizaciones(info if app_nueva else None, local,   # noqa: E731
                                                         ultima if ytdlp_nueva else "")
            partes = ([f"YTLoader {info['tag'].lstrip('v')}"] if app_nueva else []) + (
                [f"yt-dlp {ultima}"] if ytdlp_nueva else [])
            # Al arrancar, una notificación (clic → la ventana con los botones); si se pidió a mano, la ventana
            if manual or self.notificar("Hay actualizaciones", " y ".join(partes) + " ya están disponibles. "
                                        "Haz clic aquí para verlas.", segundos=15, al_clic=abrir) is None:
                abrir()
            return
        if not manual:
            return
        if info is None:
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, f"No se pudo buscar actualizaciones de YTLoader.\n\n{err}")
            return
        texto = f"Todo está al día.\n\nYTLoader {APP_VERSION}"
        texto += f"\nyt-dlp {local}" if local else "\nyt-dlp: no se pudo leer su versión"
        messagebox.showinfo(NONBRE_DEL_CHUNCHE, texto)

    def ventana_actualizaciones(self, info, ytdlp_local: str, ytdlp_nueva: str) -> None:
        """Avisa de lo que hay nuevo: YTLoader y/o yt-dlp, cada uno con su botón."""
        vieja = getattr(self, "_win_actualizaciones", None)
        if vieja is not None and vieja.winfo_exists():
            vieja.destroy()
        p = self.theme.palette
        fuente = p.font or "Segoe UI"
        v = tk.Toplevel(self.root)
        self._win_actualizaciones = v
        v.title("Actualizaciones disponibles")
        v.configure(bg=p.bg)
        v.resizable(False, False)
        v.transient(self.root)
        tk.Frame(v, bg=p.accent, height=4).pack(fill="x")
        cuerpo = tk.Frame(v, bg=p.bg, padx=20, pady=14)
        cuerpo.pack(fill="both", expand=True)
        tk.Label(cuerpo, text="⬆ Actualizaciones disponibles", font=(fuente, 13, "bold"), bg=p.bg,
                 fg=p.fg).pack(anchor="w", pady=(0, 10))

        def seccion(titulo: str, linea: str, notas: str = "") -> tk.Frame:
            caja = tk.Frame(cuerpo, bg=p.surface, padx=14, pady=10, highlightthickness=1, highlightbackground=p.border)
            caja.pack(fill="x", pady=(0, 10))
            tk.Label(caja, text=titulo, font=(fuente, 11, "bold"), bg=p.surface, fg=p.fg).pack(anchor="w")
            tk.Label(caja, text=linea, font=(fuente, 10), bg=p.surface, fg=p.fg_muted).pack(anchor="w", pady=(2, 0))
            if notas:
                tk.Label(caja, text=notas, font=(fuente, 9), bg=p.surface, fg=p.fg, justify="left",
                         wraplength=460).pack(anchor="w", pady=(6, 0))
            return caja

        if info is not None:
            # Notas de la release sin los símbolos de Markdown (##, **, `)
            limpias = "\n".join(l for l in info["notes"].splitlines() if not l.lstrip().startswith("#"))
            limpias = re.sub(r"\n{3,}", "\n\n", limpias.replace("**", "").replace("`", "")).strip()
            notas = limpias[:400] + ("…" if len(limpias) > 400 else "")
            caja = seccion(f"YTLoader {info['tag'].lstrip('v')}", f"Tienes la {APP_VERSION}.", notas)
            if info["asset_url"]:
                def instalar() -> None:
                    if self.manager.running:
                        messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Espera a que terminen las descargas y vuelve a intentarlo.",
                                            parent=v)
                        return
                    v.destroy()
                    self._descargar_actualizacion(info)

                ttk.Button(caja, text="Descargar e instalar", command=instalar).pack(anchor="e", pady=(8, 0))
            else:
                ttk.Button(caja, text="Abrir la página de descarga",
                           command=lambda: webbrowser.open(info["page"])).pack(anchor="e", pady=(8, 0))
        if ytdlp_nueva:
            caja = seccion(f"yt-dlp {ytdlp_nueva}",
                           f"Tienes la {ytdlp_local}. Las versiones nuevas arreglan descargas de YouTube, TikTok y otros "
                           "sitios cuando cambian.")
            boton = ttk.Button(caja, text="Actualizar yt-dlp")

            def actualizar() -> None:
                if self.manager.running:
                    messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Espera a que terminen las descargas para actualizar yt-dlp.",
                                        parent=v)
                    return
                boton.configure(text="Actualizando… (ver registro)", state="disabled")
                self._boton_ytdlp = boton
                self.update_ytdlp()

            boton.configure(command=actualizar)
            boton.pack(anchor="e", pady=(8, 0))
        ttk.Button(cuerpo, text="Ahora no", command=v.destroy).pack(anchor="e")
        v.bind("<Escape>", lambda _e: v.destroy())
        v.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - v.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - v.winfo_reqheight()) // 3
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        if getattr(self, "avisos", None) is not None:
            self.avisos.sonar("info")

    def _descargar_actualizacion(self, info) -> None:
        self.notificar(f"Descargando YTLoader {info['tag'].lstrip('v')}",
                       "La nueva versión se instalará sola al terminar. Puedes seguir usando YTLoader.",
                       progreso=0, segundos=None, al_clic=lambda: None)
        self.status_var.set(f"Descargando YTLoader {info['tag']}…")
        self.log(f"⬆ Descargando actualización {info['tag']}…", "info")

        def download() -> None:
            import hashlib
            try:
                dest = Path(tempfile.gettempdir()) / info["asset_name"]
                req = urllib.request.Request(info["asset_url"], headers={"User-Agent": "YTLoader-updater"})
                sha = hashlib.sha256()
                with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as fh:
                    total = int(resp.headers.get("Content-Length") or 0)
                    bajado, ultimo = 0, -1
                    while True:
                        chunk = resp.read(1024 * 256)
                        if not chunk:
                            break
                        fh.write(chunk)
                        sha.update(chunk)
                        bajado += len(chunk)
                        pct = int(bajado * 100 / total) if total else -1
                        if pct != ultimo:
                            ultimo = pct
                            self.events.put(("app_dl", pct))
                if info["sha256"] and sha.hexdigest().lower() != info["sha256"]:
                    dest.unlink(missing_ok=True)
                    raise RuntimeError("El archivo descargado no coincide con el hash SHA-256 publicado.")
                self.events.put(("app_install", dest))
            except Exception as exc:
                self.events.put(("log", f"No se pudo descargar la actualización: {exc}", "error"))
                self.events.put(("statusbar", "Error al descargar la actualización"))
                self.events.put(("app_dl", -2))

        threading.Thread(target=download, daemon=True).start()

    def _launch_installer(self, path: Path) -> None:
        try:
            subprocess.Popen([str(path), "/SILENT", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"],
                             cwd=str(path.parent))
        except Exception as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo iniciar el instalador:\n{exc}")
            return
        self.on_close()

    # ---- Ver → Personalizar…: tema, estilo, icono, avisos y sonidos en un solo panel
    def _temas_disponibles(self) -> list[tuple[str, str]]:
        temas = [("Modo claro", "light"), ("Modo oscuro", "dark"), ("Frutiger Aero (azul cristal)", "aero"),
                 ("Frutiger Metro", "metro"), ("macOS Glass (claro)", "macglass"), ("YTLoader (azul y amarillo)", "ytloader")]
        temas += [(nombre, ident) for ident, nombre in TEMAS_PERSONALIZADOS.items()]
        return temas

    def abrir_personalizar(self, pestaña: str = "apariencia") -> None:
        viejo = getattr(self, "_win_personalizar", None)
        if viejo is not None and viejo.winfo_exists():
            if pestaña == getattr(viejo, "_pestaña_inicial", pestaña):
                viejo.lift()
                return
            viejo.destroy()
        p = self.theme.palette
        fuente = p.font or "Segoe UI"
        v = tk.Toplevel(self.root)
        v._pestaña_inicial = pestaña  # type: ignore[attr-defined]
        self._win_personalizar = v
        v.title("Personalizar YTLoader")
        v.configure(bg=p.bg)
        v.resizable(False, False)
        v.transient(self.root)
        tk.Label(v, text="🎨 Personalizar YTLoader", font=(fuente, 13, "bold"), bg=p.bg, fg=p.fg,
                 anchor="w").pack(fill="x", padx=14, pady=(12, 4))
        pestañas = ttk.Notebook(v)
        pestañas.pack(fill="both", expand=True, padx=8, pady=(4, 0))

        def hoja_nueva(titulo: str) -> tk.Frame:
            h = tk.Frame(pestañas, bg=p.bg, padx=14, pady=12)
            pestañas.add(h, text=titulo)
            return h

        def rotulo(padre, texto: str, negrita: bool = False, gris: bool = False) -> tk.Label:
            return tk.Label(padre, text=texto, bg=p.bg, fg=p.fg_muted if gris else p.fg, anchor="w", justify="left",
                            font=(fuente, 10 if negrita else 9, "bold" if negrita else "normal"), wraplength=440)

        def reabrir(en: str) -> None:
            """Los colores de este panel son del tema de cuando se abrió: tras cambiar de tema se vuelve a abrir."""
            x, y = v.winfo_x(), v.winfo_y()
            v.destroy()
            self.abrir_personalizar(en)
            nuevo = self._win_personalizar
            nuevo.update_idletasks()
            nuevo.geometry(f"+{x}+{y}")

        # -- Apariencia: tema, estilo de interfaz e icono de la aplicación
        ap = hoja_nueva("🖌 Apariencia")
        rotulo(ap, "Tema", negrita=True).pack(fill="x")
        rotulo(ap, "Los colores y la letra de todas las ventanas de YTLoader.", gris=True).pack(fill="x", pady=(0, 6))
        fila = tk.Frame(ap, bg=p.bg)
        fila.pack(fill="x")
        nombres = dict(self._temas_disponibles())
        tema_var = tk.StringVar(value=next((n for n, i in nombres.items() if i == self.theme.mode), self.theme.mode))

        def cargar_temas() -> None:
            nombres.clear()
            nombres.update(dict(self._temas_disponibles()))
            combo_tema.configure(values=list(nombres))

        combo_tema = ttk.Combobox(fila, textvariable=tema_var, values=list(nombres), state="readonly", width=32,
                                  postcommand=cargar_temas)
        combo_tema.pack(side="left")

        def elegir_tema(_e=None) -> None:
            ident = nombres.get(tema_var.get())
            if ident and ident != self.theme.mode:
                self._set_theme(ident)
                self._fill_theme_menu()
                reabrir("apariencia")

        combo_tema.bind("<<ComboboxSelected>>", elegir_tema)
        ttk.Button(fila, text="Claro / oscuro",
                   command=lambda: (self._toggle_theme(), reabrir("apariencia"))).pack(side="left", padx=(6, 0))
        fila2 = tk.Frame(ap, bg=p.bg)
        fila2.pack(fill="x", pady=(6, 0))
        ttk.Button(fila2, text="Crear tema…", command=self.crear_tema).pack(side="left")
        ttk.Button(fila2, text="Importar tema…", command=self.importar_tema).pack(side="left", padx=(6, 0))
        ttk.Button(fila2, text="📦 Guardar todo (.ytltema)…", command=self.exportar_personalizacion
                   ).pack(side="left", padx=(6, 0))
        ttk.Button(fila2, text="Abrir carpeta de temas", command=self._open_themes_dir).pack(side="left", padx=(6, 0))

        ttk.Separator(ap).pack(fill="x", pady=12)
        rotulo(ap, "Estilo de interfaz", negrita=True).pack(fill="x")
        rotulo(ap, "Cómo se ordena la ventana principal.", gris=True).pack(fill="x", pady=(0, 6))
        for texto_estilo, valor in (("Clásico (YTLoader)", "classic"), ("Estilo JDownloader 2", "jd2")):
            ttk.Radiobutton(ap, text=texto_estilo, value=valor, variable=self.style_var,
                            command=lambda: self._set_ui_style(self.style_var.get())).pack(anchor="w")

        ttk.Separator(ap).pack(fill="x", pady=12)
        rotulo(ap, "Icono de la aplicación", negrita=True).pack(fill="x")
        rotulo(ap, "El de la barra de tareas y la barra de título.", gris=True).pack(fill="x", pady=(0, 6))
        ttk.Button(ap, text="Cambiar icono de la app…", command=self.open_icon_chooser).pack(anchor="w")
        ttk.Checkbutton(ap, text="Mostrar YTLoader en la bandeja del sistema (junto al reloj)",
                        variable=self.bandeja_var, command=self._set_bandeja).pack(anchor="w", pady=(8, 0))
        ttk.Checkbutton(ap, text=f"Iniciar YTLoader al {'arrancar ' if ES_BENTANITAS else ''}{NOMBRE_INICIO} "
                                 f"({'oculto en la bandeja' if TrayIcon.available() else 'minimizado'})",
                        variable=self.inicio_var, command=self._set_inicio).pack(anchor="w", pady=(4, 0))

        # -- Avisos: la imagen de cada tipo de aviso
        av = hoja_nueva("💬 Avisos")
        rotulo(av, "Iconos de los avisos", negrita=True).pack(fill="x")
        rotulo(av, "Elige una de las 10 formas para cada tipo de aviso, o pon una imagen propia "
                   "(.ico, .png, .jpg, .gif, .bmp o .webp).", gris=True).pack(fill="x", pady=(0, 8))
        pruebas = {
            "info": lambda: messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Así se ve un aviso de información.", parent=v),
            "advertencia": lambda: messagebox.showwarning(NONBRE_DEL_CHUNCHE, "Así se ve un aviso de atención.", parent=v),
            "error": lambda: messagebox.showerror(NONBRE_DEL_CHUNCHE, "Así se ve un aviso de error.", parent=v),
            "pregunta": lambda: messagebox.askyesno(NONBRE_DEL_CHUNCHE, "¿Así se ve un aviso de pregunta?", parent=v),
        }
        nombres_aviso = {"info": "Información", "advertencia": "Atención", "error": "Error", "pregunta": "Pregunta"}
        avisos = self.avisos
        for tipo in AvisosYTL.TIPOS:
            fila = tk.Frame(av, bg=p.surface, highlightthickness=1, highlightbackground=p.border, padx=10, pady=8)
            fila.pack(fill="x", pady=3)
            lienzo = tk.Canvas(fila, width=44, height=44, bg=p.surface, highlightthickness=0)
            lienzo.pack(side="left")
            tk.Label(fila, text=nombres_aviso[tipo], bg=p.surface, fg=p.fg, font=(fuente, 10, "bold"),
                     width=11, anchor="w").pack(side="left", padx=(10, 0))
            ttk.Button(fila, text="Probar", command=pruebas[tipo]).pack(side="right", padx=(6, 0))
            b_cambiar = ttk.Button(fila, text="Cambiar icono…")
            b_cambiar.pack(side="right")
            descripcion = tk.Label(fila, bg=p.surface, fg=p.fg_muted, font=(fuente, 9), anchor="w")
            descripcion.pack(side="left", padx=(4, 0))

            def pintar(tipo=tipo, lienzo=lienzo, descripcion=descripcion) -> None:
                avisos.dibujar_icono(lienzo, tipo, p, fondo=p.surface)
                descripcion.configure(text="Imagen propia" if icono_aviso_propio(tipo)
                                      else dict(FORMAS_AVISO)[avisos.forma(tipo)])

            def cambiar(tipo=tipo, pintar=pintar) -> None:
                if not PIL_OK:
                    messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Para cambiar los iconos hace falta Pillow "
                                                   "(python -m pip install pillow).", parent=v)
                    return
                IconoAvisoDialog(self, tipo, v, al_aplicar=pintar)

            b_cambiar.configure(command=cambiar)
            pintar()

        # -- Mensajes: el «Servicio de mensajes para YTLoader» (notificaciones de abajo a la derecha)
        ms = hoja_nueva("✉ Mensajes")
        rotulo(ms, "✉ " + SERVICIO_MENSAJES, negrita=True).pack(fill="x")
        rotulo(ms, "Los mensajes que salen abajo a la derecha: al descargar en segundo plano, al terminar si no "
                   "estás mirando YTLoader y cuando hay actualizaciones.", gris=True).pack(fill="x", pady=(0, 6))
        fila_n = tk.Frame(ms, bg=p.bg)
        fila_n.pack(fill="x")
        ttk.Checkbutton(fila_n, text="Activar el servicio de mensajes", variable=self.notif_var,
                        command=self.save_settings).pack(side="left")
        ttk.Button(fila_n, text="Probar un mensaje", command=self.probar_notificacion).pack(side="right")
        previa_m = tk.Label(ms, bg=p.bg, bd=0)
        previa_m.pack(pady=(10, 8))
        nombres_est = {"tema": "Del tema", **ESTILOS_DISENO}

        def guardar_mensajes(**cambios) -> None:
            actual = mensajes_cfg(self.settings.get("mensajes"))
            actual.update(cambios)
            self.settings["mensajes"] = {"estilo": actual["estilo"], "colores": dict(actual["colores"]),
                                         "pos": {k: list(v) for k, v in actual["pos"].items()},
                                         "escala": {k: list(v) for k, v in actual["escala"].items()},
                                         "barra": actual["barra"], "icono": actual["icono"]}
            self.save_settings()
            ver_mensaje()

        def muestra_mensaje(alto_fijo: int | None = None):
            actual = mensajes_cfg(self.settings.get("mensajes"))
            col = colores_mensaje(actual["estilo"], self.theme.palette, actual["colores"])
            try:
                icono = icono_mensajes(actual, self.icon_cfg, 64)
            except Exception:
                icono = None
            datos = {"remitente": SERVICIO_MENSAJES, "titulo": "Seguimos descargando",
                     "texto": "YTLoader está corriendo en segundo plano, tómate un café mientras",
                     "tip": "tip: " + TIPS_YTL[0]}
            e = elementos_mensaje(actual["estilo"], col, datos, icono, 62, barra=actual["barra"])
            if alto_fijo is None:          # la vista previa ya con los tamaños elegidos (el editor los aplica él)
                e = escalar_elementos(e, actual["escala"], rehacer_icono_barra(
                    self.icon_cfg, lambda w, h: barra_mensaje(actual["barra"], actual["estilo"], w, h, 62, 0, col),
                    actual))
            alto = alto_fijo or max(actual["pos"][k][1] + img.height for k, img in e.items()) + 10
            fondo = fondo_mensaje(actual["estilo"], MENSAJE_ANCHO, alto, col, actual["pos"]["barra"][1] - 14)
            return actual, col, e, fondo

        def ver_mensaje() -> None:
            try:
                actual, _col, e, fondo = muestra_mensaje()
                img = fondo.copy()
                for k, im in e.items():
                    pegar(img, im, *actual["pos"][k])
                from PIL import ImageDraw as _PD

                d = _PD.Draw(img)      # la ✕ roja, como en el mensaje de verdad
                d.rectangle((img.width - 34, 4, img.width - 4, 32), fill="#E81123")
                d.line((img.width - 25, 12, img.width - 13, 24), fill="#FFFFFF", width=2)
                d.line((img.width - 25, 24, img.width - 13, 12), fill="#FFFFFF", width=2)
                previa_m._foto = ImageTk.PhotoImage(img)  # type: ignore[attr-defined]
                previa_m.configure(image=previa_m._foto)
            except Exception:
                write_crash_log(traceback.format_exc())

        fila_e = tk.Frame(ms, bg=p.bg)
        fila_e.pack(fill="x")
        tk.Label(fila_e, text="Estilo:", bg=p.bg, fg=p.fg, font=(fuente, 9)).pack(side="left")
        estilo_m = tk.StringVar(value=nombres_est[mensajes_cfg(self.settings.get("mensajes"))["estilo"]])
        cb_m = ttk.Combobox(fila_e, textvariable=estilo_m, values=list(nombres_est.values()), state="readonly",
                            width=17)
        cb_m.pack(side="left", padx=(4, 0))
        cb_m.bind("<<ComboboxSelected>>", lambda _e: guardar_mensajes(
            estilo=next(k for k, n in nombres_est.items() if n == estilo_m.get()), colores={}))

        def mover_mensaje() -> None:
            actual, col, e, fondo = muestra_mensaje(MENSAJE_ALTO_EDITOR)
            EditorDisposicion(self, v, "Mover elementos de los mensajes", fondo, e, actual["pos"],
                              MENSAJE_POS_DEFECTO, MENSAJE_NOMBRES,
                              lambda pos, escala: guardar_mensajes(pos={k: tuple(x) for k, x in pos.items()},
                                                                   escala={k: tuple(x) for k, x in escala.items()}),
                              escala=actual["escala"],
                              rehacer=rehacer_icono_barra(self.icon_cfg, lambda w, h: barra_mensaje(
                                  actual["barra"], actual["estilo"], w, h, 62, 0, col), actual))

        ttk.Button(fila_e, text="✥ Mover elementos…", command=mover_mensaje).pack(side="left", padx=(12, 0))

        fila_c = tk.Frame(ms, bg=p.bg)
        fila_c.pack(fill="x", pady=(8, 0))
        tk.Label(fila_c, text="Colores:", bg=p.bg, fg=p.fg, font=(fuente, 9)).pack(side="left")
        for campo, texto_c in (("c1", "Fondo 1"), ("c2", "Fondo 2"), ("texto", "Texto"), ("relleno", "Barra")):
            def cambiar_color(campo=campo, texto_c=texto_c) -> None:
                actual = mensajes_cfg(self.settings.get("mensajes"))
                base = colores_mensaje(actual["estilo"], self.theme.palette, actual["colores"])[campo]
                _rgb, hexa = colorchooser.askcolor(color=base, parent=v, title=f"Color de los mensajes: {texto_c}")
                if hexa:
                    colores = dict(actual["colores"])
                    colores[campo] = hexa.upper()
                    guardar_mensajes(colores=colores)

            ttk.Button(fila_c, text=texto_c, command=cambiar_color).pack(side="left", padx=(4, 0))
        ttk.Button(fila_c, text="Colores del estilo",
                   command=lambda: guardar_mensajes(colores={})).pack(side="left", padx=(10, 0))

        fila_b = tk.Frame(ms, bg=p.bg)
        fila_b.pack(fill="x", pady=(8, 0))
        tk.Label(fila_b, text="Barra de progreso:", bg=p.bg, fg=p.fg, font=(fuente, 9)).pack(side="left")
        barra_m = tk.StringVar(value=BARRAS_MENSAJE[mensajes_cfg(self.settings.get("mensajes"))["barra"]])
        cb_b = ttk.Combobox(fila_b, textvariable=barra_m, values=list(BARRAS_MENSAJE.values()), state="readonly",
                            width=28)
        cb_b.pack(side="left", padx=(4, 0))
        cb_b.bind("<<ComboboxSelected>>", lambda _e: guardar_mensajes(
            barra=next(k for k, n in BARRAS_MENSAJE.items() if n == barra_m.get())))

        fila_i = tk.Frame(ms, bg=p.bg)
        fila_i.pack(fill="x", pady=(8, 0))
        tk.Label(fila_i, text="Icono:", bg=p.bg, fg=p.fg, font=(fuente, 9)).pack(side="left")

        def icono_propio() -> None:
            ruta = filedialog.askopenfilename(parent=v, title="Icono para los mensajes", filetypes=[
                ("Imágenes", "*.png *.ico *.jpg *.jpeg *.gif *.bmp *.webp"), ("Todos", "*.*")])
            if not ruta:
                return
            try:
                LA_VODEGA.mkdir(parents=True, exist_ok=True)
                preparar_icono_aviso(Path(ruta)).save(LA_VODEGA / ICONO_MENSAJES_ARCHIVO)  # cuadrado, 128×128
            except Exception as exc:
                messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo usar esa imagen:\n{exc}", parent=v)
                return
            guardar_mensajes(icono="propio")

        def icono_dibujado(nombre: str) -> None:
            """Tras dibujar: se elige el color y el dibujo pasa a ser el icono de los mensajes."""
            mascara = mascara_simbolo(nombre) if nombre else None
            if mascara is None:
                return
            actual = mensajes_cfg(self.settings.get("mensajes"))
            base = colores_mensaje(actual["estilo"], self.theme.palette, actual["colores"])["texto"]
            _rgb, hexa = colorchooser.askcolor(color=base, parent=v, title="Color de tu dibujo")
            if not hexa:
                return
            try:
                lienzo = Image.new("RGBA", (128, 128), _hex_rgb(hexa.upper()) + (255,))
                lienzo.putalpha(mascara.convert("L").resize((128, 128), Image.LANCZOS))
                LA_VODEGA.mkdir(parents=True, exist_ok=True)
                lienzo.save(LA_VODEGA / ICONO_MENSAJES_ARCHIVO)
            except Exception as exc:
                messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo usar el dibujo:\n{exc}", parent=v)
                return
            guardar_mensajes(icono="propio")

        ttk.Button(fila_i, text="Elegir imagen…", command=icono_propio).pack(side="left", padx=(4, 0))
        ttk.Button(fila_i, text="✎ Dibujar…",
                   command=lambda: EditorSimbolo(self, v, al_guardar=icono_dibujado)).pack(side="left", padx=(6, 0))
        ttk.Button(fila_i, text="Usar el de YTLoader",
                   command=lambda: guardar_mensajes(icono="ytloader")).pack(side="left", padx=(6, 0))
        rotulo(ms, "«Fondo 2» es la franja de abajo en el estilo «Del tema», y el segundo color del fondo en los "
                   "demás.", gris=True).pack(fill="x", pady=(6, 0))
        ver_mensaje()

        # -- Pantalla de carga: la que sale al abrir YTLoader
        pc = hoja_nueva("🚀 Pantalla de carga")
        rotulo(pc, "Pantalla de carga", negrita=True).pack(fill="x")
        rotulo(pc, "La imagen que sale unos segundos al abrir YTLoader.", gris=True).pack(fill="x", pady=(0, 6))
        sp = splash_cfg(self.settings.get("splash"))
        self.settings["splash"] = sp
        cuerpo_pc = tk.Frame(pc, bg=p.bg)
        cuerpo_pc.pack(fill="x")
        izq = tk.Frame(cuerpo_pc, bg=p.bg)
        izq.pack(side="left", fill="y", anchor="n")
        der = tk.Frame(cuerpo_pc, bg=p.bg)
        der.pack(side="left", fill="both", expand=True, padx=(14, 0), anchor="n")
        previa = tk.Label(der, bg=p.surface, bd=0, text="", fg=p.fg_muted, font=(fuente, 9))
        previa.pack(anchor="n")
        modo_var = tk.StringVar(value=sp["modo"])
        dis = tk.Frame(izq, bg=p.bg)                     # opciones de la «diseñada»
        titulo_var = tk.StringVar(value=sp["titulo"])
        sub_var = tk.StringVar(value=sp["subtitulo"])
        icono_var = tk.BooleanVar(value=sp["icono"])
        dur_var = tk.DoubleVar(value=sp["duracion"])
        barra_var = tk.BooleanVar(value=sp["barra"])
        pendiente = {"id": None}

        def guardar_y_ver() -> None:
            sp.update(modo=modo_var.get(), titulo=titulo_var.get()[:40], subtitulo=sub_var.get()[:70],
                      icono=bool(icono_var.get()), duracion=round(float(dur_var.get()) * 2) / 2,
                      barra=bool(barra_var.get()))
            self.save_settings()
            if modo_var.get() == "disenada":
                dis.pack(fill="x", pady=(4, 0), after=radios[-2])
            else:
                dis.pack_forget()
            try:
                cuadros, _e = cuadros_splash(sp, self.icon_cfg)
                if cuadros:
                    m = cuadros[0].copy()
                    m.thumbnail((300, 170), Image.LANCZOS)
                    previa._foto = ImageTk.PhotoImage(m)  # type: ignore[attr-defined]
                    previa.configure(image=previa._foto, text="", width=m.width, height=m.height)
                else:
                    previa.configure(image="", text="Sin pantalla de carga", width=38, height=9)
            except Exception:
                write_crash_log(traceback.format_exc())

        def luego(_e=None) -> None:                      # al escribir: espera a que pares un momento
            if pendiente["id"]:
                v.after_cancel(pendiente["id"])
            pendiente["id"] = v.after(400, guardar_y_ver)

        radios = []
        for texto_modo, valor in (("Original de YTLoader", "original"), ("Imagen propia (también GIF animado)", "imagen"),
                                  ("Diseñada por ti", "disenada"), ("Sin pantalla de carga", "ninguna")):
            r = ttk.Radiobutton(izq, text=texto_modo, value=valor, variable=modo_var, command=guardar_y_ver)
            r.pack(anchor="w", pady=1)
            radios.append(r)

        def elegir_imagen() -> None:
            if not PIL_OK:
                messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Para usar imágenes hace falta Pillow.", parent=v)
                return
            ruta = filedialog.askopenfilename(parent=v, title="Imagen para la pantalla de carga",
                                              filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                                                         ("Todos los archivos", "*.*")])
            if not ruta:
                return
            try:
                poner_splash_propio(Path(ruta))
            except Exception as exc:
                messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo usar esa imagen:\n{exc}", parent=v)
                return
            modo_var.set("imagen")
            guardar_y_ver()

        ttk.Button(izq, text="Elegir imagen…", command=elegir_imagen).pack(anchor="w", padx=(22, 0), pady=(2, 4),
                                                                          after=radios[1])

        def fila_dis(texto_f: str, var) -> None:
            tk.Label(dis, text=texto_f, bg=p.bg, fg=p.fg, font=(fuente, 9)).pack(anchor="w", padx=(22, 0))
            e = ttk.Entry(dis, textvariable=var, width=30)
            e.pack(anchor="w", padx=(22, 0), pady=(0, 4))
            e.bind("<KeyRelease>", luego)

        fila_dis("Título:", titulo_var)
        fila_dis("Subtítulo:", sub_var)

        def color(campo: str, titulo_c: str) -> None:
            _rgb, hexa = colorchooser.askcolor(color=sp[campo], parent=v, title=titulo_c)
            if hexa:
                sp[campo] = hexa.upper()
                guardar_y_ver()

        colores = tk.Frame(dis, bg=p.bg)
        colores.pack(anchor="w", padx=(22, 0))
        ttk.Button(colores, text="Fondo 1", command=lambda: color("c1", "Color de fondo 1")).pack(side="left")
        ttk.Button(colores, text="Fondo 2", command=lambda: color("c2", "Color de fondo 2")).pack(side="left", padx=4)
        ttk.Button(colores, text="Texto", command=lambda: color("texto", "Color del texto")).pack(side="left")
        ttk.Checkbutton(dis, text="Con el icono de la app", variable=icono_var,
                        command=guardar_y_ver).pack(anchor="w", padx=(22, 0), pady=(4, 0))
        fila_est = tk.Frame(dis, bg=p.bg)
        fila_est.pack(anchor="w", padx=(22, 0), pady=(6, 0))
        tk.Label(fila_est, text="Estilo:", bg=p.bg, fg=p.fg, font=(fuente, 9)).pack(side="left")
        estilo_sp = tk.StringVar(value=ESTILOS_DISENO[sp["estilo"]])
        cb_est = ttk.Combobox(fila_est, textvariable=estilo_sp, values=list(ESTILOS_DISENO.values()),
                              state="readonly", width=17)
        cb_est.pack(side="left", padx=(4, 0))

        def elegir_estilo_sp(_e=None) -> None:
            sp["estilo"] = next(k for k, n in ESTILOS_DISENO.items() if n == estilo_sp.get())
            sp["c1"], sp["c2"], sp["texto"] = COLORES_ESTILO[sp["estilo"]]     # luego se pueden cambiar
            guardar_y_ver()

        cb_est.bind("<<ComboboxSelected>>", elegir_estilo_sp)

        def mover_splash() -> None:
            e = elementos_splash(sp, self.icon_cfg)
            defecto = splash_pos_defecto(e)
            actual = dict(defecto)
            actual.update({k: tuple(v) for k, v in (sp.get("pos") or {}).items() if k in defecto})

            def guardar_pos(pos: dict, escala: dict) -> None:
                sp["pos"] = pos
                sp["escala"] = escala
                guardar_y_ver()

            EditorDisposicion(self, v, "Mover elementos de la pantalla de carga",
                              fondo_estilo(sp["estilo"], SPLASH_W, SPLASH_H, sp["c1"], sp["c2"]), e, actual,
                              defecto, SPLASH_NOMBRES, guardar_pos,
                              escala=leer_escala(sp.get("escala"), SPLASH_NOMBRES),
                              rehacer=rehacer_icono_barra(self.icon_cfg))

        ttk.Button(dis, text="✥ Mover elementos…", command=mover_splash).pack(anchor="w", padx=(22, 0), pady=(6, 0))

        ttk.Separator(pc).pack(fill="x", pady=10)
        abajo = tk.Frame(pc, bg=p.bg)
        abajo.pack(fill="x")
        tk.Label(abajo, text="Duración:", bg=p.bg, fg=p.fg, font=(fuente, 9)).pack(side="left")
        dur_txt = tk.Label(abajo, bg=p.bg, fg=p.fg_muted, font=(fuente, 9), width=6)

        def al_mover(_v=None) -> None:
            dur_txt.configure(text=f"{round(float(dur_var.get()) * 2) / 2:.1f} s")
            luego()

        ttk.Scale(abajo, from_=0.5, to=6.0, variable=dur_var, orient="horizontal", length=160,
                  command=al_mover).pack(side="left", padx=6)
        dur_txt.pack(side="left")
        ttk.Checkbutton(abajo, text="Barra de carga", variable=barra_var, command=guardar_y_ver).pack(side="left", padx=(10, 0))
        ttk.Button(pc, text="▶ Ver la pantalla de carga",
                   command=lambda: (guardar_y_ver(), show_splash_screen(self.root, self.settings))).pack(anchor="w", pady=(10, 0))
        al_mover()
        guardar_y_ver()

        # -- Sonidos: la misma ventana «Sonido», como pestaña
        self.ventana_sonidos(pestañas)

        pie = tk.Frame(v, bg=p.bg, padx=8, pady=10)
        pie.pack(fill="x")
        ttk.Button(pie, text="Cerrar", command=v.destroy).pack(side="right")
        v.bind("<Escape>", lambda _e: v.destroy())
        indices = {"apariencia": 0, "avisos": 1, "mensajes": 2, "carga": 3, "sonidos": 4}
        pestañas.select(indices.get(pestaña, 0))
        v.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - v.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - v.winfo_reqheight()) // 4
        y = min(y, v.winfo_screenheight() - v.winfo_reqheight() - 80)   # que «Cerrar» no quede bajo la barra de tareas
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    # ---- Ver → Sonidos de YTLoader…
    def abrir_sonidos(self) -> None:
        """En Windows abre el panel de sonido de Windows (pestaña Sonidos), donde está la sección «YTLoader».
        En Linux y macOS, que no tienen ese panel, abre una ventana que se le parece."""
        # YTL_SONIDOS_PROPIOS=1: usar también en Windows la ventana de Linux/macOS (para probarla)
        if ES_BENTANITAS and os.environ.get("YTL_SONIDOS_PROPIOS") != "1":
            try:
                subprocess.Popen(["control", "mmsys.cpl,,2"], creationflags=NO_WINDOW)
                self.log("🔊 Panel de sonido de Windows abierto: baja hasta «YTLoader» en «Eventos de programa».", "info")
                return
            except OSError:
                pass
        self.ventana_sonidos()

    @staticmethod
    def _sonidos_del_sistema() -> list[Path]:
        """Sonidos que trae el sistema, para la lista «Sonidos:» (como C:\\Windows\\Media en Windows)."""
        if ES_BENTANITAS:
            carpetas, tipos = [Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Media"], (".wav",)
        elif ES_LA_MANSANITA:
            carpetas, tipos = [Path("/System/Library/Sounds"), Path.home() / "Library" / "Sounds"], (".aiff", ".aif", ".wav")
        else:
            carpetas = [Path("/usr/share/sounds/freedesktop/stereo")] + sorted(Path("/usr/share/sounds").glob("*/stereo"))
            tipos = (".oga", ".ogg", ".wav")
        vistos, salida = set(), []
        for c in carpetas:
            try:
                for p in sorted(c.iterdir()):
                    if p.suffix.lower() in tipos and p.name not in vistos:
                        vistos.add(p.name)
                        salida.append(p)
            except OSError:
                continue
        return salida[:200]

    def ventana_sonidos(self, pestañas: "ttk.Notebook | None" = None) -> None:
        """Ventana «Sonido». Con `pestañas`, se mete como una pestaña más (la del panel «Personalizar»)."""
        if pestañas is None:
            vieja = getattr(self, "_win_sonidos", None)
            if vieja is not None and vieja.winfo_exists():
                vieja.lift()
                return
        p = self.theme.palette
        fuente = p.font or "Segoe UI"
        fabrica = getattr(getattr(self, "avisos", None), "sonidos", None) or generar_sonidos_avisos(SONIDOS_DIR)
        nombres_fabrica = {"info": "YTLoader - Información", "advertencia": "YTLoader - Atención",
                           "error": "YTLoader - Error", "pregunta": "YTLoader - Pregunta"}

        # Lista «Sonidos:»: (Ninguno), los de YTLoader, los del sistema y los que el usuario examine
        opciones: dict[str, str] = {"(Ninguno)": ""}
        for k, ruta in fabrica.items():
            opciones[nombres_fabrica.get(k, ruta.stem)] = str(ruta)
        for ruta in self._sonidos_del_sistema():
            opciones.setdefault(ruta.stem, str(ruta))

        def nombre_de(valor: str) -> str:
            if not valor:
                return "(Ninguno)"
            for n, v in opciones.items():
                if v and os.path.normcase(v) == os.path.normcase(valor):
                    return n
            nombre = Path(valor).stem
            opciones[nombre] = valor
            return nombre

        def valor_inicial(evento: str) -> str:
            v = eleccion_usuario(evento)
            if v is None:
                defecto = EVENTOS_SONIDO[evento][2]
                return str(fabrica[defecto]) if defecto and defecto in fabrica else ""
            return v

        actuales = {e: valor_inicial(e) for e in EVENTOS_SONIDO}
        pendientes = dict(actuales)

        dentro = pestañas is not None
        if dentro:
            v = pestañas.winfo_toplevel()
        else:
            v = tk.Toplevel(self.root)
            self._win_sonidos = v
            v.title("Sonido")
            v.configure(bg=p.bg)
            v.resizable(False, False)
            v.transient(self.root)
            pestañas = ttk.Notebook(v)
            pestañas.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        hoja = tk.Frame(pestañas, bg=p.bg, padx=12, pady=10)
        pestañas.add(hoja, text="🔊 Sonidos" if dentro else "Sonidos")

        def texto(t: str, **k) -> tk.Label:
            return tk.Label(hoja, text=t, bg=p.bg, fg=p.fg, font=(fuente, 9), justify="left", anchor="w",
                            wraplength=400, **k)

        texto("Un tema de sonido es un conjunto de sonidos aplicados a eventos de YTLoader. Selecciona un tema "
              "existente o cambia los sonidos uno por uno.").pack(fill="x")
        texto("Combinación de sonidos:").pack(fill="x", pady=(10, 2))
        fila_tema = tk.Frame(hoja, bg=p.bg)
        fila_tema.pack(fill="x")
        tema_var = tk.StringVar()
        FABRICA, NINGUNO = "Predeterminado de YTLoader", "Sin sonidos"
        de_fabrica = {e: (str(fabrica[d]) if d and d in fabrica else "") for e, (_c, _n, d) in EVENTOS_SONIDO.items()}
        # Perfiles: los dos de serie y los que guarde el usuario (config.json, «perfiles_sonido»)
        guardados = self.settings.get("perfiles_sonido")
        perfiles_usuario: dict[str, dict[str, str]] = guardados if isinstance(guardados, dict) else {}
        self.settings["perfiles_sonido"] = perfiles_usuario

        def perfiles() -> dict[str, dict[str, str]]:
            todos = {FABRICA: dict(de_fabrica), NINGUNO: {e: "" for e in EVENTOS_SONIDO}}
            for nombre in sorted(perfiles_usuario, key=str.lower):
                todos[nombre] = {e: str(perfiles_usuario[nombre].get(e, "")) for e in EVENTOS_SONIDO}
            return todos

        ultimo = {"perfil": str(self.settings.get("perfil_sonido") or FABRICA)}
        tema_combo = ttk.Combobox(fila_tema, textvariable=tema_var, values=list(perfiles()), state="readonly", width=30)
        tema_combo.pack(side="left")
        b_guardar_como = ttk.Button(fila_tema, text="Guardar como...")
        b_guardar_como.pack(side="left", padx=(6, 0))
        b_eliminar = ttk.Button(fila_tema, text="Eliminar")
        b_eliminar.pack(side="left", padx=(6, 0))
        texto("Para cambiar los sonidos, haz clic en un evento de la siguiente lista y selecciona un sonido para "
              "aplicarlo.").pack(fill="x", pady=(10, 0))
        texto("Eventos de programa:").pack(fill="x", pady=(8, 2))

        marco_lista = tk.Frame(hoja, bg=p.border, padx=1, pady=1)
        marco_lista.pack(fill="x")
        arbol = ttk.Treeview(marco_lista, show="tree", height=8, selectmode="browse")
        barra = ttk.Scrollbar(marco_lista, orient="vertical", command=arbol.yview)
        arbol.configure(yscrollcommand=barra.set)
        arbol.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        raiz = arbol.insert("", "end", text="🖥 YTLoader", open=True)

        def rotulo(evento: str) -> str:
            return ("🔊 " if pendientes[evento] else "      ") + EVENTOS_SONIDO[evento][1]

        for evento in EVENTOS_SONIDO:
            arbol.insert(raiz, "end", iid=evento, text=rotulo(evento))

        ttk.Checkbutton(hoja, text="Reproducir sonidos de YTLoader", variable=self.sounds_var,
                        command=self._set_sounds).pack(anchor="w", pady=(8, 0))
        texto("Sonidos:").pack(fill="x", pady=(8, 2))
        fila = tk.Frame(hoja, bg=p.bg)
        fila.pack(fill="x")
        sonido_var = tk.StringVar(value="(Ninguno)")
        combo = ttk.Combobox(fila, textvariable=sonido_var, values=list(opciones), state="disabled", width=30)
        combo.pack(side="left")
        b_probar = ttk.Button(fila, text="▶ Probar", state="disabled")
        b_probar.pack(side="left", padx=(6, 0))
        b_examinar = ttk.Button(fila, text="Examinar...", state="disabled")
        b_examinar.pack(side="left", padx=(6, 0))

        pie = tk.Frame(hoja if dentro else v, bg=p.bg, padx=0 if dentro else 8, pady=10)
        pie.pack(fill="x")
        b_aplicar = ttk.Button(pie, text="Aplicar", state="disabled")
        b_aplicar.pack(side="right")
        b_cancelar = ttk.Button(pie, text="Cancelar", command=v.destroy)
        b_cancelar.pack(side="right", padx=(0, 6))
        b_aceptar = ttk.Button(pie, text="Aceptar")
        b_aceptar.pack(side="right", padx=(0, 6))
        if dentro and ES_BENTANITAS:
            ttk.Button(pie, text="Panel de Windows…", command=self.abrir_sonidos).pack(side="left")

        def evento_sel() -> str | None:
            sel = arbol.selection()
            return sel[0] if sel and sel[0] in EVENTOS_SONIDO else None

        def refrescar() -> None:
            for e in EVENTOS_SONIDO:
                arbol.item(e, text=rotulo(e))
            combo.configure(values=list(opciones))
            cambiado = pendientes != actuales
            b_aplicar.configure(state="normal" if cambiado else "disabled")
            todos = perfiles()
            tema_combo.configure(values=list(todos))
            iguales = [n for n, valores in todos.items() if valores == pendientes]
            if ultimo["perfil"] in iguales:
                tema_var.set(ultimo["perfil"])
            elif iguales:
                tema_var.set(iguales[0])
                ultimo["perfil"] = iguales[0]
            else:
                tema_var.set(f"{ultimo['perfil']} (modificado)")
            # Los dos de serie no se pueden borrar (como «Predeterminado de Windows»)
            b_eliminar.configure(state="normal" if tema_var.get() in perfiles_usuario else "disabled")

        def al_elegir_evento(_e=None) -> None:
            e = evento_sel()
            estado = "normal" if e else "disabled"
            combo.configure(state="readonly" if e else "disabled")
            b_examinar.configure(state=estado)
            if e:
                sonido_var.set(nombre_de(pendientes[e]))
                b_probar.configure(state="normal" if pendientes[e] else "disabled")
            else:
                sonido_var.set("(Ninguno)")
                b_probar.configure(state="disabled")

        def al_elegir_sonido(_e=None) -> None:
            e = evento_sel()
            if not e:
                return
            pendientes[e] = opciones.get(sonido_var.get(), "")
            b_probar.configure(state="normal" if pendientes[e] else "disabled")
            refrescar()

        def probar() -> None:
            e = evento_sel()
            ruta = resolver_sonido(pendientes[e]) if e and pendientes[e] else None
            if ruta is not None:
                reproducir_wav(ruta)

        def examinar() -> None:
            e = evento_sel()
            if not e:
                return
            ruta = filedialog.askopenfilename(parent=v, title="Buscar un sonido",
                                              filetypes=[("Sonidos", "*.wav *.ogg *.oga *.aiff *.aif *.mp3"),
                                                         ("Todos los archivos", "*.*")])
            if ruta:
                pendientes[e] = ruta
                sonido_var.set(nombre_de(ruta))
                b_probar.configure(state="normal")
                refrescar()

        def elegir_tema(_e=None) -> None:
            valores = perfiles().get(tema_var.get())
            if valores is None:
                return
            ultimo["perfil"] = tema_var.get()
            pendientes.update(valores)
            al_elegir_evento()
            refrescar()

        def guardar_como() -> None:
            propuesto = ultimo["perfil"] if ultimo["perfil"] in perfiles_usuario else ""
            nombre = simpledialog.askstring("Guardar combinación",
                                            "Guardar esta combinación de sonidos como:",
                                            initialvalue=propuesto, parent=v)
            nombre = (nombre or "").strip()
            if not nombre:
                return
            if nombre in (FABRICA, NINGUNO):
                messagebox.showwarning(NONBRE_DEL_CHUNCHE, f"«{nombre}» es una combinación de serie. Elige otro nombre.",
                                       parent=v)
                return
            if nombre in perfiles_usuario and not messagebox.askyesno(
                    NONBRE_DEL_CHUNCHE, f"Ya existe la combinación «{nombre}». ¿Reemplazarla?", parent=v):
                return
            perfiles_usuario[nombre] = dict(pendientes)
            ultimo["perfil"] = nombre
            self.save_settings()
            refrescar()
            self.log(f"🔊 Combinación de sonidos guardada: {nombre}", "info")

        def eliminar() -> None:
            nombre = tema_var.get()
            if nombre not in perfiles_usuario:
                return
            if not messagebox.askyesno(NONBRE_DEL_CHUNCHE, f"¿Eliminar la combinación de sonidos «{nombre}»?\n\n"
                                                  "Los sonidos que tienes puestos ahora no cambian.", parent=v):
                return
            del perfiles_usuario[nombre]
            ultimo["perfil"] = FABRICA
            self.save_settings()
            refrescar()

        def aplicar() -> None:
            for e, valor in pendientes.items():
                if valor != actuales[e]:
                    guardar_eleccion(e, valor)
            actuales.update(pendientes)
            self.settings["perfil_sonido"] = ultimo["perfil"]
            self.save_settings()
            refrescar()
            self.log("🔊 Sonidos de YTLoader guardados.", "info")

        arbol.bind("<<TreeviewSelect>>", al_elegir_evento)
        combo.bind("<<ComboboxSelected>>", al_elegir_sonido)
        tema_combo.bind("<<ComboboxSelected>>", elegir_tema)
        b_guardar_como.configure(command=guardar_como)
        b_eliminar.configure(command=eliminar)
        b_probar.configure(command=probar)
        b_examinar.configure(command=examinar)
        b_aplicar.configure(command=aplicar)
        b_aceptar.configure(command=lambda: (aplicar(), v.destroy()))
        refrescar()
        if dentro:
            return
        v.bind("<Escape>", lambda _e: v.destroy())
        v.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - v.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - v.winfo_reqheight()) // 3
        v.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def update_ytdlp(self) -> None:
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Espera a que terminen las descargas para actualizar yt-dlp.")
            return
        if self._updating:
            return
        self._updating = True
        self.notificar("Actualizando yt-dlp", "Es lo que descarga los videos: las versiones nuevas arreglan "
                       "YouTube, TikTok y otros sitios cuando cambian.", progreso="indet", segundos=None,
                       al_clic=lambda: None)
        self.status_var.set("Actualizando yt-dlp…")
        self.log("⟳ Buscando actualización de yt-dlp…", "info")

        def work() -> None:
            ok = False
            try:
                result = subprocess.run([str(EL_CHALAM), "-U"], stdin=subprocess.DEVNULL, capture_output=True,
                                        text=True, encoding="utf-8", errors="replace", timeout=300,
                                        creationflags=NO_WINDOW, cwd=str(LA_KASITA))
                for line in (result.stdout + "\n" + result.stderr).splitlines():
                    if line.strip():
                        self.events.put(("log", "   " + line.strip(), "dim"))
                ok = result.returncode == 0
            except Exception as exc:
                self.events.put(("log", f"No se pudo actualizar yt-dlp: {exc}", "error"))
            self.events.put(("update_done", ok))

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ trabajos
    # ---- tema y estilo de interfaz
    def rows(self, kind: str) -> RowViews:
        """Actualiza las filas en TODAS las vistas (clásica y JDownloader 2)."""
        return RowViews(self, kind)

    def _on_palette(self, p: Palette) -> None:
        self._apply_menu_palette(p)
        if getattr(self, "marca_pro", None) is not None:   # marca de agua del Día de los Inocentes
            self.marca_pro.configure(bg=p.surface, fg=p.fg_muted)
        if getattr(self, "creditos_lbl", None) is not None:
            self.creditos_lbl.configure(bg=p.surface)
        for tab in self.tabs.values():
            tab.apply_palette(p)
        if self.jd is not None:
            self.jd.apply_palette(p)
        if self.monitor_win is not None:
            try:
                self.monitor_win.apply_palette(p)
            except tk.TclError:
                pass
        # Propaga el tema a todas las ventanas secundarias abiertas.
        for child in list(self.root.winfo_children()):
            try:
                if child.winfo_class() == "Toplevel" and child.winfo_viewable():
                    apply_titlebar_theme(child, p)
            except tk.TclError:
                pass
        # Guarda el nombre de la paleta para que las ventanas se pinten al abrirse.
        if hasattr(self, "log_window"):
            try:
                self.log_window.top._palette_name = p.name  # type: ignore[attr-defined]
            except Exception:
                pass

    def _fill_theme_menu(self) -> None:
        """Ver → Tema: los temas integrados, los de la carpeta «temas» y las opciones para importar."""
        menu = self.theme_menu
        menu.delete(0, "end")

        def radio(label: str, value: str) -> None:
            menu.add_radiobutton(label=label, value=value, variable=self.theme_var,
                                 command=lambda: self._set_theme(self.theme_var.get()))

        radio("Modo claro", "light")
        radio("Modo oscuro", "dark")
        menu.add_separator()
        radio("Frutiger Aero (azul cristal)", "aero")
        radio("Frutiger Metro", "metro")
        radio("macOS Glass (claro)", "macglass")
        radio("YTLoader (azul y amarillo)", "ytloader")
        if TEMAS_PERSONALIZADOS:
            menu.add_separator()
            for ident, nombre in TEMAS_PERSONALIZADOS.items():
                radio(nombre, ident)
        menu.add_separator()
        menu.add_command(label="Crear tema…", command=self.crear_tema)
        menu.add_command(label="Importar tema…", command=self.importar_tema)
        menu.add_command(label="📦 Guardar toda mi personalización (.ytltema)…", command=self.exportar_personalizacion)
        menu.add_command(label="Abrir carpeta de temas", command=self._open_themes_dir)

    def _tema_a_guardar(self) -> str:
        """El tema que se guarda en la configuración; un borrador del creador nunca se guarda."""
        if not hasattr(self, "theme"):
            return self.theme_mode
        if self.theme.mode == ThemeCreator.BORRADOR:
            creador = getattr(self, "_creador_temas", None)
            return creador.previo if creador is not None else "light"
        return self.theme.mode

    def crear_tema(self) -> None:
        """Ver → Tema → Crear tema…: abre el creador (una sola ventana a la vez)."""
        actual = getattr(self, "_creador_temas", None)
        if actual is not None and actual.win.winfo_exists():
            actual.win.lift()
            return
        self._creador_temas = ThemeCreator(self)

    def _open_themes_dir(self) -> None:
        try:
            TEMAS_DIR.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo crear la carpeta de temas:\n{exc}")
            return
        open_folder(TEMAS_DIR)

    def importar_tema(self) -> None:
        """Ver → Tema → Importar tema…: valida el archivo, lo copia a «temas» y lo aplica."""
        ruta = filedialog.askopenfilename(
            parent=self.root, title="Elige un tema de YTLoader",
            filetypes=[("Temas de YTLoader", "*.ytltema *.json"), ("Todos", "*.*")])
        if not ruta:
            return
        origen = Path(ruta)
        try:
            ident, nombre, paleta = leer_tema(origen, set(tkfont.families(self.root)))
        except (ValueError, OSError) as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"Ese tema no es válido:\n{exc}")
            return
        try:
            TEMAS_DIR.mkdir(parents=True, exist_ok=True)
            destino = TEMAS_DIR / origen.name
            if origen.resolve() != destino.resolve():
                if destino.exists() and not messagebox.askyesno(
                        NONBRE_DEL_CHUNCHE, f"Ya existe un tema llamado «{origen.name}» en la carpeta de temas.\n¿Reemplazarlo?",
                        parent=self.root):
                    return
                for otro in TEMAS_DIR.glob(origen.stem + ".*"):  # .json y .ytltema con el mismo nombre chocan
                    if otro.suffix.lower() in (".json", ".ytltema") and otro.name != origen.name:
                        messagebox.showerror(NONBRE_DEL_CHUNCHE, f"Ya existe «{otro.name}» con el mismo nombre.\n"
                                                        "Renombra uno de los dos archivos.", parent=self.root)
                        return
                shutil.copy2(origen, destino)
        except OSError as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo guardar el tema:\n{exc}")
            return
        registrar_tema(ident, nombre, paleta)
        self._fill_theme_menu()
        self._set_theme(ident)
        self.log(f"🎨 Tema importado: {nombre}", "info")
        try:
            extra = leer_personalizacion(origen)
        except (ValueError, OSError, zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError) as exc:
            self.log(f"⚠ La personalización del tema no es válida y se ignoró: {exc}", "warn")
            extra = None
        if extra is not None and messagebox.askyesno(
                NONBRE_DEL_CHUNCHE, f"«{nombre}» trae además su propia personalización:\n"
                           "icono, avisos, mensajes, pantalla de carga y sonidos.\n\n"
                           "¿Aplicarla también? (Sustituye la tuya actual.)", parent=self.root):
            hecho = aplicar_personalizacion(self, *extra)
            self.log(f"🎨 Personalización aplicada: {', '.join(hecho) or 'nada'}", "ok")
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Listo. Se aplicó: " + (", ".join(hecho) or "nada") + ".\n\n"
                                "La pantalla de carga nueva se verá al volver a abrir YTLoader.", parent=self.root)

    def exportar_personalizacion(self) -> None:
        """Guarda el tema activo y TODA la personalización (icono, avisos, mensajes, carga, sonidos) en un .ytltema."""
        nombre = simpledialog.askstring(NONBRE_DEL_CHUNCHE, "Nombre de tu tema (así lo verán quienes lo importen):",
                                        initialvalue=TEMAS_PERSONALIZADOS.get(self.theme.mode, "Mi YTLoader"),
                                        parent=self.root)
        if not nombre or not nombre.strip():
            return
        nombre = nombre.strip()[:40]
        slug = re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")[:30] or "mi-ytloader"
        destino = filedialog.asksaveasfilename(
            parent=self.root, title="Guardar toda mi personalización", defaultextension=".ytltema",
            initialfile=f"{slug}.ytltema", filetypes=[("Tema de YTLoader", "*.ytltema")])
        if not destino:
            return
        try:
            incluido = exportar_personalizacion(self, Path(destino), nombre)
            leer_tema(Path(destino), set(tkfont.families(self.root)))       # comprobación de ida y vuelta
            leer_personalizacion(Path(destino))
        except Exception as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo crear el .ytltema:\n{exc}", parent=self.root)
            return
        self.log(f"📦 Personalización guardada en {destino}: {', '.join(incluido)}", "ok")
        messagebox.showinfo(NONBRE_DEL_CHUNCHE, f"Guardado en:\n{destino}\n\nIncluye: {', '.join(incluido)}.\n\n"
                            "Quien lo abra con «Importar tema…» tendrá tu YTLoader igual que el tuyo.", parent=self.root)

    def _set_theme(self, mode: str) -> None:
        self.theme.aplicar(mode)
        self.theme_var.set(self.theme.mode)
        self.save_settings()
        if getattr(self, "ayudante", None) is not None:
            self.ayudante.al_cambiar_tema()          # en modo oscuro, el compañero se pone cool

    def _toggle_theme(self) -> None:
        self._set_theme("light" if self.theme.mode == "dark" else "dark")

    def _set_companero(self) -> None:
        """YTLBOT o YTLBETTY: el asistente y el de la barra de descarga del juego (ahí, al volver a abrirlo)."""
        PROGRESO_JUEGO["companero"] = self.companero_var.get()
        self.save_settings()
        if getattr(self, "ayudante", None) is not None:
            self.ayudante.cambiar_companero()

    def _set_frente(self) -> None:
        if getattr(self, "ayudante", None) is not None:
            self.ayudante.aplicar_frente()
        self.save_settings()

    # ---- Ver → Funciones con IA: activar, desactivar, desinstalar y volver a instalar
    def _llenar_menu_ia(self) -> None:
        m = self.menu_ia
        m.delete(0, "end")
        self.ia_chat_var = tk.BooleanVar(value=not (LA_KASITA / "sin_ia.txt").exists())
        self.ia_subs_var = tk.BooleanVar(value=not (LA_KASITA / "sin_subs_ia.txt").exists())
        m.add_checkbutton(label=tr("💬 Chat con IA"), variable=self.ia_chat_var,
                          command=lambda: self._activar_funcion("sin_ia.txt", self.ia_chat_var.get()))
        m.add_checkbutton(label=tr("📝 Subtítulos con IA (Whisper)"), variable=self.ia_subs_var,
                          command=lambda: self._activar_funcion("sin_subs_ia.txt", self.ia_subs_var.get()))
        m.add_separator()
        modelo = tamano_carpetas([IA_DIR])
        m.add_command(label=tr("Borrar el modelo del chat") + (f" ({modelo / 1e9:.1f} GB)" if modelo else ""),
                      command=self._borrar_modelo_chat, state="normal" if modelo else "disabled")
        instaladas = carpetas_whisper_instaladas()
        if instaladas:
            m.add_command(label=tr("Desinstalar Whisper") + f" ({tamano_carpetas(instaladas) / 1e6:.0f} MB)",
                          command=self._desinstalar_whisper)
        elif ES_BENTANITAS:
            m.add_command(label=tr("Instalar Whisper (descarga unos 260 MB)"), command=self._instalar_whisper)

    def _aplicar_al_reiniciar(self) -> None:
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, tr("Guardado. Se aplica la próxima vez que abras YTLoader."),
                                parent=self.root)
        elif messagebox.askyesno(NONBRE_DEL_CHUNCHE, tr("Se aplica al reiniciar YTLoader. ¿Reiniciar ahora?"),
                                 parent=self.root):
            self.reiniciar()

    def _activar_funcion(self, marca: str, activa: bool) -> None:
        try:
            poner_funcion(marca, activa)
        except OSError as e:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, str(e), parent=self.root)
            return
        if (marca == "sin_subs_ia.txt" and activa and ES_BENTANITAS and not carpetas_whisper_instaladas()
                and messagebox.askyesno(NONBRE_DEL_CHUNCHE, tr("Whisper no está instalado. ¿Descargarlo ahora "
                                                      "(unos 260 MB)?"), parent=self.root)):
            self._instalar_whisper()
            return
        self._aplicar_al_reiniciar()

    def _borrar_modelo_chat(self) -> None:
        if not messagebox.askyesno(NONBRE_DEL_CHUNCHE, tr("¿Borrar el modelo del chat? Si lo vuelves a usar habrá que "
                                                 "descargarlo otra vez."), parent=self.root):
            return
        EL_SAVELOTODO.cerrar()
        time.sleep(.5)          # que Windows suelte los archivos de llama-server
        shutil.rmtree(IA_DIR, ignore_errors=True)
        if tamano_carpetas([IA_DIR]):
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, tr("No se pudo borrar todo: cierra YTLoader e inténtalo otra vez."),
                                   parent=self.root)

    def _desinstalar_whisper(self) -> None:
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, tr("Espera a que terminen las descargas."), parent=self.root)
            return
        if not messagebox.askyesno(NONBRE_DEL_CHUNCHE, tr("¿Desinstalar Whisper? Puedes volver a instalarlo desde este "
                                                 "mismo menú."), parent=self.root):
            return
        for carpeta in carpetas_whisper_instaladas():
            shutil.rmtree(carpeta, ignore_errors=True)
        if carpetas_whisper_instaladas():
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, tr("No se pudo borrar todo: cierra YTLoader e inténtalo otra vez."),
                                   parent=self.root)
            return
        poner_funcion("sin_subs_ia.txt", False)
        self._aplicar_al_reiniciar()

    def _instalar_whisper(self) -> None:
        if getattr(self, "_bajando_whisper", False):
            return
        self._bajando_whisper = True
        win = tk.Toplevel(self.root)
        win.title(NONBRE_DEL_CHUNCHE)
        win.resizable(False, False)
        texto = ttk.Label(win, text=tr("Descargando Whisper…"), width=46)
        texto.pack(padx=16, pady=(14, 6))
        barra = ttk.Progressbar(win, length=320, maximum=1.0)
        barra.pack(padx=16, pady=(0, 14))
        estado = {"que": "", "x": 0.0, "fin": False, "error": None}

        def trabajo() -> None:
            try:
                instalar_whisper(lambda que, x: estado.update(que=que, x=x))
            except Exception as e:                  # sin internet, disco lleno…
                estado["error"] = str(e)
            estado["fin"] = True

        def mirar() -> None:
            if not estado["fin"]:
                if win.winfo_exists():
                    texto.config(text=tr("Descargando Whisper…") + f"  {estado['que']}  {estado['x'] * 100:.0f} %")
                    barra["value"] = estado["x"]
                self.root.after(300, mirar)
                return
            self._bajando_whisper = False
            if win.winfo_exists():
                win.destroy()
            if estado["error"]:
                messagebox.showerror(NONBRE_DEL_CHUNCHE, estado["error"], parent=self.root)
                return
            poner_funcion("sin_subs_ia.txt", True)
            self._aplicar_al_reiniciar()

        threading.Thread(target=trabajo, daemon=True).start()
        mirar()

    def _set_completas(self) -> None:
        LAZ_PORTADITAZ["completas"] = self.completas_var.get()
        self.save_settings()

    def _set_cerebro(self) -> None:
        EL_SAVELOTODO.cerebro = self.cerebro_var.get()       # el servidor se cambia solo en la próxima pregunta
        self.save_settings()

    def _set_voz(self) -> None:
        if not self.voz_var.get():
            EL_PERIKO.callar()
        self.save_settings()

    def _set_ayudante(self) -> None:
        """Muestra u oculta la ventanita del compañero."""
        if getattr(self, "ayudante", None) is None:
            self.ayudante = Ayudante(self)
        if self.ayudante_var.get():
            self.ayudante.mostrar()
            nombre = LOS_CONPADRES[self.companero_var.get()][0]
            self.ayudante.decir(tr("¡Aquí estoy! Soy {0}.").format(nombre), "Saludar")
        else:
            self.ayudante.ocultar()
        self.save_settings()

    def _iniciar_ayudante(self) -> None:
        if getattr(self, "ayudante", None) is None:
            self.ayudante = Ayudante(self)
        if not self.ayudante_var.get() or INICIO_OCULTO:
            return
        self.ayudante.mostrar()
        nombre = LOS_CONPADRES[self.companero_var.get()][0]
        self.ayudante.decir(tr("¡Hola! Soy {0}. Pega un enlace (Ctrl+V) y pulsa «Descargar»: yo te aviso de "
                               "cómo va.").format(nombre), "Saludar")

    def ayudante_decir(self, texto: str, anim: str = "Reposo", vueltas: int = 1) -> None:
        if getattr(self, "ayudante", None) is not None:
            self.ayudante.decir(texto, anim, vueltas)

    def _ayudante_agregados(self) -> None:
        n, self._agregados = getattr(self, "_agregados", 0), 0
        self._agregados_tic = None
        if n:
            self.ayudante_decir(tr("¡Anotado! {0} enlace(s) en la lista. Cuando quieras, pulsa «Descargar».").format(n),
                                "Saludar")

    def _set_playlist_numbering(self) -> None:
        """Guarda si se antepone el índice 001 - al nombre de cada archivo de playlist."""
        self.settings["playlist_numbering"] = bool(self.playlist_numbering_var.get())
        save_config(self.settings)
        state = "activada" if self.playlist_numbering_var.get() else "desactivada"
        self.log(f"Numeración de playlists {state}.", "info")

    def _set_ui_style(self, style: str) -> None:
        self._apply_ui_style(style)
        self.save_settings()

    def _apply_ui_style(self, style: str) -> None:
        """Muestra la vista clásica (pestañas) o la de JDownloader 2. Ambas comparten los mismos datos."""
        self.ui_style = style if style in ("classic", "jd2") else "classic"
        self.style_var.set(self.ui_style)
        self.notebook.pack_forget()
        if self.jd is not None:
            self.jd.pack_forget()
        target = self.jd if (self.ui_style == "jd2" and self.jd is not None) else self.notebook
        target.pack(fill="both", expand=True, padx=8, pady=(8, 0))

    def active_kind(self) -> str:
        """Tipo activo: 'music' o 'video' (pestaña visible o selector del panel de JDownloader 2)."""
        if self.ui_style == "jd2" and self.jd is not None:
            return self.jd.kind_var.get()
        return "music" if self.notebook.index(self.notebook.select()) == 0 else "video"

    def open_browser(self) -> None:
        try:
            if self.browser_win is not None and self.browser_win.top.winfo_exists():
                self.browser_win.top.deiconify()
                self.browser_win.top.lift()
                return
        except tk.TclError:
            pass
        self.browser_win = BrowserWindow(self)

    def open_cookies(self) -> None:
        CookiesDialog(self)

    def has_job(self, kind: str, url: str) -> bool:
        if any(f.kind == kind and f.source_url == url for f in self.folders.values()):
            return True
        return any(j.kind == kind and j.url == url and j.status != STATUS_OK for j in self.jobs.values())

    # ---- listas de descargas compartibles (.ytl)
    def exportar_lista(self) -> None:
        """Archivo → Exportar lista (.ytl): guarda la carpeta (o las filas) seleccionada del tipo activo."""
        kind = self.active_kind()
        vista = self.jd if (self.ui_style == "jd2" and self.jd is not None) else self.tabs[kind]
        jobs, folders = vista.selected_rows()
        jobs = [j for j in jobs if j.kind == kind]
        folders = [f for f in folders if f.kind == kind]
        if not jobs and not folders:  # sin selección: todo lo del tipo activo que siga pendiente
            folders = [f for f in self.folders.values() if f.kind == kind]
            jobs = [j for j in self.jobs.values() if j.kind == kind and j.folder is None and j.status != STATUS_OK]
        elementos: list[tuple[str, str]] = []
        vistos: set[str] = set()
        for job in [c for f in folders for c in f.children] + jobs:
            url = enlace_valido(job.url)
            if url and url not in vistos and not job.removed and not job.blocked:
                vistos.add(url)
                elementos.append(((job.music_title or job.title or url), url))
        if not elementos:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No hay enlaces para exportar en esta pestaña.\n"
                                           "Agrega enlaces o selecciona una carpeta.")
            return
        modelo = folders[0] if len(folders) == 1 and not jobs else None
        nombre = modelo.name if modelo is not None else simpledialog.askstring(
            NONBRE_DEL_CHUNCHE, "Nombre de la lista:", initialvalue="Mi lista", parent=self.root)
        if not nombre or not nombre.strip():
            return
        nombre = nombre_carpeta_seguro(nombre)
        origen = modelo or (jobs[0] if jobs else folders[0])
        ruta = filedialog.asksaveasfilename(
            parent=self.root, title="Guardar lista de descargas", defaultextension=".ytl",
            initialfile=f"{nombre}.ytl", filetypes=[("Lista de YTLoader", "*.ytl")])
        if not ruta:
            return
        try:
            escribir_lista_ytl(Path(ruta), nombre, kind, origen.fmt, origen.quality,
                               bool(getattr(origen, "cover", True)), elementos)
        except OSError as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo guardar la lista:\n{exc}")
            return
        self.log(f"📤 Lista «{nombre}» exportada: {len(elementos)} enlace(s) → {ruta}", "info")

    def importar_lista(self, ruta: str | None = None) -> None:
        """Archivo → Importar lista (.ytl): crea una carpeta con los enlaces y la deja lista para descargar."""
        if not ruta:
            ruta = filedialog.askopenfilename(parent=self.root, title="Elige una lista de YTLoader",
                                              filetypes=[("Lista de YTLoader", "*.ytl"), ("Todos", "*.*")])
        if not ruta:
            return
        try:
            lista = leer_lista_ytl(Path(ruta))
        except (ValueError, OSError) as exc:
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"Esa lista no es válida:\n{exc}", parent=self.root)
            return
        kind = lista["tipo"]
        elementos = [(t, u) for t, u in lista["elementos"] if not motivo_bloqueo(u)]
        bloqueados = len(lista["elementos"]) - len(elementos)
        elementos = [(t, u) for t, u in elementos if not self.has_job(kind, u)]
        repetidos = len(lista["elementos"]) - bloqueados - len(elementos)
        if not elementos:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No se importó nada: todos los enlaces estaban repetidos o bloqueados.",
                                parent=self.root)
            return
        tab = self.tabs[kind]
        etiqueta = "música" if kind == "music" else "videos"
        if not messagebox.askyesno(
                NONBRE_DEL_CHUNCHE, f"Lista «{lista['nombre']}» ({etiqueta})\n\n{len(elementos)} enlace(s) nuevo(s)"
                           + (f"\n{bloqueados} bloqueado(s) por contenido para adultos" if bloqueados else "")
                           + (f"\n{repetidos} ya estaban en la cola" if repetidos else "")
                           + "\n\nSolo importa listas de personas de confianza. ¿Agregarla a la cola?",
                parent=self.root):
            return
        dest = tab._resolve_dest()
        if dest is None:
            return
        folder = self.add_folder(kind, lista["nombre"], lista["formato"] or tab.fmt_var.get(),
                                 lista["calidad"] or tab.quality_var.get(), dest, cover=lista["caratula"])
        for titulo, url in elementos:
            self.add_child(folder, url, titulo, 0.0)
        self.rows(kind).refresh_folder(folder)
        self.update_counts()
        self.notebook.select(0 if kind == "music" else 1)
        self.save_settings()
        self.log(f"📥 Lista «{folder.name}» importada: {len(elementos)} enlace(s)"
                 + (f", {bloqueados} bloqueado(s)" if bloqueados else "") + ". Elige «Descargar» cuando quieras.", "info")

    def add_job(self, kind: str, url: str, fmt: str, quality: str, dest: str, cover: bool = True,
                subtitles: bool = False, sub_langs: str = "es,en.*", sub_format: str = "srt",
                sub_mode: str = "external", audio_multistreams: bool = False, audio_langs: str = "all") -> Job:
        job = Job(uid=next(self.uid_counter), url=url, kind=kind, fmt=fmt, quality=quality, dest=dest,
                  playlist=is_playlist_url(url), site=guess_site(url), cover=cover, subtitles=subtitles,
                  sub_langs=sub_langs, sub_format=sub_format, sub_mode=sub_mode,
                  audio_multistreams=audio_multistreams, audio_langs=audio_langs)
        if self.engine == "ytl-mds":
            motivo = motivo_bloqueo(url)
            if motivo:  # se muestra en la tabla como error y no se consulta el sitio
                job.blocked = motivo
                job.status, job.meta_state = STATUS_ERROR, "fail"
                job.error_text = f"ERROR: {motivo}"
                self.log(f"🚫 Enlace rechazado: {motivo}. YTLoader no descarga contenido para adultos.", "error")
        self.jobs[job.uid] = job
        self.rows(kind).add_job_row(job)
        self.update_counts()
        self._agregados = getattr(self, "_agregados", 0) + 1     # el compañero lo comenta una vez por tanda
        if getattr(self, "_agregados_tic", None) is None:
            self._agregados_tic = self.root.after(700, self._ayudante_agregados)
        return job

    # ---- carpetas de playlist
    def add_folder(self, kind: str, name: str, fmt: str, quality: str, dest: str, cover: bool = True,
                   source_url: str = "", site: str = "", subtitles: bool = False,
                   sub_langs: str = "es,en.*", sub_format: str = "srt", sub_mode: str = "external",
                   audio_multistreams: bool = False, audio_langs: str = "all") -> Folder:
        folder = Folder(fid=next(self.fid_counter), name=name, kind=kind, fmt=fmt, quality=quality, dest=dest,
                        cover=cover, site=site, source_url=source_url, subtitles=subtitles,
                        sub_langs=sub_langs, sub_format=sub_format, sub_mode=sub_mode,
                        audio_multistreams=audio_multistreams, audio_langs=audio_langs)
        self.folders[folder.fid] = folder
        self.rows(kind).add_folder_row(folder)
        return folder

    def add_child(self, folder: Folder, url: str, title: str, duration: float) -> Job:
        job = Job(uid=next(self.uid_counter), url=url, kind=folder.kind, fmt=folder.fmt, quality=folder.quality,
                  dest=folder.dest, site=guess_site(url) or folder.site, title=title, music_title=title,
                  duration=duration, meta_state="ok", cover=folder.cover, folder=folder,
                  subtitles=folder.subtitles, sub_langs=folder.sub_langs,
                  sub_format=folder.sub_format, sub_mode=folder.sub_mode,
                  audio_multistreams=folder.audio_multistreams, audio_langs=folder.audio_langs)
        self.jobs[job.uid] = job
        folder.children.append(job)
        return job

    def remove_folder(self, folder: Folder) -> bool:
        if any(j.status == STATUS_RUNNING for j in folder.children):
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No se puede quitar una carpeta que se está descargando.\n"
                                           "Usa «Detener» primero.")
            return False
        for job in list(folder.children):
            job.removed = True
            self.jobs.pop(job.uid, None)
        folder.children.clear()
        self.folders.pop(folder.fid, None)
        self.rows(folder.kind).remove_folder_row(folder)
        self.update_counts()
        return True

    def move_jobs(self, jobs: list[Job], target: Folder | None) -> int:
        """Mueve canciones entre carpetas. target=None las saca a la lista principal."""
        moved = 0
        touched: dict[int, Folder] = {}
        for job in jobs:
            if job.removed or job.status == STATUS_RUNNING:
                continue
            if target is not None and target.kind != job.kind:
                continue
            source = job.folder
            if source is target:
                continue
            tab = self.rows(job.kind)
            if source is None:  # estaba suelta: se quita su fila de la tabla
                tab.remove_job_row(job.uid)
            else:
                if job in source.children:
                    source.children.remove(job)
                touched[source.fid] = source
            job.folder = target
            if target is None:  # sale a la lista principal: se vuelve a leer para tener miniatura y tamaño
                job.include = True
                tab.add_job_row(job)
                self.fetcher.enqueue(job)
            else:
                target.children.append(job)
                touched[target.fid] = target
            moved += 1
        for folder in touched.values():
            self.rows(folder.kind).refresh_folder(folder)
        self.update_counts()
        return moved

    def _convert_to_folder(self, job: Job, meta: dict, image) -> bool:
        """Una playlist leída con éxito se convierte en carpeta con una fila por canción."""
        items = meta.get("items") or []
        if not items or len(items) * 2 < max(int(meta.get("entry_count", 0)), 1) or job.status != STATUS_PENDING:
            return False
        folder = self.add_folder(job.kind, meta["title"] or "Playlist", job.fmt, job.quality, job.dest,
                                 cover=job.cover, source_url=job.url, site=job.site,
                                 subtitles=job.subtitles, sub_langs=job.sub_langs,
                                 sub_format=job.sub_format, sub_mode=job.sub_mode,
                                 audio_multistreams=getattr(job, "audio_multistreams", False),
                                 audio_langs=getattr(job, "audio_langs", "all"))
        for item in items:
            self.add_child(folder, item["url"], item["title"], item["duration"])
        job.removed = True
        self.jobs.pop(job.uid, None)
        tab = self.rows(job.kind)
        tab.remove_job_row(job.uid)
        tab.refresh_folder(folder)
        if image is not None and PIL_OK:
            try:
                tab.set_folder_thumbnail(folder, ImageTk.PhotoImage(image))
            except Exception:
                write_crash_log(traceback.format_exc())
        total = int(meta.get("entry_count", len(items)))
        extra = f" (se cargaron los primeros {len(items)} de {total})" if total > len(items) else ""
        self.log(f"📁 «{folder.name}»: {len(items)} elementos{extra}. Doble clic en la carpeta para elegir cuáles bajar.",
                 "info")
        self.update_counts()
        return True

    def remove_jobs(self, kind: str, uids: list[int]) -> None:
        blocked = 0
        touched: dict[int, Folder] = {}
        for uid in uids:
            job = self.jobs.get(uid)
            if job is None:
                continue
            if job.status == STATUS_RUNNING:
                blocked += 1
                continue
            job.removed = True
            del self.jobs[uid]
            if job.folder is not None:
                if job in job.folder.children:
                    job.folder.children.remove(job)
                touched[job.folder.fid] = job.folder
            else:
                self.rows(kind).remove_job_row(uid)
        for folder in touched.values():
            self.rows(folder.kind).refresh_folder(folder)
        if blocked:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No se puede quitar un elemento que se está descargando.\n"
                                           "Usa «Detener» primero.")
        self.update_counts()

    def clear_completed(self, kind: str) -> None:
        uids = [j.uid for j in self.jobs.values() if j.kind == kind and j.status == STATUS_OK]
        before = {f.fid: len(f.children) for f in self.folders.values() if f.kind == kind}
        self.remove_jobs(kind, uids)
        for fid, count in before.items():  # carpetas que se quedaron vacías al limpiar
            folder = self.folders.get(fid)
            if folder is not None and count and not folder.children:
                self.remove_folder(folder)

    def set_status(self, job: Job, status: str) -> None:
        job.status = status
        if status != STATUS_RUNNING:
            job.pct = 0.0
            job.speed = 0.0
            job.eta = 0.0
            if status == STATUS_OK and job.total > 0:
                job.loaded = job.total
        if not job.removed:
            self.rows(job.kind).refresh_job(job)
        self._refresh_controls()

    def update_counts(self) -> None:
        music = sum(1 for j in self.jobs.values() if j.kind == "music")
        video = sum(1 for j in self.jobs.values() if j.kind == "video")
        self.counts_var.set(f"Elementos:  🎵 {music}   🎬 {video}")

    # --------------------------------------------------------------- descargas
    def start_downloads(self, jobs: list[Job] | None = None) -> None:
        """jobs=None → todos los pendientes de ambas pestañas; si no, solo esos."""
        # sin yt-dlp el programa abre igual; al descargar con el motor clásico se pide
        if self.engine == "classic" and not EL_CHALAM.is_file() and not ensure_ytdlp(self.root):
            return
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Ya hay una descarga en curso. Espera a que termine o pulsa «Detener».")
            return
        if self.reading_info():  # seguro por si se llega aquí sin pasar por el botón (menús, doble clic, reanudar)
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Todavía se está leyendo la información de los enlaces.\n"
                                           "Espera un momento: las playlists se convierten en carpetas al terminar.")
            return
        candidates = list(self.jobs.values()) if jobs is None else jobs
        # Un enlace que ytl-mds rechazó queda bloqueado aunque luego se cambie de motor
        pending = [j for j in candidates if j.status != STATUS_OK and not j.removed and j.include and not j.blocked]
        if not pending:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No hay elementos pendientes.\n"
                                           "Agrega enlaces en las pestañas de Música o Video.")
            return
        for job in pending:
            self.set_status(job, STATUS_PENDING)
        self.save_settings()
        self._global_peak = 0.0
        self._juego_ofrecido = False     # el juego se ofrece como mucho una vez por tanda de descargas
        self._lento_desde = None
        self._set_busy(True)
        self._lote_inicio = time.time()
        self.log(f"=== Iniciando {len(pending)} descarga(s) ===", "info")
        self.ayudante_decir(tr("¡Allá vamos! Descargando {0} archivo(s)…").format(len(pending)), "Saludar")
        if any(j.kind == "video" and KE_TAN_VONITO_SE_BE.get(j.quality, 0) > 1080 for j in pending):
            self.log("🧪 2K/4K/8K: a esas resoluciones YouTube solo ofrece VP9/AV1 (no H.264). En MP4 se guardan así; "
                     "si tu reproductor no los abre, usa MKV o WEBM, o instala las extensiones de video VP9/AV1.", "warn")
        self.sounds.play("download_start")
        self.cobrar_descarga(pending)   # Día de los Inocentes (si está activo); no bloquea la descarga
        self.manager.start(pending, self.scan_var.get())
        self.update_global_progress()

    def stop_downloads(self) -> None:
        """Cancelar. Los parciales se conservan (así se puede reanudar); un directo se finaliza con lo grabado."""
        if self.manager.running:
            self.log("⏹ Deteniendo descargas…", "warn")
            self.status_var.set("Deteniendo…")
            self.sounds.play("cancel")
            self.manager.stop()

    def pause_downloads(self) -> None:
        """Pausa = detener yt-dlp conservando los .part; «Reanudar» continúa donde se quedó (yt-dlp lo admite)."""
        if not self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No hay descargas en curso que pausar.")
            return
        if any(j.live and j.status == STATUS_RUNNING for j in self.manager.batch):
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Un directo en grabación no se puede pausar: la transmisión sigue "
                                           "emitiendo.\nUsa «Detener» para terminar la grabación y conservar lo grabado.")
            return
        self.log("⏸ Pausando… (los archivos parciales se conservan para reanudar)", "warn")
        self.status_var.set("Pausando…")
        self.manager.pause()

    def resume_downloads(self) -> None:
        jobs = [j for j in self.jobs.values()
                if j.status in (STATUS_PAUSED, STATUS_PENDING) and not j.removed and j.include]
        if not jobs:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No hay descargas pausadas ni pendientes.")
            return
        self.start_downloads(jobs)

    def cancel_and_discard(self) -> None:
        """Cancela y borra los parciales de esta tarea (con confirmación). No toca archivos completos ni ajenos."""
        leftovers = [j for j in self.jobs.values() if j.status != STATUS_OK and j.artifacts]
        if not self.manager.running and not leftovers:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No hay archivos parciales de esta sesión que borrar.")
            return
        if not messagebox.askyesno(NONBRE_DEL_CHUNCHE, "Se cancelarán las descargas y se BORRARÁN los archivos parciales de esta "
                                              "tarea.\n(No se tocan archivos completos que ya tenías ni otros ajenos.)\n\n"
                                              "¿Continuar?"):
            return
        self.log("🗑 Cancelando y borrando el progreso…", "warn")
        self.status_var.set("Cancelando…")
        self.manager.stop(finalize_live=False)
        self._wait_manager_then(self._discard_partials)

    def _discard_partials(self) -> None:
        removed = 0
        for job in list(self.jobs.values()):
            if job.status == STATUS_OK:
                continue
            removed += len(mds_discard_partials(job))  # parciales de ytl-mds (temp/_ytl-mds)
            removed += len(discard_partial_files(job))
            job.base_bytes = job.loaded = job.total = 0.0
            if job.status in (STATUS_RUNNING, STATUS_PAUSED, STATUS_CANCELLED, STATUS_ERROR):
                self.set_status(job, STATUS_PENDING)
        self.log(f"🗑 {removed} archivo(s) parcial(es) eliminado(s).", "ok")
        self.status_var.set("Progreso borrado")
        self.update_global_progress(final=True)

    def _drain_events(self) -> None:
        try:
            while True:
                self._handle_event(self.events.get_nowait())
        except queue.Empty:
            pass

    def _wait_manager_then(self, callback, tries: int = 0) -> None:
        """Espera SIN bloquear a que el hilo de descargas termine y entonces ejecuta callback."""
        if self.manager.running and tries < 100:  # hasta ~10 s
            self.root.after(100, lambda: self._wait_manager_then(callback, tries + 1))
            return
        if self.manager.running:
            self.log("⚠ yt-dlp tardó demasiado en detenerse; se continúa igualmente.", "warn")
        self._drain_events()  # que los estados finales ya estén aplicados antes de seguir
        callback()

    def reading_info(self) -> bool:
        """True mientras algún enlace (p. ej. una playlist) sigue leyendo su información: aún no se sabe si es
        un solo archivo o una carpeta, y descargarlo ahora lo trataría como un único archivo."""
        return any(j.meta_state == "loading" and not j.removed and j.status != STATUS_OK
                   for j in self.jobs.values())

    def _sync_start_buttons(self) -> None:
        """Bloquea «Descargar» mientras se recopila la información de los enlaces o hay una descarga en curso."""
        leyendo, busy = self.reading_info(), self.manager.running
        if (leyendo, busy) == getattr(self, "_estado_inicio", None):
            return  # sin cambios (se llama cada 100 ms)
        self._estado_inicio = (leyendo, busy)
        estado = "disabled" if (busy or leyendo) else "normal"
        textos = ((self.start_btn, "▶ Iniciar descargas"),) + (((self.jd.start_btn, "⏬ Descargar todo"),)
                                                              if self.jd is not None else ())
        for boton, original in textos:
            try:
                boton.configure(state=estado, text="⏳ Leyendo información…" if (leyendo and not busy) else original)
            except tk.TclError:
                pass

    def _set_busy(self, busy: bool) -> None:
        self.start_btn.configure(state="disabled" if busy else "normal")
        self.stop_btn.configure(state="normal" if busy else "disabled")
        if self.jd is not None:
            self.jd.set_busy(busy)
        self._refresh_controls(busy)

    def _refresh_controls(self, busy: bool | None = None) -> None:
        busy = self.manager.running if busy is None else busy
        paused = any(j.status == STATUS_PAUSED for j in self.jobs.values())
        self.pause_btn.configure(state="normal" if busy else "disabled")
        self.resume_btn.configure(state="normal" if (paused and not busy) else "disabled")

    # ------------------------------------------------- progreso global real
    def _set_progress(self, pct: float | None) -> None:
        """pct=None → indeterminado (no se conoce el total); si no, porcentaje real."""
        if pct is None:
            if str(self.progress.cget("mode")) != "indeterminate":
                self.progress.configure(mode="indeterminate")
            if self.manager.running:
                self.progress.start(15)
        else:
            self.progress.stop()
            if str(self.progress.cget("mode")) != "determinate":
                self.progress.configure(mode="determinate")
            self.progress["value"] = pct

    def _maybe_update_global(self) -> None:
        now = time.monotonic()
        if now - self._last_global >= 0.25:
            self._last_global = now
            self.update_global_progress()

    def update_global_progress(self, final: bool = False) -> None:
        """
        Avance conjunto de la tarea. Solo hay porcentaje cuando se conoce el tamaño de TODOS los archivos
        (los directos y las listas sin tamaños dan «indeterminado»: no se inventan porcentajes).
        """
        batch = [j for j in self.manager.batch if not j.removed and j.include]
        if not batch:
            self.detail_var.set("")
            PROGRESO_JUEGO.update(activa=False, total=0)
            return
        done = sum(1 for j in batch if j.status == STATUS_OK)
        running = [j for j in batch if j.status == STATUS_RUNNING]
        speed = sum(j.speed for j in running)
        known = all(not j.live and job_total_bytes(j) > 0 for j in batch)
        if known:
            total = sum(job_total_bytes(j) for j in batch)
            loaded = sum(job_total_bytes(j) if j.status == STATUS_OK else min(job_loaded_bytes(j), job_total_bytes(j))
                         for j in batch)
            pct = max(loaded / total * 100, self._global_peak) if not final else max(loaded / total * 100, 0.0)
            self._global_peak = pct
            eta = (total - loaded) / speed if speed > 0 else 0
            text = (f"{pct:.1f}% · {jd_size(loaded, 1)} / {jd_size(total, 1)} · {jd_speed(speed)}"
                    + (f" · ETA {jd_eta(eta)}" if eta > 0 else "") + f" · {done}/{len(batch)} archivos")
            self._set_progress(pct)
            self._pct_global = pct
        else:
            self._pct_global = None
            lives = [j for j in running if j.live]
            extra = f" · 🔴 {hms(lives[0].rec_seconds)} · {jd_size(lives[0].loaded, 1)}" if lives else ""
            text = f"{done}/{len(batch)} archivos · {jd_speed(speed)} · tamaño total desconocido{extra}"
            self._set_progress(None if self.manager.running else (100.0 if done == len(batch) else 0.0))
        self.detail_var.set(text)
        PROGRESO_JUEGO.update(activa=bool(self.manager.running), texto=tr(text), hechos=done, total=len(batch),
                              pct=self._pct_global if known else None)
        self._vigilar_lentitud(speed, eta if known else 0.0, any(j.live for j in running))
        if self.tray is not None:
            self.tray.set_tooltip("YTLoader — " + text)
        if self.background and self._notif is not None and self._notif.vivo() and self.manager.running:
            self._notif.actualizar(progreso=self._pct_global if self._pct_global is not None else "indet")

    JUEGO_ETA_LENTA = 180            # s: si falta más de esto, la descarga «va lenta»
    JUEGO_VEL_LENTA = 250 * 1024     # B/s: o si baja de esta velocidad
    JUEGO_ESPERA = 20                # s seguidos lenta antes de ofrecer el juego

    def _vigilar_lentitud(self, speed: float, eta: float, directo: bool) -> None:
        """Si la descarga lleva un rato lenta, ofrece jugar a YTLBOT: Anticlickfix (una vez por tanda)."""
        if (not self.manager.running or directo or self.background or getattr(self, "_juego_ofrecido", True)
                or not self.settings.get("juego_lento", True)):
            self._lento_desde = None
            return
        if not (eta > self.JUEGO_ETA_LENTA or 0 < speed < self.JUEGO_VEL_LENTA):
            self._lento_desde = None
            return
        ahora = time.monotonic()
        if self._lento_desde is None:
            self._lento_desde = ahora
        elif ahora - self._lento_desde >= self.JUEGO_ESPERA and carpeta_juego() is not None:
            self._juego_ofrecido = True
            self.root.after(0, lambda: OfrecerJuego(self))

    def _on_live(self, job: Job) -> None:
        if job.removed or job.status != STATUS_RUNNING:
            return
        self.rows(job.kind).refresh_job(job)
        self._maybe_update_global()

    def ver_letra(self, job: Job) -> None:
        if job.lyrics and letras:
            VentanaLetra(self, job)

    def clic_en_letra(self, event) -> None:
        """Clic en la celda «Ver letra» de cualquiera de las tres tablas."""
        tabla = event.widget
        fila, columna = tabla.identify_row(event.y), tabla.identify_column(event.x)
        if tabla.identify_region(event.x, event.y) != "cell" or not fila.isdigit():
            return
        job = self.jobs.get(int(fila))
        if job is None:
            return
        cual = str(tabla.column(columna, "id"))
        if cual == "lyrics" and letra_celda(job):
            self.ver_letra(job)
        elif cual == "cover" and caratula_celda(job):
            self.ver_caratula(job)

    def ver_caratula(self, job: Job) -> None:
        if job.covers and PIL_OK:
            VentanaCaratula(self, job)

    def _set_letras(self) -> None:
        LA_LETRITA["activa"] = bool(self.letras_var.get())
        self.save_settings()

    def _cambiar_idioma(self) -> None:
        """Ver → Idioma: se guarda y, como toda la ventana está hecha en el idioma anterior, se reinicia."""
        codigo = self.idioma_var.get()
        if codigo == IDIOMA["codigo"]:
            return
        self.settings["idioma"] = codigo
        self.save_settings()
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "El idioma cambiará la próxima vez que abras YTLoader (hay descargas "
                                           "en curso).", parent=self.root)
            return
        if messagebox.askyesno(NONBRE_DEL_CHUNCHE, "YTLoader se reiniciará para cambiar el idioma. ¿Reiniciar ahora?",
                               parent=self.root):
            self.reiniciar()

    def reiniciar(self) -> None:
        """Cierra YTLoader y lo vuelve a abrir (al cambiar de idioma)."""
        if self.manager.running:
            return
        orden = _orden_inicio()[:-1]                    # sin «--bandeja»: que se vea
        self._finish_close(None)
        try:
            self.root.winfo_exists()                    # sigue abierto: se canceló el cierre
            return
        except tk.TclError:
            pass
        try:
            subprocess.Popen(orden, close_fds=True, cwd=str(LA_KASITA))
        except OSError:
            write_crash_log(traceback.format_exc())

    def abrir_asistente(self) -> None:
        """Ayuda → Asistente de configuración (y solo, la primera vez que se abre YTLoader)."""
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Espera a que terminen las descargas para usar el asistente.", parent=self.root)
            return
        AsistenteBienvenida(self)

    def _set_sounds(self) -> None:
        self.sounds.enabled = bool(self.sounds_var.get())
        self.save_settings()

    def _poll_events(self) -> None:
        try:
            while True:
                self._handle_event(self.events.get_nowait())
        except queue.Empty:
            pass
        except Exception:
            write_crash_log(traceback.format_exc())
        self._sync_start_buttons()
        self.root.after(100, self._poll_events)

    def _handle_event(self, event: tuple) -> None:
        name = event[0]
        if name == "log":
            self.log(event[1], event[2])
        elif name == "progress":
            self._on_progress(event[1], event[2] if len(event) > 2 else None)
        elif name == "overall":
            self.status_var.set(f"Descargando {event[1]} de {event[2]}…")
        elif name == "statusbar":
            self.status_var.set(event[1])
        elif name == "status":
            self.set_status(event[1], event[2])
        elif name == "meta":
            self._on_meta(event[1], event[2], event[3])
        elif name == "app_dl":
            n = self._notif
            if n is not None and n.vivo() and n.titulo_actual().startswith("Descargando YTLoader"):
                if event[1] == -2:
                    n.actualizar("No se pudo actualizar", "Falló la descarga de la nueva versión. Mira el registro.",
                                 progreso=None)
                    n.win.after(8000, n.cerrar)
                else:
                    n.actualizar(progreso="indet" if event[1] < 0 else event[1])
        elif name == "app_install":
            if self._notif is not None and self._notif.vivo():
                self._notif.actualizar("Instalando la nueva versión…", "YTLoader se cerrará y se abrirá solo.",
                                       progreso=100)
            self._launch_installer(event[1])
        elif name == "app_update":
            self._on_app_update_result(event[1], event[2], event[3], event[4])
        elif name == "update_done":
            self._updating = False
            boton = getattr(self, "_boton_ytdlp", None)
            if boton is not None and boton.winfo_exists():
                boton.configure(text="✔ yt-dlp actualizado" if event[1] else "✖ No se pudo (ver registro)")
            self._boton_ytdlp = None
            n = self._notif
            if n is not None and n.vivo() and n.titulo_actual() == "Actualizando yt-dlp":
                if event[1]:
                    n.actualizar("yt-dlp actualizado", f"Ya tienes la última versión. ¡A descargar!", progreso=100)
                else:
                    n.actualizar("No se pudo actualizar yt-dlp", "Mira el registro para ver qué pasó.", progreso=None)
                n.win.after(6000, n.cerrar)
            self.status_var.set("yt-dlp: proceso terminado (ver registro)" if event[1]
                                else "No se pudo actualizar yt-dlp (ver registro)")
        elif name == "live":
            self._on_live(event[1])
        elif name == "tray":
            self._on_tray(event[1])
        elif name == "equipo":
            self._pintar_cabecera(event[1])
        elif name == "half_life":
            self._avisar_half_life()
        elif name == "batch_done":
            self._on_batch_done(event[1], event[2], event[3])

    def _on_progress(self, pct: float, job: Job | None) -> None:
        if job is None or job.removed or job.status != STATUS_RUNNING:
            return
        changed = int(pct) != int(job.pct)
        job.pct = pct
        if changed:
            self.rows(job.kind).refresh_job(job)
        self._maybe_update_global()

    def _on_meta(self, job: Job, meta: dict | None, image) -> None:
        if job.removed:
            return
        if meta is None:
            if not job.title:  # si ya tenía datos (p. ej. una canción sacada de una carpeta) se conservan
                job.meta_state = "fail"
        else:
            if meta["playlist"] and job.folder is None and self._convert_to_folder(job, meta, image):
                return
            job.meta_state = "ok"
            job.title = meta["title"]
            job.music_title = meta["music_title"]
            job.duration = meta["duration"]
            job.count = meta["count"]
            job.size_music = meta["size_music"]
            job.sizes_video = meta["sizes_video"]
            job.playlist = meta["playlist"]
            job.live = bool(meta.get("live"))
            job.quick = bool(meta.get("quick"))
            job.file_title = meta.get("file_title", "")
            job.available_subs = meta.get("available_subs", [])
            if job.kind == "video" and job.available_subs:
                self.tabs["video"].update_detected_subs(job.available_subs)
        tab = self.rows(job.kind)
        tab.refresh_job(job)
        if image is not None and PIL_OK and job.folder is None:
            try:
                tab.set_thumbnail(job, ImageTk.PhotoImage(image))
            except Exception:
                write_crash_log(traceback.format_exc())

    def _mensaje_final(self, terminados: list[Path], fallidos: list, ok: int, fail: int, cancelled: bool) -> None:
        """Los mensajes de «descarga completa», «falló» y «cancelada» (remasterizados en 1.3.5)."""
        tardo = duracion_texto(time.time() - getattr(self, "_lote_inicio", time.time()))
        audio_ext = {"." + e for e in SAVORES_DE_RUIDO} | {".mp3", ".m4a", ".opus", ".ogg", ".flac", ".wav", ".aac"}
        canciones = sum(1 for p in terminados if p.suffix.lower() in audio_ext)
        videos = len(terminados) - canciones

        def contar(n: int, uno: str, varios: str) -> str:
            return f"{n} {uno if n == 1 else varios}"

        def ver_registro() -> None:
            self._leave_background()
            self.log_window.show()

        if cancelled:
            partes = [contar(len(terminados), "archivo listo", "archivos listos")] if terminados else []
            self.notificar("Descarga cancelada",
                           " · ".join(partes + ["lo que quedó a medias se guarda para reanudarlo"]),
                           insignia="cancel", tip=False, segundos=8.0)
            return
        if terminados:
            tipos = " y ".join(x for x in (contar(canciones, "canción", "canciones") if canciones else "",
                                           contar(videos, "video", "videos") if videos else "") if x)
            peso = jd_size(real_size(terminados), 1)
            if len(terminados) == 1:
                nombre = terminados[0].stem
                nombre = nombre if len(nombre) <= 44 else nombre[:42] + "…"
                texto = f"«{nombre}»\n{terminados[0].suffix.lstrip('.').upper()} · {peso} · en {tardo}"
            else:
                texto = f"{tipos}\n{peso} · en {tardo}"
            if fail:
                titulo, insignia = "¡Casi todo listo!", "aviso"
                texto += f" · {contar(fail, 'falló', 'fallaron')}"
            else:
                titulo, insignia = ("¡Canción lista!" if canciones == 1 and len(terminados) == 1 else
                                    "¡Video listo!" if len(terminados) == 1 else "¡Descarga completa!"), "ok"
            self.notificar(titulo, texto, progreso=100, segundos=12.0, insignia=insignia, tip=False,
                           tip_fijo="Haz clic aquí para verlo en su carpeta",
                           al_clic=lambda: mostrar_en_carpeta(terminados[0]))
        elif fail:
            primero = fallidos[0] if fallidos else None
            nombre = (getattr(primero, "title", "") or getattr(primero, "url", "") or "") if primero else ""
            nombre = nombre if len(nombre) <= 44 else nombre[:42] + "…"
            motivo = motivo_error(getattr(primero, "error_text", "")) if primero else "mira el registro"
            titulo = "No se pudo descargar" if fail == 1 else f"Fallaron {fail} descargas"
            texto = (f"«{nombre}»\n" if nombre else "") + f"Motivo: {motivo}"
            if fail > 1:
                texto += f"\n(y {fail - 1} más)"
            texto += "\nHaz clic aquí para ver el registro"
            self.notificar(titulo, texto, segundos=15.0, insignia="error", tip=False, al_clic=ver_registro)

    def _on_batch_done(self, ok: int, fail: int, scan_state: str) -> None:
        self._set_busy(False)
        batch = self.manager.last_batch or {}
        paused, cancelled = bool(batch.get("paused")), bool(batch.get("cancelled"))
        self.update_global_progress(final=True)
        if paused:
            self.ayudante_decir(tr("En pausa. Lo ya descargado se guarda: pulsa «Reanudar» cuando quieras."))
        elif cancelled:
            self.ayudante_decir(tr("Descargas canceladas."))
        elif fail:
            self.ayudante_decir(tr("Terminé, pero {0} descarga(s) fallaron. Mira el registro para ver qué pasó; a "
                                   "veces se arregla con Archivo → Actualizar yt-dlp.").format(fail))
        elif ok:
            self.ayudante_decir(tr("¡Listo! {0} descarga(s) terminadas. ¡A disfrutar!").format(ok), "Bailar", vueltas=3)
        if paused:
            self.status_var.set("Pausado: pulsa «Reanudar» para continuar")
            self.log("=== Pausado (los parciales se conservan) ===", "warn")
        else:
            self.status_var.set(("Cancelado: " if cancelled else "Terminado: ") + f"{ok} correcto(s), {fail} con error")
            self.log(f"=== {'Cancelado' if cancelled else 'Finalizado'}: {ok} correcto(s), {fail} con error ===",
                     "ok" if not fail else "warn")
        sin_vista = self.background or self.root.state() != "normal" or self.root.focus_displayof() is None
        if self.background:
            self._leave_background()  # al terminar, vuelve la ventana para que el usuario lo vea
        if sin_vista and self._closing is None and not paused:
            terminados = [p for j, fs in batch.get("finished", []) if j.status == STATUS_OK for p in fs if p.is_file()]
            self._mensaje_final(terminados, batch.get("fallidos", []), ok, fail, cancelled)
        if scan_state == "threat":
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "🚨 Windows Defender detectó amenazas en los archivos descargados.\n"
                                              "No abras los archivos y revisa el historial de protección.")
        if self._closing is None and not paused:
            self._notify_batch(batch)

    def _notify_batch(self, batch: dict) -> None:
        """Sonidos y diálogos de fin de tarea. Solo se anuncia como completo lo que de verdad lo está."""
        finished = batch.get("finished", [])
        lives = [(j, f) for j, f in finished if j.live and j.status == STATUS_OK and j.validated]
        normal = [(j, f) for j, f in finished if not j.live and j.status == STATUS_OK]
        failed = [j for j in self.manager.batch if j.status == STATUS_ERROR and not j.removed]
        cancelled = bool(batch.get("cancelled"))
        if lives:
            self.sounds.play("live_done")
        elif normal and not cancelled:
            self.sounds.play("download_done")
        elif failed and not normal:
            self.sounds.play("error")
        for job, files in lives:  # directos: preguntar si se conserva
            self._ask_keep_live(job, files)
        if not cancelled:
            self._show_summary(normal, failed)

    @staticmethod
    def _short_error(job: Job) -> str:
        text = (job.error_text or "error desconocido").replace("ERROR: ", "").strip()
        return text if len(text) <= 110 else text[:107] + "…"

    def _show_summary(self, normal: list, failed: list) -> None:
        """Ventana de fin de descarga, con el mismo diseño que los mensajes nuevos (ResumenDescarga)."""
        files = [p for _job, fs in normal for p in fs if p.is_file()]
        if not files and not failed:
            return
        tardo = duracion_texto(time.time() - getattr(self, "_lote_inicio", time.time()))
        audio_ext = {"." + e for e in SAVORES_DE_RUIDO} | {".mp3", ".m4a", ".opus", ".ogg", ".flac", ".wav", ".aac"}

        def recortar(texto: str, n: int) -> str:
            return texto if len(texto) <= n else texto[:n - 1] + "…"

        filas = [("♪" if p.suffix.lower() in audio_ext else "▶", recortar(p.name, 60), jd_size(p.stat().st_size, 1))
                 for p in files[:6]]
        if len(files) > 6:
            filas.append(("", f"… y {len(files) - 6} más", ""))
        filas += [("✕", recortar(j.title or j.url, 50), motivo_error(j.error_text)) for j in failed[:4]]
        if len(failed) > 4:
            filas.append(("", f"… y {len(failed) - 4} más con error", ""))
        if files:
            canciones = sum(1 for p in files if p.suffix.lower() in audio_ext)
            if len(files) == 1:
                titulo = "¡Canción lista!" if canciones else "¡Video listo!"
            else:
                titulo = "¡Descarga completa!"
            if failed:
                titulo = "¡Casi todo listo!"
            cuenta = f"{len(files)} archivo{'s' if len(files) != 1 else ''}"
            texto = f"{cuenta} · {jd_size(real_size(files), 2)} · en {tardo}"
            if failed:
                texto += f"\n{len(failed)} no se pudo descargar" if len(failed) == 1 else \
                    f"\n{len(failed)} no se pudieron descargar"
            carpetas = sorted({str(p.parent) for p in files})
            pie = "Carpeta: " + carpetas[0] + (f"   (+{len(carpetas) - 1} más)" if len(carpetas) > 1 else "")
            botones = [("open", "📂 Abrir carpeta")]
            if len(files) == 1:
                botones.append(("play", "▶ Reproducir"))
            if failed:
                botones.append(("retry", "↻ Reintentar fallidos"))
            botones.append(("ok", "Aceptar"))
            eleccion = ResumenDescarga(self, titulo, texto, "aviso" if failed else "ok", 100, filas, pie,
                                       botones, "ok").show()
        else:
            titulo = "No se pudo descargar" if len(failed) == 1 else f"Fallaron {len(failed)} descargas"
            texto = recortar(failed[0].title or failed[0].url, 44) if len(failed) == 1 else \
                "Abajo tienes el motivo de cada una."
            eleccion = ResumenDescarga(
                self, titulo, texto, "error", None, filas, "Puedes volver a intentarlo, o ver el error completo en el "
                                                        "registro.",
                [("retry", "↻ Reintentar"), ("log", "📜 Ver registro"), ("ok", "Aceptar")], "ok").show()
        if eleccion == "open":
            mostrar_en_carpeta(files[0])
        elif eleccion == "play":
            open_path(files[0])
        elif eleccion == "log":
            self.log_window.show()
        elif eleccion == "retry":
            self.root.after(100, lambda: self.start_downloads([j for j in failed if not j.removed]))

    def _ask_keep_live(self, job: Job, files: list[Path]) -> None:
        main = files[0]
        choice = XPDialog(
            self.root, NONBRE_DEL_CHUNCHE, "¡Grabación del directo completa!",
            [f"Archivo: {main.name}", f"Tamaño final: {jd_size(real_size(files), 2)}", f"Carpeta: {main.parent}",
             "", "¿Quieres conservar este directo?"],
            [("keep", "Sí, conservar"), ("delete", "No, eliminar")], default="keep", icon="🔴", kind="live").show()
        if choice == "delete":
            self._delete_live(job, files)

    def _delete_live(self, job: Job, files: list[Path]) -> None:
        """Elimina SOLO la grabación recién creada y sus temporales (nunca lo que ya existía)."""
        keep = {os.path.normcase(os.path.abspath(p)) for p in job.preexisting}
        out_dir = job_out_dir(job)
        removed = 0
        for path in files:
            if os.path.normcase(os.path.abspath(path)) in keep or not _inside(path, out_dir):
                continue
            try:
                path.unlink()
                removed += 1
            except OSError as exc:
                self.log(f"No se pudo eliminar {path.name}: {exc}", "error")
        removed += len(discard_partial_files(job))
        self.log(f"🗑 Grabación eliminada ({removed} archivo(s)).", "ok")
        self.remove_jobs(job.kind, [job.uid])

    # ------------------------------------------------- segundo plano y bandeja
    def _enter_background(self) -> None:
        self.background = True
        if SECUNDARIA["activa"]:          # sin bandeja propia: queda minimizada y el aviso lo da el principal
            self.root.iconify()
            self.log("📥 Descargando en segundo plano (ventana minimizada).", "info")
            self.notificar("Seguimos descargando", "La segunda ventana de YTLoader sigue descargando.",
                           progreso=self._pct_global if self._pct_global is not None else "indet", segundos=None)
            self.update_global_progress()
            return
        if self.tray is None:
            self.tray = TrayIcon(self) if TrayIcon.available() else None
            if self.tray is not None and not self.tray.start():
                self.tray = None
        if self.tray is not None:
            self.root.withdraw()
            self.log("📥 Descargando en segundo plano (icono en la bandeja del sistema).", "info")
            self.notificar("Seguimos descargando",
                           "YTLoader está corriendo en segundo plano, tómate un café mientras",
                           progreso=self._pct_global if self._pct_global is not None else "indet", segundos=None)
        else:
            self.tray = None
            self.root.iconify()  # sin bandeja: queda minimizada en la barra de tareas
            self.log("📥 Descargando en segundo plano (minimizada: instala «pystray» y «pillow» para el icono "
                     "de bandeja).", "info")
        self.update_global_progress()

    def _leave_background(self) -> None:
        self.background = False
        self.oculto = False
        if self._notif is not None and self._notif.progreso is not None:    # la de «Seguimos descargando»
            self._notif.cerrar()
        if self.tray is not None and not self.bandeja_var.get():     # el icono fijo se queda
            self.tray.stop()
            self.tray = None
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except tk.TclError:
            pass

    def _on_tray(self, action: str) -> None:
        if action == "show":
            self._leave_background()
        elif action == "quit":
            self._leave_background()
            self._begin_close("cancel_close")
        elif action == "hide":
            self.oculto = True
            self.root.withdraw()
        elif action == "pause":
            self.pause_downloads()
        elif action == "resume":
            self.resume_downloads()
        elif action in ("personalizar", "updates", "exit"):
            self._leave_background()      # que se vea la ventana con la que se va a trabajar
            if action == "personalizar":
                self.abrir_personalizar()
            elif action == "updates":
                self.check_app_update(manual=True)
            else:
                self.on_close()

    # ---- enlaces que llegan de fuera (extensión del navegador: «Enviar a YTLoader»)
    def agregar_desde_fuera(self, url: str, tipo: str = "video", titulo: str = "") -> None:
        pedido = leer_enlace_agregar("ytloader://agregar?" + __import__("urllib.parse").parse.urlencode(
            {"url": url, "tipo": tipo, "titulo": titulo}))
        if pedido is None:
            return
        kind = "music" if pedido["tipo"] == "musica" else "video"
        lista = "Música" if kind == "music" else "Video"
        nombre = pedido["titulo"] or pedido["url"]
        nombre = nombre if len(nombre) <= 60 else nombre[:58] + "…"
        motivo = motivo_bloqueo(pedido["url"])
        if motivo:
            self.log(f"🚫 Enlace del navegador rechazado: {motivo}", "warn")
            self.notificar("No se añadió", motivo, insignia="error", tip=False, forzar=True, segundos=6.0)
            return
        if self.has_job(kind, pedido["url"]):
            self.notificar(f"Ya estaba en {lista}", nombre, insignia="aviso", tip=False, forzar=True, segundos=5.0)
            return
        tab = self.tabs[kind]
        tab.url_var.set(pedido["url"])
        tab.add_links()
        try:
            self.notebook.select(0 if kind == "music" else 1)
        except tk.TclError:
            pass
        self.log(f"🌐 Desde el navegador → {lista}: {nombre}", "info")
        self.notificar(f"Añadido a {lista}", nombre + "\nPulsa «Descargar» cuando quieras", insignia="ok", tip=False,
                       forzar=True, segundos=5.0)

    # ---- otras ventanas de YTLoader (ver ServicioInstancia)
    def _vigilar_principal(self) -> None:
        """Segunda ventana: cada 3 s mira si el principal sigue vivo; si se cerró, esta hereda el servicio."""
        if not SECUNDARIA["activa"]:
            return self._heredar_servicio()
        resultado: dict = {}

        def comprobar() -> None:          # en otro hilo: la conexión puede tardar hasta 1,5 s
            resultado["vivo"] = enviar_a_principal(SECUNDARIA["principal"], "hola")

        hilo = threading.Thread(target=comprobar, daemon=True)
        hilo.start()

        def ver() -> None:
            if hilo.is_alive():
                self.root.after(200, ver)
            elif resultado.get("vivo"):
                self.root.after(3000, self._vigilar_principal)
            else:
                # Con varias ventanas, que no hereden todas a la vez: espera al azar y mira si otra ya lo hizo
                self.root.after(random.randint(100, 1200), self._heredar_servicio)
        ver()

    def _heredar_servicio(self) -> None:
        if getattr(self, "servicio", None) is not None:
            return
        otro = buscar_principal()
        if otro is not None:              # otra ventana ya heredó el servicio: esta lo comparte con ella
            SECUNDARIA.update(activa=True, principal=otro)
            self.log("🪟 El YTLoader principal se cerró; el servicio ahora lo lleva otra ventana.", "info")
            self.root.after(3000, self._vigilar_principal)
            return
        SECUNDARIA.update(activa=False, principal=None)
        try:
            self.servicio = ServicioInstancia()
        except OSError as exc:
            self.log(f"No se pudo abrir el buzón entre ventanas de YTLoader: {exc}", "warn")
            return
        self.root.title(NONBRE_DEL_CHUNCHE)
        self._iniciar_bandeja()
        self._atender_instancias()
        self.log("🪟 El YTLoader principal se cerró: esta ventana sigue con el servicio "
                 "(bandeja y mensajes).", "ok")
        self.notificar("Servicio de mensajes", "El YTLoader principal se cerró. Esta ventana sigue con el servicio "
                                               "de mensajes y el icono de la bandeja.")

    def _atender_instancias(self) -> None:
        servicio = getattr(self, "servicio", None)
        if servicio is None:
            return
        while True:
            try:
                orden, datos = servicio.cola.get_nowait()
            except queue.Empty:
                break
            try:
                if orden == "mostrar":
                    self._on_tray("show")
                    self.root.attributes("-topmost", True)
                    self.root.after(300, lambda: self.root.attributes("-topmost", False))
                elif orden == "agregar":
                    self.agregar_desde_fuera(str(datos.get("url", "")), str(datos.get("tipo", "video")),
                                             str(datos.get("titulo", "")))
                elif orden == "abrir":
                    ruta = str(datos.get("ruta", ""))
                    if ruta.lower().endswith(".ytl") and os.path.isfile(ruta):
                        self.importar_lista(ruta)
                elif orden == "notificar":
                    if getattr(self, "_notif_remota", None) is not None:
                        self._notif_remota.cerrar()
                    self._notif_remota = None
                    if (datos.get("forzar") or self.notif_var.get()) and PIL_OK:
                        progreso = datos.get("progreso")
                        progreso = progreso if progreso == "indet" or isinstance(progreso, (int, float)) else None
                        segundos = datos.get("segundos")
                        self._notif_remota = NotificacionYTL(
                            self, str(datos.get("titulo", ""))[:80], str(datos.get("texto", ""))[:300], progreso,
                            float(segundos) if isinstance(segundos, (int, float)) else None, lambda: None,
                            tip=bool(datos.get("tip", True)),
                            insignia=str(datos.get("insignia", "")) if datos.get("insignia") in ("ok", "aviso", "error",
                                                                                                 "cancel") else "",
                            tip_fijo=str(datos.get("tip_fijo", ""))[:120])
                elif orden in ("actualizar", "cerrar"):
                    n = getattr(self, "_notif_remota", None)
                    if n is not None and n.vivo():
                        if orden == "cerrar":
                            n.cerrar()
                        else:
                            progreso = datos.get("progreso", "sin cambio")
                            if not (progreso in ("sin cambio", "indet", None) or isinstance(progreso, (int, float))):
                                progreso = "sin cambio"
                            n.actualizar(datos.get("titulo"), datos.get("texto"), progreso)
            except Exception:
                write_crash_log(traceback.format_exc())
        self.root.after(250, self._atender_instancias)

    # ---- notificaciones propias (abajo a la derecha)
    def notificar(self, titulo: str, texto: str, progreso=None, segundos: float | None = 7.0, al_clic=None,
                  forzar: bool = False, tip: bool = True, insignia: str = "",
                  tip_fijo: str = "") -> "NotificacionYTL | None":
        if not (forzar or self.notif_var.get()) or not PIL_OK:
            return None
        if SECUNDARIA["activa"]:       # los mensajes los enseña el YTLoader principal (si sigue abierto)
            info = SECUNDARIA["principal"]
            if enviar_a_principal(info, "notificar", titulo=titulo, texto=texto, progreso=progreso,
                                  segundos=segundos, forzar=forzar, tip=tip, insignia=insignia, tip_fijo=tip_fijo):
                self._notif = NotificacionRemota(self, info, progreso, segundos)  # type: ignore[assignment]
                return self._notif  # type: ignore[return-value]
            # el principal no contestó: el vigilante hará que esta ventana herede el servicio; mientras, se ve aquí
        if self._notif is not None:
            self._notif.cerrar()
        try:
            self._notif = NotificacionYTL(self, titulo, texto, progreso, segundos,
                                          al_clic or (lambda: self._on_tray("show")), tip=tip, insignia=insignia,
                                          tip_fijo=tip_fijo)
        except Exception:
            write_crash_log(traceback.format_exc())
            self._notif = None
        return self._notif

    def probar_notificacion(self) -> None:
        n = self.notificar("Seguimos descargando",
                           "YTLoader está corriendo en segundo plano, tómate un café mientras", progreso=0,
                           segundos=None, forzar=True, al_clic=lambda: None)

        def avanzar(pct: int) -> None:
            if n is None or not n.vivo():
                return
            if pct > 100:
                n.actualizar("¡Descarga completa!", "3 archivos · 48,2 MB · Música")
                n.win.after(4000, n.cerrar)
                return
            n.actualizar(progreso=pct)
            n.win.after(45, lambda: avanzar(pct + 1))

        if n is not None:
            n.win.after(600, lambda: avanzar(1))

    # ---- icono fijo en la bandeja del sistema (junto al reloj) mientras YTLoader está abierto
    def _iniciar_bandeja(self) -> None:
        if SECUNDARIA["activa"]:          # el icono de la bandeja es el del YTLoader principal
            return
        if self.tray is None and self.bandeja_var.get() and TrayIcon.available():
            self.tray = TrayIcon(self)
            if not self.tray.start():
                self.tray = None

    def _set_velocidad(self) -> None:
        LAZ_PATITAZ["perfil"] = self.velocidad_var.get()
        self.log(f"Velocidad de descarga: {VELOCIDADES[LAZ_PATITAZ['perfil']][0]} (se aplica a las próximas descargas).",
                 "info")
        self.save_settings()

    def _velocidad_personalizada(self) -> None:
        """Ver → Velocidad de descarga → Personalizado…: conexiones (workers) por archivo, de 1 a 16."""
        v = tk.Toplevel(self.root)
        v.title("Velocidad personalizada")
        v.transient(self.root)
        v.resizable(False, False)
        marco = ttk.Frame(v, padding=14)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Conexiones a la vez por archivo (workers)", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(marco, text="Más conexiones suelen bajar más rápido, pero algunos sitios limitan o\n"
                              "bloquean si abres demasiadas. Lo normal es 4; más de 8 rara vez ayuda.",
                  justify="left").pack(anchor="w", pady=(2, 8))
        n = tk.IntVar(value=LAZ_PATITAZ["workers"])
        fila = ttk.Frame(marco)
        fila.pack(anchor="w")
        ttk.Spinbox(fila, from_=1, to=16, textvariable=n, width=5, state="readonly").pack(side="left")
        ttk.Label(fila, text="  (1 a 16)").pack(side="left")
        botones = ttk.Frame(marco)
        botones.pack(fill="x", pady=(12, 0))

        def aceptar() -> None:
            LAZ_PATITAZ["perfil"], LAZ_PATITAZ["workers"] = "personalizado", max(1, min(16, int(n.get())))
            self.velocidad_var.set("personalizado")
            self.log(f"Velocidad de descarga: personalizada, {LAZ_PATITAZ['workers']} conexiones "
                     "(se aplica a las próximas descargas).", "info")
            self.save_settings()
            v.destroy()

        def cancelar() -> None:
            self.velocidad_var.set(LAZ_PATITAZ["perfil"])
            v.destroy()
        ttk.Button(botones, text="Aceptar", command=aceptar).pack(side="right")
        ttk.Button(botones, text="Cancelar", command=cancelar).pack(side="right", padx=(0, 6))
        v.protocol("WM_DELETE_WINDOW", cancelar)
        v.grab_set()

    def _set_canales(self) -> None:
        LAS_VOSINAS["modo"] = self.canales_var.get()
        self.log(f"Canales de audio: {CANALES_OPCIONES[LAS_VOSINAS['modo']]} (se aplica a las próximas descargas).",
                 "info")
        self.save_settings()

    def _set_codec(self) -> None:
        EL_ESPRIMIDOR["modo"] = self.codec_var.get()
        self.log(f"Códec de video: {CODEC_OPCIONES[EL_ESPRIMIDOR['modo']]} (se aplica a las próximas descargas).", "info")
        self.save_settings()

    def _set_fps(self) -> None:
        LOZ_PARPADEOZ["fps"] = int(self.fps_var.get())
        self.log(f"Fluidez del video: {FPS_OPCIONES[LOZ_PARPADEOZ['fps']]} (se aplica a las próximas descargas).", "info")
        self.save_settings()

    def _set_inicio(self) -> None:
        try:
            poner_inicio_sistema(bool(self.inicio_var.get()))
        except OSError as exc:
            self.inicio_var.set(inicio_sistema_activo())
            messagebox.showerror(NONBRE_DEL_CHUNCHE, f"No se pudo cambiar el inicio automático:\n{exc}", parent=self.root)

    def _set_bandeja(self) -> None:
        self.settings["bandeja"] = bool(self.bandeja_var.get())
        if self.bandeja_var.get():
            self._iniciar_bandeja()
            if self.tray is None:
                self.log("No se pudo poner el icono en la bandeja (hace falta «pystray»).", "warn")
        elif self.tray is not None and not self.background:
            self.tray.stop()
            self.tray = None
        self.save_settings()

    # ------------------------------------------------------- archivos temporales
    def _do_move(self) -> None:
        moved, errors = move_temp_files()
        music_dir, video_dir = official_dirs()
        self.log(f"📦 {moved} archivo(s) movidos a:\n   {music_dir}\n   {video_dir}", "ok")
        if errors:
            self.log("No se pudieron mover:\n   " + "\n   ".join(errors), "error")
            messagebox.showwarning(NONBRE_DEL_CHUNCHE, "Algunos archivos no se pudieron mover:\n\n" + "\n".join(errors[:5]))

    def move_now(self) -> None:
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Espera a que terminen las descargas.")
            return
        if not iter_temp_files():
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "No hay archivos en la carpeta temporal.")
            return
        if messagebox.askyesno(NONBRE_DEL_CHUNCHE, "¿Mover los archivos temporales a tus carpetas de Música y Videos?"):
            self._do_move()

    def delete_now(self) -> None:
        if self.manager.running:
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "Espera a que terminen las descargas.")
            return
        if not EL_TIRADERO_DE_VASURA.exists():
            messagebox.showinfo(NONBRE_DEL_CHUNCHE, "La carpeta temporal está vacía.")
            return
        if messagebox.askyesno(NONBRE_DEL_CHUNCHE, "¿Borrar definitivamente todos los archivos temporales?"):
            delete_temp_files()
            self.log("🗑 Carpeta temporal borrada.", "ok")

    def _handle_temp_on_exit(self) -> bool:
        """Devuelve False si el usuario cancela el cierre."""
        files = iter_temp_files()
        if not files:
            purge_leftovers()
            return True
        music_dir, video_dir = official_dirs()
        answer = messagebox.askyesnocancel(
            "Archivos temporales",
            f"Hay {len(files)} archivo(s) descargado(s) en la carpeta temporal:\n{EL_TIRADERO_DE_VASURA}\n\n"
            f"• Sí  →  Moverlos a tus carpetas oficiales\n"
            f"           ({music_dir}\n            {video_dir})\n"
            f"• No  →  Borrarlos definitivamente\n"
            f"• Cancelar  →  Volver a la aplicación\n\n"
            f"(Lo guardado directamente en carpetas propias no se toca.)",
        )
        if answer is None:
            return False
        if answer:
            self._do_move()
        else:
            delete_temp_files()
        return True

    def on_close(self) -> None:
        """Cerrar. Con descargas activas pregunta qué hacer; nunca bloquea la interfaz esperando a yt-dlp."""
        if self._closing is not None:
            return
        if not self.manager.running:
            self._finish_close(None)
            return
        batch = [j for j in self.manager.batch if not j.removed and j.include]
        summary = (f"{sum(1 for j in batch if j.status == STATUS_OK)} de {len(batch)} archivo(s) completado(s). "
                   + (self.detail_var.get() or ""))
        choice = ask_close_choice(self.root, summary.strip())
        if choice == "stay":
            return
        if choice == "background":
            self._enter_background()
            return
        if choice == "cancel_delete" and not messagebox.askyesno(
                NONBRE_DEL_CHUNCHE, "Se cancelarán las descargas y se BORRARÁN los archivos parciales de esta tarea.\n"
                           "(No se tocan archivos completos que ya tenías ni otros ajenos.)\n\n¿Continuar?"):
            return
        self._begin_close(choice)

    def _begin_close(self, choice: str) -> None:
        self._closing = choice
        self.status_var.set("Cerrando…")
        self.log("⏹ Cancelando descargas para cerrar…", "warn")
        if self.manager.running:
            self.manager.stop(finalize_live=False)
        self._wait_manager_then(lambda: self._finish_close(choice))

    def _finish_close(self, choice: str | None) -> None:
        try:
            if choice == "cancel_delete":
                self._discard_partials()
            if not self._handle_temp_on_exit():
                self._closing = None
                return
            self.save_settings()
        except Exception:
            write_crash_log(traceback.format_exc())
        try:
            self.fetcher.shutdown()
        except Exception:
            pass
        if self.tray is not None:
            self.tray.stop()
        if getattr(self, "servicio", None) is not None:
            self.servicio.cerrar()
        self.root.destroy()

# ============================================================================
# 7. PUNTO DE ENTRADA
# ============================================================================
# Nota que deja «ytloader://desactivar-broma»: la copia abierta de YTLoader la ve y apaga la broma de los Inocentes.
BROMA_PRO_NOTA = LA_KASITA / "ytloader_pro.txt"


AGREGAR_PENDIENTE: dict = {}       # «ytloader://agregar…» sin YTLoader abierto: se añade al arrancar


def leer_enlace_agregar(enlace: str) -> dict | None:
    """«ytloader://agregar?url=…&tipo=musica|video&titulo=…» (lo manda la extensión del navegador) → datos, o None."""
    from urllib.parse import urlsplit, parse_qs
    partes = urlsplit(enlace)
    accion = (partes.netloc or partes.path).strip("/ ").lower()
    if partes.scheme.lower() != "ytloader" or accion != "agregar":
        return None
    q = parse_qs(partes.query)
    url = (q.get("url") or [""])[0].strip()
    if not re.fullmatch(r"https?://\S{3,2040}", url):
        return None
    tipo = "musica" if (q.get("tipo") or [""])[0] == "musica" else "video"
    titulo = "".join(c for c in (q.get("titulo") or [""])[0] if c.isprintable())[:120]
    return {"url": url, "tipo": tipo, "titulo": titulo}


def registrar_protocolo() -> None:
    """Windows: que los enlaces ytloader:// (la extensión del navegador, la web) abran ESTE YTLoader."""
    if not ES_BENTANITAS:
        return
    import winreg
    orden = _orden_inicio()[:-1]                 # sin «--bandeja»
    comando = " ".join(f'"{x}"' for x in orden) + ' "%1"'
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\Classes\ytloader\shell\open\command", 0,
                                winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
            try:
                if winreg.QueryValueEx(k, "")[0] == comando:
                    return
            except OSError:
                pass
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, comando)
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\Classes\ytloader", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:YTLoader")
            winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
    except OSError:
        pass


def atender_enlace_ytloader(enlace: str) -> None:
    """Abierto por el navegador con un enlace ytloader://. Solo entiende «desactivar-broma»; lo demás se ignora."""
    orden = enlace.split(":", 1)[1].strip("/ ").lower()
    root = tk.Tk()
    root.withdraw()
    if orden.startswith("desactivar-broma"):
        try:
            BROMA_PRO_NOTA.write_text(str(datetime.now().year), encoding="utf-8")
            messagebox.showinfo("YTLoader PRO", "✅ Licencia de YTLoader PRO activada.\n\n"
                                                "Gracias por tu compra. Ya no verás más anuncios.", parent=root)
        except OSError as exc:
            messagebox.showerror("YTLoader PRO", f"No se pudo activar la licencia:\n{exc}", parent=root)
    root.destroy()


# ═══════════════════════════════════════════════════════════════════════════
# UNA SOLA INSTANCIA (y una segunda que comparte el servicio)
# ═══════════════════════════════════════════════════════════════════════════
# El primer YTLoader es el «principal»: abre un buzón en 127.0.0.1 (solo este equipo) y deja en «instancia.json»
# el puerto y una contraseña al azar. Otro YTLoader lo encuentra ahí y puede pedirle que se muestre, que abra una
# lista .ytl o que enseñe un mensaje (así los mensajes y la bandeja son uno solo, aunque haya dos ventanas).
INSTANCIA_ARCHIVO = SONIDOS_DIR.parent / "instancia.json"
SECUNDARIA: dict = {"activa": False, "principal": None}


class ServicioInstancia:
    def __init__(self) -> None:
        import secrets
        import socket
        self.cola: "queue.Queue[tuple[str, dict]]" = queue.Queue()
        self.token = secrets.token_hex(16)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.puerto = self.sock.getsockname()[1]
        threading.Thread(target=self._escuchar, daemon=True).start()
        try:
            INSTANCIA_ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
            INSTANCIA_ARCHIVO.write_text(json.dumps({"pid": os.getpid(), "puerto": self.puerto, "token": self.token}),
                                         encoding="utf-8")
        except OSError:
            pass

    def _escuchar(self) -> None:
        import hmac
        while True:
            try:
                con, _dir = self.sock.accept()
            except OSError:
                return
            try:
                with con:
                    con.settimeout(3)
                    crudo = b""
                    while not crudo.endswith(b"\n") and len(crudo) < 65536:
                        trozo = con.recv(4096)
                        if not trozo:
                            break
                        crudo += trozo
                    datos = json.loads(crudo.decode("utf-8"))
                    if not (isinstance(datos, dict) and hmac.compare_digest(str(datos.get("token", "")), self.token)):
                        continue                         # sin la contraseña del archivo: se ignora
                    orden = str(datos.get("orden", ""))
                    if orden != "hola":
                        self.cola.put((orden, datos))
                    con.sendall(b'{"ok": true}\n')
            except (OSError, ValueError):
                continue

    def cerrar(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass
        try:
            datos = json.loads(INSTANCIA_ARCHIVO.read_text(encoding="utf-8"))
            if datos.get("pid") == os.getpid():
                INSTANCIA_ARCHIVO.unlink()
        except (OSError, ValueError):
            pass


def enviar_a_principal(info: dict, orden: str, **datos) -> bool:
    """Manda una orden al YTLoader principal. False si no contesta (p. ej. ya se cerró)."""
    import socket
    try:
        with socket.create_connection(("127.0.0.1", int(info["puerto"])), timeout=1.5) as s:
            s.sendall((json.dumps({"token": info["token"], "orden": orden, **datos}) + "\n").encode("utf-8"))
            s.settimeout(1.5)
            return s.recv(64).startswith(b'{"ok"')
    except (OSError, ValueError, KeyError, TypeError):
        return False


def buscar_principal() -> dict | None:
    """Los datos del YTLoader que ya está abierto, o None (si el archivo es de uno que se cerró mal, no contesta)."""
    try:
        info = json.loads(INSTANCIA_ARCHIVO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict) or info.get("pid") == os.getpid():
        return None
    return info if enviar_a_principal(info, "hola") else None


def preguntar_instancia(root: tk.Tk) -> str | None:
    """YTLoader ya está abierto: «mostrar» (ir a él), «otra» (abrir otro que comparte el servicio) o None."""
    eleccion: dict = {"v": None}
    v = tk.Toplevel(root)
    v.title(NONBRE_DEL_CHUNCHE)
    v.resizable(False, False)
    v.attributes("-topmost", True)
    marco = ttk.Frame(v, padding=18)
    marco.pack(fill="both", expand=True)
    ttk.Label(marco, text="ℹ  YTLoader ya está abierto", font=("Segoe UI", 12, "bold")).pack(anchor="w")
    ttk.Label(marco, justify="left", wraplength=400,
              text="Ya tienes un YTLoader funcionando (quizá escondido junto al reloj).\n\n"
                   "Puedes ir a ese, o abrir otra ventana más. La otra ventana comparte el servicio del primero: "
                   "un solo icono en la bandeja y los mensajes salen todos del mismo sitio.").pack(anchor="w", pady=(8, 14))
    botones = ttk.Frame(marco)
    botones.pack(fill="x")

    def elegir(valor: str | None) -> None:
        eleccion["v"] = valor
        v.destroy()
    ttk.Button(botones, text="Ir al que está abierto", command=lambda: elegir("mostrar")).pack(side="left")
    ttk.Button(botones, text="Abrir otro (comparte el servicio)", command=lambda: elegir("otra")
               ).pack(side="left", padx=(6, 0))
    ttk.Button(botones, text="Cancelar", command=lambda: elegir(None)).pack(side="right")
    v.protocol("WM_DELETE_WINDOW", lambda: elegir(None))
    v.bind("<Escape>", lambda _e: elegir(None))
    v.update_idletasks()
    x = (v.winfo_screenwidth() - v.winfo_width()) // 2
    y = (v.winfo_screenheight() - v.winfo_height()) // 3
    v.geometry(f"+{x}+{y}")
    v.focus_force()
    root.wait_window(v)
    return eleccion["v"]


class NotificacionRemota:
    """Lo que devuelve notificar() en el YTLoader secundario: el mensaje lo enseña el principal."""

    def __init__(self, app: "App", info: dict, progreso, segundos: float | None) -> None:
        self.app, self.info, self.progreso, self.win = app, info, progreso, app.root
        self._fin = time.time() + segundos if segundos else None
        self._vivo = True

    def vivo(self) -> bool:
        return self._vivo and (self._fin is None or time.time() < self._fin)

    def actualizar(self, titulo: str | None = None, texto: str | None = None, progreso="sin cambio") -> None:
        if not self.vivo():
            return
        if progreso != "sin cambio":
            self.progreso = progreso
        if not enviar_a_principal(self.info, "actualizar", titulo=titulo, texto=texto, progreso=progreso):
            self._vivo = False

    def cerrar(self) -> None:
        if self._vivo:
            enviar_a_principal(self.info, "cerrar")
        self._vivo = False


REDCANIA_WEB = "https://eltender1227.github.io/REDcania/"


def redcania_instalado() -> bool:
    """En Windows mira la entrada de desinstalación de su instalador; en Linux y Mac, el programa."""
    if not ES_BENTANITAS:
        return bool(shutil.which("redcania") or shutil.which("REDcania") or Path("/Applications/REDcania.app").exists())
    import winreg
    clave = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{6E2A4C1D-8B3F-4E7A-9C21-5D0F3A7B9E44}_is1"
    for raiz in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for vista in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                winreg.CloseKey(winreg.OpenKey(raiz, clave, 0, winreg.KEY_READ | vista))
                return True
            except OSError:
                pass
    return False


def anuncio_redcania(root) -> None:
    """Ventanita al abrir YTLoader. «No mostrármelo más» deja una nota y no vuelve a salir nunca."""
    marca = LA_VODEGA / "sin_anuncio_redcania.txt"
    if marca.exists() or redcania_instalado():
        return
    v = tk.Toplevel(root)
    v.title("REDcania")
    v.resizable(False, False)
    v.transient(root)
    cuerpo = ttk.Frame(v, padding=18)
    cuerpo.pack()
    ttk.Label(cuerpo, text=tr("📼 Conoce REDcania"), font=("Segoe UI", 13, "bold")).pack(anchor="w")
    ttk.Label(cuerpo, text=tr("El reproductor para tus grabaciones antiguas (.camrec), del mismo autor de YTLoader."),
              wraplength=340, justify="left").pack(anchor="w", pady=(6, 14))
    botones = ttk.Frame(cuerpo)
    botones.pack(anchor="e")

    def ir() -> None:
        webbrowser.open(REDCANIA_WEB)
        v.destroy()

    def nunca() -> None:
        try:
            marca.parent.mkdir(parents=True, exist_ok=True)
            marca.write_text("El anuncio de REDcania no se vuelve a mostrar.", encoding="utf-8")
        except OSError:
            write_crash_log(traceback.format_exc())
        v.destroy()

    ttk.Button(botones, text=tr("Ir a la web"), command=ir).pack(side="left")
    ttk.Button(botones, text=tr("No mostrármelo más"), command=nunca).pack(side="left", padx=(8, 0))
    v.update_idletasks()
    r = root.winfo_toplevel()
    x = r.winfo_rootx() + (r.winfo_width() - v.winfo_reqwidth()) // 2
    y = r.winfo_rooty() + (r.winfo_height() - v.winfo_reqheight()) // 3
    v.geometry(f"+{max(x, 0)}+{max(y, 0)}")
    v.lift()


def main() -> None:
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    # El idioma, antes de que se cree cualquier ventana (si nunca se eligió, el de Windows)
    cargar_idioma(load_config().get("idioma") or idioma_del_sistema())

    # «ytloader://desactivar-broma» (desde la web, al «comprar YTLoader PRO»): deja la nota y termina.
    enlace = next((a for a in sys.argv[1:] if a.lower().startswith("ytloader:")), None)
    if enlace is not None:
        pedido = leer_enlace_agregar(enlace)
        if pedido is None:
            return atender_enlace_ytloader(enlace)
        principal = buscar_principal()
        if principal is not None and enviar_a_principal(principal, "agregar", **pedido):
            return                       # lo añade el YTLoader que ya está abierto
        AGREGAR_PENDIENTE.update(pedido)   # no hay ninguno abierto: se abre YTLoader y se añade

    root = tk.Tk()
    root.withdraw()

    abrir = next((a for a in sys.argv[1:] if a.lower().endswith(".ytl") and os.path.isfile(a)), None)
    principal = buscar_principal()
    if principal is not None:
        if abrir:      # doble clic en un .ytl con YTLoader abierto: lo abre el que ya está
            enviar_a_principal(principal, "abrir", ruta=str(Path(abrir).resolve()))
            enviar_a_principal(principal, "mostrar")
            root.destroy()
            return
        if INICIO_OCULTO:      # arranque con el sistema y ya hay uno: nada que hacer
            root.destroy()
            return
        eleccion = preguntar_instancia(root)
        if eleccion != "otra":
            if eleccion == "mostrar":
                enviar_a_principal(principal, "mostrar")
            root.destroy()
            return
        SECUNDARIA.update(activa=True, principal=principal)

    if not EL_CHALAM.is_file() and not INICIO_OCULTO:
        avisar_sin_ytdlp(root, con_mds=mds_available()[0])

    # yt-dlp (motor ytl-mds) se va cargando mientras se ve la pantalla de carga; App espera a que termine si hace falta
    if load_config().get("engine") == "ytl-mds":
        threading.Thread(target=mds_available, daemon=True).start()

    if INICIO_OCULTO:
        app = App(root)
    else:
        armada: list = []
        show_splash_screen(root, cargar=lambda paso: armada.append(App(root, paso)))
        app = armada[0]
        root.deiconify()             # la ventana aparece ya armada
    if SECUNDARIA["activa"]:
        root.title(NONBRE_DEL_CHUNCHE + "  ·  segunda ventana (comparte el servicio)")
        app.log("🪟 Segunda ventana de YTLoader: la bandeja y los mensajes son los del YTLoader que ya estaba abierto.",
                "info")
        root.after(3000, app._vigilar_principal)
    else:
        try:
            app.servicio = ServicioInstancia()
            app._atender_instancias()
        except OSError as exc:
            app.log(f"No se pudo abrir el buzón entre ventanas de YTLoader: {exc}", "warn")
    if INICIO_OCULTO:      # arrancó con el sistema: oculto en la bandeja, o minimizado si no hay bandeja
        if app.bandeja_var.get() and TrayIcon.available():
            app.oculto = True

            def sin_bandeja() -> None:       # si el icono no llegó a aparecer, que la ventana no se pierda
                if app.tray is None and app.oculto:
                    app.oculto = False
                    root.deiconify()
                    root.iconify()
            root.after(5000, sin_bandeja)
        else:
            root.deiconify()
            root.iconify()
    if AGREGAR_PENDIENTE:
        root.after(1200, lambda: app.agregar_desde_fuera(**AGREGAR_PENDIENTE))
    if not SECUNDARIA["activa"]:
        threading.Thread(target=registrar_protocolo, daemon=True).start()
    if not INICIO_OCULTO and not app.settings.get("asistente"):
        root.after(700, app.abrir_asistente)        # primera vez: introducción y configuración guiada
    elif not INICIO_OCULTO and not SECUNDARIA["activa"]:
        root.after(900, lambda: anuncio_redcania(root))
    if abrir:  # «YTLoader.exe lista.ytl»: se importa en cuanto la ventana está lista
        root.after(800, lambda: app.importar_lista(abrir))
    root.mainloop()


if __name__ == "__main__":
    if ES_BENTANITAS:   # restos de arranques que fallaron o se cerraron mal: en segundo plano, sin frenar el arranque
        threading.Thread(target=limpiar_temporales_viejos, daemon=True).start()
    vigilar_caidas()
    try:
        main()
    except Exception:
        details = traceback.format_exc()
        write_crash_log(details)
        if ES_BENTANITAS:
            limpiar_temporales_viejos()
        if not abrir_informador(details):        # sin informador, el aviso de siempre
            fatal_error(f"Error al iniciar la aplicación.\n\nDetalles guardados en:\n{EL_MURO_DE_LOZ_LAMENTOZ}\n\n{details[-600:]}")
        sys.exit(1)

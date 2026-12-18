#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YTLoader MCP: deja que una IA «vea» un video de TikTok, YouTube, Instagram, X, etc.

Servidor MCP (transporte stdio) que reutiliza lo que YTLoader ya trae: yt-dlp, ffmpeg, Whisper local
(whisper.cpp) y Gemma 3 4B (llama.cpp). Las funciones se importan de YTLoader.pyw y de ytl_mds/, no se copian.

REGLA DE ORO DEL TRANSPORTE stdio: stdout es SOLO el protocolo MCP. Aquí nunca se usa print() y todo log va a
stderr. Los programas externos se lanzan siempre con stdout/stderr capturados y stdin cerrado.

Herramientas:
    watch_video(url, max_height=720, include_frames=True, max_frames=6)
    summarize_video_local(url)
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.machinery
import importlib.util
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import types
from pathlib import Path

# ---------------------------------------------------------------------------------------------------------------
# Logs: SIEMPRE a stderr (o a un archivo si se define YTLOADER_MCP_LOG). Nunca a stdout.
# ---------------------------------------------------------------------------------------------------------------
_log_file = os.environ.get("YTLOADER_MCP_LOG")
logging.basicConfig(
    level=os.environ.get("YTLOADER_MCP_LOGLEVEL", "INFO").upper(),
    format="%(asctime)s [ytloader-mcp] %(levelname)s %(message)s",
    handlers=[logging.FileHandler(_log_file, encoding="utf-8") if _log_file else logging.StreamHandler(sys.stderr)],
)
log = logging.getLogger("ytloader-mcp")

AQUI = Path(__file__).resolve().parent
CACHE_DIR = Path(os.environ.get("YTLOADER_MCP_CACHE") or Path(tempfile.gettempdir()) / "ytloader_mcp")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MAX_TRANSCRIPT_CHARS = int(os.environ.get("YTLOADER_MCP_MAX_TRANSCRIPT", "60000"))  # tope para no inundar el contexto


# ---------------------------------------------------------------------------------------------------------------
# Carga de YTLoader.pyw como módulo (para reutilizar sus funciones sin duplicarlas)
# ---------------------------------------------------------------------------------------------------------------
class _Cualquiera:
    """Marcador de posición para las clases de Tkinter cuando no está instalado (solo hace falta para importar)."""

    def __init__(self, *a, **k):
        pass

    def __getattr__(self, nombre):
        return _Cualquiera()

    def __call__(self, *a, **k):
        return _Cualquiera()


class _ModuloFalso(types.ModuleType):
    def __getattr__(self, nombre):
        if nombre.startswith("__"):
            raise AttributeError(nombre)
        return type(nombre, (_Cualquiera,), {})


def _asegurar_tkinter() -> None:
    """YTLoader.pyw hace sys.exit() si falta tkinter; en un servidor sin interfaz lo sustituimos por uno vacío."""
    try:
        import tkinter  # noqa: F401
        from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk  # noqa: F401
        from tkinter import font  # noqa: F401
        return
    except Exception:
        log.info("tkinter no está disponible: se usa un sustituto vacío (no se necesita interfaz).")
    nombres = ("colorchooser", "filedialog", "messagebox", "simpledialog", "ttk", "font")
    base = _ModuloFalso("tkinter")
    sys.modules["tkinter"] = base
    for n in nombres:
        sub = _ModuloFalso("tkinter." + n)
        sys.modules["tkinter." + n] = sub
        setattr(base, n, sub)


_APP = None
_APP_LOCK = threading.Lock()


def app():
    """El módulo YTLoader.pyw ya cargado (una sola vez). Mientras carga, stdout se desvía a stderr."""
    global _APP
    with _APP_LOCK:
        if _APP is not None:
            return _APP
        ruta = AQUI / "YTLoader.pyw"
        if not ruta.is_file():
            raise RuntimeError(f"No encuentro YTLoader.pyw junto a ytloader_mcp.py ({AQUI}).")
        _asegurar_tkinter()
        cargador = importlib.machinery.SourceFileLoader("ytloader_app", str(ruta))
        spec = importlib.util.spec_from_loader("ytloader_app", cargador)
        modulo = importlib.util.module_from_spec(spec)
        sys.modules["ytloader_app"] = modulo
        with contextlib.redirect_stdout(sys.stderr):
            cargador.exec_module(modulo)
        with contextlib.suppress(Exception):
            modulo._export_js_runtime()          # el motor ytl-mds y yt-dlp leen deno/node de aquí
        _APP = modulo
        log.info("YTLoader %s cargado (ffmpeg=%s, whisper=%s)", modulo.APP_VERSION, modulo.ffmpeg_path(),
                 modulo.whisper_cli())
        return _APP


# ---------------------------------------------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------------------------------------------
class ErrorVideo(Exception):
    """Error esperable (enlace no soportado, falta de herramientas...). El mensaje es para la IA/usuario."""

    def __init__(self, mensaje: str, pistas: list[str] | None = None):
        super().__init__(mensaje)
        self.pistas = pistas or []


def _ejecutar(cmd: list[str], timeout: float, cwd: str | None = None) -> subprocess.CompletedProcess:
    """subprocess.run con stdin cerrado y stdout/stderr capturados: nada de esto puede llegar a nuestro stdout."""
    log.debug("ejecutando: %s", " ".join(cmd))
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout, cwd=cwd,
                          creationflags=NO_WINDOW)


def _texto(b: bytes | None) -> str:
    return (b or b"").decode("utf-8", "replace")


def _ytdlp_base() -> list[str]:
    a = app()
    ytdlp = Path(a.YTDLP)
    if not (ytdlp.is_file() or shutil.which(str(ytdlp))):
        # Sin el ejecutable, se usa yt-dlp como módulo de Python si está instalado (pip install yt-dlp).
        if importlib.util.find_spec("yt_dlp") is None:
            raise ErrorVideo("No encuentro yt-dlp.", ["Instálalo con: pip install yt-dlp (o ejecuta preparar_yt_dlp)."])
        cmd = [sys.executable, "-m", "yt_dlp"]
    else:
        cmd = [str(ytdlp)]
    cmd += ["--no-colors", "--no-warnings", "--no-playlist", "--ignore-config", "--newline"]
    ff = a.ffmpeg_path()
    if ff:
        cmd += ["--ffmpeg-location", ff]
    cmd += list(a.cookie_args()) + list(a.js_runtime_args())
    return cmd


def _ffmpeg() -> str:
    ff = app().ffmpeg_path()
    if not ff:
        raise ErrorVideo("No encuentro ffmpeg.", ["Instálalo (apt install ffmpeg / brew install ffmpeg) o ponlo junto a YTLoader.pyw."])
    return ff


def _segundos_a_marca(s: float) -> str:
    return app().hms(max(0, int(s)))


def _marca_srt_a_segundos(marca: str) -> float:
    h, m, resto = marca.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(resto.replace(",", "."))


def _cache_dir(url: str, info: dict | None) -> Path:
    """Carpeta de caché propia: extractor + id del video; si no hay id, un hash de la URL."""
    if info and info.get("id"):
        ext = re.sub(r"\W+", "", str(info.get("extractor_key") or info.get("extractor") or "web")).lower()
        clave = f"{ext}_{re.sub(r'[^A-Za-z0-9_-]', '_', str(info['id']))[:80]}"
    else:
        clave = "url_" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    d = CACHE_DIR / clave
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------------------------------------------
def _obtener_info(url: str) -> dict:
    """Metadatos sin descargar (yt-dlp --dump-single-json)."""
    r = _ejecutar(_ytdlp_base() + ["--dump-single-json", "--skip-download", url], timeout=120)
    if r.returncode != 0 or not r.stdout.strip():
        detalle = _texto(r.stderr)[-600:]
        raise ErrorVideo("yt-dlp no pudo leer el enlace: " + (detalle.strip().splitlines() or ["error desconocido"])[-1],
                         app().failure_hints(url, detalle))
    try:
        return json.loads(_texto(r.stdout))
    except json.JSONDecodeError as exc:
        raise ErrorVideo(f"Respuesta de yt-dlp no válida: {exc}") from exc


def _buscar(dir_: Path, patron: str) -> list[Path]:
    return sorted(p for p in dir_.glob(patron) if p.is_file() and p.stat().st_size > 0 and not p.name.endswith(".part"))


def _descargar(url: str, dir_: Path, max_height: int, info: dict) -> tuple[Path | None, Path | None, list[str]]:
    """Devuelve (mp4, solo_audio, avisos). Intenta video+audio ≤ max_height; si falla, solo audio.
    Reutiliza lo que ya esté en la caché."""
    avisos: list[str] = []
    h = int(max_height)
    sufijo = f"{h}p"
    video = dir_ / f"video_{sufijo}.mp4"
    if video.is_file() and video.stat().st_size > 0:
        log.info("caché: %s", video)
        return video, None, avisos
    audio_previo = _buscar(dir_, "audio.*")
    if audio_previo and not video.exists() and (dir_ / "solo_audio.flag").is_file():
        return None, audio_previo[0], ["Se reutilizó solo el audio de la caché (la descarga de video falló antes)."]

    fmt = f"bv*[height<={h}]+ba/b[height<={h}]/bv*+ba/b"
    base = _ytdlp_base() + ["-f", fmt, "--merge-output-format", "mp4", "-o", str(dir_ / f"video_{sufijo}.%(ext)s")]
    subs = ["--write-subs", "--sub-langs", "all,-live_chat", "--sub-format", "vtt/srt/best", "--convert-subs", "srt",
            "-o", "subtitle:" + str(dir_ / "subs.%(ext)s")]
    r = _ejecutar(base + subs + [url], timeout=1800)
    if r.returncode != 0:
        # los subtítulos fallan a veces (HTTP 429): reintento sin ellos antes de rendirme con el video
        log.warning("descarga con subtítulos falló (%s); reintento sin subtítulos", _texto(r.stderr)[-200:])
        r = _ejecutar(base + [url], timeout=1800)
    encontrados = _buscar(dir_, f"video_{sufijo}.*")
    mp4 = next((p for p in encontrados if p.suffix == ".mp4"), None)
    if mp4 is None and encontrados:
        mp4 = _a_mp4(encontrados[0], video)
    if mp4 and not _tiene_video(mp4):
        avisos.append("La fuente solo trae audio (sin imagen).")
        return None, mp4, avisos
    if mp4:
        return mp4, None, avisos

    # --- respaldo: TikTok y otros fallan a veces con el formato combinado → solo audio + transcripción
    detalle = _texto(r.stderr)[-500:]
    log.warning("video combinado falló; probando solo audio: %s", detalle[-200:])
    avisos.append("No se pudo descargar el video combinado; se usó solo el audio (sin imágenes).")
    r2 = _ejecutar(_ytdlp_base() + ["-f", "ba/b", "-x", "--audio-format", "m4a", "-o", str(dir_ / "audio.%(ext)s"), url],
                   timeout=1800)
    audio = _buscar(dir_, "audio.*")
    if r2.returncode != 0 or not audio:
        raise ErrorVideo("No se pudo descargar ni el video ni el audio: " + (_texto(r2.stderr).strip().splitlines() or [detalle])[-1],
                         app().failure_hints(url, detalle + _texto(r2.stderr)))
    (dir_ / "solo_audio.flag").write_text("1")
    return None, audio[0], avisos


def _tiene_video(media: Path) -> bool:
    probe = app().ffprobe_path()
    if not probe:
        return True
    r = _ejecutar([probe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0",
                   str(media)], timeout=60)
    return "video" in _texto(r.stdout)


def _a_mp4(origen: Path, destino: Path) -> Path | None:
    """Si yt-dlp dejó un mkv/webm, lo pasa a mp4 con ffmpeg (copia si se puede, si no recodifica)."""
    for extra in (["-c", "copy"], ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-c:a", "aac"]):
        r = _ejecutar([_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(origen), *extra, str(destino)],
                      timeout=1800)
        if r.returncode == 0 and destino.is_file():
            origen.unlink(missing_ok=True)
            return destino
    return None


def _subtitulos_nativos(dir_: Path, idioma_pref: str | None) -> tuple[list[dict], str] | None:
    """Subtítulos escritos por el autor que yt-dlp dejó en la caché (subs.<idioma>.srt)."""
    a = app()
    candidatos = _buscar(dir_, "subs.*.srt")
    if not candidatos:
        return None

    def idioma(p: Path) -> str:
        return p.name[len("subs."):-len(".srt")].lower()

    orden = sorted(candidatos, key=lambda p: (not (idioma_pref and idioma(p).startswith(idioma_pref)),
                                              not idioma(p).startswith("en"), idioma(p)))
    for p in orden:
        bloques = _bloques(a._leer_srt(p))
        if bloques:
            return bloques, idioma(p)
    return None


def _bloques(srt: list[tuple[str, str]]) -> list[dict]:
    salida = []
    for tiempos, texto in srt:
        ini, _, fin = tiempos.partition("-->")
        texto = re.sub(r"<[^>]+>", "", texto).replace("\n", " ").strip()
        if texto:
            salida.append({"start": round(_marca_srt_a_segundos(ini), 2), "end": round(_marca_srt_a_segundos(fin.split()[0]), 2),
                           "text": texto})
    return salida


class _Contexto:
    """Lo mínimo que DownloadManager._transcribir espera de «self» (log, emit, parada, candado, proceso).
    Así se reutiliza la transcripción de YTLoader tal cual, sin copiarla."""

    def __init__(self):
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        self._proc = None

    def log(self, mensaje, nivel="info"):
        log.info("whisper: %s", mensaje)

    def emit(self, *_a, **_k):
        pass


def _transcribir_whisper(media: Path, dir_: Path) -> tuple[list[dict], str]:
    a = app()
    cli, modelo, ff = a.whisper_cli(), a.whisper_modelo(), a.ffmpeg_path()
    if not (cli and modelo and ff):
        falta = "whisper-cli" if not cli else "el modelo ggml-*.bin de Whisper" if not modelo else "ffmpeg"
        raise ErrorVideo(f"Whisper local no disponible: falta {falta}.",
                         ["Descarga whisper.cpp (whisper-cli) y un modelo ggml-base.bin; colócalos en la carpeta "
                          f"'whisper' junto a YTLoader.pyw o en {a.DATOS_DIR / 'whisper'}."])
    tmp = Path(tempfile.mkdtemp(prefix="ytl_whisper_", dir=str(dir_)))
    try:
        srt, hablado = a.DownloadManager._transcribir(_Contexto(), media, cli, modelo, ff, tmp)   # lógica de YTLoader
        bloques = _bloques(a._leer_srt(srt))
        return bloques, hablado
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _transcripcion(dir_: Path, media: Path, info: dict) -> tuple[list[dict], str, str]:
    """(segmentos, idioma, fuente). Prefiere subtítulos del autor; si no hay, Whisper local; si no hay Whisper,
    subtítulos automáticos de la plataforma."""
    cache = dir_ / "transcript.json"
    if cache.is_file():
        with contextlib.suppress(Exception):
            d = json.loads(cache.read_text(encoding="utf-8"))
            return d["segments"], d["language"], d["source"]
    pref = (info.get("language") or "")[:2].lower() or None
    nativo = _subtitulos_nativos(dir_, pref)
    if nativo:
        segs, lang, fuente = nativo[0], nativo[1], "subtítulos nativos de la plataforma"
    else:
        try:
            segs, lang = _transcribir_whisper(media, dir_)
            fuente = "Whisper local"
        except ErrorVideo as exc_whisper:
            # último recurso: subtítulos automáticos (suelen venir en YouTube)
            segs = []
            _ejecutar(_ytdlp_base() + ["--skip-download", "--write-auto-subs", "--sub-langs", "all,-live_chat",
                                           "--convert-subs", "srt", "-o", "subtitle:" + str(dir_ / "subs.%(ext)s"),
                                           info.get("webpage_url") or info.get("original_url") or ""], timeout=300)
            auto = _subtitulos_nativos(dir_, pref)
            if not auto:
                raise exc_whisper
            segs, lang, fuente = auto[0], auto[1], "subtítulos automáticos de la plataforma (Whisper no disponible)"
    cache.write_text(json.dumps({"segments": segs, "language": lang, "source": fuente}, ensure_ascii=False), encoding="utf-8")
    return segs, lang, fuente


def _duracion(media: Path, info: dict) -> float:
    d = info.get("duration")
    if isinstance(d, (int, float)) and d > 0:
        return float(d)
    probe = app().ffprobe_path()
    if probe:
        r = _ejecutar([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(media)], timeout=60)
        with contextlib.suppress(ValueError):
            return float(_texto(r.stdout).strip())
    return 0.0


def _extraer_frames(video: Path, dir_: Path, duracion: float, n: int) -> list[tuple[float, Path]]:
    """n frames distribuidos uniformemente (en el centro de n tramos iguales), JPEG de ≤768 px de ancho."""
    n = max(1, min(int(n), 12))
    carpeta = dir_ / f"frames_{n}"
    carpeta.mkdir(exist_ok=True)
    if duracion <= 0:
        instantes = [0.0]
    else:
        instantes = [duracion * (i + .5) / n for i in range(n)]
    salida: list[tuple[float, Path]] = []
    for i, t in enumerate(instantes, 1):
        destino = carpeta / f"frame_{i:02d}_{int(t):05d}s.jpg"
        if not destino.is_file():
            r = _ejecutar([_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(video),
                           "-frames:v", "1", "-vf", "scale='min(768,iw)':-2", "-q:v", "4", str(destino)], timeout=120)
            if r.returncode != 0 or not destino.is_file():
                log.warning("frame %s falló: %s", i, _texto(r.stderr)[-200:])
                continue
        salida.append((t, destino))
    return salida


def _procesar(url: str, max_height: int, include_frames: bool, max_frames: int) -> dict:
    """Todo el pipeline. Devuelve un dict serializable con rutas locales."""
    a = app()
    url = (url or "").strip()
    if not re.match(r"^https?://", url, re.I):
        raise ErrorVideo("La URL debe empezar por http:// o https://.")
    motivo = a.motivo_bloqueo(url)       # misma lista de bloqueo que usa la aplicación
    if motivo:
        raise ErrorVideo(f"YTLoader no procesa este enlace: {motivo}.")
    max_height = max(144, min(int(max_height), 2160))

    info = _obtener_info(url)
    motivo = a.motivo_bloqueo(url, info)
    if motivo:
        raise ErrorVideo(f"YTLoader no procesa este contenido: {motivo}.")
    if info.get("_type") == "playlist" or info.get("entries"):
        raise ErrorVideo("El enlace es una lista/perfil; pasa el enlace de un video concreto.")
    if info.get("is_live"):
        raise ErrorVideo("Es una transmisión en vivo; no se puede analizar hasta que termine.")

    dir_ = _cache_dir(url, info)
    video, solo_audio, avisos = _descargar(url, dir_, max_height, info)
    media = video or solo_audio
    segs, idioma, fuente = _transcripcion_segura(dir_, media, info, avisos)
    duracion = _duracion(media, info)

    frames: list[tuple[float, Path]] = []
    if include_frames and video:
        frames = _extraer_frames(video, dir_, duracion, max_frames)
    elif include_frames:
        avisos.append("Sin frames: solo hay audio.")

    return {
        "metadata": {
            "title": info.get("title"), "uploader": info.get("uploader") or info.get("channel"),
            "description": (info.get("description") or "")[:2000], "duration_seconds": duracion,
            "duration": _segundos_a_marca(duracion), "platform": a.guess_site(url) if a.platform_key(url) else (info.get("extractor_key") or a.guess_site(url)),
            "video_id": info.get("id"), "upload_date": info.get("upload_date"), "view_count": info.get("view_count"),
            "like_count": info.get("like_count"), "url": url,
        },
        "transcript": {"language": idioma, "source": fuente, "segments": segs},
        "video_path": str(video) if video else None,
        "audio_path": str(solo_audio) if solo_audio else None,
        "frames": [{"time_seconds": round(t, 1), "time": _segundos_a_marca(t), "path": str(p)} for t, p in frames],
        "warnings": avisos,
        "cache_dir": str(dir_),
    }


def _transcripcion_segura(dir_: Path, media: Path, info: dict, avisos: list[str]):
    """La falta de transcripción no debe tumbar el resultado: se avisa y se siguen entregando metadata y frames."""
    try:
        return _transcripcion(dir_, media, info)
    except ErrorVideo as exc:
        avisos.append("Sin transcripción: " + str(exc) + " " + " ".join(exc.pistas))
    except Exception as exc:      # noqa: BLE001 - nunca romper la respuesta por la transcripción
        log.exception("transcripción falló")
        avisos.append(f"Sin transcripción: {type(exc).__name__}: {exc}")
    return [], "und", "no disponible"


def _transcripcion_en_texto(segs: list[dict], limite: int = MAX_TRANSCRIPT_CHARS) -> str:
    lineas, total = [], 0
    for s in segs:
        linea = f"[{_segundos_a_marca(s['start'])}] {s['text']}"
        total += len(linea) + 1
        if total > limite:
            lineas.append("[… transcripción recortada por longitud …]")
            break
        lineas.append(linea)
    return "\n".join(lineas)


# ---------------------------------------------------------------------------------------------------------------
# Servidor MCP (FastMCP en mcp 1.x; MCPServer —mismo API— en mcp 2.x)
# ---------------------------------------------------------------------------------------------------------------
try:
    from mcp.server.fastmcp import FastMCP, Image
except ImportError:
    try:
        from mcp.server.mcpserver import MCPServer as FastMCP, Image
    except ImportError:
        log.error("Falta el paquete 'mcp'. Instálalo con:  pip install mcp")
        sys.exit(1)

mcp = FastMCP(
    "ytloader",
    instructions=(
        "Usa watch_video cuando el usuario comparta un enlace de TikTok, YouTube, Instagram, X u otra plataforma "
        "de video que no puedas abrir. Devuelve metadatos, la transcripción con marcas de tiempo y frames clave "
        "para que puedas opinar sobre el video. summarize_video_local da solo un resumen corto (ahorra tokens)."
    ),
)


def _formato_texto(r: dict) -> str:
    m = r["metadata"]
    t = r["transcript"]
    partes = [
        f"# {m['title']}",
        f"Plataforma: {m['platform']} · Autor: {m['uploader']} · Duración: {m['duration']} · URL: {m['url']}",
    ]
    if m["description"]:
        partes += ["", "## Descripción", m["description"]]
    partes += ["", f"## Transcripción ({t['language']}, fuente: {t['source']})",
               _transcripcion_en_texto(t["segments"]) or "(sin transcripción disponible)"]
    if r["frames"]:
        partes += ["", "## Frames (imágenes adjuntas, en este orden)"] + \
                  [f"- [{f['time']}] {f['path']}" for f in r["frames"]]
    partes += ["", "## Archivos locales", f"- Video: {r['video_path'] or '(solo audio)'}"]
    if r["audio_path"]:
        partes.append(f"- Audio: {r['audio_path']}")
    if r["warnings"]:
        partes += ["", "## Avisos"] + [f"- {w}" for w in r["warnings"]]
    return "\n".join(partes)


@mcp.tool()
def watch_video(url: str, max_height: int = 720, include_frames: bool = True, max_frames: int = 6) -> list:
    """Mira un video (TikTok, YouTube, Instagram, X, etc.) y devuelve lo necesario para opinar sobre él:
    metadatos, transcripción con marcas de tiempo, frames clave (imágenes) y la ruta local del MP4.

    Args:
        url: enlace del video.
        max_height: altura máxima del video descargado (por defecto 720).
        include_frames: adjuntar imágenes de frames clave (para ver el contenido visual y el texto en pantalla).
        max_frames: máximo de frames (1-12, por defecto 6), repartidos uniformemente.
    """
    try:
        r = _procesar(url, max_height, include_frames, max_frames)
    except ErrorVideo as exc:
        msg = f"ERROR: {exc}" + ("\n" + "\n".join(f"- {p}" for p in exc.pistas) if exc.pistas else "")
        return [msg]
    except subprocess.TimeoutExpired as exc:
        return [f"ERROR: tiempo agotado ejecutando {Path(str(exc.cmd[0])).name}. Prueba con un video más corto."]
    except Exception as exc:      # noqa: BLE001
        log.exception("watch_video falló")
        return [f"ERROR inesperado: {type(exc).__name__}: {exc}"]
    contenido: list = [_formato_texto(r)]
    for f in r["frames"]:
        try:
            contenido.append(Image(path=f["path"]))
        except Exception:     # noqa: BLE001 - el cliente igual tiene la ruta en el texto
            log.exception("no se pudo adjuntar %s", f["path"])
    contenido.append("JSON estructurado:\n" + json.dumps(
        {k: v for k, v in r.items() if k != "transcript"} | {"transcript_language": r["transcript"]["language"],
                                                              "transcript_source": r["transcript"]["source"]},
        ensure_ascii=False))
    return contenido


SISTEMA_RESUMEN = ("Eres un asistente que resume videos a partir de su transcripción con marcas de tiempo. "
                   "Responde en el idioma de la transcripción, de forma compacta: 1 frase de tema, 3-6 viñetas con "
                   "los puntos clave (con su marca de tiempo aproximada) y el tono del video. No inventes lo que no "
                   "esté en el texto.")
TROZO_CHARS = 6000       # la IA local usa contexto de 4096 tokens (CerebroIA: «-c 4096»)


def _resumir(r: dict) -> str:
    a = app()
    cerebro = a.CEREBRO
    cerebro.cerebro = "listo"                      # Gemma 3 4B
    if not cerebro.descargado():
        raise ErrorVideo("La IA local (Gemma 3 4B) no está descargada.",
                         ["Ábrela una vez desde YTLoader (compañero de descarga con IA) para bajar llama.cpp y el modelo; "
                          f"se guardan en {a.IA_DIR}."])
    segs = r["transcript"]["segments"]
    if not segs:
        raise ErrorVideo("No hay transcripción que resumir.")
    m = r["metadata"]
    cabecera = f"Título: {m['title']}\nAutor: {m['uploader']}\nDuración: {m['duration']}\n"
    texto = _transcripcion_en_texto(segs)
    trozos = [texto[i:i + TROZO_CHARS] for i in range(0, len(texto), TROZO_CHARS)]
    if len(trozos) == 1:
        return cerebro.preguntar(SISTEMA_RESUMEN, cabecera + "\nTranscripción:\n" + trozos[0], max_tokens=500)
    parciales = [cerebro.preguntar(SISTEMA_RESUMEN, f"{cabecera}\nParte {i}/{len(trozos)} de la transcripción:\n{t}",
                                   max_tokens=350) for i, t in enumerate(trozos, 1)]
    return cerebro.preguntar(SISTEMA_RESUMEN, cabecera + "\nResúmenes parciales, en orden:\n\n" + "\n\n".join(parciales)
                             + "\n\nUnifícalos en un único resumen compacto.", max_tokens=500)


@mcp.tool()
def summarize_video_local(url: str) -> str:
    """Resume un video con la IA local de YTLoader (Gemma 3 4B): descarga/transcribe y devuelve solo un resumen
    corto en texto, sin imágenes (ahorra tokens). Más lento que watch_video si el modelo local no está cargado."""
    try:
        r = _procesar(url, 360, False, 1)       # sin frames y a baja resolución: solo hace falta el audio/texto
        resumen = _resumir(r)
    except ErrorVideo as exc:
        return f"ERROR: {exc}" + ("\n" + "\n".join(f"- {p}" for p in exc.pistas) if exc.pistas else "")
    except Exception as exc:      # noqa: BLE001
        log.exception("summarize_video_local falló")
        return f"ERROR inesperado: {type(exc).__name__}: {exc}"
    m = r["metadata"]
    avisos = ("\n\nAvisos: " + " ".join(r["warnings"])) if r["warnings"] else ""
    return f"{m['title']} — {m['uploader']} ({m['duration']}, {m['platform']})\n\n{resumen}{avisos}"


def main() -> None:
    log.info("YTLoader MCP arrancando (stdio). Caché: %s", CACHE_DIR)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

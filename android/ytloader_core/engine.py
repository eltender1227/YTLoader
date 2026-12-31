# -*- coding: utf-8 -*-
"""
Motor de descargas: usa el MÓDULO yt_dlp (no hay yt-dlp.exe en Android). Sin interfaz: se prueba en cualquier PC.

· Progreso REAL por «progress_hooks» (bytes, velocidad, ETA): no se parsea texto.
· Pausar/cancelar = el hook lanza DownloadCancelled; yt-dlp deja el .part y «continuedl» lo reanuda.
· Directos: se detienen finalizando el .part (MPEG-TS) en un archivo reproducible.
"""
from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import mds
from . import letras
from .covers import embed_cover, why_missing
from .files import discard_partials, real_size, unique_path
from .models import Job
from .options import VIDEO_QUALITIES, build_ydl_opts, mp3_bitrate, video_height
from .subs import SubsCancelled, SubsError, add_subtitles, npu_works
from .urls import InvalidURL, validate_url

log = logging.getLogger("ytloader.engine")
MAX_ITEMS = 500
# YouTube a veces rechaza (403) lo que él mismo acaba de ofrecer. None = lo que elija yt-dlp; luego, vía por vía.
YOUTUBE_WAYS = (None, None, "tv_samsung", "visionos", "web_embedded", "android_vr")
RETRY_WAIT = 4.0


class EngineUnavailable(RuntimeError):
    """Falta el módulo yt_dlp."""


class ProbeError(RuntimeError):
    pass


def import_yt_dlp():
    try:
        import yt_dlp

        return yt_dlp
    except ImportError as exc:
        raise EngineUnavailable("Falta el módulo yt-dlp (en el APK lo incluye buildozer.spec → requirements).") from exc


@dataclass
class ProbeResult:
    kind: str  # "video" | "playlist"
    title: str = ""
    site: str = ""
    duration: float = 0.0
    live: bool = False
    items: list = field(default_factory=list)  # playlist: [{"url","title","duration"}]
    entry_count: int = 0
    est_music: float = 0.0
    est_video: dict = field(default_factory=dict)  # altura → bytes


class Control:
    """Canal para pedir a una descarga en curso que se detenga y de qué manera."""

    def __init__(self) -> None:
        self.cancel = threading.Event()
        self.mode: str | None = None  # pause | cancel | discard | stop_live

    def request(self, mode: str) -> None:
        self.mode = mode
        self.cancel.set()


class _Logger:
    """Guarda el último error de yt-dlp (para explicarlo) y no escribe en pantalla."""

    def __init__(self) -> None:
        self.last_error = ""
        self.warnings: list[str] = []

    def debug(self, msg): pass
    def info(self, msg): pass

    def warning(self, msg):
        self.warnings.append(str(msg))

    def error(self, msg):
        self.last_error = str(msg)


def friendly_error(text: str) -> str:
    low = (text or "").lower()
    clean = (text or "error desconocido").replace("ERROR: ", "").strip()
    if "requested format is not available" in low:
        return "No hay un formato disponible para este enlace. Actualiza yt-dlp o prueba otra calidad."
    if "javascript runtime" in low or "js runtime" in low or "n challenge" in low:
        return "No se pudo resolver la protección JavaScript de YouTube. Puede que haga falta una versión nueva de YTLoader."
    if "http error 403" in low:
        return "El sitio rechazó la descarga (error 403), también al reintentar. Prueba más tarde o con otra red."
    if "sign in" in low or "login" in low or "private" in low:
        return "El contenido exige iniciar sesión o es privado."
    return clean if len(clean) <= 160 else clean[:157] + "…"


def _estimate(info: dict, kind: str, height: int) -> float:
    best = 0.0
    for fmt in info.get("formats") or []:
        size = fmt.get("filesize") or fmt.get("filesize_approx") or 0
        if not size:
            continue
        audio_only = fmt.get("vcodec") in (None, "none") and fmt.get("acodec") not in (None, "none")
        muxed = fmt.get("vcodec") not in (None, "none") and fmt.get("acodec") not in (None, "none")
        if kind == "music" and audio_only:
            best = max(best, float(size))
        elif kind == "video" and muxed and (not height or (fmt.get("height") or 0) <= height):
            best = max(best, float(size))
    return best


def _describe_video(info: dict, asked: str) -> str:
    """Resolución y fps REALES del archivo («1080p 60 fps»), y si es menos de lo pedido, que el video no tenía más."""
    source = next((f for f in info.get("requested_formats") or [] if f.get("height")), info)
    sides = [int(x) for x in (source.get("width"), source.get("height")) if x]
    if not source.get("height"):
        return ""
    side = min(sides)
    text = VIDEO_QUALITIES[str(side)] if str(side) in VIDEO_QUALITIES else f"{side}p"
    if source.get("fps"):
        text += f" {source['fps']:.0f} fps"
    return text + (" (no había más)" if side < video_height(asked) * 0.7 else "")


class DownloadEngine:
    def __init__(self, yt_dlp_module=None, ffmpeg: str | None = None) -> None:
        self._yt = yt_dlp_module
        self.ffmpeg = ffmpeg
        self.quick = None  # lectura rápida de un video (rapido.datos); None = siempre la completa
        self._encoder: str | None = None
        self._ffmpeg_problem = ""
        self.motor = "classic"  # o "ytl-mds" (ver mds.py)
        self.js: str | None = None  # ejecutable de QuickJS (YouTube lo necesita)
        self.cache_dir: str = ""  # aquí yt-dlp guarda lo ya resuelto, para no repetirlo en cada descarga
        self.whisper: str | None = None  # ejecutable de whisper.cpp
        self.models_dir: str = ""
        self.npu: dict | None = None  # {"cli", "probe", "env"}: solo si el celular puede tener NPU compatible
        self.npu_ready = False

    @property
    def yt_dlp(self):
        if self._yt is None:
            self._yt = import_yt_dlp()
        return self._yt

    def _site_opts(self, way: str | None = None) -> dict:
        """Opciones comunes para hablar con las páginas."""
        opts: dict = {}
        if self.js:
            opts["js_runtimes"] = {"quickjs": {"path": self.js}}
        if self.cache_dir:
            opts["cachedir"] = self.cache_dir
        # Sin vía elegida se suman las de siempre y la de TV: algunas solo ofrecen calidades bajas y yt-dlp junta los formatos.
        opts["extractor_args"] = {"youtube": {"player_client": [way] if way else ["default", "tv_samsung"]}}
        return opts

    # ------------------------------------------------------------ lectura de datos
    def probe(self, url: str, maybe_playlist: bool = True) -> ProbeResult:
        if self.quick is not None and not maybe_playlist:  # un solo video: basta con título y artista
            found = self.quick(url)
            if found:
                return ProbeResult("video", title=found["title"])
        logger = _Logger()
        opts = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": "in_playlist",
                "noplaylist": not maybe_playlist, "socket_timeout": 20, "logger": logger, **self._site_opts()}
        try:
            with self.yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
        except EngineUnavailable:
            raise
        except Exception as exc:
            raise ProbeError(friendly_error(logger.last_error or str(exc))) from exc
        if not isinstance(info, dict):
            raise ProbeError("No se pudieron leer los datos del enlace.")
        if info.get("_type") == "playlist" or info.get("entries") is not None:
            entries = list(info.get("entries") or [])
            items, seen = [], set()
            for entry in entries[:MAX_ITEMS]:
                if not isinstance(entry, dict):
                    continue
                link = entry.get("url") or entry.get("webpage_url")
                if not link and str(entry.get("ie_key", "")).lower() == "youtube" and entry.get("id"):
                    link = f"https://www.youtube.com/watch?v={entry['id']}"
                try:
                    clean = validate_url(link).url
                except InvalidURL:
                    continue  # elementos con enlaces no permitidos se ignoran
                if clean in seen:
                    continue
                seen.add(clean)
                items.append({"url": clean, "title": str(entry.get("title") or entry.get("id") or clean),
                              "duration": float(entry.get("duration") or 0)})
            return ProbeResult("playlist", title=str(info.get("title") or "Lista"), items=items,
                               entry_count=len(entries))
        live = bool(info.get("is_live")) or info.get("live_status") == "is_live"
        heights = {0, 1080, 720, 480, 360}
        return ProbeResult("video", title=str(info.get("track") or info.get("title") or ""),
                           duration=float(info.get("duration") or 0), live=live,
                           est_music=_estimate(info, "music", 0),
                           est_video={h: _estimate(info, "video", h) for h in heights})

    # ------------------------------------------------------------ descarga
    def download(self, job: Job, out_dir, control: Control, notify=None) -> str:
        """Devuelve 'ok' | 'error' | 'paused' | 'cancelled'. Bloquea: llamar desde un hilo."""
        out_dir = Path(out_dir)
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            job.error = f"No se pudo usar la carpeta de destino: {exc}"
            return "error"
        yt = self.yt_dlp
        job.base_bytes = job.loaded = job.total = 0.0
        job.note = job.phase = job.got = ""
        job.detail = [] if self.js else ["sin QuickJS"]
        job.error, job.validated, job.cover_embedded, job.files = "", False, False, []
        job.has_lyrics, job.lyrics_file, job.lyrics_copy, job.copies = False, "", "", []
        job.lyrics_text = job.lyrics_source = ""
        started = time.time()
        before = {p.name for p in out_dir.iterdir() if p.is_file()}
        throttle = {"last": 0.0}
        logger = _Logger()
        cancel_exc = getattr(getattr(yt, "utils", None), "DownloadCancelled", None) or _Cancelled

        def hook(d: dict) -> None:
            if control.cancel.is_set():
                raise cancel_exc()
            self._on_hook(job, d, before, started, notify, throttle)

        def fetch(folder: Path, extra: dict | None = None) -> tuple[dict, list[str]]:
            return self._fetch(yt, job, folder, control, hook, logger, notify, extra or {})

        def convert(path: str) -> str:
            if job.kind != "music" or not self.ffmpeg or job.live:
                return path
            if job.fmt == "m4a":
                if path.lower().endswith(".m4a"):
                    return path  # es el audio original: no hay nada que convertir
                job.note = "La página no tenía M4A: quedó en MP3"
            job.converting = True
            if notify is not None:
                notify(job)
            try:
                mp3 = self._to_mp3(job, path, control)
            finally:
                job.converting = False
            if mp3 is None:
                logger.last_error = job.error
                raise _Cancelled()
            return mp3

        own = self.motor == "ytl-mds" and not job.live
        try:
            if own:
                before = set()  # se trabaja en una carpeta temporal propia
                info, final = mds.download(self, job, out_dir, control, notify, fetch, convert)
                files = [final]
            else:
                info, files = fetch(out_dir)
                if control.cancel.is_set() and job.live and control.mode == "stop_live":
                    return self._finish_live(job, out_dir)
                bad = [f for f in files if not os.path.isfile(f) or os.path.getsize(f) <= 0 or os.path.exists(f + ".part")]
                if not files or bad:
                    job.error = "El archivo está incompleto o vacío." if bad else "yt-dlp no generó ningún archivo."
                    return "error"
                if job.kind == "music":
                    files = [convert(files[0])]
        except Exception as exc:  # noqa: BLE001
            return self._on_exception(exc, job, control, logger, out_dir)
        if job.kind == "video":
            job.got = _describe_video(info, job.quality)
        if job.kind == "video" and job.subs and not job.live:
            finished = self._subtitle(job, files[0], control, notify)
            if not finished and control.mode in ("pause", "discard"):  # «Detener» conserva el video, ya completo
                if control.mode == "discard" and files[0] not in job.preexisting:
                    job.artifacts.append(files[0])
                return self._on_exception(_Cancelled(), job, control, logger, out_dir)
        job.files = files
        job.validated = True
        if job.kind == "music" and not job.live and not own:  # ytl-mds ya puso las suyas
            job.cover_embedded = embed_cover(files[0], info, cover=job.cover, ffmpeg=self.ffmpeg)
            if job.cover and not job.cover_embedded:
                reason = f"Sin carátula: {why_missing(info, self.ffmpeg)}"
                job.note = f"{job.note} · {reason}" if job.note else reason
        if job.kind == "music" and job.lyrics and not job.live:
            self._lyrics(job, files[0], info)
        return "ok"

    def _lyrics(self, job: Job, path: str, info: dict) -> None:
        """Nunca estropea la descarga: si no hay letra o falla la red, job.note lo dice."""
        try:
            lrc, source = letras.find(info)
        except Exception as exc:  # noqa: BLE001
            log.warning("No se pudo buscar la letra: %s", exc)
            reason = f"Sin letra: {str(exc)[:80]}"
        else:
            if lrc:
                job.lyrics_file = letras.save(path, lrc)
                if job.lyrics_file:
                    job.artifacts.append(job.lyrics_file)
                job.has_lyrics, job.lyrics_text, job.lyrics_source = True, lrc, source
                if letras.timed_lines(lrc):
                    return
                reason = "Letra sin sincronizar"
            else:
                reason = "Sin letra para esta canción"
        job.note = f"{job.note} · {reason}" if job.note else reason

    def _fetch(self, yt, job: Job, folder: Path, control: Control, hook, logger: _Logger, notify, extra: dict) -> tuple[dict, list[str]]:
        """Baja con yt-dlp y devuelve (datos, archivos). Si YouTube responde 403, repite y luego prueba otras vías."""
        ways = YOUTUBE_WAYS if "youtu" in job.url else (None,)
        first_error = ""
        own, live = extra.get("match_filter"), []

        def check(info, *args, **kwargs):  # yt-dlp lo llama con todos los datos justo antes de bajar
            if not job.live and (info.get("is_live") or info.get("live_status") == "is_live"):
                live.append(True)  # la lectura rápida no sabe si es un directo: se vuelve a empezar como tal
                return "es un directo"
            size = _estimate(info, job.kind, video_height(job.quality) if job.kind == "video" else 0)
            if size:
                job.est_bytes = size
            return own(info, *args, **kwargs) if own else None
        for n, way in enumerate(ways):
            opts = {**build_ydl_opts(job, folder, ffmpeg=self.ffmpeg, hook=hook, logger=logger), **self._site_opts(way), **extra, "match_filter": check}
            try:
                with yt.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(job.url, download=True) or {}
                    if not live:
                        return info, self._collect_files(ydl, info)
                job.live = True
                return self._fetch(yt, job, folder, control, hook, logger, notify, extra)
            except Exception as exc:  # noqa: BLE001
                text = logger.last_error or str(exc)
                first_error = first_error or text
                job.detail.append(f"{way or 'normal'}: {text}")
                # solo se insiste si lo primero fue un 403; las otras vías pueden fallar por motivos suyos
                if "403" not in first_error or n == len(ways) - 1 or control.cancel.is_set():
                    logger.last_error = first_error
                    raise
                log.warning("Rechazado (%s) por la vía %s: %s", job.url, way or "normal", text)
                if ways[n + 1] != way:
                    discard_partials(job, folder)  # otra vía puede dar otro archivo: no se mezclan trozos
                logger.last_error, job.base_bytes, job.loaded = "", 0.0, 0.0
                job.phase = f"YouTube rechazó la descarga. Reintento {n + 1} de {len(ways) - 1}…"
                if notify is not None:
                    notify(job)
                control.cancel.wait(RETRY_WAIT)
                job.phase = ""
                if control.cancel.is_set():
                    raise
        raise RuntimeError("sin vías")  # inalcanzable

    @property
    def can_subtitle(self) -> bool:
        return bool(self.whisper and self.ffmpeg and self.models_dir)

    def check_npu(self) -> bool:
        """Arranca la NPU de verdad (no se fía del modelo de celular). Bloquea hasta unos segundos: llamar desde un hilo."""
        self.npu_ready = bool(self.npu) and npu_works(self.npu)
        return self.npu_ready

    # ------------------------------------------------------------ subtítulos con Whisper
    def _subtitle(self, job: Job, video: str, control: Control, notify) -> bool:
        """Nunca estropea la descarga: si no se puede, el video queda igual y job.note dice por qué. False = cancelado."""
        if not self.can_subtitle:
            job.note = "Sin subtítulos: esta instalación no trae Whisper."
            return True
        last = {"text": ""}

        def progress(text: str, pct: float) -> None:
            job.phase = f"{text}… {pct:.0f}%"
            if notify is not None and job.phase != last["text"]:
                last["text"] = job.phase
                notify(job)

        try:
            lang, by_npu = add_subtitles(video, whisper=self.whisper, ffmpeg=self.ffmpeg, models_dir=self.models_dir, model=job.subs,
                                 cancelled=control.cancel.is_set, progress=progress,
                                         npu=self.npu if self.npu_ready else None)
            if self.npu_ready and not by_npu:
                self.npu_ready = False  # falló: el resto de la sesión va con el procesador
            extra = ", ".join(x for x in (lang if lang != "und" else "", "NPU" if by_npu else "") if x)
            job.note = "Con subtítulos" + (f" ({extra})" if extra else "")
        except SubsCancelled:
            job.note = "Sin subtítulos: se detuvo."
            return False
        except SubsError as exc:
            job.note = f"Sin subtítulos: {exc}."
        except Exception as exc:  # noqa: BLE001
            log.exception("Subtítulos")
            job.note = f"Sin subtítulos: {exc}"
        finally:
            job.phase = ""
        return True

    # ------------------------------------------------------------ conversión a MP3
    def _mp3_encoder(self) -> str | None:
        if self._encoder is None:
            try:
                run = subprocess.run([self.ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True,
                                     errors="replace", stdin=subprocess.DEVNULL, timeout=30)
            except (OSError, subprocess.SubprocessError) as exc:
                log.warning("ffmpeg no se pudo ejecutar: %s", exc)
                self._ffmpeg_problem = str(exc)
                return None
            out = run.stdout.split()
            self._encoder = next((e for e in ("libmp3lame", "libshine") if e in out), None)
            if self._encoder is None:
                last = (run.stderr.strip().splitlines() or [""])[-1]
                self._ffmpeg_problem = last[-200:] or (f"código {run.returncode}" if run.returncode else "no trae codificador de MP3")
                log.warning("ffmpeg no funciona (código %s): %s", run.returncode, run.stderr[-2000:])
        return self._encoder

    def _to_mp3(self, job: Job, source: str, control: Control) -> str | None:
        """Convierte `source` a MP3 con la calidad elegida. None = cancelado o error (motivo en job.error).
        Si ffmpeg no arranca, devuelve el audio original y lo explica en job.note."""
        if source.lower().endswith(".mp3"):
            return source
        encoder = self._mp3_encoder()
        if encoder is None:
            # la canción ya está bajada: mejor entregarla tal cual que perderla
            job.note = f"Sin convertir a MP3: ffmpeg no arrancó en este celular ({self._ffmpeg_problem})"
            return source
        final = unique_path(Path(source).with_suffix(".mp3"))
        temp = str(final) + ".part"
        job.artifacts.append(str(final))
        cmd = [self.ffmpeg, "-y", "-nostdin", "-v", "error", "-i", source, "-map", "0:a:0", "-vn", "-c:a", encoder,
               "-b:a", f"{mp3_bitrate(job.quality)}k", "-ar", "44100", "-ac", "2", "-f", "mp3", temp]
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            while True:
                try:
                    _out, err = proc.communicate(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    if control.cancel.is_set():
                        proc.kill()
                        proc.communicate()
                        self._unlink(temp)
                        return None  # el audio original se conserva: «Reanudar» solo repite la conversión
            if proc.returncode != 0 or not os.path.isfile(temp) or os.path.getsize(temp) <= 0:
                self._unlink(temp)
                lines = err.decode("utf-8", "replace").strip().splitlines()
                job.error = "No se pudo convertir a MP3" + (f": {lines[-1][:120]}" if lines else ".")
                return None
            os.replace(temp, final)
        except OSError as exc:
            self._unlink(temp)
            job.error = f"No se pudo convertir a MP3: {exc}"
            return None
        if source not in job.preexisting:
            self._unlink(source)
        return str(final)

    @staticmethod
    def _unlink(path: str) -> None:
        try:
            os.remove(path)
        except OSError:
            pass

    @staticmethod
    def _on_hook(job: Job, d: dict, before: set, started: float, notify, throttle: dict) -> None:
        for path in (d.get("tmpfilename"), d.get("filename")):
            if path and path not in job.artifacts and path not in job.preexisting:
                existed = os.path.basename(path) in before and not path.endswith(".part")
                (job.preexisting if existed else job.artifacts).append(path)
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            job.loaded = float(d.get("downloaded_bytes") or 0)
            job.total = float(total)
            job.speed = float(d.get("speed") or 0)
            job.eta = float(d.get("eta") or 0)
            job.progress = (job.loaded / total * 100) if total else 0.0
            if job.live:
                job.rec_seconds = float(d.get("elapsed") or (time.time() - started))
            now = time.monotonic()
            if notify is not None and now - throttle["last"] >= 0.25:
                throttle["last"] = now
                notify(job)
        elif status == "finished":  # termina UNA corriente (video o audio): se acumula
            job.base_bytes += float(d.get("total_bytes") or d.get("downloaded_bytes") or 0)
            job.loaded = job.total = job.speed = job.eta = 0.0

    @staticmethod
    def _collect_files(ydl, info: dict) -> list[str]:
        files = [rd.get("filepath") or rd.get("_filename") for rd in (info.get("requested_downloads") or [])]
        files = [f for f in files if f]
        if not files and info:
            try:
                candidate = ydl.prepare_filename(info)
                if os.path.isfile(candidate):
                    files = [candidate]
            except Exception:
                pass
        return files

    def _on_exception(self, exc, job: Job, control: Control, logger: _Logger, out_dir: Path) -> str:
        if control.cancel.is_set():  # cualquier excepción tras pedir parada se interpreta como parada
            if control.mode == "stop_live" and job.live:
                return self._finish_live(job, out_dir)
            if control.mode == "discard":
                discard_partials(job, out_dir)
                return "cancelled"
            return "paused" if control.mode == "pause" else "cancelled"
        job.error = friendly_error(logger.last_error or str(exc))
        log.warning("Descarga fallida (%s): %s", job.url, exc)
        return "error"

    @staticmethod
    def _finish_live(job: Job, out_dir: Path) -> str:
        """Directo detenido: el .part (MPEG-TS) pasa a archivo final .ts; solo se acepta si tiene contenido."""
        parts = [p for raw in job.artifacts for p in (raw + ".part", raw) if p.endswith(".part") and os.path.isfile(p)
                 and os.path.getsize(p) > 0]
        if not parts:
            job.error = "No había nada grabado que conservar."
            return "cancelled"
        part = max(parts, key=os.path.getsize)
        final = unique_path(Path(part[:-5]).with_suffix(".ts"))
        try:
            os.replace(part, final)
        except OSError as exc:
            job.error = f"No se pudo finalizar la grabación: {exc}"
            return "error"
        job.files = [str(final)]
        job.artifacts.append(str(final))
        job.validated = real_size(job.files) > 0
        return "ok" if job.validated else "error"


class _Cancelled(Exception):
    """Respaldo si el módulo yt_dlp no expone DownloadCancelled."""

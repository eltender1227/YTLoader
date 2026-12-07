# -*- coding: utf-8 -*-
"""
Adaptador de ytl-mds (el motor experimental de la versión de escritorio) para la app de Android.

ytl-mds no se modifica: se usa tal cual y aquí solo se extiende para Android.
  · Sin ffmpeg, el video se baja por separado y se une con MediaMuxer (1080p / 1440p / 4K).
  · La música se baja en m4a y se convierte a MP3 con jump3r; ytl-mds escribe las etiquetas y la portada.
  · Se conservan sus fases propias: bloqueo de contenido, verificación, metadatos (.info.json) y cuarentena.

Misma interfaz que DownloadEngine (probe / download) para que el Controller no note la diferencia.
"""
from __future__ import annotations

import hashlib
import logging
import os
import shutil
import tempfile
import time

from .android_split import MergeError, convert_mp3, split_download
from .engine import friendly_error
from .models import Job
from .options import video_height

log = logging.getLogger("ytloader.mds")


def available() -> bool:
    try:
        import ytl_mds  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def _motor_android_class():
    """La subclase se crea al usarla, para que la app arranque aunque falte ytl_mds."""
    from ytl_mds import motor as M
    from ytl_mds.bloqueo import motivo_bloqueo
    from ytl_mds.descargadores import Cancelada
    from ytl_mds.eventos import EstadoDescarga

    class MotorAndroid(M.MotorYTL):
        def __init__(self, *args, media=None, height=0, kbps=320, on_hook=None, **kw):
            super().__init__(*args, **kw)
            self.media = media
            if media is not None:
                self.ffmpeg = None  # en Android se usan siempre MediaMuxer / jump3r (más fiable que un ffmpeg suelto)
            self.height = height
            self.kbps = kbps
            self.on_hook = on_hook

        def _descarga_yt_dlp(self, url, carpeta, modo, formato, calidad, id_tarea, control, subtitulos):
            if self.ffmpeg or self.media is None:
                return super()._descarga_yt_dlp(url, carpeta, modo, formato, calidad, id_tarea, control, subtitulos)
            if modo == "musica":
                ruta, info = super()._descarga_yt_dlp(url, carpeta, "musica", "m4a", "mejor", id_tarea, control,
                                                      subtitulos)
                if (formato or "mp3") == "mp3":
                    self._emitir(EstadoDescarga.UNIENDO, url, id_tarea, titulo=info.get("title"),
                                 mensaje="Convirtiendo a MP3…")
                    ruta, err = convert_mp3(self.media, ruta, self.kbps)
                    if err:
                        self._emitir(EstadoDescarga.UNIENDO, url, id_tarea, titulo=info.get("title"),
                                     mensaje=f"No se pudo convertir a MP3, se deja en m4a: {err}")
                return ruta, info
            return self._video_split(url, carpeta, id_tarea, control)

        def _video_split(self, url, carpeta, id_tarea, control):
            yt_dlp = M._importar_yt_dlp()

            def gancho(d):
                if not control.esperar_si_pausada():
                    raise Cancelada()
                if self.on_hook is not None:
                    self.on_hook(d)

            def comprobar(info):
                motivo = motivo_bloqueo(url, info)
                if motivo:
                    raise M.Bloqueada(motivo)

            opciones = {
                "quiet": True, "no_warnings": True, "noplaylist": True, "noprogress": True,
                "progress_hooks": [gancho], "retries": 5, "fragment_retries": 5,
                "concurrent_fragment_downloads": self.perfil.workers,
                "continuedl": True, "windowsfilenames": True, **M._runtimes_js(),
            }
            info, files = split_download(yt_dlp, opciones, url, self.height, carpeta, self.media,
                                         stem="%(title).80B [%(id)s]", check=comprobar)
            if not files or not os.path.exists(files[0]):
                raise M.ErrorMotor("yt-dlp terminó pero no se encontró el archivo descargado")
            return files[0], info

    return MotorAndroid, Cancelada, EstadoDescarga, M.Bloqueada


class MdsEngine:
    """Motor ytl-mds con la misma interfaz que DownloadEngine."""

    def __init__(self, classic, media=None, temp_dir: str | None = None) -> None:
        self.classic = classic  # se reutiliza para leer datos/listas (probe)
        self.media = media
        self.temp_dir = temp_dir or os.path.join(tempfile.gettempdir(), "ytl-mds")

    def probe(self, url: str, maybe_playlist: bool = True):
        return self.classic.probe(url, maybe_playlist)

    def _task_dir(self, url: str) -> str:  # misma carpeta que usa ytl-mds para reanudar
        return os.path.join(self.temp_dir, "tarea_" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12])

    def download(self, job: Job, out_dir, control, notify=None) -> str:
        """Devuelve 'ok' | 'error' | 'paused' | 'cancelled'. Bloquea: llamar desde un hilo."""
        MotorAndroid, Cancelada, Estado, Bloqueada = _motor_android_class()
        from ytl_mds.control import ControlTarea

        job.base_bytes = job.loaded = job.total = 0.0
        job.error, job.validated, job.cover_embedded, job.files = "", False, False, []
        throttle = {"last": 0.0, "prev_total": 0.0}
        no_cover = {"v": False}

        def push():
            now = time.monotonic()
            if notify is not None and now - throttle["last"] >= 0.25:
                throttle["last"] = now
                notify(job)

        def progress(loaded, total, speed, eta):
            if total and throttle["prev_total"] and total != throttle["prev_total"] and loaded < job.loaded:
                job.base_bytes += throttle["prev_total"]  # empezó la segunda corriente (audio)
            throttle["prev_total"] = float(total or 0)
            job.loaded, job.total = float(loaded or 0), float(total or 0)
            job.speed, job.eta = float(speed or 0), float(eta or 0)
            job.progress = (job.loaded / job.total * 100) if job.total else 0.0
            push()

        def on_hook(d):  # descarga de video por separado (yt-dlp directo)
            if d.get("status") == "downloading":
                progress(d.get("downloaded_bytes"), d.get("total_bytes") or d.get("total_bytes_estimate"),
                         d.get("speed"), d.get("eta"))

        def on_event(e):  # eventos de ytl-mds
            if e.estado is Estado.DESCARGANDO and e.descargado is not None:
                progress(e.descargado, e.total, e.velocidad, e.eta)
            if e.mensaje:
                log.info("ytl-mds: %s", e.mensaje)
                if e.mensaje.startswith("Sin portada"):
                    no_cover["v"] = True

        tarea = ControlTarea()
        stop = {"done": False}

        def watch():  # el Controller pide pausar/cancelar con control.cancel → ytl-mds lo entiende como cancelar
            while not stop["done"]:
                if control.cancel.wait(0.2):
                    tarea.cancelar()
                    return

        import threading
        threading.Thread(target=watch, daemon=True).start()
        kind = "musica" if job.kind == "music" else "video"
        motor = MotorAndroid(str(out_dir), carpeta_temporal=self.temp_dir, perfil="equilibrado",
                             al_evento=on_event, media=self.media, height=video_height(job.quality),
                             kbps=int(job.quality) if str(job.quality).isdigit() else 320, on_hook=on_hook)
        try:
            final = motor.descargar(job.url, modo=kind, formato="mp3" if kind == "musica" else None,
                                    calidad="mejor", id_tarea=job.uid, control=tarea)
        except Cancelada:
            if control.mode == "discard":
                shutil.rmtree(self._task_dir(job.url), ignore_errors=True)
                return "cancelled"
            return "paused" if control.mode == "pause" else "cancelled"
        except Bloqueada as exc:
            job.error = str(exc)
            return "error"
        except MergeError as exc:
            job.error = str(exc)
            return "error"
        except Exception as exc:  # noqa: BLE001
            if control.cancel.is_set():
                return "paused" if control.mode == "pause" else "cancelled"
            job.error = friendly_error(str(exc))
            log.warning("ytl-mds falló (%s): %s", job.url, exc)
            return "error"
        finally:
            stop["done"] = True
        job.files = [final]
        job.validated = True
        job.cover_embedded = job.kind == "music" and not no_cover["v"]
        return "ok"


class SwitchEngine:
    """Elige el motor según el ajuste «engine» del Controller (clásico o ytl-mds)."""

    def __init__(self, classic, mds, choice) -> None:
        self.classic, self.mds, self.choice = classic, mds, choice

    @property
    def current(self):
        return self.mds if (self.mds is not None and self.choice() == "ytl-mds") else self.classic

    def probe(self, url: str, maybe_playlist: bool = True):
        return self.classic.probe(url, maybe_playlist)

    def download(self, job, out_dir, control, notify=None) -> str:
        return self.current.download(job, out_dir, control, notify=notify)

    _OWN = ("classic", "mds", "choice")

    def __getattr__(self, name):  # cualquier otra cosa (yt_dlp, ffmpeg…) → motor clásico
        if name in SwitchEngine._OWN:
            raise AttributeError(name)
        return getattr(self.classic, name)

    def __setattr__(self, name, value):  # p. ej. engine._yt = módulo falso en las pruebas
        if name in SwitchEngine._OWN:
            object.__setattr__(self, name, value)
        else:
            setattr(self.classic, name, value)

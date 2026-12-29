# -*- coding: utf-8 -*-
"""
ytl-mds en Android: el motor propio del YTLoader de PC (carpeta ytl_mds/ del repositorio, sin cambios).
Aporta su bloqueo de contenido, la comprobación de cada archivo y sus etiquetas. La bajada y el paso a MP3 los hace el
motor de la app, que ya sabe tratar con YouTube y con el ffmpeg de Android. Compilar copia ytl_mds/ junto a main.py.
"""
from __future__ import annotations

import hashlib
import logging
import os
import shutil
import sys
from pathlib import Path

from .covers import _cover_data, _download
from .files import discard_partials

log = logging.getLogger("ytloader.mds")
TEMP = ".ytl-mds"  # dentro de la carpeta de destino: así «borrar parciales» también lo alcanza


def _import():
    try:
        from ytl_mds import motor
    except ImportError:  # en el PC, desde el código: está en la raíz del repositorio
        root = str(Path(__file__).resolve().parents[2])
        if not os.path.isdir(os.path.join(root, "ytl_mds")) or root in sys.path:
            raise
        sys.path.append(root)
        from ytl_mds import motor
    return motor


def available() -> bool:
    try:
        _import()
        return True
    except Exception:  # noqa: BLE001
        log.exception("ytl-mds no está")
        return False


def download(engine, job, out_dir: Path, control, notify, fetch, convert) -> tuple[dict, str]:
    """Devuelve (datos, archivo final). Lanza la excepción que corresponda; si se canceló, control.cancel ya lo dice."""
    M = _import()
    from ytl_mds.control import ControlTarea
    from ytl_mds.eventos import EstadoDescarga as Estado

    found: dict = {"info": {}, "cover": False}

    class Tarea(ControlTarea):
        cancelado = property(lambda self: control.cancel.is_set())

    class Motor(M.MotorYTL):
        def _descarga_yt_dlp(self, url, carpeta, *_a, **_k):
            reason = []

            def check(info, *_a, **_k):  # yt-dlp lo llama con los datos ANTES de descargar
                why = M.motivo_bloqueo(url, info)
                if why:
                    reason.append(why)
                return why

            info, files = fetch(Path(carpeta), {"match_filter": check, "concurrent_fragment_downloads": self.workers})
            if reason:
                raise M.Bloqueada(reason[0])
            if not files:
                raise M.ErrorMotor("yt-dlp no generó ningún archivo.")
            found["info"] = info
            return convert(files[0]), info

        def _bajar_portada(self, info_yt, base, *_a, **_k):
            data = _cover_data(info_yt, _download, self.ffmpeg) if job.kind == "music" and job.cover else None
            if not data:
                return None
            Path(base + ".portada.jpg").write_bytes(data)
            found["cover"] = True
            return base + ".portada.jpg"

        def _cuarentena(self, ruta, url, id_tarea, motivo):
            os.remove(ruta)  # recién bajado y dañado; en el celular nadie vería una carpeta de cuarentena
            raise M.ErrorMotor(motivo)

    def event(e):
        if e.mensaje:
            job.detail.append(e.mensaje)
            if e.mensaje.startswith("Metadatos sin escribir"):
                found["cover"] = False
        job.phase = {Estado.VERIFICANDO: "Comprobando el archivo…", Estado.UNIENDO: "Escribiendo las etiquetas…"}.get(e.estado, "")
        if notify is not None:
            notify(job)

    temp = Path(out_dir) / TEMP
    motor = Motor(str(out_dir), carpeta_temporal=str(temp), al_evento=event, carpeta_ffmpeg=engine.ffmpeg)
    motor.ffmpeg = engine.ffmpeg
    try:
        final = motor.descargar(job.url, modo="musica" if job.kind == "music" else "video", id_tarea=job.uid, control=Tarea())
        job.artifacts.clear()  # lo que quedaba era temporal, y el archivo ya es definitivo
        job.cover_embedded = found["cover"]
        return found["info"], final
    except BaseException:
        if control.mode == "discard":
            discard_partials(job, out_dir)
            shutil.rmtree(temp / ("tarea_" + hashlib.sha1(job.url.encode("utf-8")).hexdigest()[:12]), ignore_errors=True)
        raise
    finally:
        job.phase = ""
        try:
            temp.rmdir()  # solo si quedó vacía
        except OSError:
            pass

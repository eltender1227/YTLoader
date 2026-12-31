# -*- coding: utf-8 -*-
"""Lectura rápida, directos detectados al bajar y varias descargas a la vez."""
import os, sys, tempfile, threading, time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ytloader_core import models as M, rapido
from ytloader_core.controller import PARALLEL, Controller
from ytloader_core.engine import DownloadEngine

FAILS = []


def check(ok, name):
    print(("  OK   " if ok else "  ✗✗   ") + name)
    if not ok:
        FAILS.append(name)


asked = []
reply = b'{"title":"19-2000","author_name":"Gorillaz - Topic","thumbnail_url":"https://i.ytimg.com/x.jpg"}'
found = rapido.datos("https://music.youtube.com/watch?v=WXR-bCF5dbM", fetch=lambda u, t: asked.append(u) or reply)
check(found["title"] == "Gorillaz - 19-2000" and found["artist"] == "Gorillaz", "título y artista")
check("www.youtube.com%2Fwatch" in asked[0] and found["thumbnail"], "una sola petición, con la miniatura")
check(rapido.datos("https://vimeo.com/1", fetch=lambda u, t: reply) is None, "otras páginas se leen como siempre")
check(rapido.datos("https://youtu.be/abc", fetch=lambda u, t: b"Unauthorized") is None, "si no responde, lectura completa")


def boom(*_a):
    raise AssertionError("no hacía falta yt-dlp")


engine = DownloadEngine(boom)
engine.quick = lambda url: {"title": "Rápido"}
check(engine.probe("https://youtu.be/abc", False).title == "Rápido", "un video suelto no pasa por yt-dlp")


class Live:
    """yt-dlp mínimo de un directo: solo para ver que se vuelve a empezar como grabación."""
    class YoutubeDL:
        tries = []

        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def extract_info(self, url, download=True):
            Live.YoutubeDL.tries.append((self.opts["match_filter"]({"is_live": True}), self.opts.get("hls_use_mpegts")))
            return {}

        def prepare_filename(self, info):
            return ""


live = M.Job(uid=1, url="https://youtu.be/vivo", kind="video")
DownloadEngine(Live).download(live, tempfile.mkdtemp(), __import__("ytloader_core.engine", fromlist=["Control"]).Control())
check(live.live and len(Live.YoutubeDL.tries) == 2 and Live.YoutubeDL.tries[1] == (None, True), "un directo se detecta al bajar")


class Fake:
    motor = "classic"
    quick = None

    def __init__(self):
        self.now, self.most, self.order, self.lock = 0, 0, [], threading.Lock()

    def download(self, job, out_dir, control, notify=None):
        with self.lock:
            self.now += 1
            self.most = max(self.most, self.now)
            self.order.append((job.title, job.kind, self.now))
        time.sleep(0.15)
        with self.lock:
            self.now -= 1
        return "ok"


def run(jobs):
    folder = tempfile.mkdtemp()
    fake = Fake()
    ctl = Controller(fake, folder, os.path.join(folder, "s.json"))
    ctl.engine = fake
    ctl.settings["engine"] = "classic"
    for n, (title, kind, subs) in enumerate(jobs, 1):
        ctl.jobs[n] = M.Job(uid=n, url=f"https://youtu.be/{n}", kind=kind, title=title, subs=subs)
    ctl.start()
    ctl._thread.join(10)
    return ctl, fake


ctl, fake = run([("v", "video", "")] + [(f"c{n}", "music", "") for n in range(5)])
check(fake.most == PARALLEL, f"bajan {PARALLEL} a la vez → {fake.most}")
check([j.kind for j in ctl.batch][-1] == "video" and ctl.batch[0].kind == "music", "la música va antes que el video")
check(all(j.status == M.DONE for j in ctl.jobs.values()), "y todas terminan")
ctl, fake = run([("igual", "music", ""), ("igual", "music", "")])
check(fake.most == 1, "dos con el mismo nombre no se pisan")
ctl, fake = run([("a", "video", "tiny"), ("b", "video", ""), ("c", "video", "")])
check(fake.order[0][2] == 1 and fake.order[1][2] == 1, "el video con subtítulos va solo")
print("RESULTADO:", "TODO OK ✅" if not FAILS else FAILS)
sys.exit(1 if FAILS else 0)

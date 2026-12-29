"""Motor ytl-mds de la app: el ytl_mds REAL del repositorio con un yt-dlp simulado y ffmpeg real (se omite si no está)."""
import shutil, subprocess, sys, tempfile, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ytloader_core import engine as E, mds
from ytloader_core.controller import Controller
from ytloader_core.engine import Control, DownloadEngine
from ytloader_core.models import Job

FF = shutil.which("ffmpeg")
if not FF:
    print("ffmpeg no instalado: prueba omitida"); sys.exit(0)
E.RETRY_WAIT = 0.01
fails = []
def check(ok, text):
    print(("  OK   " if ok else "  ✗✗   ") + text)
    if not ok: fails.append(text)

class Cancel(Exception): pass
class YDL:
    age, broken, refuse, stop, calls = 0, False, 0, None, 0
    def __init__(self, opts): self.o = opts
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def extract_info(self, url, download=True):
        YDL.calls += 1
        video = "merge_output_format" in self.o
        info = {"title": "Grupo - Tema (Official Video)", "id": "x", "extractor_key": "Youtube", "age_limit": YDL.age, "upload_date": "20240102"}
        if self.o.get("match_filter") and self.o["match_filter"](info, incomplete=False): return info
        out = Path(self.o["outtmpl"]).parent / ("Tema.mp4" if video else "Tema.m4a")
        hook = lambda st: [h({"status": st, "filename": str(out), "tmpfilename": str(out) + ".part", "downloaded_bytes": 5, "total_bytes": 10}) for h in self.o["progress_hooks"]]
        Path(str(out) + ".part").write_bytes(b"x")
        if YDL.refuse:
            YDL.refuse -= 1; raise RuntimeError("HTTP Error 403: Forbidden")
        if YDL.stop: YDL.stop()
        hook("downloading"); Path(str(out) + ".part").unlink()
        src = ["-f", "lavfi", "-i", "sine=duration=2"] + (["-f", "lavfi", "-i", "testsrc=s=320x180:d=2", "-pix_fmt", "yuv420p"] if video else [])
        subprocess.run([FF, "-y", "-v", "error", *src, "-c:a", "aac", str(out)], check=True)
        if YDL.broken: out.write_bytes(out.read_bytes()[:3000])
        hook("finished")
        return {**info, "requested_downloads": [{"filepath": str(out)}], "height": 180, "width": 320, "fps": 25}
yt = types.SimpleNamespace(YoutubeDL=YDL, utils=types.SimpleNamespace(DownloadCancelled=Cancel))
cover = subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360", "-frames:v", "1", "-c:v", "mjpeg", "-f", "image2pipe", "pipe:1"], capture_output=True, check=True).stdout
mds._download = lambda url: cover

def run(folder, kind="music", control=None, **state):
    YDL.age, YDL.broken, YDL.refuse, YDL.stop, YDL.calls = 0, False, 0, None, 0
    for k, v in state.items(): setattr(YDL, k, v)
    eng = DownloadEngine(yt, ffmpeg=FF); eng.motor = "ytl-mds"
    job = Job(1, "https://www.youtube.com/watch?v=dQw4w9WgXcQ", kind, cover=state.pop("cover", True))
    return eng.download(job, folder, control or Control()), job, sorted(p.name for p in Path(folder).rglob("*"))

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    from mutagen.id3 import ID3
    check(mds.available(), "ytl_mds del repositorio se encuentra")
    r, j, names = run(td / "a"); tags = ID3(j.files[0]) if j.files else {}
    check(r == "ok" and names == ["Tema.mp3"] and j.validated, f"música → solo el MP3, sin restos {names} {j.error}")
    check(str(tags.get("TIT2")) == "Tema" and str(tags.get("TPE1")) == "Grupo" and str(tags.get("TDRC")) == "2024" and tags.getall("APIC") and j.cover_embedded, "etiquetas propias de ytl-mds y carátula")
    r, j, names = run(td / "a"); check(r == "ok" and names == ["Tema (1).mp3", "Tema.mp3"], "si ya existe no lo pisa")
    r, j, names = run(td / "n", cover=False); check(r == "ok" and not ID3(j.files[0]).getall("APIC") and not j.cover_embedded, "sin carátula si no se pide")
    r, j, names = run(td / "b", "video"); check(r == "ok" and names == ["Tema.mp4"] and "25 fps" in j.got, f"video → {names} {j.got} {j.error}")
    r, j, names = run(td / "c", refuse=1); check(r == "ok" and YDL.calls == 2, "un 403 también se reintenta")
    r, j, names = run(td / "d", age=18); check(r == "error" and "edad" in j.error and not names, f"contenido 18+ bloqueado antes de bajar: {j.error}")
    r, j, names = run(td / "e", "video", broken=True); check(r == "error" and not [n for n in names if n.endswith(".mp4")] and j.error, f"archivo dañado: no se entrega ({j.error[:60]})")
    c = Control(); r, j, names = run(td / "f", control=c, stop=lambda: c.request("pause"))
    check(r == "paused" and "Tema.m4a.part" in names, "pausar conserva el trozo bajado")
    c = Control(); r, j, names = run(td / "f", control=c, stop=lambda: c.request("discard")); check(r == "cancelled" and not names, f"cancelar y borrar no deja nada {names}")
    ctl = Controller(DownloadEngine(yt, ffmpeg=FF), str(td / "g"), str(td / "cfg.json")); ctl.settings["engine"] = "ytl-mds"; ctl.save_settings()
    check(Controller(ctl.engine, str(td), str(td / "cfg.json")).settings["engine"] == "ytl-mds", "la elección de motor se recuerda")
print("RESULTADO:", fails or "TODO OK"); sys.exit(bool(fails))

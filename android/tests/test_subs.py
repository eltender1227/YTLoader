"""Subtítulos: ffmpeg REAL y Whisper simulado; con WHISPER_CLI + WHISPER_AUDIO, además Whisper y modelo reales."""
import io, os, shutil, stat, subprocess, sys, tempfile, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ytloader_core.engine import Control, DownloadEngine
from ytloader_core.models import Job
from ytloader_core import subs

FF = shutil.which("ffmpeg")
if not FF:
    print("ffmpeg no instalado: prueba omitida"); sys.exit(0)
def ok(cond, msg): assert cond, msg; print("  OK  ", msg)
def info(path): return subprocess.run([FF, "-hide_banner", "-i", path], capture_output=True, text=True).stderr
FAKE = f'''#!{sys.executable}
import sys, time
a = sys.argv
assert open(a[a.index("-f") + 1], "rb").read(4) == b"RIFF"
print("whisper_full_with_state: auto-detected language: es (p = 0.99)", flush=True)
print("whisper_print_progress_callback: progress =  50%", flush=True)
time.sleep(SLEEP)
open(a[a.index("-of") + 1] + ".srt", "w").write(TEXT)
'''
SRT = "1\n00:00:00,000 --> 00:00:01,500\nHola, ¿qué tal?\n"

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    def video(name, audio=("-f", "lavfi", "-i", "sine=duration=2")):
        out = str(td / name)
        subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=2", *audio, "-pix_fmt", "yuv420p", out], check=True)
        return out
    def fake(name, text=SRT, sleep=0):
        p = td / name; p.write_text(FAKE.replace("SLEEP", str(sleep)).replace("TEXT", repr(text))); p.chmod(p.stat().st_mode | stat.S_IEXEC); return str(p)
    engine = DownloadEngine(object(), ffmpeg=FF); engine.models_dir = str(td / "models")
    class Resp(io.BytesIO):
        def __init__(self, data, size=None): super().__init__(data); self.headers = {"Content-Length": str(size or len(data))}
    seen = []
    p = subs.ensure_model(td / "models", "base", lambda: False, lambda t, n: seen.append(n), opener=lambda u: Resp(b"lmgg" + b"0" * 900000))
    ok(p.is_file() and seen[-1] == 100, "descarga el modelo una vez y muestra el avance")
    ok(subs.ensure_model(td / "models", "base", lambda: False, None, opener=None) == p, "la segunda vez no descarga nada")
    for bad in (Resp(b"lmgg", 99), Resp(b"<html>")):
        try: subs.ensure_model(td / "models", "small", lambda: False, lambda *a: 0, opener=lambda u: bad); raise SystemExit("debía fallar")
        except subs.SubsError: pass
    ok([f.name for f in (td / "models").iterdir()] == [p.name], "una descarga incompleta o falsa se rechaza sin dejar restos")

    engine.whisper = fake("w1"); v = video("Mi vídeo.mp4"); job = Job(1, "u", "video", subs="base"); phases = []
    ok(engine._subtitle(job, v, Control(), lambda j: phases.append(j.phase)), "genera los subtítulos")
    ok("Subtitle: mov_text" in info(v) and "(spa)" in info(v) and "Video: h264" in info(v) and "Audio: aac" in info(v), "pista en español dentro del MP4, con su video y su audio")
    text = subprocess.run([FF, "-v", "error", "-i", v, "-map", "0:s", "-f", "srt", "-"], capture_output=True).stdout.decode()
    ok("Hola, ¿qué tal?" in text and any("50%" in x for x in phases) and job.note == "Con subtítulos (es)", "texto correcto y progreso visible")

    for name, cli, src, expect in (("sin voz", fake("w2", ""), video("b.mp4"), "voz"), ("sin audio", fake("w3"), video("c.mp4", ()), "audio"), ("Whisper no arranca", "/no/existe", video("d.mp4"), "")):
        engine.whisper = cli; before = Path(src).read_bytes(); job = Job(2, "u", "video", subs="base")
        assert engine._subtitle(job, src, Control(), None)
        ok(job.note.startswith("Sin subtítulos") and expect in job.note and Path(src).read_bytes() == before, f"{name}: el video queda intacto → «{job.note}»")
    engine.whisper = fake("w4", sleep=30); v = video("e.mp4"); before = Path(v).read_bytes(); c = Control(); threading.Timer(1, c.request, ("pause",)).start()
    ok(engine._subtitle(Job(3, "u", "video", subs="base"), v, c, None) is False and Path(v).read_bytes() == before, "se puede cancelar a mitad y el video queda intacto")
    ok([f.name for f in (td / "models").iterdir()] == [p.name] and not list(td.glob("*.ytl-subs*")), "sin archivos temporales olvidados")

    # NPU: la usa si responde; si falla a mitad, repite con el procesador
    probe = td / "probe"; probe.write_text('#!/bin/sh\n[ "$NPU" = 1 ] && echo "npu: HTP0"\n'); probe.chmod(0o755)
    good = td / "npu"; good.write_text(FAKE.replace("SLEEP", "0").replace("TEXT", repr(SRT)).replace("import sys, time", "import sys, time, os; assert os.environ['NPU']; print('whisper_backend_init_gpu: using HTP0 backend')")); good.chmod(0o755)
    dead = td / "npu_mala"; dead.write_text("#!/bin/sh\necho using HTP0 backend\nkill -ABRT $$\n"); dead.chmod(0o755)
    engine.whisper = fake("w5")
    engine.npu = {"cli": str(good), "probe": str(probe), "env": {}}; ok(engine.check_npu() is False, "sin NPU que responda no se intenta usar")
    engine.npu["env"] = {"NPU": "1"}; ok(engine.check_npu(), "NPU detectada")
    job = Job(5, "u", "video", subs="base"); phases.clear(); engine._subtitle(job, video("n.mp4"), Control(), lambda j: phases.append(j.phase))
    ok(job.note == "Con subtítulos (es, NPU)" and any("con la NPU… 50%" in x for x in phases), f"los hace la NPU: «{job.note}»")
    engine.npu["cli"] = str(dead); job = Job(6, "u", "video", subs="base"); engine._subtitle(job, video("n2.mp4"), Control(), None)
    ok(job.note == "Con subtítulos (es)" and not engine.npu_ready, "si la NPU se cae, termina con el procesador y no se vuelve a intentar")

    if os.environ.get("WHISPER_CLI"):
        engine.whisper = os.path.abspath(os.environ["WHISPER_CLI"]); engine.models_dir = str(td / "real")
        v = video("real.mp4", ("-i", os.environ["WHISPER_AUDIO"])); job = Job(4, "u", "video", subs="base"); engine._subtitle(job, v, Control(), None)
        text = subprocess.run([FF, "-v", "error", "-i", v, "-map", "0:s", "-f", "srt", "-"], capture_output=True).stdout.decode()
        ok("country" in text.lower() and job.note == "Con subtítulos (en)", "Whisper REAL entiende la voz: " + " ".join(text.split())[:90])
print("RESULTADO: TODO OK")

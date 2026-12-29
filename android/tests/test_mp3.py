"""Conversión a MP3 con ffmpeg REAL (se omite si no está instalado)."""
import os, shutil, subprocess, sys, tempfile, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ytloader_core.covers import embed_cover
from ytloader_core.engine import Control, DownloadEngine
from ytloader_core.models import Job

FF = shutil.which("ffmpeg")
if not FF:
    print("ffmpeg no instalado: prueba omitida"); sys.exit(0)

def sample(path, seconds):
    subprocess.run([FF, "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=440:duration={seconds}", "-c:a", "aac", path], check=True)

with tempfile.TemporaryDirectory() as td:
    engine = DownloadEngine(object(), ffmpeg=FF)
    for quality, kbps in (("128", 128), ("max", 320)):
        src = os.path.join(td, f"Canción {quality}.m4a"); sample(src, 3)
        out = engine._to_mp3(Job(1, "u", "music", quality), src, Control())
        info = subprocess.run([FF, "-hide_banner", "-i", out], capture_output=True, text=True).stderr
        assert out.endswith(".mp3") and f"{kbps} kb/s" in info and "mp3" in info, info
        assert not os.path.exists(src), "el original debe borrarse"
        print("  OK   MP3 a", kbps, "kbps")
    from mutagen.id3 import ID3
    assert embed_cover(out, {"title": "Hola", "artist": "Yo", "extractor_key": "Youtube", "id": "x"}, fetch=lambda u: b"\xff\xd8" + b"0" * 2000)
    tags = ID3(out); assert str(tags["TIT2"]) == "Hola" and tags.getall("APIC"); print("  OK   etiquetas y carátula en el MP3")
    # portada WebP apaisada (TikTok y otras) → JPEG cuadrado; y «sin carátula» → solo etiquetas
    webp = subprocess.run([FF, "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360", "-frames:v", "1", "-c:v", "libwebp", "-f", "webp", "pipe:1"], capture_output=True, check=True).stdout
    info = {"title": "Tk", "thumbnail": "https://p16-sign.tiktokcdn-us.com/obj/x~tplv.image?a=1"}
    asked = []
    def fetch(url): asked.append(url); return webp
    ID3(out).delete(out)
    assert not embed_cover(out, info, fetch=fetch, cover=False, ffmpeg=FF) and not asked
    assert str(ID3(out)["TIT2"]) == "Tk" and not ID3(out).getall("APIC"); print("  OK   sin carátula: solo etiquetas, no descarga la imagen")
    assert embed_cover(out, info, fetch=fetch, ffmpeg=FF)
    pic = ID3(out).getall("APIC")[0].data; img = os.path.join(td, "p.jpg"); Path(img).write_bytes(pic)
    assert "360x360" in subprocess.run([FF, "-i", img], capture_output=True, text=True).stderr; print("  OK   portada WebP → JPEG cuadrado 360x360")
    m4a = os.path.join(td, "c.m4a"); sample(m4a, 1); assert embed_cover(m4a, info, fetch=fetch, ffmpeg=FF); print("  OK   también en M4A")
    assert not embed_cover(out, {"thumbnail": "https://eviltiktokcdn.com/a.jpg"}, fetch=lambda u: 1 / 0, ffmpeg=FF); print("  OK   servidores desconocidos descartados")
    src = os.path.join(td, "largo.m4a"); sample(src, 3600); c = Control(); threading.Timer(0.3, c.request, ("pause",)).start()
    assert engine._to_mp3(Job(2, "u", "music", "320"), src, c) is None and os.path.exists(src) and not os.path.exists(src[:-4] + ".mp3.part")
    print("  OK   cancelar a mitad conserva el original y no deja restos")
    bad = os.path.join(td, "malo.m4a"); Path(bad).write_bytes(b"no es audio"); j = Job(3, "u", "music")
    assert engine._to_mp3(j, bad, Control()) is None and "MP3" in j.error; print("  OK   archivo dañado:", j.error)
    roto = DownloadEngine(object(), ffmpeg=os.path.join(td, "no-existe")); j = Job(4, "u", "music")
    assert roto._to_mp3(j, m4a, Control()) == m4a and os.path.exists(m4a) and "Sin convertir a MP3" in j.note
    print("  OK   si ffmpeg no arranca, se entrega el M4A y se explica:", j.note)

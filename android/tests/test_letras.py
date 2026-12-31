import shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ytloader_core import letras
from mutagen.id3 import ID3

LRC = "[00:01.50]Hola\n[00:03.00]Adiós"
assert letras.title_and_artist({"title": "Gorillaz - 19-2000 (Official Video)"}) == ("19-2000", "Gorillaz")
assert letras.title_and_artist({"track": "19-2000", "artist": "Gorillaz, Miho Hatori"}) == ("19-2000", "Gorillaz")
assert letras.title_and_artist({"title": "19-2000", "uploader": "Gorillaz - Topic"}) == ("19-2000", "Gorillaz")
import base64
largo = "\n".join(f"[00:0{n}.00]línea {n}" for n in range(1, 6))
def servicios(**caso):
    def fetch(url, body=None):
        if body is not None:
            url += "#" + body["context"]["client"]["clientName"]
        for trozo, value in caso.items():
            if trozo in url:
                if isinstance(value, Exception):
                    raise value
                return value
        return None
    return fetch
cancion = {"title": "A - B", "duration": 207}
found = [{"duration": 300, "syncedLyrics": "[00:00.00]otra"}, {"duration": 208, "syncedLyrics": LRC}, {"duration": 207, "syncedLyrics": None}]
assert letras.find(cancion, fetch=servicios(lrclib=found)) == (LRC, "LRCLIB")
netease = {"search/get": {"result": {"songs": [{"id": 1, "name": "Otra cosa", "duration": 207000}, {"id": 2, "name": "B", "duration": 207500}]}},
           "song/lyric": {"lrc": {"lyric": "[00:00.00] 作词 : X\n" + largo}}}
assert letras.find(cancion, fetch=servicios(lrclib=OSError("caído"), **netease)) == (largo, "NetEase")
kugou = {"krcs": {"candidates": [{"id": "1", "accesskey": "k", "duration": 207000, "song": "B"}]},
         "download": {"content": base64.b64encode(largo.encode()).decode()}}
assert letras.find(cancion, fetch=servicios(**kugou)) == (largo, "Kugou")
assert letras.find(cancion, fetch=servicios(ovh={"lyrics": "solo texto"})) == ("solo texto", "lyrics.ovh")
assert letras.find(cancion, fetch=servicios()) == ("", "")
yt = {"title": "A - B", "duration": 207, "extractor_key": "Youtube", "id": "abc"}
watch = {"tabs": [{"browseEndpoint": {"browseId": "MPLYt_1"}}]}
rows = {"x": {"timedLyricsData": [{"lyricLine": f"l{n}", "cueRange": {"startTimeMilliseconds": str(n * 61000)}} for n in range(5)]}}
texto, quien = letras.find(yt, fetch=servicios(**{"next?": watch, "#ANDROID_MUSIC": rows}))
assert quien == "YouTube Music" and texto.splitlines()[1] == "[01:01.00]l1"
plano = {"musicDescriptionShelfRenderer": {"description": {"runs": [{"text": "texto de ytm"}]}}}
base = {"next?": watch, "#ANDROID_MUSIC": {}, "browse?prettyPrint=false#WEB_REMIX": plano}
assert letras.find(yt, fetch=servicios(**base)) == ("texto de ytm", "YouTube Music")
assert letras.find(yt, fetch=servicios(lrclib=found, **base)) == (LRC, "LRCLIB")  # antes una con tiempos
try:
    letras.find(cancion, fetch=servicios(lrclib=OSError("sin internet")))
    raise AssertionError("debía fallar")
except OSError:
    pass
assert letras.timed_lines(LRC) == [("Hola", 1500), ("Adiós", 3000)]
with tempfile.TemporaryDirectory() as td:
    mp3 = f"{td}/c.mp3"
    subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=d=1", mp3], check=True)
    lrc = letras.save(mp3, LRC)
    assert Path(lrc).read_text(encoding="utf-8") == LRC
    tags = ID3(mp3)
    assert tags.getall("USLT")[0].text == LRC and len(tags.getall("SYLT")[0].text) == 2
print("OK letras")
with tempfile.TemporaryDirectory() as td:
    mp3 = f"{td}/c.mp3"
    subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=d=1", mp3], check=True)
    letras.save(mp3, LRC)
    letras.remove(mp3)
    assert not ID3(mp3).getall("USLT") and not ID3(mp3).getall("SYLT")
print("OK quitar letra")
with tempfile.TemporaryDirectory() as td:
    mp3 = f"{td}/c.mp3"
    subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=d=1", mp3], check=True)
    assert letras.save(mp3, "solo texto") == "" and not Path(f"{td}/c.lrc").exists()
    assert ID3(mp3).getall("USLT")[0].text == "solo texto" and not ID3(mp3).getall("SYLT")
art = {"a": {"playlistPanelVideoRenderer": {"videoId": "abc", "thumbnail": {"thumbnails": [
    {"url": "https://lh3.googleusercontent.com/x=w60-h60-l90-rj"}, {"url": "https://lh3.googleusercontent.com/x=w544-h544-l90-rj"}]}}}}
assert letras.album_art("abc", fetch=lambda url, body=None: art) == "https://lh3.googleusercontent.com/x=w1200-h1200-l90-rj"
assert letras.album_art("otro", fetch=lambda url, body=None: art) == ""
thumb = lambda u: {"thumbnail": {"thumbnails": [{"url": u}]}}
col = lambda *t: {"musicResponsiveListItemFlexColumnRenderer": {"text": {"runs": [{"text": x} for x in t]}}}
row = lambda title, artist: {"musicResponsiveListItemRenderer": {
    "thumbnail": {"musicThumbnailRenderer": thumb(f"https://lh3.googleusercontent.com/{title}=w60-h60")},
    "flexColumns": [col(title), col(artist, " • ", "Album")]}}
hits = [row("Otra", "Gorillaz"), row("19-2000", "Banda ajena"), row("19-2000", "Gorillaz")]
ytm = lambda url, body=None: hits if "/search?" in url else {}
assert letras.album_art("vid", "19-2000", "Gorillaz", fetch=ytm) == "https://lh3.googleusercontent.com/19-2000=w1200-h1200-l90-rj"
assert letras.album_art("vid", "Nada", "Nadie", fetch=ytm) == ""
pair = {"playlistPanelVideoWrapperRenderer": {"primaryRenderer": {"videoId": "vid"},
                                              "counterpart": [{"counterpartRenderer": thumb("https://lh3.googleusercontent.com/par=w60-h60")}]}}
assert letras.album_art("vid", fetch=lambda url, body=None: pair).endswith("/par=w1200-h1200-l90-rj")
from ytloader_core import covers
import io
from PIL import Image
foto = io.BytesIO(); Image.new("RGB", (480, 360), "red").save(foto, "JPEG")
assert Image.open(io.BytesIO(covers._square(foto.getvalue(), bars=True))).size == (270, 270)  # sin las franjas
pedidas = []
covers._cover_data({"extractor_key": "Youtube", "id": "abc"}, lambda u: pedidas.append(u), None, art=lambda i: "https://lh3.googleusercontent.com/x=w1200-h1200-l90-rj")
assert pedidas[0].startswith("https://lh3.") and "maxresdefault" in pedidas[1]  # primero el álbum; si falla, la miniatura
print("OK sin sincronizar")

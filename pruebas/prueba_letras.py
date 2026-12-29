# -*- coding: utf-8 -*-
"""
Letra de las canciones, sin internet: los servicios se simulan y la descarga sale de un servidor en 127.0.0.1.
Necesita ffmpeg, yt-dlp y mutagen. Uso:  python pruebas/prueba_letras.py
Usa carpetas temporales: no toca config.json, el registro de Windows ni los accesos directos.
"""
import base64
import functools
import importlib.machinery
import importlib.util
import json
import os
import queue
import shutil
import sys
import tempfile
import threading
import urllib.error
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mutagen.id3 import ID3
from mutagen.mp4 import MP4
from ytl_mds import letras

LRC = "[00:01.50]Hola\n[00:03.00]Adiós"
largo = "\n".join(f"[00:0{n}.00]línea {n}" for n in range(1, 6))
fallos = []


def comprobar(nombre, condicion):
    print(("PASA " if condicion else "FALLA") + "  " + nombre, flush=True)
    if not condicion:
        fallos.append(nombre)


def servicios(**caso):
    """fetch de mentira: responde según un trozo de la dirección y apunta lo que se le pidió."""
    pedidos = []

    def fetch(url, body=None):
        pedidos.append((url, body))
        for trozo, value in caso.items():
            if trozo.replace("_", "/") in url:
                if callable(value):
                    value = value(body)
                if isinstance(value, Exception):
                    raise value
                return value
        return None
    fetch.pedidos = pedidos
    return fetch


def ytm(timed=None, plain=""):
    """Las tres respuestas de YouTube Music."""
    def browse(body):
        if body["context"]["client"]["clientName"] == "ANDROID_MUSIC" and timed:
            return {"a": {"timedLyricsData": [{"lyricLine": t, "cueRange": {"startTimeMilliseconds": str(ms)}}
                                             for ms, t in timed]}}
        return {"b": [{"musicDescriptionShelfRenderer": {"description": {"runs": [{"text": plain}]}}}]} if plain else {}
    return {"v1_next": {"x": [{"browseId": "UC123"}, {"browseId": "MPLYt_abc"}]}, "v1_browse": browse}


def audio(ruta, *extra):
    subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=2", *extra, str(ruta)],
                   check=True)


cancion = {"title": "A - B", "duration": 207}
video = {"title": "A - B", "duration": 207, "video_id": "abcdefghijk"}
bueno = {"trackName": "B", "artistName": "A", "duration": 208, "syncedLyrics": LRC}

print("== Título, artista e ID")
comprobar("título «Artista - Canción (Official Video)»",
          letras.title_and_artist({"title": "Gorillaz - 19-2000 (Official Video)"}) == ("19-2000", "Gorillaz"))
comprobar("datos de música de la página", letras.title_and_artist({"track": "19-2000", "artist": "Gorillaz, Miho"})
          == ("19-2000", "Gorillaz"))
comprobar("canal «- Topic»", letras.title_and_artist({"title": "19-2000", "uploader": "Gorillaz - Topic"})
          == ("19-2000", "Gorillaz"))
comprobar("coletilla sin paréntesis", letras.title_and_artist({"title": "Shakira - Ojos Así Official Video"})
          == ("Ojos Así", "Shakira"))
comprobar("ID de enlaces de YouTube", all(letras.video_id(u) == "abcdefghijk" for u in (
    "https://www.youtube.com/watch?v=abcdefghijk&t=3", "https://music.youtube.com/watch?v=abcdefghijk",
    "https://youtu.be/abcdefghijk", "https://youtube.com/shorts/abcdefghijk")))
comprobar("otros sitios no tienen ID", not letras.video_id("https://vimeo.com/watch?v=abcdefghijk")
          and not letras.video_id("https://notyoutube.com/watch?v=abcdefghijk"))

print("== Orden de los servicios")
f = servicios(**ytm([(0, "♪"), (1500, "uno"), (3000, "dos")]), lrclib=[bueno])
comprobar("primero YouTube Music", letras.find(video, f) == ("[00:00.00]\n[00:01.50]uno\n[00:03.00]dos", "YouTube Music"))
comprobar("y a YouTube solo va el ID", [b.get("videoId") or b.get("browseId") for _u, b in f.pedidos]
          == ["abcdefghijk", "MPLYt_abc"] and "A" not in json.dumps([b.get("videoId") for _u, b in f.pedidos]))
f = servicios(**ytm(plain="texto de YouTube"), lrclib=[bueno])
comprobar("con tiempos gana a YouTube sin tiempos", letras.find(video, f) == (LRC, "LRCLIB"))
comprobar("texto solo: primero YouTube Music", letras.find(video, servicios(
    **ytm(plain="texto de YouTube"), lrclib=[{**bueno, "syncedLyrics": None, "plainLyrics": "otro"}]))
    == ("texto de YouTube", "YouTube Music"))
f = servicios(lrclib=[bueno])
comprobar("sin ID no se pregunta a YouTube", letras.find(cancion, f) == (LRC, "LRCLIB")
          and not any("youtube" in u for u, _b in f.pedidos))
netease = {"search_get": {"result": {"songs": [{"id": 1, "name": "Otra cosa", "duration": 207000},
                                               {"id": 2, "name": "B", "duration": 207500}]}},
           "song_lyric": {"lrc": {"lyric": "[00:00.00] 作词 : X\n" + largo}}}
comprobar("LRCLIB caído: NetEase", letras.find(cancion, servicios(lrclib=OSError("caído"), **netease))
          == (largo, "NetEase"))
kugou = {"krcs": {"candidates": [{"id": "1", "accesskey": "k", "duration": 207000, "song": "B"}]},
         "download": {"content": base64.b64encode(largo.encode()).decode()}}
f = servicios(**kugou)
comprobar("Kugou", letras.find(cancion, f) == (largo, "Kugou"))
comprobar("a ningún servicio se le manda la duración", not any("207" in u for u, _b in f.pedidos))
ovh = {"suggest": {"data": [{"title": "B", "artist": {"name": "A"}, "duration": 207}]},
       "v1_A_B": {"lyrics": "solo texto"}}
comprobar("lyrics.ovh como último recurso", letras.find(cancion, servicios(**ovh)) == ("solo texto", "lyrics.ovh"))

print("== Solo la canción correcta")
for nombre, item in (("otra duración", {**bueno, "duration": 300}), ("otro título", {**bueno, "trackName": "B Side"})):
    comprobar(f"LRCLIB con {nombre} no vale", letras.find(cancion, servicios(lrclib=[item])) == ("", ""))
comprobar("lyrics.ovh sin canción que coincida no vale", letras.find(cancion, servicios(
    suggest={"data": [{"title": "B", "artist": {"name": "A"}, "duration": 90}]}, v1_A_B={"lyrics": "x"})) == ("", ""))
comprobar("sin duración ni ID no se pregunta", letras.find({"title": "A - B"}, servicios(lrclib=[bueno])) == ("", ""))
try:
    letras.find(cancion, servicios(lrclib=OSError("sin internet")))
    comprobar("sin internet se dice", False)
except letras.SinConexion as exc:
    comprobar("sin internet se dice qué servicio falló", "LRCLIB" in str(exc))
comprobar("un 404 es «no la tengo»", letras.find(cancion, servicios(
    lrclib=urllib.error.HTTPError("u", 404, "no", None, None))) == ("", ""))

print("== Guardar y quitar")
comprobar("marcas de tiempo", letras.timed_lines(LRC) == [("Hola", 1500), ("Adiós", 3000)])
comprobar("para leer, sin marcas ni datos", letras.readable("[ar:X]\n" + LRC) == "Hola\nAdiós")
with tempfile.TemporaryDirectory() as td:
    mp3, m4a, flac = f"{td}/c.mp3", f"{td}/d.m4a", f"{td}/e.flac"
    for ruta in (mp3, m4a, flac):
        audio(ruta)
    inside, lrc = letras.save(mp3, LRC)
    tags = ID3(mp3)
    comprobar("MP3: dentro (USLT y SYLT) y .lrc", inside and Path(lrc).read_text(encoding="utf-8") == LRC
              and tags.getall("USLT")[0].text == LRC and len(tags.getall("SYLT")[0].text) == 2)
    letras.remove(mp3, lrc, LRC)
    comprobar("quitar: fuera de la canción y el .lrc", not ID3(mp3).getall("USLT") and not ID3(mp3).getall("SYLT")
              and not os.path.exists(lrc))
    inside, lrc = letras.save(m4a, LRC)
    comprobar("M4A: dentro y .lrc", inside and MP4(m4a)["\xa9lyr"] == [LRC] and os.path.isfile(lrc))
    Path(lrc).write_text("[00:01.00]la corregí yo", encoding="utf-8")
    letras.remove(m4a, lrc, LRC)
    comprobar("quitar: un .lrc que cambiaste se queda", "\xa9lyr" not in MP4(m4a).tags and os.path.isfile(lrc))
    Path(f"{td}/e.lrc").write_text("mío", encoding="utf-8")
    ficha = letras.apply(flac, cancion, servicios(lrclib=[bueno]))
    comprobar("un .lrc que ya existe no se toca", Path(f"{td}/e.lrc").read_text(encoding="utf-8") == "mío"
              and not ficha["lrc"] and any("Ya había" in n for n in ficha["notes"]))
    comprobar("FLAC: se avisa que no cabe dentro", any("FLAC" in n for n in ficha["notes"]))
    os.remove(f"{td}/c.mp3")
    audio(mp3)
    comprobar("sin tiempos no hay .lrc", letras.save(mp3, "solo texto") == (True, "")
              and not os.path.exists(f"{td}/c.lrc"))
    roto = f"{td}/roto.m4a"
    Path(roto).write_bytes(b"no soy audio")
    ficha = letras.apply(roto, cancion, servicios(lrclib=[bueno]))
    comprobar("archivo que no se puede etiquetar: no revienta y lo dice",
              ficha["text"] == LRC and any("No se pudo guardar" in n for n in ficha["notes"]))
    comprobar("sin red: la ficha trae el motivo", any("conexión" in n for n in letras.apply(
        mp3, cancion, servicios(lrclib=OSError("x")))["notes"]))

print("== Las demás son de repuesto")
with tempfile.TemporaryDirectory() as td:
    mp3 = f"{td}/c.mp3"
    audio(mp3)
    red = servicios(lrclib=[bueno], **netease)
    ficha = letras.apply(mp3, cancion, red)
    comprobar("primero la de LRCLIB", ficha["source"] == "LRCLIB")
    comprobar("«Probar otra» pasa a la siguiente", letras.another(ficha, cancion, red) and ficha["source"] == "NetEase"
              and ID3(mp3).getall("USLT")[0].text == largo and Path(ficha["lrc"]).read_text(encoding="utf-8") == largo)
    comprobar("sin más opciones, se queda la que había", not letras.another(ficha, cancion, red)
              and ficha["source"] == "NetEase" and ID3(mp3).getall("USLT")[0].text == largo
              and "No hay otra" in ficha["notes"][0])

# ------------------------------------------------------------ dentro de YTLoader
print("== Dentro de YTLoader (descarga de 127.0.0.1)")
tmp = Path(tempfile.mkdtemp(prefix="ytl_prueba_letras_"))
os.environ["LOCALAPPDATA"] = str(tmp / "datos")
config = RAIZ / "config.json"
copia_config = config.read_bytes() if config.exists() else None
config.write_text(json.dumps({"asistente": "99", "idioma": "es", "bandeja": False, "sounds": False,
                              "ayudante_visible": False, "scan": False}), encoding="utf-8")
cargador = importlib.machinery.SourceFileLoader("ytloader", str(RAIZ / "YTLoader.pyw"))
yt = importlib.util.module_from_spec(importlib.util.spec_from_loader("ytloader", cargador))
sys.modules["ytloader"] = yt
cargador.exec_module(yt)
yt.EL_CHALAM = Path(shutil.which("yt-dlp") or yt.EL_CHALAM)
for nombre in ("actualizar_accesos_directos", "poner_inicio_sistema", "registrar_sonidos_windows"):
    setattr(yt, nombre, lambda *a, **k: None)
yt.inicio_sistema_activo = lambda: False

job = yt.Job(uid=1, url="https://youtu.be/abcdefghijk", kind="music", fmt="mp3", quality="128 kbps")
lista = tmp / "l.txt"
orden = yt.build_command(job, tmp, lista, info_path=tmp / "l.info")
comprobar("el comando pide los datos de la canción", yt.INFO_LETRA in orden)
comprobar("sin letra, el comando es el de siempre", yt.INFO_LETRA not in yt.build_command(job, tmp, lista))

web = tmp / "web"
web.mkdir()
audio(web / "A - B.mp3")


class Callado(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Callado, directory=str(web)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
enlace = f"http://127.0.0.1:{srv.server_address[1]}/A%20-%20B.mp3"


def bajar(fetch, carpeta, activa=True):
    yt.letras._get = fetch
    yt.LA_LETRITA["activa"] = activa
    eventos = queue.Queue()
    manager = yt.DownloadManager(eventos)
    tarea = yt.Job(uid=2, url=enlace, kind="music", fmt="mp3", quality="128 kbps", dest=str(tmp / carpeta), cover=False)
    manager._run([tarea], scan=False)
    return tarea, manager


original = yt.letras._get
duracion = {**bueno, "duration": 2}
tarea, m = bajar(servicios(lrclib=[duracion]), "uno")
mp3 = tmp / "uno" / "A - B.mp3"
comprobar("la descarga termina con letra", tarea.status == yt.STATUS_PENDING and m.last_batch["ok"] == 1
          and tarea.lyrics and tarea.lyrics[0]["source"] == "LRCLIB" and ID3(mp3).getall("USLT")[0].text == LRC
          and mp3.with_suffix(".lrc").is_file())
tarea2, m = bajar(servicios(lrclib=OSError("sin red")), "dos")
comprobar("sin red, la descarga termina igual y dice por qué", m.last_batch["ok"] == 1
          and not tarea2.lyrics[0]["text"] and "conexión" in tarea2.lyrics[0]["notes"][0])
f = servicios(lrclib=[duracion])
tarea3, m = bajar(f, "tres", activa=False)
comprobar("con «No», no se pregunta a nadie", m.last_batch["ok"] == 1 and not f.pedidos and not tarea3.lyrics)
srv.shutdown()

print("== Ventana")
yt.LA_LETRITA["activa"] = True
avisos = []
yt.messagebox.showerror = lambda *a, **k: avisos.append(a)
root = yt.tk.Tk()
app = yt.App(root)
app.check_app_update = lambda manual=False: None


def mostrar(tarea_hecha, uid):
    tarea_hecha.uid, tarea_hecha.status, tarea_hecha.meta_state = uid, yt.STATUS_OK, "ok"
    app.jobs[uid] = tarea_hecha
    app.rows("music").add_job_row(tarea_hecha)
    app.rows("music").refresh_job(tarea_hecha)
    root.update()


mostrar(tarea, 101)
mostrar(tarea2, 102)
tabla = app.tabs["music"].tree
comprobar("celda «Ver letra»", tabla.set("101", "lyrics") == "📝 Ver letra")
comprobar("celda «Sin letra»", tabla.set("102", "lyrics") == "⚠ Sin letra")
tabla.see("101")
root.update()
caja = tabla.bbox("101", "lyrics")
antes = set(root.winfo_children())
if caja:
    tabla.event_generate("<ButtonRelease-1>", x=caja[0] + 5, y=caja[1] + 5)
    root.update()
nuevas = set(root.winfo_children()) - antes
comprobar("clic en la celda abre la letra", len(nuevas) == 1)
for w in nuevas:
    w.destroy()
ventana = yt.VentanaLetra(app, tarea)
comprobar("dice de qué servicio salió", str(ventana.lbl_fuente.cget("text")) == "Servicio: LRCLIB")
comprobar("y enseña la letra sin marcas", ventana.texto.get("1.0", "end").strip() == "Hola\nAdiós")
yt.letras._get = servicios(lrclib=[duracion], search_get={"result": {"songs": [{"id": 2, "name": "B", "duration": 2000}]}},
                           song_lyric={"lrc": {"lyric": largo}})
ventana.probar_otra()
for _ in range(100):
    root.update()
    if str(ventana.lbl_fuente.cget("text")) == "Servicio: NetEase":
        break
    threading.Event().wait(0.05)
comprobar("botón «Probar otra»", str(ventana.lbl_fuente.cget("text")) == "Servicio: NetEase"
          and ID3(mp3).getall("USLT")[0].text == largo)
ventana.quitar()
root.update()
comprobar("«Quitar letra» la quita de todo", not avisos and not ID3(mp3).getall("USLT")
          and not mp3.with_suffix(".lrc").exists() and tabla.set("101", "lyrics") == "⚠ Sin letra")
ventana.v.destroy()
for idioma in ("en", "ja"):
    yt.cargar_idioma(idioma)
    comprobar(f"traducido ({idioma})", yt.tr("📝 Ver letra") != "📝 Ver letra"
              and "{" not in yt.tr("No se pudo preguntar a: LRCLIB. Revisa tu conexión.")
              and yt.tr("No se pudo preguntar a: LRCLIB. Revisa tu conexión.").count("LRCLIB") == 1)
yt.cargar_idioma("es")

print("== El .lrc viaja con su canción al mover los temporales")
yt.KIND_DIRS = {"music": tmp / "temp" / "Musica", "video": tmp / "temp" / "Videos"}
yt.EL_TIRADERO_DE_VASURA = tmp / "temp"
oficial = tmp / "oficial"
oficial.mkdir()
(oficial / "x.mp3").write_bytes(b"vieja")
yt.official_dirs = lambda: (oficial, tmp / "videos")
yt.KIND_DIRS["music"].mkdir(parents=True)
(yt.KIND_DIRS["music"] / "x.mp3").write_bytes(b"nueva")
(yt.KIND_DIRS["music"] / "x.lrc").write_bytes(b"letra")
movidos, errores = yt.move_temp_files()
comprobar("los dos quedan como «x (1)»", movidos == 2 and not errores and (oficial / "x (1).lrc").read_bytes() == b"letra")

yt.letras._get = original
root.destroy()
if copia_config is None:
    config.unlink()
else:
    config.write_bytes(copia_config)
shutil.rmtree(tmp, ignore_errors=True)
print(f"\n{'TODO BIEN' if not fallos else 'FALLARON: ' + ', '.join(fallos)}")
sys.exit(1 if fallos else 0)

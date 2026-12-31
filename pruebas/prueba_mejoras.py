# -*- coding: utf-8 -*-
"""
Lectura rápida, 3 descargas a la vez, carátula de YouTube Music, terminal, Half-Life 3 y huevo de pascua.
Sin internet: los servicios se simulan y las descargas salen de un servidor en 127.0.0.1.
Necesita ffmpeg, yt-dlp, mutagen y Pillow. Uso:  python pruebas/prueba_mejoras.py
"""
import functools
import importlib.machinery
import importlib.util
import io
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from PIL import Image
from ytl_mds import halflife, letras, portada, rapido, terminal

fallos = []


def comprobar(nombre, condicion):
    print(("PASA " if condicion else "FALLA") + "  " + nombre, flush=True)
    if not condicion:
        fallos.append(nombre)


print("== Lectura rápida")
resp = lambda url, t: json.dumps({"title": "Canción", "author_name": "Grupo - Topic", "thumbnail_url": "x"}).encode()
d = rapido.datos("https://youtu.be/abcdefghijk", fetch=resp)
comprobar("título y artista de un canal Topic", d["title"] == "Grupo - Canción" and d["name"] == "Canción")


def sin_red(url, t):
    raise OSError("sin red")


comprobar("si falla, None (se lee como antes)", rapido.datos("https://youtu.be/abcdefghijk", fetch=sin_red) is None)
comprobar("otro sitio no usa oEmbed", rapido.datos("https://vimeo.com/1", fetch=resp) is None)

print("== Carátula de YouTube Music")
GRANDE = {"thumbnails": [{"url": "https://lh3.googleusercontent.com/abc=w120-h120-l90-rj"}]}


def ficha(titulo, artista):
    col = lambda t: {"text": {"runs": [{"text": t}]}}
    return {"musicResponsiveListItemRenderer": {"flexColumns": [col(titulo), col(artista)], "thumbnail": GRANDE}}


def ytm(cola=None, busqueda=None):
    def fetch(url, body=None):
        return cola if "/next" in url else busqueda
    return fetch


directa = ytm(cola={"playlistPanelVideoRenderer": {"videoId": "v", "thumbnail": GRANDE}})
comprobar("la del video, en grande", portada.direccion("v", "B", "A", fetch=directa).endswith("=w1200-h1200-l90-rj"))
comprobar("buscada: título y artista coinciden", bool(portada.direccion("v", "B", "A", fetch=ytm({}, ficha("B", "A")))))
comprobar("buscada: otro artista no vale", not portada.direccion("v", "B", "A", fetch=ytm({}, ficha("B", "Z"))))
comprobar("buscada: otro título no vale", not portada.direccion("v", "B", "A", fetch=ytm({}, ficha("B otra", "A"))))

print("== Half-Life 3")


def steam(nombre, soon, dev="Valve"):
    def fetch(url, *a):
        if "storesearch" in url:
            return {"items": [{"id": 7, "name": nombre}]}
        return {"7": {"data": {"developers": [dev], "release_date": {"coming_soon": soon}}}}
    return fetch


comprobar("salido y de Valve: sí", halflife.salio(steam("Half-Life 3", False)))
comprobar("anunciado, de otro u otro nombre: no", not halflife.salio(steam("Half-Life 3", True))
          and not halflife.salio(steam("Half-Life 3", False, "Otro")) and not halflife.salio(steam("Half-Life 2", False)))

print("== YTLoader")
tmp = Path(tempfile.mkdtemp(prefix="ytl_prueba_mejoras_"))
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


def tarea(uid, kind="music", titulo="", **mas):
    return yt.Job(uid=uid, url=f"http://x/{uid}", kind=kind, fmt="mp3", quality="128 kbps",
                  title=titulo or f"t{uid}", **mas)


def reparto(tareas, limite=3):
    """Corre el reparto de verdad con descargas de mentira y apunta qué coincidió."""
    m = yt.DownloadManager(queue.Queue())
    m.limite = limite
    activas, grupos, orden, seguro = set(), [], [], threading.Lock()

    def una(job):
        with seguro:
            activas.add(job.uid)
            orden.append(job.uid)
            grupos.append(set(activas))
        time.sleep(0.25)
        with seguro:
            activas.discard(job.uid)

    m._repartir(tareas, una)
    return orden, grupos


orden, grupos = reparto([tarea(1, "video"), tarea(2), tarea(3), tarea(4), tarea(5)])
comprobar("como mucho 3 a la vez, y llega a 3", max(map(len, grupos)) == 3)
comprobar("primero la música, después el video", sorted(orden[:3]) == [2, 3, 4])
_, grupos = reparto([tarea(1, titulo="Igual"), tarea(2, titulo="igual"), tarea(3)])
comprobar("dos con el mismo nombre no van a la vez", not any({1, 2} <= g for g in grupos))
_, grupos = reparto([tarea(1, "video"), tarea(2, "video", subtitles=True), tarea(3, "video")])
comprobar("el video con subtítulos va solo", all(len(g) == 1 for g in grupos if 2 in g))
_, grupos = reparto([tarea(1), tarea(2)], limite=1)
comprobar("ytl-mds sigue de una en una", yt.YtlMdsManager.limite == 1 and max(map(len, grupos)) == 1)

print("== Descargas reales de 127.0.0.1")
web = tmp / "web"
web.mkdir()
for n in "abcd":
    subprocess.run([yt.ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", "sine=duration=2",
                    str(web / f"{n}.mp3")], check=True)


class Callado(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Callado, directory=str(web)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"
yt.LA_LETRITA["activa"] = False
eventos = queue.Queue()
manager = yt.DownloadManager(eventos)
cuatro = [yt.Job(uid=i, url=f"{base}/{n}.mp3", kind="music", fmt="mp3", quality="128 kbps", title=n,
                 dest=str(tmp / "cuatro"), cover=False) for i, n in enumerate("abcd", 1)]
cuatro[0].quick, cuatro[0].file_title = True, "a"
manager._run(cuatro, scan=False)
comprobar("las 4 terminan bien", manager.last_batch["ok"] == 4 and len(list((tmp / "cuatro").glob("*.mp3"))) == 4)
comprobar("la de lectura rápida se completó antes de bajar", not cuatro[0].quick and not manager._procs)

print("== Detener y pausar con 3 a la vez")


class Lento(Callado):
    def copyfile(self, origen, destino):
        datos = origen.read()
        try:
            for i in range(0, len(datos), 200):
                destino.write(datos[i:i + 200])
                destino.flush()
                time.sleep(0.4)
        except OSError:
            pass


lento = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Lento, directory=str(web)))
lento.daemon_threads = True
threading.Thread(target=lento.serve_forever, daemon=True).start()
for accion in ("stop", "pause"):
    m = yt.DownloadManager(queue.Queue())
    lotes = [yt.Job(uid=i, url=f"http://127.0.0.1:{lento.server_address[1]}/{n}.mp3", kind="music", fmt="mp3",
                    quality="128 kbps", title=n, dest=str(tmp / accion), cover=False) for i, n in enumerate("abcd", 20)]
    m.start(lotes, scan=False)
    for _ in range(300):
        if len(m._procs) == 3:
            break
        time.sleep(0.1)
    habia = len(m._procs)
    procesos = list(m._procs)
    getattr(m, accion)()
    m.join(30)
    comprobar(f"«{accion}» detiene las 3 y no empieza la cuarta", habia == 3 and not m.running and not m._procs
              and all(p.poll() is not None for p in procesos) and m.last_batch["ok"] == 0
              and m.last_batch["paused"] == (accion == "pause"))
lento.shutdown()

print("== Carátula puesta en la canción")
tapa = io.BytesIO()
Image.effect_noise((600, 600), 60).convert("RGB").save(tapa, "JPEG")
originales = (portada.direccion, portada.bajar)
portada.direccion = lambda vid, t, a, fetch=None: "https://lh3.googleusercontent.com/x=w1200-h1200"
portada.bajar = lambda url, timeout=15: tapa.getvalue()
cancion = next((tmp / "cuatro").glob("a.mp3"))
job = yt.Job(uid=9, url="https://youtu.be/abcdefghijk", kind="music", fmt="mp3", quality="128 kbps", title="a")
manager._poner_portadas(job, [cancion])
comprobar("queda dentro del MP3", bool(yt.leer_caratula(cancion))
          and Image.open(io.BytesIO(yt.leer_caratula(cancion))).size == (600, 600))
yt.LAZ_PORTADITAZ["completas"] = True
antes = cancion.read_bytes()
portada.bajar = lambda url, timeout=15: b"no se usa"
manager._poner_portadas(job, [cancion])
comprobar("con «Carátulas completas» no se toca", cancion.read_bytes() == antes)
yt.LAZ_PORTADITAZ["completas"] = False
portada.direccion, portada.bajar = originales

print("== Ventanas")
avisos = []
root = yt.tk.Tk()
app = yt.App(root)
yt.messagebox.showinfo = lambda titulo, texto, **k: avisos.append((titulo, texto))   # la app pone sus propios cuadros
app.check_app_update = lambda manual=False: None
app._mirar_half_life = lambda: None
root.update()

# 1-3: añadir un enlace solo lo añade, «Iniciar» apagado mientras se lee, lectura rápida
rapido_de_verdad = rapido.datos
rapido.datos = lambda url: {"title": "Grupo - Canción", "name": "Canción", "artist": "Grupo", "thumbnail": ""}
tab = app.tabs["music"]
app.fetcher.enqueue = lambda job: None
tab.url_var.set("https://youtu.be/abcdefghijk")
tab.add_links()
nuevo = next(iter(app.jobs.values()))
app._sync_start_buttons()
comprobar("«Iniciar» apagado mientras se lee", str(app.start_btn.cget("state")) == "disabled")
comprobar("añadir no descarga nada", not app.manager.running)
yt.MetadataFetcher(app.events, workers=0)._process(nuevo)
app._drain_events()
app._sync_start_buttons()
comprobar("lectura rápida en la tabla", nuevo.quick and nuevo.title == "Grupo - Canción" and nuevo.file_title == "Canción"
          and str(app.start_btn.cget("state")) == "normal" and not app.manager.running)
rapido.datos = rapido_de_verdad

nuevo.status, nuevo.covers = yt.STATUS_OK, [cancion]
app.rows("music").refresh_job(nuevo)
tabla = app.tabs["music"].tree
comprobar("celda «Ver carátula»", tabla.set(str(nuevo.uid), "cover") == "🖼 Ver carátula")
tabla.see(str(nuevo.uid))
root.update()
caja = tabla.bbox(str(nuevo.uid), "cover")
previas = set(root.winfo_children())
if caja:
    tabla.event_generate("<ButtonRelease-1>", x=caja[0] + 5, y=caja[1] + 5)
    root.update()
abiertas = set(root.winfo_children()) - previas
comprobar("clic en la celda abre la carátula", len(abiertas) == 1)
for w in abiertas:
    w.destroy()

# 10: registro
app.log("línea antes de abrir", "info")
app.log_window.show()
for _ in range(200):
    app._drain_events()
    root.update()
    if app.log_window._cabecera_hecha:
        break
    time.sleep(0.05)
texto = app.log_window.text.get("1.0", "end")
marca = app.log_window.marca
comprobar("título y «only for nerds»", app.log_window.top.title().startswith("YTLOADER TERMINAL DEBUG") and "only for nerds" in texto)
comprobar("root, versión, sistema, kernel y componentes",
          all(x in texto for x in ("root    :", "version :", "system  :", "kernel  :", "ram    :", "cpu    :",
                                   "gpu    :", "storage:", "HALF_LIFE_3: false")))
comprobar("las líneas empiezan con «$» o «#»", any(ln.startswith(marca + " [") and "línea antes" in ln
                                                   for ln in texto.splitlines()))
comprobar("fondo negro y letra blanca", app.log_window.text.cget("bg") == "#000000"
          and app.log_window.text.cget("fg") == "#ffffff")
app.log_window.clear()
limpio = app.log_window.text.get("1.0", "end")
comprobar("«Limpiar» deja la cabecera", "only for nerds" in limpio and "línea antes" not in limpio)
app.log_window.hide()

# 11 y 12
app._avisar_half_life()
comprobar("aviso de Half-Life 3 y queda apuntado", avisos[-1][1] == "Half-Life 3 salió. Ahora quiero el 4."
          and app.settings["hl3_avisado"]
          and json.loads(config.read_text(encoding="utf-8"))["hl3_avisado"])
del app._mirar_half_life
pedidos = []
halflife_salio, halflife.salio = halflife.salio, lambda *a: pedidos.append(1) or True
app._mirar_half_life()
time.sleep(0.3)
comprobar("no se vuelve a preguntar", not pedidos)
halflife.salio = halflife_salio
app.acerca_de()
root.update()
avisos.clear()
for _ in range(6):
    app._win_acerca.logo.event_generate("<Button-1>")
comprobar("6 toques: nada", not avisos)
app._win_acerca.logo.event_generate("<Button-1>")
root.update()
comprobar("7 toques: HALF_LIFE_3:HOPE", avisos and avisos[0][0].startswith("HALF_LIFE_3:HOPE"))
app._win_acerca.destroy()
for idioma in ("en", "ja"):
    yt.cargar_idioma(idioma)
    comprobar(f"traducido ({idioma})", yt.tr("🖼 Ver carátula") != "🖼 Ver carátula"
              and yt.tr("¡Un headcrab! Menos mal que traías la palanca.").find("headcrab! Menos") < 0)
yt.cargar_idioma("es")

srv.shutdown()
root.destroy()
if copia_config is None:
    config.unlink()
else:
    config.write_bytes(copia_config)
shutil.rmtree(tmp, ignore_errors=True)
print("\n" + ("FALLARON: " + ", ".join(fallos) if fallos else "TODO BIEN"))
sys.exit(1 if fallos else 0)

# -*- coding: utf-8 -*-
"""
Prueba de YTLoader.pyw con Tkinter real y el motor ytl-mds (necesita red).
Crea la ventana de verdad, la maneja desde código y procesa los eventos de Tk.

Uso:  python pruebas/prueba_interfaz.py FASE CARPETA_SALIDA
FASES: menu_descargas · pausa · playlist · respaldo · bloqueo

Restaura config.json al terminar. Los diálogos modales se sustituyen por registros.
"""
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FASE = sys.argv[1]
SALIDA = Path(sys.argv[2]).resolve()
SALIDA.mkdir(parents=True, exist_ok=True)

VIDEO_CORTO = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"          # Big Buck Bunny (Blender, CC-BY)
LISTA = "https://www.youtube.com/playlist?list=PLa1F2ddGya__fTBj6FlL39NEBPZLB50ey"  # Made with Blender (reels cortos)

config = RAIZ / "config.json"
copia_config = config.read_bytes() if config.exists() else None

cargador = importlib.machinery.SourceFileLoader("ytloader", str(RAIZ / "YTLoader.pyw"))
spec = importlib.util.spec_from_loader("ytloader", cargador)
yt = importlib.util.module_from_spec(spec)
sys.modules["ytloader"] = yt          # los dataclass lo necesitan
cargador.exec_module(yt)

# --- diálogos: se registran en lugar de bloquear
dialogos = []
def _registrar(tipo, ret):
    def f(*a, **k):
        dialogos.append((tipo, a[1] if len(a) > 1 else k.get("message", "")))
        return ret
    return f
yt.messagebox.showinfo = _registrar("info", "ok")
yt.messagebox.showerror = _registrar("error", "ok")
yt.messagebox.showwarning = _registrar("aviso", "ok")
yt.messagebox.askyesno = _registrar("pregunta", True)

resultados = []
def comprobar(nombre, condicion, detalle=""):
    resultados.append((nombre, bool(condicion)))
    print(("PASA " if condicion else "FALLA") + f"  {nombre}" + (f"  — {detalle}" if detalle else ""), flush=True)


root = yt.tk.Tk()
app = yt.App(root)
app.check_app_update = lambda manual=False: None   # sin consultas a GitHub durante la prueba
registro = []
_log_original = app.log
def _log(texto, tag=None):
    registro.append(str(texto))
    _log_original(texto, tag)
app.log = _log
resumenes = []
app._show_summary = lambda normal, failed: resumenes.append(
    ([str(p) for _j, fs in normal for p in fs], [(j.url, j.error_text) for j in failed]))
app._ask_keep_live = lambda job, files: resumenes.append(("directo", [str(f) for f in files]))
progresos = []
_prog_original = app._on_progress
def _prog(pct, job):
    if job is not None:
        progresos.append((time.monotonic(), pct, job.speed, job.eta, app.status_var.get(), app.detail_var.get()))
    _prog_original(pct, job)
app._on_progress = _prog


def bombear(segundos=0.0, hasta=None, limite=900):
    """Procesa eventos de Tk hasta que pase el tiempo o se cumpla la condición."""
    t0 = time.monotonic()
    while True:
        root.update()
        if hasta is not None and hasta():
            return True
        if hasta is None and time.monotonic() - t0 >= segundos:
            return True
        if time.monotonic() - t0 > limite:
            return False
        time.sleep(0.03)


def captura(nombre):
    try:
        from PIL import ImageGrab
        root.update()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        ImageGrab.grab((x, y, x + root.winfo_width(), y + root.winfo_height())).save(SALIDA / f"{nombre}.png")
    except Exception as exc:
        print("   (sin captura:", exc, ")")


def agregar(kind, url, fmt, quality, dest, **extra):
    job = app.add_job(kind, url, fmt, quality, str(dest), **extra)
    app.fetcher.enqueue(job)                         # como hace el botón «Agregar»
    return job


def esperar_fin(limite=900):
    bombear(0.5)
    ok = bombear(hasta=lambda: not app.manager.running, limite=limite)
    bombear(0.5)
    return ok


def temporal_mds():
    if not yt.MDS_TEMP_DIR.exists():
        return []
    return sorted(str(p.relative_to(yt.MDS_TEMP_DIR)) for p in yt.MDS_TEMP_DIR.rglob("*"))


try:
    bombear(1.5)
    if FASE == "menu_descargas":
        # 1) el menú existe
        menu_archivo = app.menu_bar.nametowidget(app.menu_bar.entrycget("Archivo", "menu"))
        etiquetas = [menu_archivo.entrycget(i, "label") for i in range(menu_archivo.index("end") + 1)
                     if menu_archivo.type(i) not in ("separator", "tearoff")]
        comprobar("Archivo → Motor de descarga existe", "Motor de descarga" in etiquetas, str(etiquetas))
        sub = app.root.nametowidget(menu_archivo.entrycget("Motor de descarga", "menu"))
        opciones = [sub.entrycget(i, "label") for i in range(sub.index("end") + 1)]
        comprobar("submenú con los dos motores", len(opciones) == 2, str(opciones))

        # 2) cambiar de motor
        sub.invoke(opciones.index("ytl-mds (experimental)"))
        bombear(0.3)
        comprobar("cambio a ytl-mds desde el menú", isinstance(app.manager, yt.YtlMdsManager) and app.engine == "ytl-mds")
        comprobar("la preferencia se guarda en config.json",
                  json.loads(config.read_text(encoding="utf-8")).get("engine") == "ytl-mds")
        sub.invoke(opciones.index("Clásico (yt-dlp.exe)"))
        bombear(0.3)
        comprobar("vuelta al clásico", type(app.manager) is yt.DownloadManager and app.engine == "classic")
        sub.invoke(opciones.index("ytl-mds (experimental)"))
        bombear(0.3)

        # 3) música con ytl-mds desde la interfaz
        dest_m = SALIDA / "musica"
        job = agregar("music", VIDEO_CORTO, "mp3", "192 kbps", dest_m)
        bombear(hasta=lambda: job.meta_state != "loading", limite=90)
        app.start_downloads([job])
        bombear(hasta=lambda: job.pct > 5, limite=120)
        captura("1_musica_descargando")
        # no se puede cambiar de motor con una descarga en curso
        n = len(dialogos)
        app.engine_var.set("classic"); app.change_engine("classic")
        comprobar("no deja cambiar de motor con descarga en curso",
                  app.engine == "ytl-mds" and app.engine_var.get() == "ytl-mds" and len(dialogos) > n,
                  dialogos[-1][1].splitlines()[0] if len(dialogos) > n else "")
        esperar_fin()
        musica = list(dest_m.glob("*.mp3"))
        comprobar("música: estado Completado", job.status == yt.STATUS_OK, job.status + " " + job.error_text)
        comprobar("música: archivo en la carpeta de destino", len(musica) == 1, str(musica))
        prog_m = [p for p in progresos]
        comprobar("música: progreso, velocidad y ETA llegaron a la interfaz",
                  any(p[1] > 0 for p in prog_m) and any(p[2] > 0 for p in prog_m) and any(p[3] > 0 for p in prog_m),
                  f"{len(prog_m)} eventos; ej.: {prog_m[len(prog_m)//2][1]:.1f}% · {prog_m[len(prog_m)//2][5]}" if prog_m else "")
        comprobar("música: el resumen final lista el archivo", resumenes and resumenes[-1][0], str(resumenes[-1:]))
        if musica:
            import mutagen
            et = mutagen.File(musica[0])
            comprobar("música: etiquetas y carátula", "TIT2" in et.tags and et.tags.getall("APIC"),
                      f"TIT2={et.tags.get('TIT2')} TPE1={et.tags.get('TPE1')}")
            comprobar("música: respeta la calidad elegida (192 kbps)", 185 <= et.info.bitrate // 1000 <= 200,
                      f"{et.info.bitrate // 1000} kbps")

        # 4) video con ytl-mds
        progresos.clear()
        dest_v = SALIDA / "video"
        job = agregar("video", VIDEO_CORTO, "mp4", "720p", dest_v)
        bombear(hasta=lambda: job.meta_state != "loading", limite=90)
        app.start_downloads([job])
        bombear(hasta=lambda: job.pct > 20, limite=120)
        captura("2_video_descargando")
        esperar_fin()
        videos = list(dest_v.glob("*.mp4"))
        comprobar("video: estado Completado", job.status == yt.STATUS_OK, job.status + " " + job.error_text)
        comprobar("video: archivo en la carpeta de destino", len(videos) == 1, str(videos))
        comprobar("video: progreso, velocidad y ETA", any(p[2] > 0 for p in progresos) and any(p[3] > 0 for p in progresos),
                  f"{len(progresos)} eventos")
        comprobar("sin restos en temp/_ytl-mds", not temporal_mds(), str(temporal_mds()))
        captura("3_terminado")

    elif FASE == "pausa":
        app.change_engine("ytl-mds")
        dest = SALIDA / "pausa"
        job = agregar("video", VIDEO_CORTO, "mp4", "1080p", dest)
        bombear(hasta=lambda: job.meta_state != "loading", limite=90)
        app.start_downloads([job])
        bombear(hasta=lambda: job.pct > 25 and job.base_bytes == 0, limite=180)
        antes = job.loaded
        app.pause_downloads()
        esperar_fin(60)
        comprobar("pausar: estado Pausado", job.status == yt.STATUS_PAUSED, job.status)
        parciales = temporal_mds()
        tam_part = sum(p.stat().st_size for p in yt.MDS_TEMP_DIR.rglob("*.part")) if yt.MDS_TEMP_DIR.exists() else 0
        comprobar("pausar: el .part se conserva en temp/_ytl-mds", tam_part > 0,
                  f"{tam_part / 2**20:.1f} MiB · {parciales}")
        comprobar("pausar: botón Reanudar activo", str(app.resume_btn.cget("state")) == "normal")

        progresos.clear()
        app.resume_downloads()
        # el bucle emite siempre un 0 % al empezar cada elemento: se mira el primer dato real de yt-dlp
        bombear(hasta=lambda: job.loaded > 0, limite=120)
        primero = job.loaded
        comprobar("reanudar: continúa desde donde se quedó (no desde 0)", primero >= antes * 0.9,
                  f"pausado en {antes / 2**20:.1f} MiB; al reanudar el primer dato es {primero / 2**20:.1f} MiB")

        # Detener: cancela pero conserva parciales (igual que el motor clásico)
        app.stop_downloads()
        esperar_fin(60)
        comprobar("detener: estado Cancelado", job.status == yt.STATUS_CANCELLED, job.status)
        comprobar("detener: conserva parciales para reanudar", bool(temporal_mds()))

        # Cancelar y borrar parciales (con una descarga en curso)
        app.start_downloads([job])
        bombear(hasta=lambda: job.pct > 5, limite=120)
        app.cancel_and_discard()
        bombear(hasta=lambda: "Progreso borrado" in app.status_var.get(), limite=60)
        bombear(0.5)
        comprobar("cancelar y borrar: estado vuelve a Pendiente", job.status == yt.STATUS_PENDING, job.status)
        comprobar("cancelar y borrar: no quedan carpetas en temp/_ytl-mds", not temporal_mds(), str(temporal_mds()))
        comprobar("cancelar y borrar: nada a medias en el destino",
                  not dest.exists() or not any(dest.rglob("*")), str(list(dest.rglob("*"))) if dest.exists() else "")

    elif FASE == "playlist":
        app.change_engine("ytl-mds")
        dest = SALIDA / "lista"
        job = agregar("music", LISTA, "m4a", "Máxima", dest)
        bombear(hasta=lambda: job.removed or job.meta_state != "loading", limite=180)
        carpetas = list(app.folders.values())
        comprobar("la playlist se abre como carpeta", len(carpetas) == 1 and len(carpetas[0].children) >= 3,
                  f"{carpetas[0].name!r}: {len(carpetas[0].children)} elementos" if carpetas else "sin carpeta")
        carpeta = carpetas[0]
        for i, hijo in enumerate(carpeta.children):          # como desmarcar canciones en la carpeta
            hijo.include = i in (0, 2)
        elegidos = [h for h in carpeta.children if h.include]
        app.start_downloads(elegidos)
        esperar_fin(900)
        sub = dest / yt.safe_dirname(carpeta.name)
        archivos = sorted(sub.glob("*.m4a"))
        comprobar("subcarpeta con el nombre de la lista", sub.is_dir() and len(archivos) == 2,
                  f"{sub.name}: {[a.name for a in archivos]}")
        import mutagen
        pistas = {}
        for a in archivos:
            et = mutagen.File(a).tags
            pistas[a.name] = (et.get("\xa9alb", [""])[0], et.get("trkn", [(0, 0)])[0][0], bool(et.get("covr")))
        comprobar("etiqueta de álbum = nombre de la lista", all(v[0] == carpeta.name for v in pistas.values()), str(pistas))
        comprobar("número de pista = posición en la lista (1 y 3)", sorted(v[1] for v in pistas.values()) == [1, 3])
        comprobar("carátula en cada pista", all(v[2] for v in pistas.values()))
        comprobar("sin restos en temp/_ytl-mds", not temporal_mds(), str(temporal_mds()))

    elif FASE == "respaldo":
        app.change_engine("ytl-mds")
        # a) formato aac -> motor clásico (completo)
        dest = SALIDA / "respaldo"
        n = len(registro)
        job = agregar("music", VIDEO_CORTO, "aac", "Máxima", dest)
        bombear(hasta=lambda: job.meta_state != "loading", limite=90)
        app.start_downloads([job])
        esperar_fin()
        aviso = [l for l in registro[n:] if "ytl-mds no cubre" in l]
        comprobar("aac: usa el motor clásico y lo avisa en el registro", aviso and "AAC" in aviso[0], aviso[0] if aviso else "")
        # yt-dlp guarda el AAC en contenedor .m4a (comportamiento propio del motor clásico)
        salida = [p for p in dest.iterdir() if p.suffix in (".aac", ".m4a")] if dest.exists() else []
        comprobar("aac: el motor clásico la completa", job.status == yt.STATUS_OK and salida,
                  f"{job.status} {[p.name for p in salida]}")
        # b) subtítulos activados -> clásico (se detiene tras el aviso)
        for nombre, extra, marca in (("subtítulos", {"subtitles": True}, "subtítulos"),):
            n = len(registro)
            job = agregar("video", VIDEO_CORTO, "mp4", "360p", SALIDA / "respaldo_subs", **extra)
            bombear(hasta=lambda: job.meta_state != "loading", limite=90)
            app.start_downloads([job])
            bombear(hasta=lambda: any("ytl-mds no cubre" in l for l in registro[n:]), limite=60)
            app.stop_downloads(); esperar_fin(60)
            aviso = [l for l in registro[n:] if "ytl-mds no cubre" in l]
            comprobar(f"{nombre}: usa el motor clásico y lo avisa", aviso and marca in aviso[0], aviso[0] if aviso else "")
        # c) directo: se marca como en vivo (como haría la lectura de metadatos) y se comprueba el desvío
        n = len(registro)
        job = agregar("video", VIDEO_CORTO, "mp4", "360p", SALIDA / "respaldo_directo")
        bombear(hasta=lambda: job.meta_state != "loading", limite=90)
        job.live = True
        app.start_downloads([job])
        bombear(hasta=lambda: any("ytl-mds no cubre" in l for l in registro[n:]), limite=60)
        app.stop_downloads(); esperar_fin(60)
        aviso = [l for l in registro[n:] if "ytl-mds no cubre" in l]
        comprobar("directo: usa el motor clásico y lo avisa", aviso and "directo" in aviso[0], aviso[0] if aviso else "")

    elif FASE == "4k":
        app.change_engine("ytl-mds")
        dest = SALIDA / "4k"
        n = len(registro)
        job = agregar("video", VIDEO_CORTO, "mkv", yt.QUALITY_4K, dest)
        bombear(hasta=lambda: job.meta_state != "loading", limite=90)
        app.start_downloads([job])
        bombear(hasta=lambda: job.pct > 10, limite=180)
        captura("5_4k_descargando")
        esperar_fin(1800)
        aviso = [l for l in registro[n:] if "4K experimental" in l]
        comprobar("4K: aviso experimental en el registro", bool(aviso), aviso[0][:90] if aviso else "")
        comprobar("4K: estado Completado", job.status == yt.STATUS_OK, job.status + " " + job.error_text)
        mkv = list(dest.glob("*.mkv"))
        comprobar("4K: archivo .mkv en el destino", len(mkv) == 1, str([p.name for p in mkv]))
        if mkv:
            import subprocess
            r = subprocess.run([str(RAIZ / "ffprobe.exe"), "-v", "error", "-show_entries",
                                "stream=codec_type,codec_name,width,height", "-of", "json", str(mkv[0])],
                               capture_output=True, text=True)
            pistas = json.loads(r.stdout)["streams"]
            altos = [s.get("height") for s in pistas if s["codec_type"] == "video"]
            comprobar("4K: el video es 2160p", altos == [2160],
                      f"{[(s['codec_type'], s['codec_name'], s.get('height')) for s in pistas]} · "
                      f"{mkv[0].stat().st_size / 2**20:.0f} MiB")
            comprobar("4K: tiene pista de audio", any(s["codec_type"] == "audio" for s in pistas))
        comprobar("sin restos en temp/_ytl-mds", not temporal_mds(), str(temporal_mds()))

    elif FASE == "bloqueo":
        app.change_engine("ytl-mds")
        n = len(registro)
        job = agregar("video", "https://www.pornhub.com/view_video.php?viewkey=abc", "mp4", "720p", SALIDA / "bloqueo")
        bombear(1.0)
        comprobar("bloqueo: marcado como error en la tabla", job.status == yt.STATUS_ERROR and job.blocked, job.status)
        vista = app.rows("video")
        comprobar("bloqueo: la fila aparece en la tabla", job.uid in app.jobs)
        msg = [l for l in registro[n:] if "rechazado" in l]
        comprobar("bloqueo: mensaje claro en el registro", bool(msg), msg[0] if msg else "")
        comprobar("bloqueo: no se consultan metadatos del sitio", job.meta_state == "fail")
        captura("4_bloqueo")
        # no se descarga ni con «Descargar todo» ni cambiando al motor clásico
        n = len(dialogos)
        app.start_downloads([job])
        comprobar("bloqueo: «Descargar» no lo intenta", not app.manager.running and len(dialogos) > n)
        app.change_engine("classic")
        app.start_downloads([job])
        comprobar("bloqueo: tampoco tras cambiar al motor clásico", not app.manager.running)
        app.change_engine("ytl-mds")
        # subdominio de un dominio bloqueado
        j2 = agregar("music", "https://es.xhamster.com/videos/x", "mp3", "Máxima", SALIDA / "bloqueo")
        comprobar("bloqueo: subdominios también", j2.status == yt.STATUS_ERROR and j2.blocked)
        comprobar("no existe ninguna opción para desactivar el bloqueo",
                  not any(k for k in app.settings if "bloq" in k.lower() or "adult" in k.lower()))
    else:
        raise SystemExit(f"Fase desconocida: {FASE}")
finally:
    try:
        if app.manager.running:
            app.manager.stop(); app.manager.join(15)
        app.fetcher.shutdown()
        root.destroy()
    except Exception:
        pass
    if copia_config is not None:
        config.write_bytes(copia_config)

fallos = [n for n, ok in resultados if not ok]
print(f"\n{len(resultados) - len(fallos)}/{len(resultados)} comprobaciones pasan" + (f" · FALLAN: {fallos}" if fallos else ""))
if dialogos:
    print("Diálogos mostrados:", [(t, m.splitlines()[0] if m else "") for t, m in dialogos])
sys.exit(1 if fallos else 0)

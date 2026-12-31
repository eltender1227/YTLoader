"""Humo de la interfaz con Kivy FALSO: comprueba la lógica de main.py (NO el dibujado en pantalla)."""
import os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
import kivy_stub, fake_ytdlp
clock, window = kivy_stub.install()
import logo_hook, main
from kivy_stub import Popup
from ytloader_core import models as M

FAILS = []
def check(c, m):
    print(("  OK   " if c else "  ✗✗   ") + m)
    if not c: FAILS.append(m)
def wait(pred, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        if pred(): return True
        time.sleep(0.03)
    return False
def tick(app): [fn(0) for fn in list(clock.intervals) if fn == app._tick]
def press(widget_root, text):
    btn = next(w for w in widget_root.walk() if getattr(w, "text", None) == text and "on_release" in w._b)
    btn.fire("on_release")
def last_popup(): return Popup.opened[-1]
def popup_text(p): return "\n".join(str(w.text) for w in p.content.walk() if hasattr(w, "text") and w.text)
def close_popups():
    while Popup.opened and main_app._popup is not None: press(main_app._popup.content, "Aceptar") if any(getattr(w, "text", "") == "Aceptar" for w in main_app._popup.content.walk()) else main_app._popup.dismiss()
    clock.once.clear()

with tempfile.TemporaryDirectory() as td:
    tmp = Path(td)
    main.bridge.default_download_dir = lambda: str(tmp / "dl")
    main.bridge.find_ffmpeg = main.bridge.find_whisper = lambda: None
    main_app = main.YTLoaderApp(); main_app.user_data_dir = str(tmp / "cfg")
    root = main_app.build(); main_app.ctl.engine._yt = fake_ytdlp
    main_app.ctl.engine.quick = None  # las pruebas no preguntan a YouTube
    print("== 1. Arranque ==")
    check(len(root.children) == 1 and main_app.quality_btn.text == "Calidad: Máxima", "interfaz construida, calidad de música visible")
    check(clock.intervals and window.clearcolor == main.THEMES["dark"]["fondillo"], "temporizador de refresco activo y tema oscuro por defecto")

    print("== 1b. Bienvenida la primera vez ==")
    check(main_app.welcome is not None and len(main_app.dots) == 5, "la primera vez sale el carrusel")
    press(root, "Siguiente"); check(main_app.welcome.index == 1, "«Siguiente» avanza")
    check(main_app._on_key(None, 27) is True and main_app.welcome.index == 0, "«atrás» retrocede una página")
    press(root, "Siguiente"); press(root, "YTLBETTY")
    check(main_app.ctl.settings["companion"] == "ytlbetty" and main_app.welcome.index == 1 and len(main_app._robots) == 2, "se elige compañera en su página")
    for _ in range(3): press(root, "Siguiente")
    press(root, "Claro"); check(main_app.welcome.index == 4 and main_app.ctl.settings["theme"] == "light", "elegir tema no te saca de la página")
    press(root, "Oscuro"); main_app.set_music_folder({"uri": "content://x", "name": "Music/Rock"})
    check("Música: Music/Rock" in main_app.folder_text.text, "la carpeta de la música se ve en su página"); main_app.set_music_folder({})
    main_app.set_video_folder({"uri": "content://v", "name": "Movies/Clips"})
    check("Videos: Movies/Clips" in main_app.folder_text.text and main_app.ctl.settings["video_folder"]["uri"] == "content://v", "la carpeta de los videos también se elige")
    main_app.set_video_folder({})
    main_app.receive("https://youtu.be/dQw4w9WgXcQ")
    check(main_app.welcome is None and not main_app.ctl.settings["welcome_done"], "si llega un enlace compartido, va primero y la bienvenida queda para después")
    press(last_popup().content, "Cancelar"); clock.once.clear(); main_app.show_welcome(4); press(root, "Empezar")
    check(main_app.welcome is None and main.Controller(main_app.ctl.engine, str(tmp), main_app.ctl.settings_path).settings["welcome_done"], "«Empezar» cierra y no vuelve a salir")

    print("== 1c. Compañero ==")
    check(main_app.companion.who == "ytlbetty" and main_app.bubble.text == "¡Aquí estoy! Soy YTLBETTY.", "al terminar la bienvenida saluda")
    main_app.companion.play("Bailar", 2)
    for _ in range(48): main_app.companion.tick()
    check(main_app.companion.anim == "Reposo", "baila dos vueltas y vuelve a reposo")
    main_app.say("hola"); check(main_app.container.children.count(main_app.bubble) == 1, "solo hay un globo a la vez")
    main_app.show_companion(); press(last_popup().content, "Cambiar a YTLBOT"); check(main_app.companion.who == "ytlbot", "se cambia desde su menú")
    main_app._popup = None; main_app.show_companion(); press(last_popup().content, "Ocultar")
    check(main_app.companion is None and main_app.bubble is None and not main_app._robots, "se puede ocultar"); main_app.say("x")
    main_app._popup = None; main_app._set_companion("companion_on", True); clock.once.clear()
    from ytloader_core import companero as C
    check(all(os.path.isfile(C.hoja(main.BASE, w, a)) for w in C.COMPANEROS for a in C.ANIMS), "están todas las animaciones")
    check(all(C.voz(main.BASE, w, t) for w, (n, _) in C.COMPANEROS.items() for t in C.CON_VOZ + (C.AQUI.format(n),)), "están todas las voces")

    print("== 2. Añadir enlace y ver su tarjeta ==")
    main_app.url.text = "https://youtu.be/dQw4w9WgXcQ"; main_app.add_from_field()
    check(main_app.url.text == "", "el campo se vacía al añadir")
    check(wait(lambda: all(j.meta_state == "ok" for j in main_app.ctl.jobs.values())), "datos leídos")
    tick(main_app); card = list(main_app.cards.values())[0]
    check(len(main_app.cards) == 1 and card.title.text == "Una cancion" and "Pendiente" in card.info.text, f"tarjeta: «{card.title.text}» · «{card.info.text}»")
    main_app.url.text = "https://evil.com/x"; main_app.add_from_field()
    check("No se pudo añadir" in last_popup().title, "enlace no permitido → diálogo explicativo"); close_popups()

    print("== 3. Lista → paquete expandible ==")
    main_app.add_links("https://www.youtube.com/playlist?list=PLabcdefghijkl")
    check(wait(lambda: len(main_app.ctl.packages) == 1), "paquete creado"); tick(main_app)
    pkg_card = next(c for k, c in main_app.cards.items() if k[0] == "pkg")
    check(len(pkg_card.children_cards) == 0 and pkg_card.head.text.startswith("> Mi Lista  [4]"), f"colapsado: «{pkg_card.head.text}»")
    pkg_card.head.fire("on_release"); tick(main_app)
    check(len(pkg_card.children_cards) == 4 and pkg_card.head.text.startswith("v "), "al expandir aparecen las 4 canciones")
    first = pkg_card.children_cards[1]; first.check.active = False; first.check.fire("active", False)
    check(first.job.include is False, "desmarcar una canción la excluye de la descarga")

    print("== 4. Descargar y avisar al terminar ==")
    main_app.start()
    check(main_app.ctl.running, "descargando")
    while main_app.ctl.running: tick(main_app); time.sleep(0.05)
    tick(main_app); tick(main_app)
    check(not any(j.job.uid == first.job.uid and first.job.status == M.DONE for j in [first]), "la canción excluida NO se descargó")
    p = last_popup(); txt = popup_text(p)
    check(p.title == "Descargas completadas" and "Tamaño final" in txt and "Carpeta: Música/YTLoader" in txt, "diálogo «Descargas completadas» con tamaño real y carpeta")
    real = sum(os.path.getsize(f) for j in main_app.ctl.jobs.values() for f in j.files)
    check(f"{M.human_size(real, 2)}" in txt, f"el tamaño mostrado coincide con el de los archivos en disco ({M.human_size(real, 2)})"); close_popups()

    print("== 4a. Ver y quitar la letra ==")
    song = next(j for j in main_app.ctl.jobs.values() if j.status == M.DONE and j.kind == "music")
    lrc = os.path.splitext(song.files[0])[0] + ".lrc"
    open(lrc, "w", encoding="utf-8").write("[00:01.00]Primera línea\n[00:02.00]Segunda")
    song.has_lyrics, song.lyrics_file, song.lyrics_source = True, lrc, "LRCLIB"
    song.lyrics_text = "[00:01.00]Primera línea\n[00:02.00]Segunda"
    quitadas = []; keep_remove = main.letras.remove; main.letras.remove = quitadas.append
    main_app.show_lyrics(song)
    check("Primera línea" in popup_text(last_popup()) and "[00:" not in popup_text(last_popup()), "se ve la letra sin las marcas de tiempo"); close_popups()
    main_app.remove_lyrics(song)
    check(quitadas == song.files and not song.has_lyrics and not os.path.exists(lrc), "«Quitar letra» la quita de la canción y borra el .lrc"); close_popups()
    main.letras.remove = keep_remove

    print("== 4b. Un solo mensaje al terminar TODO, y notificación si la app está de fondo ==")
    sent = []; main.bridge.notify = lambda title, text: sent.append((title, text))
    item = lambda n: {"type": "complete", "files": [f"/x/{n}.mp3"], "size": 10, "folder": "/x", "failed": 0}
    count = len(Popup.opened); main_app._completed = [item("a")]
    ctl_cls = type(main_app.ctl); keep = ctl_cls.running; ctl_cls.running = property(lambda self: True); tick(main_app)
    check(len(Popup.opened) == count, "si aún falta algo por descargar, todavía no avisa")
    main_app._completed.append(item("b")); ctl_cls.running = keep; tick(main_app)
    check(len(Popup.opened) == count + 1 and "Archivos (2)" in popup_text(last_popup()), "al acabar todo, un único mensaje con los dos"); close_popups()
    done_job = next(j for j in main_app.ctl.jobs.values() if j.status == M.DONE); batch = {"finished": [done_job], "failed": []}
    main_app._batch_finished(batch); check(not sent, "con la app abierta no hay notificación")
    main_app.on_pause(); main_app._batch_finished(batch); main_app.on_resume()
    check(sent == [("Descargas completadas", "1 archivo(s) listos")], f"de fondo → notificación {sent}")
    seen, hidden, button = [], [], [""]
    def show(title, text, percent): seen.append((title, text, percent)); return button.pop() if button else ""
    main.bridge.show_progress = show; main.bridge.hide_progress = lambda: hidden.append(1)
    main.time = type("T", (), {"sleep": staticmethod(lambda s: time.sleep(.05))})
    ctl = main_app.ctl; job = next(iter(ctl.jobs.values())); kept, job.status = job.status, M.RUNNING
    job.title, job.kind, job.loaded, job.total, job.base_bytes, job.est_bytes, job.speed, old = "Tema", "music", 5 << 20, 10 << 20, 0, 0, 1 << 20, (ctl.batch, job.est_bytes)
    ctl.batch = [job]; check(ctl.notification() == ("Tema", "50 % · 5.0 MiB de 10.0 MiB · quedan 5s", 50.0), f"texto de la notificación {ctl.notification()}")
    job.converting = True; check(ctl.notification() == ("Tema", "Convirtiendo a MP3…", None), "al convertir, barra sin fin"); job.converting = False
    job.status = kept; ctl.batch = old[0]
    ctl.jobs.clear(); ctl.packages.clear(); ctl.add_text("https://www.youtube.com/watch?v=SLOWnotif01", "music"); button[:] = ["pausar"]
    ctl.start(); wait(lambda: hidden)
    check(seen and hidden == [1] and ctl.last_batch["paused"], f"la notificación sigue la descarga, «Pausar» funciona y luego se quita ({len(seen)} avisos)"); close_popups(); main_app.tick_all() if hasattr(main_app, "tick_all") else tick(main_app)

    print("== 5. Cerrar con una descarga en curso ==")
    main_app.add_links("https://youtu.be/SLOWSLOW001"); wait(lambda: any(j.url.endswith("SLOWSLOW001") and j.meta_state == "ok" for j in main_app.ctl.jobs.values()))
    job = next(j for j in main_app.ctl.jobs.values() if j.url.endswith("SLOWSLOW001")); main_app.ctl.start([job]); wait(lambda: job.progress > 10)
    check(main_app._on_key(None, 27) is True, "botón «atrás» con descarga activa → NO cierra y pregunta")
    pop = last_popup(); check(all(t in popup_text(pop) for t in ("Seguir en segundo plano", "Cancelar y cerrar", "Cancelar y borrar el progreso", "Volver")), "ofrece las 3 opciones + volver")
    press(pop.content, "Volver"); close_popups(); main_app._popup = None
    check(main_app._on_request_close() is True, "también al intentar cerrar la ventana"); pop = last_popup()
    press(pop.content, "Cancelar y borrar el progreso")
    check(any(fn == main_app._exit_when_idle for fn in clock.intervals), "se programa la salida SIN bloquear la interfaz")
    while main_app._exit_when_idle(0): time.sleep(0.05)
    check(getattr(main_app, "stopped", False) and not any(os.path.exists(a) for a in job.artifacts), "al terminar: la app sale y los parciales de esa tarea se borraron")
    check(main_app._popup is not None or True, "ok"); main_app._popup = None; Popup.opened.clear()

    print("== 6. Directo: ¿conservar? ==")
    main_app.add_links("https://www.youtube.com/live/LIVEEND0001"); wait(lambda: any(j.live and j.meta_state == "ok" for j in main_app.ctl.jobs.values()))
    live = next(j for j in main_app.ctl.jobs.values() if j.live); main_app.ctl.start([live])
    while main_app.ctl.running: tick(main_app); time.sleep(0.05)
    tick(main_app); p = last_popup()
    check(p.title == "Grabación del directo completa" and "¿Quieres conservar este directo?" in popup_text(p), "diálogo de directo con la pregunta")
    rec = live.files[0]; press(p.content, "No, eliminar")
    check(not os.path.exists(rec), "«No, eliminar» borra la grabación"); main_app._popup = None

    print("== 7. Tema y calidad ==")
    before = main_app.ctl.settings["theme"]; main_app.toggle_theme()
    check(main_app.ctl.settings["theme"] != before and window.clearcolor == main.THEMES[main_app.ctl.settings["theme"]]["fondillo"], "alternar tema reconstruye la interfaz")
    main_app._popup = None; main_app.set_theme("cristal"); wall = main_app.wall
    check(wall and window.render_context["pared_medida"][1] < 0 and main_app.url.placa, "cristal: foto de fondo y vidrio en el campo")
    main_app.cycle_wall(); check(main_app.ctl.settings["wall"] == "atardecer" and main_app.wall is not wall, "el fondo del cristal rota y se guarda"); main_app._popup = None
    main_app.toggle_theme(); check(main_app.ctl.settings["theme"] == "dark" and main_app.wall is None, "al salir de cristal se quita la foto"); main_app._popup = None
    q = main_app.quality_btn.text; main_app.cycle_quality(); check(main_app.quality_btn.text != q, "la calidad rota y se guarda")
    check(Path(main_app.user_data_dir, "settings.json").exists(), "ajustes escritos en el almacenamiento de la app")

    print("== 8. Compartir: MP4 o MP3 y calidad ==")
    ctl = main_app.ctl; main_app._popup = None; Popup.opened.clear(); ctl.notices.clear()
    next(w for w in main_app.container.walk() if getattr(w, "name", "") == "Ajustes").fire("on_release"); p = last_popup()
    check(p.title == "Ajustes" and "Carátula en la música" in popup_text(p) and "Ver registro" not in popup_text(p), "el engranaje abre los ajustes")
    press(p.content, "Motor: clásico (yt-dlp)"); p = last_popup()
    check("Motor: ytl-mds" in popup_text(p) and main_app.ctl.settings["engine"] == "ytl-mds", "el motor se cambia en Ajustes")
    press(p.content, "Motor: ytl-mds (experimental)"); press(last_popup().content, "Cerrar")
    main_app._popup = None; main_app.show_menu(); check("Ver registro" in popup_text(last_popup()), "«Más» abre las acciones"); press(last_popup().content, "Cerrar"); main_app._popup = None; Popup.opened.clear()
    main_app.ask_format(""); check(not Popup.opened, "compartir vacío no molesta")
    main_app.ask_format("mira esto https://youtu.be/SHAREVID001"); p = last_popup(); txt = popup_text(p)
    check(p.title == "¿Cómo lo quieres?" and "Video MP4" in txt and "Música M4A" in txt, "pregunta el formato (sin ffmpeg ofrece M4A, no promete MP3)")
    main_app._popup.dismiss(); check(not any("SHAREVID001" in j.url for j in ctl.jobs.values()), "cancelar no añade nada")
    ctl.engine.ffmpeg = "/x/ffmpeg"; main_app.ask_format("https://youtu.be/SHAREVID001"); p = last_popup()
    press(p.content, "Música MP3"); check("192 kbps" in popup_text(p) and "720p" not in popup_text(p), "MP3 → calidades en kbps")
    check("Con carátula" in popup_text(p), "la música pregunta por la carátula"); press(p.content, "Sin carátula")
    press(p.content, "Video MP4"); check("Con carátula" not in popup_text(p), "el video no"); check("720p" in popup_text(p) and "192 kbps" not in popup_text(p), "MP4 → calidades en p")
    check("Whisper" not in popup_text(p), "sin Whisper instalado no se ofrecen subtítulos")
    main_app._popup.dismiss(); ctl.engine.whisper = "/x/whisper"; main_app.ask_format("https://youtu.be/SHAREVID001"); p = last_popup()
    press(p.content, "Música MP3"); press(p.content, "Sin carátula"); press(p.content, "Video MP4"); press(p.content, "Preciso"); check("190 MB" in popup_text(p), "avisa de la descarga del modelo")
    check(all(x in popup_text(p) for x in ("8K", "4K", "60 fps", "120 fps")), "ofrece 4K, 8K, 60 y 120 fps"); press(p.content, "120 fps"); press(p.content, "720p"); press(p.content, "Añadir a la lista"); ctl.engine.whisper = None
    job = next(j for j in ctl.jobs.values() if "SHAREVID001" in j.url)
    check(job.subs == "small" and ctl.settings["subs"] == "small", "los subtítulos elegidos se aplican y se recuerdan")
    check(ctl.settings["music_cover"] is False and job.cover is False, "«Sin carátula» se aplica y se recuerda"); main_app.toggle_cover(); check(ctl.settings["music_cover"], "el menú la vuelve a activar"); main_app._popup.dismiss()
    check((job.kind, job.quality, job.fps) == ("video", "720", "120"), "se añade con el formato y la calidad elegidos")
    def done(): tick(main_app); return job.status == M.DONE
    check(job.status == M.PENDING and not ctl.running, "compartir solo añade: no empieza solo"); wait(lambda: job.meta_state != "loading"); main_app.start(); check(wait(done), "se descarga al pulsar Iniciar"); check("Sin subtítulos" in job.note, f"si no se pueden crear, el video vale igual y se explica: «{job.note}»"); ctl.engine.ffmpeg = None
    tick(main_app); main_app._popup = None; main_app._dialogs.clear()
    main_app.ask_format("https://www.youtube.com/playlist?list=PLzzzzzzzzzzzz"); press(last_popup().content, "Video MP4"); press(last_popup().content, "Añadir a la lista")
    wait(lambda: any(pk.source_url.endswith("PLzzzzzzzzzzzz") for pk in ctl.packages.values())); tick(main_app); main_app._popup = None; main_app._dialogs.clear(); main_app.start()
    def pkg_done(): tick(main_app); return any(pk.source_url.endswith("PLzzzzzzzzzzzz") and all(j.status == M.DONE for j in pk.items) for pk in ctl.packages.values())
    check(wait(pkg_done), "una lista compartida se descarga al pulsar Iniciar")
    from types import SimpleNamespace as N
    tick(main_app); main_app._popup = None; main_app._dialogs.clear()
    toque = N(pos=(1, 1), time_start=100.0); logo_ = N(collide_point=lambda *p: True)
    for _ in range(7):
        main_app.tap_logo(logo_, toque)
    check("headcrab" in popup_text(last_popup()) + str(getattr(last_popup(), "title", "")), "siete toques al logo: huevo de pascua")
    check(main_app.tap_logo(N(collide_point=lambda *p: False), toque) is False, "tocar fuera del logo no cuenta")
    tick(main_app); main_app._popup = None; main_app._dialogs.clear()
    instalados = []; _inst, main.bridge.install_update = main.bridge.install_update, lambda i: instalados.append(i) or True
    main_app.update_ready("9.9.9", "https://x/y.apk", 7)
    check("¿Deseas instalar esta app?" in popup_text(last_popup()), "tras bajar la versión nueva pregunta si instalarla")
    press(last_popup().content, "Instalar"); check(instalados == [7], "«Instalar» abre el instalador")
    main.bridge.install_update = _inst; main_app._popup = None; main_app._dialogs.clear()
    main_app.update_ready("9.9.9", "https://x/y.apk", None)
    check("No se pudo actualizar" == last_popup().title, "si llega mal, no ofrece instalar"); main_app._popup.dismiss(); main_app._popup = None
    grande = M.Package(pid=9000, name="Grande", kind="music", expanded=True)
    for n in range(142):
        grande.items.append(M.Job(uid=10000 + n, url=f"https://youtu.be/g{n:010d}", kind="music", title=f"c{n}", meta_state="ok", package=grande))
    caja = main.PackageCard(main_app, grande)
    check(len(caja.children_cards) == 10 and caja.more_btn.text == "Ver más (132)", "de 142 canciones solo se dibujan 10")
    caja.show_more(); check(len(caja.children_cards) == 20 and caja.more_btn.text == "Ver más (122)", "«Ver más» suma 10")
    caja.shown = 150; caja.update(force=True); check(len(caja.children_cards) == 142 and caja.more_btn is None, "al verlas todas se quita el botón")
    caja._toggle(); caja._toggle(); check(len(caja.children_cards) == 10, "al cerrar y abrir vuelve a 10")
    sueltas = {20000 + n: M.Job(uid=20000 + n, url=f"https://youtu.be/s{n:010d}", kind="music", meta_state="ok") for n in range(25)}
    ctl.jobs.update(sueltas); main_app._refresh_list(); antes = len(main_app.cards)
    main_app.show_more(); check(antes == 10 and len(main_app.cards) == 20, "las sueltas también van de 10 en 10")
    for uid in sueltas:
        del ctl.jobs[uid]
    main_app.shown = 10; main_app._refresh_list()
    leyendo = M.Job(uid=9999, url="https://youtu.be/leyendo0001", kind="video", quality="max")
    leyendo.meta_state = "loading"; ctl.jobs[9999] = leyendo
    main_app._tick(0); empezo = []; _start, ctl.start = ctl.start, lambda *a: empezo.append(1) or True
    main_app.start(); check(main_app.start_btn.disabled and not empezo, "mientras se leen los datos no se puede iniciar")
    leyendo.meta_state = "ok"; main_app._tick(0); check(not main_app.start_btn.disabled, "y al terminar de leer, sí")
    ctl.start = _start; del ctl.jobs[9999]
    main_app._popup = None; main_app._dialogs.clear(); main_app.ask_format("https://youtu.be/dQw4w9WgXcQ")
    check("Descargar" not in popup_text(last_popup()) and "Añadir a la lista" in popup_text(last_popup()), "al compartir ya no sale «Descargar»"); main_app._popup.dismiss()
    java = "protected void onNewIntent(Intent intent) {\n        " + logo_hook.SIN_OYENTES + "\n    }"
    check("setIntent(intent)" in logo_hook.guardar_compartido(java) and logo_hook.guardar_compartido(logo_hook.guardar_compartido(java)).count("setIntent") == 1, "lo compartido al cargar se guarda")
    import io as _io
    from PIL import Image as _PIL
    from ytloader_core import fondo as _fondo
    foto = _io.BytesIO(); _PIL.new("RGB", (900, 600), "orange").save(foto, "JPEG")
    main_app._popup = None; main_app._dialogs.clear()
    check(main_app.use_as_wall(foto.getvalue()) and _fondo.listo(main_app.wall_folder) and ctl.settings["wall"] == "propia" and ctl.settings["theme"] == "cristal", "una foto propia queda de fondo")
    main_app._popup = None; main_app._dialogs.clear()
    check(main_app.use_as_wall(b"no es una imagen") is False, "lo que no es imagen se rechaza")
    main_app._popup = None; main_app._dialogs.clear(); main_app.cycle_wall(); check(ctl.settings["wall"] != "propia", "y se puede volver a los fondos de siempre")
    ctl.log("linea uno\nlinea dos")
    import android_bridge as _bridge
    _real = _bridge.device_info  # esta computadora puede tener «su»: las pruebas fijan que no hay root
    _bridge.device_info = lambda: {"root": "no detectado", "system": "Android", "kernel": "6"}
    check(main_app.terminal_text().startswith("YTLOADER TERMINAL DEBUG\nonly for nerds") and "$ linea uno\n$ linea dos" in main_app.terminal_text(), "el registro se ve como una terminal")
    check(all(f"\n{k}" in main_app.terminal_text() for k in ("root ", "version : YTLoader ", "system ", "kernel ")), "la terminal dice root, versión, sistema y kernel")
    check(all(f"\n  {k}" in main_app.terminal_text() for k in ("ram", "cpu", "gpu", "storage")) and " MB libres de " in main_app.terminal_text(), "y los componentes")
    check("\nHALF_LIFE_3: false\n" in main_app.terminal_text(), "Half-Life 3 sin salir: false")
    _bridge.device_info = lambda: {"root": "sí", "system": "Android", "kernel": "6"}
    check("\n# linea uno\n# linea dos" in main_app.terminal_text() and "\n$ " not in main_app.terminal_text(), "con root el prompt es «#»")
    _bridge.device_info = lambda: {"root": "no detectado", "system": "Android", "kernel": "6"}
    check("\n$ linea uno" in main_app.terminal_text(), "sin root sigue «$»")
    _bridge.device_info = _real
    ctl.settings["hl3_avisado"] = True; check("\nHALF_LIFE_3: true\n" in main_app.terminal_text(), "cuando salga: true"); ctl.settings["hl3_avisado"] = False
    main_app._popup = None; main_app._dialogs.clear(); main_app.show_log(); check(last_popup() is main_app._popup, "y se abre"); main_app._popup.dismiss()

print("\nRESULTADO:", "TODO OK ✅" if not FAILS else f"{len(FAILS)} FALLO(S): {FAILS}")
sys.exit(1 if FAILS else 0)

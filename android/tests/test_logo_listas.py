# -*- coding: utf-8 -*-
"""Logo de la app y listas .ytl. Compara con el código del YTLoader de PC y ejecuta los diálogos con un Kivy falso."""
import ast, io, json, os, re, sys, tempfile, types
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent)]
import kivy_stub
clock, window = kivy_stub.install()
import fake_ytdlp, main, logo_hook
from PIL import Image
from kivy_stub import Popup
from ytloader_core import lista, logo

FAILS = []
def check(c, m):
    print(("  OK   " if c else "  ✗    ") + m)
    if not c: FAILS.append(m)
def press(p, text): next(w for w in p.content.walk() if getattr(w, "text", None) == text).fire("on_release")
def text(p): return "\n".join(str(w.text) for w in p.content.walk() if getattr(w, "text", None))
def fails(fn, *a):
    try: fn(*a); return ""
    except ValueError as exc: return str(exc) or "?"

print("== PC ==")
src = (AQUI.parents[1] / "YTLoader.pyw").read_text(encoding="utf-8")
want = {"YTL_VERSION", "YTL_MAX_BYTES", "YTL_MAX_ELEMENTOS", "YTL_MAX_ENLACE", "_NOMBRES_RESERVADOS", "nombre_carpeta_seguro", "enlace_valido",
        "leer_lista_ytl", "escribir_lista_ytl", "AUDIO_QUALITIES", "VIDEO_QUALITIES", "ICONOS_PLANTILLAS", "FORMAS_ICONO"}
name = lambda n: getattr(n, "name", None) or getattr((getattr(n, "targets", None) or [getattr(n, "target", None)])[0], "id", None)
pc = types.SimpleNamespace(); space = {"re": re, "json": json, "Path": Path, "AUDIO_FORMATS": ("mp3", "m4a"), "VIDEO_FORMATS": ("mp4", "mkv")}
from urllib.parse import urlparse; space["urlparse"] = urlparse
exec(compile(ast.Module([n for n in ast.parse(src).body if name(n) in want], []), "pc", "exec"), space)
check(logo.PLANTILLAS == space["ICONOS_PLANTILLAS"] and logo.FORMAS == space["FORMAS_ICONO"], "mismas 20 plantillas y 9 formas que el PC")
check(set(lista.CALIDADES["music"].values()) == set(space["AUDIO_QUALITIES"]) and set(lista.CALIDADES["video"].values()) == set(space["VIDEO_QUALITIES"]), "mismas calidades que el PC")
tmp = Path(tempfile.mkdtemp())
for kind in lista.CALIDADES:
    for q in lista.CALIDADES[kind]:
        (tmp / "a.ytl").write_bytes(lista.escribir("Mis ñandúes", kind, q, False, [("Uno", "https://youtu.be/dQw4w9WgXcQ")]))
        r = space["leer_lista_ytl"](tmp / "a.ytl")
        if not (r["nombre"] == "Mis ñandúes" and r["calidad"] == lista.CALIDADES[kind][q] and r["tipo"] == kind and r["caratula"] is False and r["formato"]): check(False, f"el PC lee {kind} {q}")
check(True, "el PC abre lo que guarda el celular, en todas las calidades")
for f in sorted((AQUI.parents[1] / "listas").glob("*.ytl")):
    r = lista.leer(f.read_bytes()); check(r["elementos"] and r["calidad"] and not r["omitidos"], f"el celular abre {f.name}")

print("== Listas ajenas ==")
base = {"ytl": 1, "nombre": "../../x", "tipo": "music", "calidad": "rara", "elementos": [{"titulo": "a", "enlace": "https://youtu.be/dQw4w9WgXcQ"}]}
enc = lambda **k: json.dumps({**base, **k}).encode()
r = lista.leer(b"\xef\xbb\xbf" + enc(elementos=base["elementos"] * 2 + [{"enlace": "file:///etc/passwd"}, {"enlace": "https://malo.example/x"}, 5, None]))
check(r["nombre"] == "x" and r["calidad"] == "" and len(r["elementos"]) == 1 and r["omitidos"] == 5, "limpia el nombre y descarta lo repetido o no admitido")
for bad in (b"\x00\x01", b"[]", b"[" * 100000, enc(ytl=2), enc(ytl=True), enc(tipo="x"), enc(tipo=[]), enc(elementos=[]), enc(elementos=[{"enlace": "http://a"}]), b" " * (lista.MAX_BYTES + 1)):
    check(fails(lista.leer, bad), f"rechaza {bad[:30]!r}")

print("== Logo ==")
a, b = logo.construir(logo.normalizar({}), 256).convert("RGB"), Image.open(AQUI.parents[1] / "icon.png").convert("RGB")
diff = sum(abs(x - y) for p in range(40, 220, 9) for q in range(40, 220, 9) for x, y in zip(a.getpixel((p, q)), b.getpixel((p, q)))) / 1200
check(diff < 6, f"el logo de siempre es el icon.png del PC (diferencia media {diff:.1f}/255)")
for bad in (None, [], {"id": 3}, {"id": "personal", "c1": "rojo", "forma": [], "gorro": {}, "imagen": "/etc/passwd"}):
    s = logo.normalizar(bad); logo.construir(s, 32); check(s["forma"] == "redondeado" and s["imagen"] is False, f"ajuste raro {bad!r} → logo válido")
s7 = logo.solo_simbolo(logo.normalizar({}))
colors = {p[:3] for p in s7.getdata() if p[3] == 255}
check(s7.getpixel((2, 2))[3] == 0 and s7.getpixel((96, 150))[3] < 30 and (255, 242, 0) in colors and not any(c[2] > 150 for c in colors), "Android 7: solo la bandeja y el play, sin fondo")
photo = io.BytesIO(); Image.new("RGB", (300, 200), "#112233").save(photo, "JPEG"); logo.guardar_fondo(photo.getvalue(), str(tmp))
s = logo.normalizar({"id": "personal", "imagen": True}); check(abs(logo.construir(s, 64, str(tmp)).getpixel((32, 60))[2] - 0x33) < 8, "foto de fondo")
check(fails(logo.guardar_fondo, b"no es una foto", str(tmp)), "un archivo que no es foto se explica")
d = logo.Dibujo(); d.pulsar(50, 50); d.mover(200, 50); d.soltar(); check(d.img.getpixel((120, 50)) == 255, "lápiz")
d.herramienta = "rect"; d.pulsar(20, 100); d.mover(90, 200); d.mover(60, 160); d.soltar(); check(d.img.getpixel((50, 150)) == 255 and d.img.getpixel((85, 190)) == 0, "las formas siguen al dedo")
d.deshacer(); check(d.img.getpixel((50, 150)) == 0, "deshacer"); d.rehacer(); check(d.img.getpixel((50, 150)) == 255, "rehacer")
d.herramienta = "cubo"; d.pulsar(250, 250); d.soltar(); check(d.img.getpixel((250, 5)) == 255, "rellenar"); d.limpiar(); check(d.vacio(), "borrar todo")

print("== APK ==")
xml = ('<manifest><application>\n<activity android:name="org.kivy.android.PythonActivity">\n<intent-filter>\n\n'
       '  <action android:name="android.intent.action.MAIN" />\n  <category android:name="android.intent.category.LAUNCHER" />\n\n\n</intent-filter></activity></application></manifest>')
xml = Path(os.environ["MANIFIESTO"]).read_text() if os.environ.get("MANIFIESTO") else xml
out = logo_hook.poner_alias(xml)
import xml.etree.ElementTree as ET
A = "{http://schemas.android.com/apk/res/android}"
app = ET.fromstring(out if "xmlns:android" in out else out.replace("<manifest", '<manifest xmlns:android="http://schemas.android.com/apk/res/android"', 1)).find("application")
al = app.findall("activity-alias")
check(len(al) == 20 and [x.get(A + "name") for x in al if x.get(A + "enabled") == "true"] == [".Logo_clasico"], "20 iconos en el APK y solo uno encendido")
check(not any(c.get(A + "name", "").endswith("LAUNCHER") for c in app.find("activity").iter("category")), "la actividad ya no pone un icono de más")
check(logo_hook.poner_alias(out) == out, "repetir la compilación no los duplica")
logo_hook.poner_imagenes(str(tmp / "res"))
refs = set(re.findall(r'@(mipmap|drawable)/(\w+)', out + "".join(p.read_text() for p in tmp.rglob("*.xml")))) - {("mipmap", "icon")}
files = {(p.parent.name.split("-")[0], p.stem) for p in (tmp / "res").rglob("*.*")}
check(refs <= files, f"existen todas las imágenes que se nombran ({len(refs)})")

print("== Diálogos ==")
app = main.YTLoaderApp(); type(app).user_data_dir = str(tmp); main.bridge.default_download_dir = lambda: str(tmp / "dl")
calls = []; main.bridge.set_launcher_icon = lambda i, ids: calls.append((i, len(ids)))
app.build(); app.ctl.engine._yt = fake_ytdlp
app.ctl.engine.quick = None  # las pruebas no preguntan a YouTube
app.show_logo(); p = Popup.opened[-1]
thumb = next(w for w in p.content.walk() if getattr(w, "name", "") == "Atardecer"); thumb.fire("on_release"); press(p, "Hexágono"); press(p, "Aplicar")
check(app.ctl.settings["logo"]["id"] == "atardecer" and app.ctl.settings["logo"]["forma"] == "hexagono" and calls == [("atardecer", 20)], "plantilla y forma: se guarda y cambia el icono del menú de apps")
main.bridge.pick_file = lambda mime, limit, done: done(photo.getvalue()) or True
app.show_logo(); p = Popup.opened[-1]; press(p, "Símbolo"); next(w for w in p.content.walk() if getattr(w, "color_hex", "") == "#D50000").fire("on_release"); press(p, "Bruja"); press(p, "Elegir foto"); clock.once[-1](0); press(p, "Aplicar")
s = main.Controller(app.ctl.engine, str(tmp), app.ctl.settings_path).settings["logo"]
check((s["id"], s["simbolo"], s["gorro"], s["imagen"], s["forma"]) == ("personal", "#D50000", "bruja", True, "hexagono") and len(calls) == 1, "personalizado: se recuerda al reabrir y no toca el icono del menú")
app._popup = None; app.show_logo(); press(Popup.opened[-1], "Dibujar"); app._next_dialog(); p = Popup.opened[-1]; pad = next(w for w in p.content.walk() if hasattr(w, "drawing")); pad.drawing.pulsar(9, 9); press(p, "Guardar"); app._next_dialog()
check(Popup.opened[-1].title == "Logo de la app" and "Mi dibujo" in text(Popup.opened[-1]), "el dibujo vuelve al selector"); press(Popup.opened[-1], "Cancelar")

saved = []; main.bridge.save_file = lambda n, c, done: saved.append((n, c)) or done(True) or True
app._popup = None; app._dialogs.clear(); app.receive((AQUI.parents[1] / "listas/ejemplo-lista.ytl").read_bytes()); p = Popup.opened[-1]
check(p.title == "¿Añadir esta lista?" and "2 enlace(s) nuevo(s)" in text(p), "abrir un .ytl pregunta antes de añadir"); press(p, "Añadir a la lista")
pk = next(iter(app.ctl.packages.values())); check((pk.name, len(pk.items), pk.items[0].quality) == ("Ejemplo de lista", 2, "320"), "crea la carpeta con su calidad")
app._popup = None; app.receive((AQUI.parents[1] / "listas/ejemplo-lista.ytl").read_bytes()); check(Popup.opened[-1].title == "Nada nuevo que añadir", "abrirlo otra vez no duplica")
app._popup = None; app.receive(b"hola"); check(Popup.opened[-1].title == "No se pudo abrir la lista", "otro archivo se explica")
app._popup = None; app.ask_export(); press(Popup.opened[-1], "Guardar"); (tmp / "b.ytl").write_bytes(saved[0][1]); r = space["leer_lista_ytl"](tmp / "b.ytl")
check(saved[0][0] == "Ejemplo de lista.ytl" and len(r["elementos"]) == 2 and r["calidad"] == "320 kbps", "guardar: el PC lo abre igual")

print("RESULTADO:", "TODO OK" if not FAILS else f"FALLOS: {FAILS}"); sys.stdout.flush(); os._exit(bool(FAILS))

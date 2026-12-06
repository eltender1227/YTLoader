import os, subprocess, sys, tempfile, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pruebas import servidor_prueba as sp
from ytl_mds import MotorYTL, ColaDescargas, EstadoDescarga
from ytl_mds.bloqueo import motivo_bloqueo
from ytl_mds import metadatos

tmp = tempfile.mkdtemp()

# --- audio real generado con ffmpeg
mp3 = os.path.join(tmp, "tono.mp3")
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                "-b:a", "128k", mp3], check=True)
audio = open(mp3, "rb").read()
sp.DATOS = audio
srv, base = sp.iniciar()

eventos = []
motor = MotorYTL(os.path.join(tmp, "destino"), os.path.join(tmp, "temp"), al_evento=eventos.append)
cola = ColaDescargas(motor, "equilibrado", al_evento=eventos.append)

# 1) enlace directo con audio válido -> completo
t = cola.agregar(base + "/cancion.mp3")
cola.esperar_todas(60)
print("1) estado:", t.estado.value, "| ruta:", t.ruta)
assert t.estado is EstadoDescarga.COMPLETADO
# Con mutagen instalado se añade una etiqueta ID3, así que el tamaño crece: se comprueba el audio y la etiqueta
try:
    import mutagen
    leido = mutagen.File(t.ruta)
    assert leido is not None and abs(leido.info.length - 3) < 0.5, "el audio final no se puede leer"
    assert str(leido.tags["TIT2"]) == "cancion", "falta la etiqueta de título"
    assert os.path.getsize(t.ruta) >= len(audio)
except ImportError:
    assert os.path.getsize(t.ruta) == len(audio)
print("   mensajes de unión:", [e.mensaje for e in eventos if e.estado is EstadoDescarga.UNIENDO and e.mensaje])

# 2) archivo corrupto (bytes aleatorios con extensión .mp3) -> cuarentena
sp.DATOS = os.urandom(200_000)
t2 = cola.agregar(base + "/roto.mp3")
cola.esperar_todas(60)
print("2) corrupto ->", t2.estado.value, "|", (t2.error or "")[:90])
assert t2.estado is EstadoDescarga.ERROR
assert os.listdir(os.path.join(tmp, "temp", "cuarentena"))

# 3) bloqueo
assert motivo_bloqueo("https://www.pornhub.com/view_video.php?viewkey=x")
assert motivo_bloqueo("https://youtube.com/watch?v=a", {"age_limit": 18})
assert not motivo_bloqueo("https://youtube.com/watch?v=a", {"age_limit": 0})
try:
    cola.agregar_enlace("https://xvideos.com/video1")
    raise SystemExit("debió bloquear")
except Exception as e:
    print("3) bloqueo OK:", e)

# 4) límite de simultáneas del perfil "ahorro" (1) y cambio de perfil
# La batería real no debe influir en la prueba (con <20 % y sin cargador "ahorro" no despacha)
from ytl_mds import cola as cola_mod
bateria = {"baja": False}
cola_mod._bateria_baja = lambda: bateria["baja"]
cola.cambiar_perfil("ahorro")
activas = []
sp.DATOS = audio
orig = motor.descargar
def lenta(*a, **k):
    activas.append(1); time.sleep(0.4); activas.pop(); return orig(*a, **k)
maxima = [0]
def vigilar(*a, **k):
    activas.append(1); maxima[0] = max(maxima[0], len(activas)); time.sleep(0.3); activas.pop()
    return orig(*a, **k)
motor.descargar = vigilar
ts = [cola.agregar(base + f"/p{i}.mp3") for i in range(3)]
cola.esperar_todas(60)
print("4) simultáneas máximas con 'ahorro':", maxima[0])
assert maxima[0] == 1
motor.descargar = orig

# 5) cancelar una tarea pendiente
cola.cambiar_perfil("ahorro")
motor.descargar = lambda *a, **k: (time.sleep(0.5), orig(*a, **k))[1]
a = cola.agregar(base + "/x.mp3"); b = cola.agregar(base + "/y.mp3")
cola.cancelar(b.id)
cola.esperar_todas(60)
print("5) pendiente cancelada:", b.estado.value)
assert b.estado is EstadoDescarga.CANCELADO
motor.descargar = orig

# 5b) batería baja con "ahorro": la cola espera y arranca sola al enchufar el cargador
cola.ESPERA_BATERIA = 0.2
bateria["baja"] = True
c = cola.agregar(base + "/bateria.mp3")
time.sleep(0.5)
assert c.estado is EstadoDescarga.EN_ESPERA, c.estado
bateria["baja"] = False                       # se enchufa el cargador
cola.esperar_todas(30)
print("5b) batería baja: esperó y arrancó al recuperarse ->", c.estado.value)
assert c.estado is EstadoDescarga.COMPLETADO, c.estado

# 6) metadatos: JSON y limpieza de títulos
print("6) título limpio:", metadatos.limpiar_titulo("Artista - Canción (Official Video) [HD]"),
      "|", metadatos.separar_artista_titulo("Artista - Canción"))

# 7) ruta yt-dlp con módulo simulado (comprueba el cableado, no la red)
falso = types.ModuleType("yt_dlp")
class FalsoYDL:
    def __init__(s, o): s.o = o
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def extract_info(s, url, download=True):
        info = {"title": "Banda - Tema (Official Audio)", "id": "abc123", "extractor_key": "Falso",
                "age_limit": 0, "duration": 3, "upload_date": "20240101"}
        if download:
            ruta = os.path.join(os.path.dirname(s.o["outtmpl"]), "Tema [abc123].mp3")
            open(ruta, "wb").write(audio)
            for h in s.o["progress_hooks"]:
                h({"status": "downloading", "downloaded_bytes": 10, "total_bytes": 20, "speed": 5, "eta": 1})
            info["requested_downloads"] = [{"filepath": ruta}]
        return info
falso.YoutubeDL = FalsoYDL
sys.modules["yt_dlp"] = falso
ev7 = []
motor.al_evento = ev7.append
ruta = motor.descargar("https://www.youtube.com/watch?v=abc123", modo="musica", formato="m4a", id_tarea=99)
print("7) yt-dlp simulado ->", os.path.relpath(ruta, tmp))
assert os.path.exists(ruta)

class FalsoEdad(FalsoYDL):
    def extract_info(s, url, download=True):
        i = super().extract_info(url, download=False); i["age_limit"] = 18; return i
falso.YoutubeDL = FalsoEdad
try:
    motor.descargar("https://example.com/v", id_tarea=100)
    raise SystemExit("debió bloquear por edad")
except Exception as e:
    print("   bloqueo por edad OK:", type(e).__name__, e)

# 8) video mp4: prioriza H.264/AAC como el motor clásico y no imprime la barra propia de yt-dlp
opciones_vistas = []
class FalsoCaptura(FalsoYDL):
    def __init__(s, o):
        super().__init__(o); opciones_vistas.append(o)
falso.YoutubeDL = FalsoCaptura
motor.ffmpeg = motor.ffmpeg or "ffmpeg"
motor.descargar("https://www.youtube.com/watch?v=vid8", modo="video", formato="mp4", calidad="1080", id_tarea=101)
o = opciones_vistas[-1]
assert o.get("format_sort") == ["res", "vcodec:h264", "acodec:aac"], o.get("format_sort")
assert "[height<=1080]" in o["format"] and o.get("noprogress") is True
print("8) mp4 prioriza H.264/AAC OK:", o["format"])

# 9) CLI: un enlace bloqueado debe terminar con código de salida 1
r = subprocess.run([sys.executable, "-m", "ytl_mds", "https://www.xvideos.com/v1", "--destino", os.path.join(tmp, "cli")],
                   cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), capture_output=True, text=True,
                   encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
assert r.returncode == 1 and "Sitio bloqueado" in r.stderr, (r.returncode, r.stderr)
print("9) CLI con enlace bloqueado -> código 1 OK")

# 10) música: la calidad elegida llega al extractor de audio
motor.descargar("https://www.youtube.com/watch?v=aud10", modo="musica", formato="mp3", calidad="192K", id_tarea=102)
pp = opciones_vistas[-1]["postprocessors"][0]
assert pp["preferredcodec"] == "mp3" and pp["preferredquality"] == "192", pp   # yt-dlp no entiende "192K"
print("10) calidad de audio 192K OK")

# 11) el bloqueo sigue activo aunque falte bloqueo_dominios.txt (falla cerrado)
from ytl_mds import bloqueo
ruta_real = bloqueo._RUTA_LISTA
bloqueo._RUTA_LISTA = os.path.join(tmp, "no_existe.txt")
try:
    assert bloqueo.motivo_bloqueo("https://www.pornhub.com/x"), "sin la lista no debe desactivarse el bloqueo"
finally:
    bloqueo._RUTA_LISTA = ruta_real
print("11) bloqueo sin archivo de lista OK")

# 12) verificación de video: rápida (sin decodificar) y detecta archivos truncados
from ytl_mds import verificacion
video = os.path.join(tmp, "prueba.mkv")
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=4:size=640x360:rate=30",
                "-f", "lavfi", "-i", "sine=duration=4", "-shortest", video], check=True)
truncado = os.path.join(tmp, "truncado.mkv")
open(truncado, "wb").write(open(video, "rb").read()[: os.path.getsize(video) // 2])
ok_bueno, _ = verificacion.verificar_contenedor(video, "ffmpeg")
ok_malo, motivo = verificacion.verificar_contenedor(truncado, "ffmpeg")
assert ok_bueno and not ok_malo, (ok_bueno, ok_malo, motivo)
llamadas = []
real_run = verificacion.subprocess.run
verificacion.subprocess.run = lambda cmd, **k: (llamadas.append(cmd), real_run(cmd, **k))[1]
verificacion.verificar_contenedor(video, "ffmpeg")
verificacion.subprocess.run = real_run
assert "copy" in llamadas[-1], "debe leer el contenedor sin decodificar (un 4K largo superaba el límite)"
print("12) verificación de video sin decodificar OK · truncado:", motivo[:50])
srv.shutdown()
print("TODO OK")

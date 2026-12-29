# Uso: python generar_voces.py <carpeta con kokoro/kokoro-v1.0.int8.onnx y kokoro/voices-v1.0.bin>
#   (requiere: pip install kokoro-onnx soundfile; ffmpeg.exe junto a YTLoader.pyw)
# Graba con Kokoro las frases fijas del compañero: YTLBOT = Alex (em_alex), YTLBETTY = Dora (ef_dora).
# Salida: juego/voz/<compañero>/<clave>.wav (ADPCM, mono 22 kHz) + indice.json. La clave sale del texto ya «limpio»,
# igual que en YTLoader (voz_clave): así YTLoader encuentra el audio de cada frase.
import ast, hashlib, json, re, subprocess, sys, time, pathlib
import soundfile as sf
from kokoro_onnx import Kokoro
B = pathlib.Path(__file__).resolve().parent.parent
S = pathlib.Path(sys.argv[1])
src = (B / "YTLoader.pyw").read_text(encoding="utf-8")
arbol = ast.parse(src)

def limpiar(t):
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u2060]", "", t)
    return t.replace("«", "").replace("»", "").strip()
def clave(t):
    return hashlib.sha1(limpiar(t).encode("utf-8")).hexdigest()[:16]

fijas, con_nombre, tips = [], [], []
for n in ast.walk(arbol):
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("decir", "ayudante_decir") and n.args:
        a = n.args[0]
        if isinstance(a, ast.Call) and getattr(a.func, "id", "") == "tr" and isinstance(a.args[0], ast.Constant):
            fijas.append(a.args[0].value)
        elif isinstance(a, ast.Call) and isinstance(a.func, ast.Attribute) and a.func.attr == "format" \
                and isinstance(a.func.value, ast.Call) and getattr(a.func.value.func, "id", "") == "tr":
            t = a.func.value.args[0].value
            if t.startswith(("¡Hola! Soy {0}", "¡Aquí estoy! Soy {0}")):
                con_nombre.append(t)
for n in arbol.body:
    if isinstance(n, (ast.Assign, ast.AnnAssign)) and getattr((n.targets[0] if isinstance(n, ast.Assign) else n.target), "id", "") == "TIPS_YTL":
        tips = [e.value for e in n.value.elts if isinstance(e, ast.Constant)]
cool = next(ast.literal_eval(n.value) for n in arbol.body        # lo que presume cada uno en modo oscuro
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LOS_CONPADRES_FASHEROS")
cerebro = "Para hablar contigo necesito mi cerebro: la IA {0} de Google (unos {1} GB, se descarga una sola vez). Después funciono sin internet y nada sale de tu PC. ¿La descargo?"
assert cerebro in src.replace('"\n                          "', "")

def mayus(tip):
    k = next((i for i, ch in enumerate(tip) if ch.isalpha()), 0)
    return "💡 " + tip[:k] + tip[k:k + 1].upper() + tip[k + 1:]

# cómo se pronuncia (solo para la voz; la clave usa el texto real)
def para_decir(t):
    for a, b in (("YTLoader", "Y T Loader"), ("YTLBOT", "Y T L Bot"), ("YTLBETTY", "Y T L Betty"), ("Ctrl+", "control "),
                 ("Alt+", "alt "), ("TF2", "T F 2"), ("yt-dlp", "Y T D L P"), ("(", ", "), (")", ", ")):
        t = t.replace(a, b)
    return limpiar(t)

k = Kokoro(str(S / "kokoro" / "kokoro-v1.0.int8.onnx"), str(S / "kokoro" / "voices-v1.0.bin"))
for comp, voz, nombre in (("ytlbot", "em_alex", "YTLBOT"), ("ytlbetty", "ef_dora", "YTLBETTY")):
    frases = list(dict.fromkeys(fijas + [t.format(nombre) for t in con_nombre]
                                + [cerebro.format("Gemma 3 1B", "0,8"), cerebro.format("Gemma 3 4B", "2,5")]
                                + [mayus(t) for t in tips]
                                + [*cool[comp]["entra"], cool[comp]["sale"]]))
    out = B / "juego" / "voz" / comp
    out.mkdir(parents=True, exist_ok=True)
    indice = {}
    t0 = time.time()
    for i, f in enumerate(frases, 1):
        c = clave(f)
        destino = out / f"{c}.wav"
        indice[c] = limpiar(f)
        if destino.is_file():
            continue
        audio, sr = k.create(para_decir(f), voice=voz, speed=1.1, lang="es")
        tmp = S / "voz_tmp.wav"
        sf.write(tmp, audio, sr)
        subprocess.run([str(B / "ffmpeg.exe"), "-y", "-loglevel", "error", "-i", str(tmp), "-ac", "1", "-ar", "22050",
                        "-c:a", "adpcm_ima_wav", str(destino)], check=True)
        print(f"{comp} {i}/{len(frases)} ({time.time() - t0:.0f} s)", flush=True)
    (out / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
    print(comp, "listo:", len(indice), "frases", flush=True)

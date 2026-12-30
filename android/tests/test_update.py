import re, sys
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from ytloader_core import update


def apk(v, base=update.ORIGEN):
    name = f"YTLoader-{v}-android-arm64.apk"
    return {"name": name, "download_url": base + "rama/descargas/" + name}


def sin_red(url):
    raise OSError("sin red")


spec = re.search(r"^version = (\S+)$", (RAIZ / "buildozer.spec").read_text(encoding="utf-8"), re.M).group(1)
assert spec == update.VERSION, (spec, update.VERSION)
lista = [apk("0.4.2"), apk("0.5.2"), apk("0.10.0"), {"name": "x.sha256", "download_url": update.ORIGEN}]
assert update.newer("0.5.1", lambda url: lista)[0] == "0.10.0"   # 0.10 es más nueva que 0.5
assert update.newer("0.10.0", lambda url: lista) is None
assert update.newer("0.5.1", lambda url: [apk("0.5.0")]) is None
assert update.newer("0.5.1", lambda url: [apk("9.0.0", "https://otro.sitio/")]) is None
assert update.newer("0.5.1", sin_red) is None
assert update.newer("0.5.1", lambda url: {"message": "rate limit"}) is None
print("BIEN")

# -*- coding: utf-8 -*-
"""El actualizador elige el instalador de la misma arquitectura que el programa (sin red: respuesta simulada)."""
import importlib.machinery, importlib.util, io, json, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
cargador = importlib.machinery.SourceFileLoader("ytloader", str(RAIZ / "YTLoader.pyw"))
yt = importlib.util.module_from_spec(importlib.util.spec_from_loader("ytloader", cargador))
sys.modules["ytloader"] = yt
cargador.exec_module(yt)

release = {"tag_name": "v1.1.0", "body": "", "html_url": "", "assets": [
    {"name": "YTLoader-1.1.0-setup-x86.exe", "browser_download_url": "u86", "digest": "sha256:aa"},
    {"name": "YTLoader-1.1.0-setup-x64.exe", "browser_download_url": "u64", "digest": "sha256:bb"},
    {"name": "YTLoader.exe", "browser_download_url": "portable", "digest": ""},
]}


class Respuesta(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


yt.urllib.request.urlopen = lambda req, timeout=0: Respuesta(json.dumps(release).encode())
for maxsize, esperado in ((2 ** 63 - 1, "YTLoader-1.1.0-setup-x64.exe"), (2 ** 31 - 1, "YTLoader-1.1.0-setup-x86.exe")):
    yt.sys.maxsize = maxsize
    info = yt.fetch_latest_release()
    assert info["asset_name"] == esperado, info
    assert info["version"] == (1, 1, 0)
    print(f"{'64' if maxsize > 2 ** 32 else '32'} bits -> {info['asset_name']} OK")
print("TODO OK")

# -*- coding: utf-8 -*-
"""El informador de errores: se abre ante un error sin atrapar y tras una caída de golpe.  python pruebas/prueba_informador.py"""
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HIJO = r'''
import importlib.machinery, importlib.util, sys, threading, faulthandler
from pathlib import Path
raiz, carpeta, caso = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(raiz))
l = importlib.machinery.SourceFileLoader("ytloader", str(raiz / "YTLoader.pyw"))
yt = importlib.util.module_from_spec(importlib.util.spec_from_loader("ytloader", l)); sys.modules["ytloader"] = yt; l.exec_module(yt)
yt.LA_KASITA, yt.EL_MURO_DE_LOZ_LAMENTOZ = carpeta, carpeta / "error_log.txt"
(carpeta / "memorydump_informer.pyw").write_text("")
yt.subprocess.Popen = lambda orden, **k: print("ABRE", Path(orden[1]).name, Path(orden[2]).name)
yt.vigilar_caidas()
if caso == "hilo":
    h = threading.Thread(target=lambda: 1 / 0); h.start(); h.join()
    h = threading.Thread(target=lambda: [][0]); h.start(); h.join()
elif caso == "golpe":
    faulthandler._sigsegv()
print("FIN")
'''
fallos = []


def correr(carpeta, caso):
    r = subprocess.run([sys.executable, "-c", HIJO, str(RAIZ), str(carpeta), caso], capture_output=True, text=True,
                       timeout=120)
    return r.stdout, r.returncode


def comprobar(nombre, ok):
    print(("PASA " if ok else "FALLA") + "  " + nombre)
    if not ok:
        fallos.append(nombre)


with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    out, _ = correr(d, "nada")
    comprobar("sin errores no abre nada", "ABRE" not in out and "FIN" in out)
    out, _ = correr(d, "hilo")
    comprobar("un error en un hilo lo abre, una sola vez", out.count("ABRE") == 1
              and "ZeroDivisionError" in (d / "memorydump.txt").read_text(encoding="utf-8"))
    out, codigo = correr(d, "golpe")
    comprobar("la caída de golpe cierra el programa", codigo != 0 and "FIN" not in out)
    out, _ = correr(d, "nada")
    comprobar("al volver a abrir la enseña", "ABRE" in out
              and "cerró de golpe" in (d / "memorydump.txt").read_text(encoding="utf-8"))
    out, _ = correr(d, "nada")
    comprobar("y no la repite", "ABRE" not in out)
print("\n" + ("FALLARON: " + ", ".join(fallos) if fallos else "TODO BIEN"))
sys.exit(1 if fallos else 0)

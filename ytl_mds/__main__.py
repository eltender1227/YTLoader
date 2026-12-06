"""Uso: python -m ytl_mds URL [URL ...] [--modo musica|video] [--formato mp3|m4a|mp4|mkv] [--calidad 2160]"""
import argparse
import os
import sys

from . import ColaDescargas, MotorYTL, PERFILES, EstadoDescarga
from .antivirus import detectar


def _formato_bytes(n):
    if n is None:
        return "?"
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.1f} {u}"
        n /= 1024


def main(argv=None):
    p = argparse.ArgumentParser(prog="ytl-mds", description="Motor de descarga de YTLoader")
    p.add_argument("urls", nargs="+")
    p.add_argument("--modo", choices=("musica", "video"), default="musica")
    p.add_argument("--formato", help="musica: m4a, mp3, flac, opus, wav · video: mp4, mkv, webm")
    p.add_argument("--calidad", default="mejor", help="video: mejor, 2160, 1440, 1080, 720...")
    p.add_argument("--destino", default=os.path.join(os.path.expanduser("~"), "Downloads", "YTLoader"))
    p.add_argument("--perfil", choices=list(PERFILES), default="equilibrado")
    p.add_argument("--antivirus", choices=("ninguno", "defender"), default="ninguno")
    p.add_argument("--subtitulos", default="", help="idiomas separados por coma, p. ej. es,en")
    p.add_argument("--conservar-auxiliares", action="store_true", help="conserva el .info.json y la portada")
    a = p.parse_args(argv)

    ultimo = {}

    def mostrar(e):
        if e.estado is EstadoDescarga.DESCARGANDO and e.total and e.id_tarea:
            ultimo[e.id_tarea] = e
            print(f"\r[{e.id_tarea}] {e.descargado / e.total:6.1%}  {_formato_bytes(e.velocidad)}/s", end="", flush=True)
        elif e.estado is not EstadoDescarga.DESCARGANDO or e.mensaje:
            print(f"\r[{e.id_tarea}] {e.estado.value}: {e.titulo or e.url} {e.mensaje or ''}".ljust(100))

    motor = MotorYTL(a.destino, perfil=a.perfil, antivirus=detectar().get(a.antivirus),
                     conservar_auxiliares=a.conservar_auxiliares)
    cola = ColaDescargas(motor, a.perfil, al_evento=mostrar)
    langs = tuple(x for x in a.subtitulos.split(",") if x)
    rechazados = 0                    # enlaces bloqueados o sin resolver: no llegan a ser tareas
    for url in a.urls:
        try:
            cola.agregar_enlace(url, modo=a.modo, formato=a.formato, calidad=a.calidad, subtitulos=langs)
        except Exception as exc:
            rechazados += 1
            print(f"No se pudo agregar {url}: {exc}", file=sys.stderr)
    try:
        cola.esperar_todas()
    except KeyboardInterrupt:
        for t in cola.tareas():
            cola.cancelar(t.id)
        cola.esperar_todas(10)
    errores = [t for t in cola.tareas() if t.estado in (EstadoDescarga.ERROR, EstadoDescarga.BLOQUEADO)]
    print()
    return 1 if errores or rechazados else 0


if __name__ == "__main__":
    sys.exit(main())

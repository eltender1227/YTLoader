#!/usr/bin/env python3
"""Prepara un video de un enlace para que una IA lo "vea" usando el motor de YTLoader (ytl_mds).

Genera en la carpeta de salida:
  resumen.md        datos del video, capítulos y transcripción con tiempos
  fotogramas/*.jpg  capturas repartidas por todo el video (el nombre lleva el minuto)
  resultado.json    lo mismo en formato máquina (rutas, duración, avisos)

Uso:  python ver_video.py URL [--salida DIR] [--fotogramas 12] [--ancho 768] [--idiomas es,en]
                              [--calidad 360] [--solo-texto] [--ytloader DIR]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile


def _localizar_ytloader(indicada=None):
    """Busca la carpeta de YTLoader (la que contiene ytl_mds/)."""
    candidatos = [indicada, os.environ.get("YTLOADER_DIR")]
    aqui = os.path.dirname(os.path.abspath(__file__))
    for _ in range(5):                                   # sube desde skills/ver-videos/scripts
        candidatos.append(aqui)
        aqui = os.path.dirname(aqui)
    candidatos += [os.path.expanduser("~/YTLoader"), os.path.expanduser("~/Downloads/YTLoader")]
    for c in candidatos:
        if c and os.path.isdir(os.path.join(c, "ytl_mds")):
            return os.path.abspath(c)
    sys.exit("No encuentro YTLoader (carpeta con ytl_mds/). Pasa --ytloader RUTA o define YTLOADER_DIR.\n"
             "Descárgalo de https://github.com/eltender1227/YTLoader")


def _hms(seg):
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:d}:{s:02d}"


# ------------------------------------------------------------------ subtítulos
_TIEMPO = re.compile(r"(?:(\d+):)?(\d+):(\d+)[.,](\d+)\s*-->")
_ETIQ = re.compile(r"<[^>]+>")


def leer_vtt(ruta):
    """Devuelve [(segundos, texto)] sin repeticiones (los subtítulos automáticos repiten líneas)."""
    salida, ultimo, t = [], "", None
    with open(ruta, encoding="utf-8", errors="replace") as f:
        for linea in f:
            linea = linea.strip()
            m = _TIEMPO.match(linea)
            if m:
                h, mi, s = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
                t = h * 3600 + mi * 60 + s
                continue
            if not linea or t is None or linea.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
                continue
            texto = re.sub(r"\s+", " ", _ETIQ.sub("", linea)).strip()
            if texto and texto != ultimo:
                salida.append((t, texto))
                ultimo = texto
    return salida


def agrupar(lineas, bloque=30):
    """Junta las líneas en párrafos de ~30 s con su marca de tiempo."""
    out, actual, inicio = [], [], None
    for t, texto in lineas:
        if inicio is None:
            inicio = t
        if t - inicio >= bloque and actual:
            out.append((inicio, " ".join(actual)))
            actual, inicio = [], t
        actual.append(texto)
    if actual:
        out.append((inicio, " ".join(actual)))
    return out


# ------------------------------------------------------------------ información
def obtener_info(url, carpeta, idiomas, bloqueo, importar_yt_dlp, runtimes):
    """Metadatos y subtítulos con yt-dlp (sin bajar el video). Devuelve (info, ruta_vtt|None, aviso|None)."""
    yt_dlp = importar_yt_dlp()
    opc = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True,
           "writesubtitles": True, "writeautomaticsub": True, "subtitleslangs": idiomas,
           "subtitlesformat": "vtt", "outtmpl": os.path.join(carpeta, "sub.%(ext)s"), **runtimes()}
    with yt_dlp.YoutubeDL(opc) as ydl:
        info = ydl.extract_info(url, download=True)
    motivo = bloqueo(url, info)
    if motivo:
        sys.exit(f"Bloqueado por YTLoader: {motivo}")
    vtts = sorted(f for f in os.listdir(carpeta) if f.endswith(".vtt"))
    ruta = None
    for lang in idiomas:                                  # respeta el orden de preferencia
        for f in vtts:
            if f.split(".")[-2].split("-")[0] == lang.split("-")[0]:
                ruta = os.path.join(carpeta, f)
                break
        if ruta:
            break
    ruta = ruta or (os.path.join(carpeta, vtts[0]) if vtts else None)
    return info, ruta, (None if ruta else "El video no trae subtítulos: no hay transcripción.")


def duracion_ffprobe(ffmpeg, ruta):
    ffprobe = shutil.which("ffprobe") or os.path.join(os.path.dirname(ffmpeg), "ffprobe")
    try:
        r = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration",
                            "-of", "default=nw=1:nk=1", ruta], capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0.0


def sacar_fotogramas(ffmpeg, video, duracion, n, ancho, destino):
    os.makedirs(destino, exist_ok=True)
    rutas = []
    for i in range(n):
        t = duracion * (i + 0.5) / n
        nombre = os.path.join(destino, f"{i + 1:02d}_{int(t) // 60:02d}m{int(t) % 60:02d}s.jpg")
        r = subprocess.run([ffmpeg, "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
                            "-vf", f"scale={ancho}:-2", "-q:v", "4", nombre], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(nombre):
            rutas.append({"tiempo": round(t, 1), "marca": _hms(t), "ruta": nombre})
    return rutas


def main(argv=None):
    p = argparse.ArgumentParser(description="Prepara un video de un enlace para que una IA lo vea (usa YTLoader).")
    p.add_argument("url")
    p.add_argument("--salida", help="carpeta de salida (por defecto una temporal)")
    p.add_argument("--fotogramas", type=int, default=12, help="cuántas capturas sacar (0 = ninguna)")
    p.add_argument("--ancho", type=int, default=768, help="ancho en píxeles de las capturas")
    p.add_argument("--idiomas", default="es,en", help="subtítulos preferidos, separados por coma")
    p.add_argument("--calidad", default="360", help="altura del video bajado solo para las capturas")
    p.add_argument("--solo-texto", action="store_true", help="no baja el video: solo datos y transcripción")
    p.add_argument("--ytloader", help="carpeta de YTLoader")
    a = p.parse_args(argv)

    raiz = _localizar_ytloader(a.ytloader)
    sys.path.insert(0, raiz)
    from ytl_mds import MotorYTL
    from ytl_mds.bloqueo import motivo_bloqueo
    from ytl_mds.motor import _importar_yt_dlp, _runtimes_js

    motivo = motivo_bloqueo(a.url)
    if motivo:
        sys.exit(f"Bloqueado por YTLoader: {motivo}")
    if not re.match(r"^https?://", a.url):
        sys.exit("Solo se aceptan enlaces http/https.")

    salida = os.path.abspath(a.salida or tempfile.mkdtemp(prefix="ver_video_"))
    os.makedirs(salida, exist_ok=True)
    avisos, idiomas = [], [x for x in a.idiomas.split(",") if x]
    motor = MotorYTL(os.path.join(salida, "_video"), carpeta_temporal=os.path.join(salida, "_tmp"))

    info, vtt, aviso = {}, None, None
    if motor.es_enlace_directo(a.url):
        aviso = "Enlace directo a un archivo: no hay metadatos ni subtítulos."
    else:
        try:
            info, vtt, aviso = obtener_info(a.url, os.path.join(salida, "_tmp"), idiomas,
                                            motivo_bloqueo, _importar_yt_dlp, _runtimes_js)
        except SystemExit:
            raise
        except Exception as exc:
            aviso = f"No se pudo leer la información del enlace: {exc}"
    if aviso:
        avisos.append(aviso)

    texto = agrupar(leer_vtt(vtt)) if vtt else []
    duracion = float(info.get("duration") or 0)

    fotos = []
    if not a.solo_texto and a.fotogramas > 0:
        if not motor.ffmpeg:
            avisos.append("No hay ffmpeg: sin capturas. Instala ffmpeg o usa el que trae YTLoader.")
        else:
            try:
                ruta_video = motor.descargar(a.url, modo="video", formato="mp4", calidad=a.calidad)
                duracion = duracion or duracion_ffprobe(motor.ffmpeg, ruta_video)
                fotos = sacar_fotogramas(motor.ffmpeg, ruta_video, duracion, a.fotogramas, a.ancho,
                                         os.path.join(salida, "fotogramas")) if duracion else []
                if not fotos:
                    avisos.append("No se pudieron sacar capturas del video.")
            except Exception as exc:
                avisos.append(f"No se pudo descargar el video para las capturas: {exc}")

    # ---- resumen.md
    L = [f"# {info.get('title') or a.url}", "", f"- Enlace: {a.url}"]
    if info.get("uploader"):
        L.append(f"- Canal: {info['uploader']}")
    if duracion:
        L.append(f"- Duración: {_hms(duracion)}")
    if info.get("upload_date"):
        d = info["upload_date"]
        L.append(f"- Publicado: {d[:4]}-{d[4:6]}-{d[6:]}")
    if info.get("view_count") is not None:
        L.append(f"- Vistas: {info['view_count']:,}")
    for av in avisos:
        L.append(f"- ⚠️ {av}")
    if info.get("description"):
        L += ["", "## Descripción", "", info["description"].strip()[:3000]]
    if info.get("chapters"):
        L += ["", "## Capítulos", ""] + [f"- {_hms(c['start_time'])} {c.get('title', '')}" for c in info["chapters"]]
    if fotos:
        L += ["", "## Fotogramas", "", "Mira estas imágenes en orden; la marca es el momento del video."]
        L += [f"- {f['marca']} → {os.path.relpath(f['ruta'], salida)}" for f in fotos]
    if texto:
        L += ["", "## Transcripción", ""] + [f"[{_hms(t)}] {s}" for t, s in texto]
    with open(os.path.join(salida, "resumen.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")

    res = {"url": a.url, "titulo": info.get("title"), "duracion": duracion, "salida": salida,
           "resumen": os.path.join(salida, "resumen.md"), "fotogramas": fotos,
           "transcripcion": bool(texto), "avisos": avisos}
    with open(os.path.join(salida, "resultado.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    for d in ("_video", "_tmp"):                          # el video completo no se conserva
        shutil.rmtree(os.path.join(salida, d), ignore_errors=True)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

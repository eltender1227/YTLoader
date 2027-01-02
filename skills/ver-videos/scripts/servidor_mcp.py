#!/usr/bin/env python3
"""Servidor MCP (stdio) «ver-videos»: expone ver_video.py como la herramienta `ver_video`.

Requiere:  pip install "mcp>=1.2,<2" yt-dlp mutagen   (y ffmpeg)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from mcp.server.fastmcp import FastMCP, Image

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ver_video.py")
mcp = FastMCP("ver-videos")


@mcp.tool()
def ver_video(url: str, fotogramas: int = 8, idiomas: str = "es,en", solo_texto: bool = False) -> list:
    """Ve un video de un enlace (YouTube y otros sitios de yt-dlp, o un .mp4 directo) con YTLoader.

    Devuelve los datos del video, la transcripción con tiempos [m:ss] y fotogramas repartidos por
    todo el video (con su minuto). Los fotogramas son muestras: no describas lo que pasa entre ellos.
    Sin subtítulos no hay transcripción. YTLoader bloquea contenido para adultos.

    url: enlace http/https. fotogramas: cuántas capturas (0-16). idiomas: subtítulos preferidos.
    solo_texto: no baja el video, solo datos y transcripción.
    """
    if not re.match(r"^https?://", url or ""):
        return ["Solo se aceptan enlaces http/https."]
    n = max(0, min(16, int(fotogramas)))
    carpeta = tempfile.mkdtemp(prefix="ver_video_mcp_")
    try:
        cmd = [sys.executable, SCRIPT, url, "--salida", carpeta, "--fotogramas", str(n),
               "--idiomas", idiomas] + (["--solo-texto"] if solo_texto else [])
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        ruta_json = os.path.join(carpeta, "resultado.json")
        if not os.path.exists(ruta_json):
            return [f"No se pudo procesar el video: {(r.stderr or r.stdout).strip()[-800:]}"]
        with open(ruta_json, encoding="utf-8") as f:
            res = json.load(f)
        with open(res["resumen"], encoding="utf-8") as f:
            salida = [f.read()]
        for foto in res.get("fotogramas", []):
            salida.append(f"Fotograma {foto['marca']}:")
            with open(foto["ruta"], "rb") as img:      # se lee ya: la carpeta se borra al salir
                salida.append(Image(data=img.read(), format="jpeg"))
        return salida
    except subprocess.TimeoutExpired:
        return ["Se agotó el tiempo (15 min) procesando el video."]
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)


if __name__ == "__main__":
    mcp.run()

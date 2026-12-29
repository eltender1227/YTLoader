# -*- coding: utf-8 -*-
"""
Crea companeros/ a partir de juego/ (el del YTLoader de PC). Solo hace falta si cambian los modelos o las voces:
    python preparar_companeros.py      (necesita Pillow y ffmpeg)
Una hoja por animación: así el celular solo carga en memoria la que está usando.
"""
import os
import subprocess

from PIL import Image

from ytloader_core.companero import ALTO, ANIMS, AQUI, COLUMNAS, COMPANEROS, CON_VOZ, clave

AQUI_DIR = os.path.dirname(os.path.abspath(__file__))
JUEGO, SALIDA = os.path.join(AQUI_DIR, "..", "juego"), os.path.join(AQUI_DIR, "companeros")
FILAS = {"Reposo": 0, "Saludar": 4, "Bailar": 7, "Baile_Fortnite": 9, "Kazotsky_Kick": 12, "Robot": 14, "Ola": 16}

os.makedirs(os.path.join(SALIDA, "voz"), exist_ok=True)
for quien, (nombre, _) in COMPANEROS.items():
    todo = Image.open(os.path.join(JUEGO, f"asistente_{quien}.png")).convert("RGBA")
    for anim, cuadros in ANIMS.items():
        filas = -(-cuadros // COLUMNAS)
        todo.crop((0, FILAS[anim] * ALTO, todo.width, (FILAS[anim] + filas) * ALTO)).save(
            os.path.join(SALIDA, f"{quien}_{anim}.png"), optimize=True)
    for frase in CON_VOZ + (AQUI.format(nombre),):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(JUEGO, "voz", quien, clave(frase) + ".wav"),
                        "-ac", "1", "-b:a", "48k", os.path.join(SALIDA, "voz", f"{quien}_{clave(frase)}.mp3")], check=True)

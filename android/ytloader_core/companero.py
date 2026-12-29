# -*- coding: utf-8 -*-
"""
Compañeros de descarga: YTLBOT y YTLBETTY, los mismos del YTLoader de PC (animaciones y voces salen de juego/, ver
preparar_companeros.py). Aquí solo hay datos y cuentas; dibujarlos es cosa de main.py.
"""
from __future__ import annotations

import hashlib
import os
import random
import re

COMPANEROS = {"ytlbot": ("YTLBOT", "El de los videos: tranquilo, ordenado y protector."),
              "ytlbetty": ("YTLBETTY", "La de la música: alegre, inquieta y siempre con sus audífonos.")}
ANCHO, ALTO, COLUMNAS, FPS = 150, 180, 12, 12
ANIMS = {"Reposo": 48, "Saludar": 29, "Bailar": 24, "Baile_Fortnite": 29, "Kazotsky_Kick": 17, "Robot": 24, "Ola": 24}
BAILES = ("Bailar", "Baile_Fortnite", "Kazotsky_Kick", "Robot", "Ola")

# Las de PC que también son verdad en el celular (con voz) y tres propias
CONSEJOS = (
    "Comparte un video de YouTube con YTLoader y yo me encargo del resto.",
    "En Ajustes puedes elegir la carpeta donde se guarda tu música.",
    "Mantenme presionado y verás lo que sé hacer.",
    "Puedes guardar tu lista de descargas en un .ytl y abrirla en otra PC.",
    "YTLoader puede grabar directos: cuando acaban, te pregunta si quieres conservarlos.",
    "Si pausas las descargas, los trozos ya bajados se guardan y luego sigue donde iba.",
    "¿Sabías que el creador de este programa le gusta jugar TF2?",
    "Los videos se descargan más rápido si los miras fijamente. (No.)",
    "Ningún píxel fue maltratado durante esta descarga.",
    "Las barras de progreso suben más rápido con música de fondo. Científicamente no comprobado.",
    "YTLoader no necesita café, pero tú sí. Ve por uno.",
    "¿Alguien en serio lee esto?",
    "No piques hacia abajo en MC.",
    "Cómprame una pizza.",
    "YTLoader se creó después de GTA VI.",
    "¿Sabías que el primer video de YouTube fue Me at the zoo, de 2005?",
    "AMO LOS GATOS.",
    "Pronto habrá una actualización. No sé cuándo, pero habrá.",
    "The cake is a lie.",
    "M1 0rtogr4fi4 eS perfectaa.",
    "Supercalifragilisticoespialidoso.",
)
OTRO = "¡Hola! Ahora te acompaño yo."
AQUI = "¡Aquí estoy! Soy {0}."
PAUSA = "En pausa. Lo ya descargado se guarda: pulsa «Reanudar» cuando quieras."
CANCELADAS = "Descargas canceladas."
CON_VOZ = CONSEJOS[3:] + (OTRO, PAUSA, CANCELADAS)


def clave(texto: str) -> str:
    """La misma cuenta que voz_grabada() en el YTLoader de PC."""
    limpio = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u2060]", "", texto)
    return hashlib.sha1(limpio.replace("«", "").replace("»", "").strip().encode("utf-8")).hexdigest()[:16]


def voz(base: str, quien: str, texto: str) -> str | None:
    """La grabación de esa frase, si existe. Las demás se quedan en el globo, sin voz."""
    path = os.path.join(base, "companeros", "voz", f"{quien}_{clave(texto)}.mp3")
    return path if os.path.isfile(path) else None


def hoja(base: str, quien: str, anim: str) -> str:
    return os.path.join(base, "companeros", f"{quien}_{anim}.png")


def region(n: int, alto_hoja: float) -> tuple:
    """Dónde está el cuadro n en su hoja, contando desde abajo como Kivy."""
    return (n % COLUMNAS) * ANCHO, alto_hoja - (n // COLUMNAS + 1) * ALTO, ANCHO, ALTO


class Consejos:
    """Salen todos, en desorden, antes de repetir."""

    def __init__(self) -> None:
        self.quedan: list[str] = []

    def otro(self) -> str:
        if not self.quedan:
            self.quedan = random.sample(CONSEJOS, len(CONSEJOS))
        return self.quedan.pop()

# -*- coding: utf-8 -*-
"""
Logo de la app: el mismo sistema que «Icono de la aplicación» del YTLoader de PC (mismas plantillas, formas, gorros y
dibujo). Un logo es DATOS: {id, c1, c2 (degradado), simbolo (color), gorro, forma, imagen, dibujo} y se compone con Pillow.
`imagen` y `dibujo` son sí/no: los archivos están siempre en la misma carpeta (logo_fondo.png y logo_dibujo.png).
"""
from __future__ import annotations

import io
import math
import os
import re

try:
    from PIL import Image as PI, ImageChops as PC, ImageDraw as PD, ImageFilter as PF
except ImportError:  # sin Pillow la app funciona igual, con el logo de siempre
    PI = None

MAX_IMAGEN = 15 * 1024 * 1024
MAX_LADO = 8000
DEFECTO = "clasico"
PERSONAL = "personal"
PLANTILLAS: list[dict] = [
    {"id": "clasico", "nombre": "Clásico", "c1": "#3F48CC", "c2": "#242A96", "simbolo": "#FFF200", "gorro": ""},
    {"id": "positivo", "nombre": "Positivo", "c1": "#FFFFFF", "c2": "#E2E6F5", "simbolo": "#3F48CC", "gorro": ""},
    {"id": "negativo", "nombre": "Negativo", "c1": "#1A1C2E", "c2": "#080914", "simbolo": "#FFF200", "gorro": ""},
    {"id": "navidad", "nombre": "Navidad", "c1": "#3F48CC", "c2": "#242A96", "simbolo": "#FFF200", "gorro": "navidad"},
    {"id": "halloween", "nombre": "Halloween", "c1": "#3F48CC", "c2": "#242A96", "simbolo": "#FFF200", "gorro": "bruja"},
    {"id": "navidad-oscuro", "nombre": "Navidad oscuro", "c1": "#1A1C2E", "c2": "#080914", "simbolo": "#FFF200", "gorro": "navidad"},
    {"id": "halloween-oscuro", "nombre": "Halloween oscuro", "c1": "#1A1C2E", "c2": "#080914", "simbolo": "#FF8000", "gorro": "bruja"},
    {"id": "rojo", "nombre": "Rojo", "c1": "#C62828", "c2": "#7F1010", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "verde", "nombre": "Verde", "c1": "#2E7D32", "c2": "#12441A", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "morado", "nombre": "Morado", "c1": "#6A1B9A", "c2": "#38006B", "simbolo": "#FFD54F", "gorro": ""},
    {"id": "naranja", "nombre": "Naranja", "c1": "#EF6C00", "c2": "#9A3F00", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "rosa", "nombre": "Rosa", "c1": "#D81B60", "c2": "#8A0B3A", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "turquesa", "nombre": "Turquesa", "c1": "#00897B", "c2": "#004D40", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "dorado", "nombre": "Dorado sobre negro", "c1": "#1A1A1A", "c2": "#000000", "simbolo": "#FFC107", "gorro": ""},
    {"id": "atardecer", "nombre": "Atardecer", "c1": "#FF8A00", "c2": "#6A1B9A", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "oceano", "nombre": "Océano", "c1": "#00B4D8", "c2": "#023E8A", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "bosque", "nombre": "Bosque", "c1": "#1B5E20", "c2": "#0B2A10", "simbolo": "#FFF176", "gorro": ""},
    {"id": "grafito", "nombre": "Grafito", "c1": "#455A64", "c2": "#1C262B", "simbolo": "#FFFFFF", "gorro": ""},
    {"id": "menta", "nombre": "Menta", "c1": "#A7F3D0", "c2": "#34D399", "simbolo": "#064E3B", "gorro": ""},
    {"id": "rojo-amarillo", "nombre": "Rojo y amarillo", "c1": "#D50000", "c2": "#7F0000", "simbolo": "#FFEA00", "gorro": ""},
]
FORMAS = {"redondeado": "Cuadrado redondeado", "circulo": "Círculo", "cuadrado": "Cuadrado",
                "hexagono": "Hexágono", "octogono": "Octógono", "gota": "Gota", "hoja": "Hoja",
                "escudo": "Escudo", "sello": "Sello"}
GORROS = {"": "Sin gorro", "navidad": "Navidad", "bruja": "Bruja"}
COLORES = ["#3F48CC", "#242A96", "#00B4D8", "#023E8A", "#00897B", "#2E7D32", "#A7F3D0", "#FFF200",
           "#FFC107", "#FF8000", "#D50000", "#D81B60", "#6A1B9A", "#FFFFFF", "#455A64", "#000000"]
_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
ARCHIVO_FONDO, ARCHIVO_DIBUJO = "logo_fondo.png", "logo_dibujo.png"


def _hex_rgb(valor: str) -> tuple[int, int, int]:
    return int(valor[1:3], 16), int(valor[3:5], 16), int(valor[5:7], 16)
def normalizar(cfg: object) -> dict:
    """Lo guardado en los ajustes → un logo válido; lo que no sirva vuelve al de siempre."""
    cfg = cfg if isinstance(cfg, dict) else {}
    defecto = next(p for p in PLANTILLAS if p["id"] == DEFECTO)
    forma = cfg.get("forma") if isinstance(cfg.get("forma"), str) and cfg["forma"] in FORMAS else "redondeado"
    if cfg.get("id") != PERSONAL:
        base = next((p for p in PLANTILLAS if p["id"] == cfg.get("id")), defecto)
        return dict(base, forma=forma, imagen=False, dibujo=False)
    spec = {"id": PERSONAL, "nombre": "Personalizado", "forma": forma}
    for campo in ("c1", "c2", "simbolo"):
        valor = cfg.get(campo)
        spec[campo] = valor if isinstance(valor, str) and _COLOR.fullmatch(valor) else defecto[campo]
    spec["gorro"] = cfg.get("gorro") if cfg.get("gorro") in ("navidad", "bruja") else ""
    spec["imagen"], spec["dibujo"] = cfg.get("imagen") is True, cfg.get("dibujo") is True
    return spec


def mascara_forma(forma: str, lado: int):
    """Máscara «L» (Pillow) lado×lado con la forma del icono; 255 = dentro."""
    m = PI.new("L", (lado, lado), 0)
    d = PD.Draw(m)
    s = lado - 1
    if forma == "circulo":
        d.ellipse((0, 0, s, s), fill=255)
    elif forma == "cuadrado":
        d.rounded_rectangle((0, 0, s, s), radius=max(1, int(lado * 0.04)), fill=255)
    elif forma in ("hexagono", "octogono", "sello"):
        lados, giro = {"hexagono": (6, -90.0), "octogono": (8, -67.5), "sello": (32, -90.0)}[forma]
        pts = []
        for k in range(lados):
            r = lado / 2 if forma != "sello" or k % 2 == 0 else lado * 0.45
            ang = math.radians(giro + 360 * k / lados)
            pts.append((lado / 2 + r * math.cos(ang), lado / 2 + r * math.sin(ang)))
        d.polygon(pts, fill=255)
    elif forma == "gota":       # círculo con la esquina de arriba a la derecha en punta
        d.ellipse((0, 0, s, s), fill=255)
        d.rounded_rectangle((lado // 2, 0, s, lado // 2), radius=int(lado * 0.06), fill=255)
    elif forma == "hoja":       # dos esquinas muy redondas y dos casi rectas
        d.rounded_rectangle((0, 0, s, s), radius=int(lado * 0.45), fill=255)
        d.rounded_rectangle((lado // 2, 0, s, lado // 2), radius=int(lado * 0.06), fill=255)
        d.rounded_rectangle((0, lado // 2, lado // 2, s), radius=int(lado * 0.06), fill=255)
    elif forma == "escudo":
        d.polygon([(0, 0), (s, 0)] + _bezier((s, lado * 0.5), (s, lado * 0.82), (lado / 2, s))
                  + _bezier((lado / 2, s), (0, lado * 0.82), (0, lado * 0.5)), fill=255)
    else:                       # «redondeado»: la ficha de siempre
        d.rounded_rectangle((0, 0, s, s), radius=int(lado * 0.22), fill=255)
    return m


def _bezier(p0, p1, p2, pasos: int = 40):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / pasos for i in range(pasos + 1))]

def _gorro_capa(tipo: str, big: int):
    """Capa RGBA (big×big) con el gorro, apoyado en la esquina superior derecha del icono."""
    W, H = (960, 760) if tipo == "navidad" else (960, 820)
    loc = PI.new("RGBA", (W, H), (0, 0, 0, 0))
    d = PD.Draw(loc)
    if tipo == "navidad":
        rojo, osc, blanco, gris = (218, 32, 48), (165, 18, 34), (255, 255, 255), (222, 228, 240)
        d.polygon(_bezier((70, 560), (110, 190), (440, 110)) + _bezier((440, 110), (700, 70), (800, 330)) + [(840, 560)], fill=rojo)
        d.polygon(_bezier((470, 118), (700, 100), (800, 330)) + [(840, 560), (640, 560), (610, 300)], fill=osc)
        d.rounded_rectangle((20, 520, 890, 690), radius=85, fill=blanco)
        d.rounded_rectangle((20, 640, 890, 690), radius=40, fill=gris)
        d.ellipse((700, 190, 900, 390), fill=blanco)
        d.ellipse((740, 330, 860, 390), fill=gris)
        giro, ancho_rel = -14, 0.60
    else:
        mor, osc, nar, amar = (92, 38, 140), (62, 22, 100), (255, 128, 0), (255, 214, 0)
        d.ellipse((10, 600, 950, 800), fill=osc)
        d.ellipse((10, 590, 950, 770), fill=mor)
        d.polygon(_bezier((250, 640), (330, 300), (470, 130)) + _bezier((470, 130), (560, 20), (700, 40))
                  + _bezier((700, 40), (610, 120), (640, 250)) + _bezier((640, 250), (660, 420), (720, 640)), fill=mor)
        d.polygon(_bezier((470, 130), (560, 20), (700, 40)) + _bezier((700, 40), (610, 120), (640, 250))
                  + [(640, 250), (700, 640), (560, 640), (560, 330)], fill=osc)
        d.polygon([(262, 560), (718, 560), (726, 650), (252, 650)], fill=nar)
        d.rounded_rectangle((440, 548, 550, 662), radius=14, fill=amar)
        d.rounded_rectangle((466, 574, 524, 636), radius=8, fill=nar)
        giro, ancho_rel = -12, 0.62
    loc = loc.rotate(giro, resample=PI.BICUBIC, expand=True)
    capa = PI.new("RGBA", (big, big), (0, 0, 0, 0))
    ancho = int(big * ancho_rel)
    alto = int(loc.height * ancho / loc.width)
    capa.alpha_composite(loc.resize((ancho, alto), PI.LANCZOS), (big - ancho + int(big * 0.015), 0))
    return capa


def _abrir(carpeta: str, nombre: str):
    try:
        with PI.open(os.path.join(carpeta, nombre)) as im:
            im.load()
            return im.copy()
    except (OSError, ValueError):
        return None


def cargar_dibujo(carpeta: str):
    im = _abrir(carpeta, ARCHIVO_DIBUJO)
    return im.convert("L") if im is not None else None


def guardar_fondo(datos: bytes, carpeta: str) -> None:
    """Guarda una copia propia, cuadrada, de la foto elegida. ValueError con un mensaje para el usuario si no sirve."""
    if len(datos) > MAX_IMAGEN:
        raise ValueError("La imagen pesa más de 15 MB.")
    try:
        im = PI.open(io.BytesIO(datos))
        if max(im.size) > MAX_LADO:
            raise ValueError("La imagen es demasiado grande.")
        giro = {3: 180, 6: 270, 8: 90}.get(im.getexif().get(274))  # las fotos del celular suelen venir giradas
        im = im.convert("RGB")
        if giro:
            im = im.rotate(giro, expand=True)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Ese archivo no es una imagen que se pueda abrir.") from exc
    w, h = im.size
    lado = min(w, h)
    x, y = (w - lado) // 2, (h - lado) // 2
    im.crop((x, y, x + lado, y + lado)).resize((512, 512), PI.LANCZOS).save(os.path.join(carpeta, ARCHIVO_FONDO))


def _fondo(spec: dict, lado: int, carpeta: str):
    im = _abrir(carpeta, ARCHIVO_FONDO) if spec.get("imagen") else None
    if im is not None:
        return im.convert("RGBA").resize((lado, lado), PI.LANCZOS)
    grad = PI.linear_gradient("L").resize((lado, lado), PI.BILINEAR)
    return PI.composite(PI.new("RGB", (lado, lado), _hex_rgb(spec["c2"])),
                        PI.new("RGB", (lado, lado), _hex_rgb(spec["c1"])), grad).convert("RGBA")


def _simbolo(spec: dict, big: int, carpeta: str):
    """Capa transparente con el símbolo (play y bandeja, o el dibujo propio) y su sombra."""
    u = big / 100.0
    color = _hex_rgb(spec["simbolo"]) + (255,)
    capa = PI.new("RGBA", (big, big), (0, 0, 0, 0))
    d = PD.Draw(capa)
    dibujo = cargar_dibujo(carpeta) if spec.get("dibujo") else None
    if dibujo is not None:
        lado = int(72 * u)
        capa.paste(PI.new("RGBA", (lado, lado), color), (int(14 * u), int(14 * u)), dibujo.resize((lado, lado), PI.LANCZOS))
    else:
        grosor = int(6.2 * u)
        izq, der, sup, inf = 21 * u, 79 * u, 52 * u, 78 * u
        d.line([(izq, sup), (izq, inf), (der, inf), (der, sup)], fill=color, width=grosor, joint="curve")
        for (x, y) in ((izq, sup), (der, sup), (izq, inf), (der, inf)):
            d.ellipse((x - grosor / 2, y - grosor / 2, x + grosor / 2, y + grosor / 2), fill=color)
        r = 2.6 * u
        tri = [(33.5 * u, 17.5 * u), (33.5 * u, 62.5 * u), (71 * u, 40 * u)]
        cx = sum(p[0] for p in tri) / 3
        cy = sum(p[1] for p in tri) / 3
        interior = []
        for (x, y) in tri:
            vx, vy = cx - x, cy - y
            longitud = math.hypot(vx, vy)
            kk = r / (longitud * 0.5)
            interior.append((x + vx * kk, y + vy * kk))
        d.polygon(interior, fill=color)
        for (x, y) in interior:
            d.ellipse((x - r, y - r, x + r, y + r), fill=color)
        for i in range(3):
            d.line([interior[i], interior[(i + 1) % 3]], fill=color, width=int(r * 2))
    sombra = PI.new("RGBA", (big, big), (0, 0, 0, 0))
    sombra.paste((0, 0, 40, 110), (0, int(1.4 * u)), capa.split()[3])
    return PI.alpha_composite(sombra.filter(PF.GaussianBlur(1.6 * u)), capa)


def construir(spec: dict, n: int = 256, carpeta: str = ""):
    """El logo completo (RGBA n×n): fondo + símbolo, recortado con su forma, y el gorro asomando."""
    big = n * 3
    base = PI.alpha_composite(_fondo(spec, big, carpeta), _simbolo(spec, big, carpeta))
    mascara = mascara_forma(spec["forma"], big)
    if sum(_hex_rgb(spec["c1"])) > 690 and not spec.get("imagen"):  # casi blanco: contorno del color del símbolo
        g = max(2, int(big * 0.022))
        interior = PI.new("L", (big, big), 0)
        interior.paste(mascara_forma(spec["forma"], big - 2 * g), (g, g))
        base.paste(PI.new("RGBA", (big, big), _hex_rgb(spec["simbolo"]) + (255,)), (0, 0), PC.subtract(mascara, interior))
    base.putalpha(mascara)
    if spec.get("gorro"):
        lado = int(big * 0.86)
        lienzo = PI.new("RGBA", (big, big), (0, 0, 0, 0))
        lienzo.alpha_composite(base.resize((lado, lado), PI.LANCZOS), (int(big * 0.02), big - lado - int(big * 0.02)))
        lienzo.alpha_composite(_gorro_capa(spec["gorro"], big))
        base = lienzo
    return base.resize((n, n), PI.LANCZOS)


def capas_adaptables(spec: dict, n: int = 432):
    """(fondo, delante) para el icono adaptable de Android: el celular pone la forma y solo asegura el círculo central."""
    big = n * 2
    lienzo = PI.new("RGBA", (big, big), (0, 0, 0, 0))
    lienzo.alpha_composite(_simbolo(spec, big, ""))
    if spec.get("gorro"):
        lienzo = PI.new("RGBA", (big, big), (0, 0, 0, 0))
        lado = int(big * 0.86)
        lienzo.alpha_composite(_simbolo(spec, big, "").resize((lado, lado), PI.LANCZOS), (int(big * 0.02), big - lado - int(big * 0.02)))
        lienzo.alpha_composite(_gorro_capa(spec["gorro"], big))
    pieza = lienzo.crop(lienzo.getchannel("A").point(lambda a: 255 if a > 60 else 0).getbbox())
    escala = n * (0.63 if spec.get("gorro") else 0.58) / math.hypot(*pieza.size)
    pieza = pieza.resize((round(pieza.width * escala), round(pieza.height * escala)), PI.LANCZOS)
    delante = PI.new("RGBA", (n, n), (0, 0, 0, 0))
    delante.alpha_composite(pieza, ((n - pieza.width) // 2, (n - pieza.height) // 2))
    return _fondo(spec, n, "").convert("RGB"), delante


def solo_simbolo(spec: dict, n: int = 192):
    """Android 7 no conoce los iconos adaptables: ahí el icono es solo la bandeja con el play, sin fondo."""
    capa = _simbolo(spec, n * 3, "")
    pieza = capa.crop(capa.getbbox())
    escala = n * 0.96 / max(pieza.size)
    pieza = pieza.resize((round(pieza.width * escala), round(pieza.height * escala)), PI.LANCZOS)
    lienzo = PI.new("RGBA", (n, n), (0, 0, 0, 0))
    lienzo.alpha_composite(pieza, ((n - pieza.width) // 2, (n - pieza.height) // 2))
    return lienzo


class Dibujo:
    """El lienzo para dibujar el símbolo: blanco = símbolo. Sin interfaz (la pone main.py)."""

    LADO = 256
    HERRAMIENTAS = {"lapiz": "Lápiz", "borrador": "Borrador", "linea": "Línea", "cubo": "Rellenar",
                    "rect": "Cuadro", "elipse": "Círculo", "tri": "Triángulo"}

    def __init__(self, previo=None) -> None:
        self.img = previo.resize((self.LADO, self.LADO)) if previo is not None else PI.new("L", (self.LADO, self.LADO), 0)
        self.herramienta, self.grosor = "lapiz", 18
        self._antes, self._despues = [], []
        self._inicio = self._ultimo = self._copia = None

    def _trazo(self, a, b, tinta: int) -> None:
        d, g = PD.Draw(self.img), self.grosor
        d.line([a, b], fill=tinta, width=g)
        for x, y in (a, b):
            d.ellipse((x - g / 2, y - g / 2, x + g / 2, y + g / 2), fill=tinta)

    def pulsar(self, x: float, y: float) -> None:
        self._antes.append(self.img.copy())
        del self._antes[:-40]
        self._despues.clear()
        if self.herramienta == "cubo":
            punto = (int(x), int(y))
            PD.floodfill(self.img, punto, 0 if self.img.getpixel(punto) > 127 else 255, thresh=100)
            return
        self._inicio = self._ultimo = (x, y)
        self._copia = self.img.copy()
        self.mover(x, y)

    def mover(self, x: float, y: float) -> None:
        if self._inicio is None:
            return
        if self.herramienta in ("lapiz", "borrador"):
            self._trazo(self._ultimo, (x, y), 255 if self.herramienta == "lapiz" else 0)
            self._ultimo = (x, y)
            return
        self.img = self._copia.copy()  # formas: se ven mientras se arrastra
        x0, x1 = sorted((self._inicio[0], x))
        y0, y1 = sorted((self._inicio[1], y))
        d = PD.Draw(self.img)
        if self.herramienta == "linea":
            self._trazo(self._inicio, (x, y), 255)
        elif self.herramienta == "rect":
            d.rectangle((x0, y0, x1, y1), fill=255)
        elif self.herramienta == "elipse":
            d.ellipse((x0, y0, x1, y1), fill=255)
        else:
            d.polygon([((x0 + x1) / 2, y0), (x1, y1), (x0, y1)], fill=255)

    def soltar(self) -> None:
        self._inicio = self._copia = None

    def _cambiar(self, de: list, a: list) -> None:
        if de:
            a.append(self.img)
            self.img = de.pop()

    def deshacer(self) -> None:
        self._cambiar(self._antes, self._despues)

    def rehacer(self) -> None:
        self._cambiar(self._despues, self._antes)

    def limpiar(self) -> None:
        self._antes.append(self.img)
        self.img = PI.new("L", (self.LADO, self.LADO), 0)

    def vacio(self) -> bool:
        return self.img.getbbox() is None

    def guardar(self, carpeta: str) -> None:
        self.img.save(os.path.join(carpeta, ARCHIVO_DIBUJO))

    def vista(self):
        fondo = PI.new("RGBA", self.img.size, (58, 58, 58, 255))
        d = PD.Draw(fondo)
        for k in range(32, self.LADO, 32):
            d.line([(k, 0), (k, self.LADO)], fill=(70, 70, 70, 255))
            d.line([(0, k), (self.LADO, k)], fill=(70, 70, 70, 255))
        fondo.paste((255, 255, 255, 255), (0, 0), self.img)
        return fondo

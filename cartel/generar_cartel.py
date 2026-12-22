"""Genera el cartel A4 de YTLoader con un QR a la web (logotipo en el centro).

Uso: pip install pillow qrcode && python cartel/generar_cartel.py
"""
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
URL = "https://eltender1227.github.io/YTLoader/"
AZUL, AZUL_OSCURO = (63, 72, 204), (35, 40, 140)
AMARILLO, BLANCO = (255, 242, 0), (255, 255, 255)
W, H = 2480, 3508  # A4 a 300 ppp


def fuente(nombre, talla):
    for ruta in (f"/usr/share/fonts/opentype/inter/{nombre}.otf",
                 "C:/Windows/Fonts/arialbd.ttf"):
        if Path(ruta).exists():
            return ImageFont.truetype(ruta, talla)
    return ImageFont.load_default(talla)


def centrado(d, y, texto, f, color):
    d.text((W // 2, y), texto, font=f, fill=color, anchor="mm")


# Fondo degradado
degradado = Image.linear_gradient("L").resize((W, H))
cartel = Image.composite(Image.new("RGB", (W, H), AZUL_OSCURO),
                         Image.new("RGB", (W, H), AZUL), degradado)
d = ImageDraw.Draw(cartel)
logo = Image.open(RAIZ / "icon.png").convert("RGBA")

# Cabecera
grande = logo.resize((560, 560), Image.LANCZOS)
d.rounded_rectangle((W // 2 - 298, 182, W // 2 + 298, 778), 135, fill=AMARILLO)
cartel.paste(grande, (W // 2 - 280, 200), grande)
centrado(d, 1000, "YTLoader", fuente("InterDisplay-Black", 360), AMARILLO)
centrado(d, 1240, "Descarga música y video", fuente("Inter-Bold", 140), BLANCO)
centrado(d, 1400, "Rápido · Portable · Sin complicaciones",
         fuente("InterDisplay-Medium", 90), BLANCO)

# QR con correccion de errores alta para poder tapar el centro
qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, border=4)
qr.add_data(URL)
qr.make(fit=True)
lado_modulos = qr.modules_count + 8
qr.box_size = 1400 // lado_modulos
m = qr.get_matrix()  # incluye el borde blanco
n, c, e = len(m), qr.box_size, 4  # e: supermuestreo para bordes suaves
p = c * e
img_qr = Image.new("RGB", (n * p, n * p), BLANCO)
dm = ImageDraw.Draw(img_qr)
ojos = [(4, 4), (4, n - 11), (n - 11, 4)]  # (fila, columna) de cada esquina


def negro(f, col):
    en_ojo = any(a <= f < a + 7 and b <= col < b + 7 for a, b in ojos)
    return 0 <= f < n and 0 <= col < n and m[f][col] and not en_ojo


# Modulos redondeados: los vecinos quedan unidos
for f in range(n):
    for col in range(n):
        if not negro(f, col):
            continue
        x, y = col * p, f * p
        dm.ellipse((x, y, x + p - 1, y + p - 1), fill=AZUL_OSCURO)
        if negro(f, col + 1):
            dm.rectangle((x + p // 2, y, x + p + p // 2, y + p - 1), fill=AZUL_OSCURO)
        if negro(f + 1, col):
            dm.rectangle((x, y + p // 2, x + p - 1, y + p + p // 2), fill=AZUL_OSCURO)
        if negro(f, col + 1) and negro(f + 1, col) and negro(f + 1, col + 1):
            dm.rectangle((x + p // 2, y + p // 2, x + p + p // 2, y + p + p // 2),
                         fill=AZUL_OSCURO)

# Esquinas redondeadas
for f, col in ojos:
    x, y = col * p, f * p
    for margen, radio, color in ((0, 2.2, AZUL_OSCURO), (1, 1.4, BLANCO),
                                 (2, 1.0, AZUL_OSCURO)):
        dm.rounded_rectangle((x + margen * p, y + margen * p,
                              x + (7 - margen) * p - 1, y + (7 - margen) * p - 1),
                             int(radio * p), fill=color)
img_qr = img_qr.resize((n * c,) * 2, Image.LANCZOS)
lado = img_qr.width

# Logotipo en el centro, ~22 % del ancho del codigo
util = lado - 8 * qr.box_size
hueco = int(util * 0.25)
centro = lado // 2
dq = ImageDraw.Draw(img_qr)
dq.rounded_rectangle((centro - hueco // 2, centro - hueco // 2,
                      centro + hueco // 2, centro + hueco // 2), 60, fill=BLANCO)
chico = logo.resize((int(util * 0.22),) * 2, Image.LANCZOS)
img_qr.paste(chico, (centro - chico.width // 2,) * 2, chico)

y_qr = 1530
x_qr = (W - lado) // 2
d.rounded_rectangle((x_qr - 50, y_qr - 50, x_qr + lado + 50, y_qr + lado + 50),
                    90, fill=BLANCO)
cartel.paste(img_qr, (x_qr, y_qr))

# Pie
y = y_qr + lado + 150
centrado(d, y, "¡Escanéame y descárgalo!", fuente("InterDisplay-Black", 130), AMARILLO)
centrado(d, y + 150, URL.removeprefix("https://"), fuente("Inter-SemiBold", 80), BLANCO)
centrado(d, H - 100, "Windows 10/11  ·  Linux", fuente("Inter-SemiBold", 75), BLANCO)

salida = RAIZ / "cartel"
cartel.save(salida / "cartel_ytloader.png", dpi=(300, 300))
cartel.save(salida / "cartel_ytloader.pdf", resolution=300)
print("Cartel creado en", salida)

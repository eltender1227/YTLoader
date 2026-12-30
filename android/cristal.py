# -*- coding: utf-8 -*-
"""
Tema «cristal líquido»: vidrio que deja ver el fondo desenfocado y lo dobla cerca del borde, como una lupa.
El efecto se añade al shader de la ventana (uno solo para toda la app: compilar uno por botón sería lento). Lo que no
es vidrio se dibuja igual que siempre. Si el celular no lo admite, queda un vidrio sencillo, sin esa curva.
"""
import logging
import os

from kivy.core.image import Image as CoreImage
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.graphics.context_instructions import BindTexture, ChangeState
from kivy.graphics.shader import Shader
from kivy.metrics import dp

log = logging.getLogger("ytloader")
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paredes")
PAREDES = {"aurora": "Aurora", "atardecer": "Atardecer", "medianoche": "Medianoche", "propia": "Tu foto"}
NADA = [0.0, 0.0, 0.0, 0.0]

SHADER = """$HEADER$
uniform vec4 vidrio;         // ancho, alto, radio y grosor del borde que dobla; ancho 0 = esto no es vidrio
uniform vec4 vidrio_tinte;
uniform vec4 pared_medida;   // de píxel de la ventana a punto del fondo: escala x, y; desplazamiento x, y
uniform vec2 vidrio_luz;     // grosor de la línea de luz, fuerza
uniform sampler2D pared_borrosa;

vec4 cristal(void) {
    vec2 medio = vidrio.xy * .5, p = (tex_coord0 - .5) * vidrio.xy;
    float r = min(vidrio.z, min(medio.x, medio.y));
    vec2 q = abs(p) - medio + r, a = max(q, 0.);
    float l = length(a), hondo = r - l - min(max(q.x, q.y), 0.);   // distancia al borde, hacia dentro
    vec2 n = l > 0. ? a / l : (q.x > q.y ? vec2(1., 0.) : vec2(0., 1.));
    n *= vec2(p.x < 0. ? -1. : 1., p.y < 0. ? -1. : 1.);
    float t = clamp(1. - hondo / vidrio.w, 0., 1.);
    vec2 uv = (gl_FragCoord.xy - n * (1. - sqrt(1. - t * t)) * vidrio.w * 1.6) * pared_medida.xy + pared_medida.zw;
    vec3 c = texture2D(pared_borrosa, clamp(uv, .002, .998)).rgb;
    c = mix(vec3(dot(c, vec3(.299, .587, .114))), c, 1.35);        // colores más vivos
    c = mix(c, vidrio_tinte.rgb, vidrio_tinte.a);
    c += .06 * t * t;
    // luz: fuerte arriba a la izquierda y abajo a la derecha, casi nada en medio
    float d = clamp(.5 + (p.x / vidrio.x - p.y / vidrio.y) * .5, 0., 1.);
    float luz = mix(.95, .16, smoothstep(0., .34, d)) + .55 * smoothstep(.62, 1., d);
    luz *= vidrio_luz.y * (1. - smoothstep(vidrio_luz.x - .5, vidrio_luz.x + .7, hondo));
    return vec4(mix(c, vec3(1.), clamp(luz, 0., 1.)), clamp(hondo + .5, 0., 1.));
}

void main(void) {
    if (vidrio.x > 0.) {
        gl_FragColor = frag_color * cristal();
    } else {
        gl_FragColor = frag_color * texture2D(texture0, tex_coord0);
    }
}
"""

_puesto = None  # None = sin probar; True = el shader funciona; False = no


def preparar() -> bool:
    """Añade el efecto a la ventana la primera vez que se usa el tema."""
    global _puesto
    if _puesto is None:
        try:
            _puesto = bool(Shader(None, SHADER).success)
            if _puesto:
                rc = Window.render_context
                rc.shader.fs = SHADER
                rc["vidrio"], rc["vidrio_tinte"], rc["pared_medida"] = list(NADA), list(NADA), list(NADA)
                rc["vidrio_luz"], rc["pared_borrosa"] = [dp(1.1), 1.0], 1
        except Exception:
            log.exception("Sin efecto de cristal")
            _puesto = False
    return _puesto


def textura(cual: str, capa: str = "", carpeta: str = CARPETA):
    # nocache: la foto propia cambia sin cambiar de nombre
    return CoreImage(os.path.join(carpeta, cual + capa + ".jpg"), nocache=True).texture


class Pared:
    """El fondo de la app, detrás de todo. Se quita con quitar()."""

    def __init__(self, widget, cual, carpeta=CARPETA):
        preparar()
        self.widget = widget
        self.vidrio, self.panel = textura(cual, "_vidrio", carpeta), textura(cual, "_panel", carpeta)
        foto = textura(cual, "", carpeta)
        self.medida = foto.size
        with widget.canvas.before:
            self._color, self._rect = Color(1, 1, 1, 1), Rectangle(texture=foto)
        widget.bind(size=self.colocar)
        self.colocar()

    def colocar(self, *_):
        """Cubre la ventana sin deformarse; al vidrio se le dice dónde quedó."""
        (w, h), (iw, ih) = Window.size, self.medida
        escala = max(w / iw, h / ih)
        ancho, alto = iw * escala, ih * escala
        x, y = (w - ancho) / 2, (h - alto) / 2
        self._rect.pos, self._rect.size = (x, y), (ancho, alto)
        if _puesto:  # las fotos de Kivy van de arriba abajo; la ventana, de abajo arriba
            Window.render_context["pared_medida"] = [1 / ancho, -1 / alto, -x / ancho, 1 + y / alto]

    def quitar(self):
        self.widget.unbind(size=self.colocar)
        self.widget.canvas.before.remove(self._rect)
        self.widget.canvas.before.remove(self._color)


class Vidrio:
    """Placa de vidrio detrás del contenido de un widget. panel=True: más desenfocada, para leer texto encima."""

    def __init__(self, widget, tema, radio=None, panel=False):
        self.widget, self.radio = widget, radio or tema["esquina_sin_filo"]
        self.tinte = [float(c) for c in tema["vidrio_panel" if panel else "vidrio_chismoso"]]
        pared = tema["pared_loca"]
        with widget.canvas.before:
            if _puesto:
                self._estado = ChangeState(vidrio=list(NADA), vidrio_tinte=self.tinte)
                BindTexture(texture=pared.panel if panel else pared.vidrio, index=1)
                Color(1, 1, 1, 1)
                self._rect = Rectangle()
                ChangeState(vidrio=list(NADA))
            else:
                r, g, b, _a = self.tinte
                Color(r, g, b, .94 if panel else .45)
                self._rect = RoundedRectangle(radius=[self.radio])
                Color(1, 1, 1, .35)
                self._borde = Line(width=1)
        widget.placa = self  # Kivy solo guarda referencias débiles: sin esto dejaría de seguir al widget
        widget.bind(pos=self.colocar, size=self.colocar)
        self.colocar()

    def colocar(self, *_):
        (x, y), (w, h) = self.widget.pos, self.widget.size
        if _puesto:
            self._estado.changes = {"vidrio": [float(max(w, 1)), float(max(h, 1)), float(self.radio), float(max(1, min(dp(20), h / 2)))],
                                    "vidrio_tinte": self.tinte}
        else:
            self._borde.rounded_rectangle = (x, y, w, h, min(self.radio, w / 2, h / 2))
        self._rect.pos, self._rect.size = (x, y), (w, h)

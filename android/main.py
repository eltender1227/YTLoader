# -*- coding: utf-8 -*-
"""
YTLoader para Android (Kivy). Solo interfaz: toda la lógica está en ytloader_core (probada sin Kivy).
Sin emojis a propósito: la fuente por defecto de Kivy no los dibuja (saldrían cuadrados).
"""
import io
import logging
import os
import random
import threading
import time

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.image import Image as CoreImage
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.carousel import Carousel
from kivy.uix.checkbox import CheckBox
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

import android_bridge as bridge
import cristal
from ytloader_core import rapido, covers, fondo, companero, halflife, update, letras, lista, logo, mds, models as M
from ytloader_core.controller import ENGINES, Controller
from ytloader_core.engine import DownloadEngine
from ytloader_core.options import FPS_OPTIONS, MUSIC_FORMATS, VIDEO_FORMATS, MUSIC_QUALITIES, VIDEO_QUALITIES
from ytloader_core.subs import MODEL_MB, SUBS_OPTIONS, model_path
from ytloader_core.urls import extract_urls

log = logging.getLogger("ytloader.ui")

UI_STATUS = {M.PENDING: "Pendiente", M.RUNNING: "Descargando", M.DONE: "Completado", M.ERROR: "Error",
             M.PAUSED: "Pausado", M.CANCELLED: "Cancelado"}
BASE = os.path.dirname(os.path.abspath(__file__))
HALF_LIFE_3 = "HALF_LIFE_3:HOPE"  # al abrir se mira en Steam si por fin salió
# Los nombres de los colores los eligió el dueño de la app; así se lee cada uno:
#   fondillo = fondo · tarjetota = tarjeta · letrota = texto · letrita_timida = texto suave · color_presumido = color que
#   resalta · letra_del_presumido = texto sobre él · boton_gordito = botón · ya_quedo = bien · ya_valio = error ·
#   pega_aqui = campo del enlace · esquina_sin_filo = redondeo de las esquinas
# Solo en cristal: vidrio_chismoso = tinte del vidrio · vidrio_panel = el de los diálogos · pared_loca = foto de detrás
THEMES = {
    "dark": dict(fondillo=(.07, .07, .08, 1), tarjetota=(.14, .14, .16, 1), letrota=(.93, .93, .94, 1), letrita_timida=(.62, .64, .68, 1),
                 color_presumido=(.17, .83, .65, 1), letra_del_presumido=(.04, .07, .12, 1), boton_gordito=(.22, .22, .25, 1),
                 ya_quedo=(.31, .76, .48, 1), ya_valio=(.96, .44, .40, 1), pega_aqui=(.18, .18, .20, 1), esquina_sin_filo=dp(14)),
    "light": dict(fondillo=(.94, .94, .95, 1), tarjetota=(1, 1, 1, 1), letrota=(.10, .10, .11, 1), letrita_timida=(.33, .35, .38, 1),
                  color_presumido=(.04, .48, .37, 1), letra_del_presumido=(1, 1, 1, 1), boton_gordito=(.86, .86, .88, 1),
                  ya_quedo=(.10, .50, .22, 1), ya_valio=(.78, .16, .16, 1), pega_aqui=(1, 1, 1, 1), esquina_sin_filo=dp(14)),
    "cristal": dict(fondillo=(.04, .08, .25, 1), tarjetota=(0, 0, 0, 0), letrota=(1, 1, 1, 1), letrita_timida=(1, 1, 1, .88),
                    color_presumido=(.22, .88, .73, 1), letra_del_presumido=(.02, .14, .11, 1), boton_gordito=(1, 1, 1, .16),
                    ya_quedo=(.71, 1, .79, 1), ya_valio=(1, .82, .79, 1), pega_aqui=(0, 0, 0, 0), esquina_sin_filo=dp(24),
                    vidrio_chismoso=(.08, .10, .31, .26), vidrio_panel=(.09, .10, .26, .52)),
}
# Lo que cambia con cada fondo del cristal
WALL_COLORS = {
    "aurora": {},
    "atardecer": dict(fondillo=(.29, .06, .22, 1), vidrio_chismoso=(.31, .05, .20, .30), vidrio_panel=(.31, .08, .23, .54),
                      color_presumido=(1, .82, .36, 1), letra_del_presumido=(.23, .08, 0, 1)),
    "medianoche": dict(fondillo=(.04, .05, .09, 1), vidrio_chismoso=(.08, .10, .18, .26), vidrio_panel=(.08, .09, .16, .54),
                       color_presumido=(.56, .78, 1, 1), letra_del_presumido=(.02, .09, .18, 1)),
    "propia": dict(fondillo=(.05, .05, .06, 1), vidrio_chismoso=(.05, .05, .07, .30), vidrio_panel=(.05, .05, .07, .58),
                   color_presumido=(1, 1, 1, 1), letra_del_presumido=(.06, .06, .08, 1)),
}
WALL_LIMIT = 20_000_000  # bytes de la foto de fondo
THEME_NAMES = {"dark": "oscuro", "light": "claro", "cristal": "cristal"}


class RButton(Button):
    """Botón de esquinas redondeadas (el de Kivy es un rectángulo plano)."""

    def __init__(self, fill, radius=None, **kw):
        kw.setdefault("font_size", dp(15))
        super().__init__(background_normal="", background_down="", background_color=(0, 0, 0, 0), **kw)
        with self.canvas.before:
            self._fill = Color(*fill)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[radius or dp(10)])
        self.bind(pos=self._sync, size=self._sync, state=self._press)

    def paint(self, fill, color):
        self._fill.rgba, self.color = fill, color

    def _sync(self, *_):
        self._rect.pos, self._rect.size = self.pos, self.size

    def _press(self, *_):
        self.opacity = 0.65 if self.state == "down" else 1


def to_texture(img):
    """Imagen de Pillow → textura de Kivy (que cuenta las filas desde abajo)."""
    texture = Texture.create(size=img.size, colorfmt="rgba")
    texture.blit_buffer(img.convert("RGBA").tobytes(), colorfmt="rgba", bufferfmt="ubyte")
    texture.flip_vertical()
    return texture


class LogoButton(ButtonBehavior, Image):
    """Miniatura que se puede pulsar; la elegida lleva un fondo del color del tema."""

    def __init__(self, name, **kw):
        super().__init__(fit_mode="contain", **kw)
        self.name = name
        with self.canvas.before:
            self._fill = Color(0, 0, 0, 0)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        self.bind(pos=self._sync, size=self._sync)

    def mark(self, color):
        self._fill.rgba = color

    def _sync(self, *_):
        self._rect.pos, self._rect.size = self.pos, self.size


class GlassIcon(ButtonBehavior, BoxLayout):
    """Icono dentro de un círculo de vidrio; se pulsa el círculo entero."""


class DrawPad(Image):
    """Lienzo para dibujar con el dedo (la lógica está en logo.Dibujo)."""

    def __init__(self, drawing, **kw):
        super().__init__(fit_mode="contain", **kw)
        self.drawing = drawing
        self.refresh()

    def refresh(self):
        self.texture = to_texture(self.drawing.vista())

    def _point(self, touch):
        side, last = min(self.width, self.height), self.drawing.LADO - 1
        x = (touch.x - self.center_x) / side + .5
        y = .5 - (touch.y - self.center_y) / side
        return min(max(x, 0), 1) * last, min(max(y, 0), 1) * last

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        touch.grab(self)
        self.drawing.pulsar(*self._point(touch))
        self.refresh()
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return False
        self.drawing.mover(*self._point(touch))
        self.refresh()
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        self.drawing.soltar()
        return True


class Bar(Widget):
    """Barra de progreso con los colores del tema."""

    def __init__(self, theme, **kw):
        super().__init__(size_hint_y=None, height=dp(8), **kw)
        self.value = 0
        with self.canvas.before:
            Color(*((0, 0, .12, .3) if "pared_loca" in theme else theme["boton_gordito"]))
            self._back = RoundedRectangle(radius=[dp(4)])
            Color(*((1, 1, 1, 1) if "pared_loca" in theme else theme["color_presumido"]))
            self._front = RoundedRectangle(radius=[dp(4)])
        self.bind(pos=self._sync, size=self._sync)

    def set(self, value):
        self.value = min(max(value or 0, 0), 100)
        self._sync()

    def _sync(self, *_):
        self._back.pos, self._back.size = self.pos, self.size
        self._front.pos, self._front.size = self.pos, (self.width * self.value / 100, self.height)


class Line(Label):
    """Etiqueta de UNA línea que se acorta con «…» si no cabe."""

    def __init__(self, height=22, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("halign", "left")
        kw.setdefault("valign", "middle")
        kw.setdefault("shorten", True)
        kw.setdefault("shorten_from", "right")
        super().__init__(height=dp(height), **kw)
        self.bind(size=lambda *_: setattr(self, "text_size", (self.width, self.height)))


class Wrap(Label):
    """Etiqueta de varias líneas con altura automática (para diálogos)."""

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("halign", "left")
        kw.setdefault("valign", "top")
        super().__init__(**kw)
        self.bind(width=lambda *_: setattr(self, "text_size", (self.width, None)),
                  texture_size=lambda *_: setattr(self, "height", self.texture_size[1] + dp(4)))


class Dot(Widget):
    """Punto que indica en qué página de la bienvenida estás."""

    def __init__(self, **kw):
        super().__init__(size_hint=(None, None), size=(dp(9), dp(9)), pos_hint={"center_y": .5}, **kw)
        with self.canvas.before:
            self._fill = Color(1, 1, 1, 1)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(4.5)])
        self.bind(pos=lambda *_: setattr(self._rect, "pos", self.pos))

    def paint(self, color):
        self._fill.rgba = color


class Robot(Image):
    """YTLBOT o YTLBETTY animado. La app llama a tick() 12 veces por segundo."""

    def __init__(self, who="ytlbot", **kw):
        super().__init__(fit_mode="contain", **kw)
        self.who, self._sheets = who, {}
        self.play("Reposo")

    def play(self, anim, loops=1):
        if anim not in self._sheets:
            self._sheets[anim] = CoreImage(companero.hoja(BASE, self.who, anim)).texture
        self.anim, self.frame, self.loops = anim, 0, loops
        self._show()

    def _show(self):
        sheet = self._sheets[self.anim]
        self.texture = sheet.get_region(*companero.region(self.frame, sheet.height))

    def tick(self):
        self.frame += 1
        if self.frame >= companero.ANIMS[self.anim]:
            self.frame, self.loops = 0, self.loops - 1
            if self.anim != "Reposo" and self.loops <= 0:
                self._sheets.pop(self.anim)  # libera memoria; «Reposo» se queda
                self.play("Reposo")
                return
        self._show()


class PickRobot(ButtonBehavior, Robot):
    """El de la bienvenida, para elegirlo."""


class Companion(Robot):
    """El que vive en la pantalla: tocar = consejo, mantener = menú, arrastrar = moverlo."""

    def __init__(self, app, who):
        super().__init__(who=who, size_hint=(None, None), size=(dp(92), dp(110)))
        self.app, self._hold, self._from = app, None, None

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        touch.grab(self)
        self._from = (touch.x, touch.y, self.x, self.y)
        self._hold = Clock.schedule_once(self._held, 0.6)
        return True

    def _held(self, _dt):
        self._hold = self._from = None
        self.app.show_companion()

    def on_touch_move(self, touch):
        if touch.grab_current is not self or self._from is None:
            return False
        tx, ty, x, y = self._from
        if self._hold is None or abs(touch.x - tx) + abs(touch.y - ty) > dp(10):
            self._cancel_hold()
            self.app.move_companion(x + touch.x - tx, y + touch.y - ty)
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        if self._hold is not None:  # ni se arrastró ni se mantuvo: fue un toque
            self._cancel_hold()
            self.app.say(self.app.tips.otro(), "Saludar")
        self._from = None
        return True

    def _cancel_hold(self):
        if self._hold is not None:
            self._hold.cancel()
            self._hold = None


class Bubble(Wrap):
    """El globo amarillo del compañero. Se cierra al tocarlo."""

    def __init__(self, close, **kw):
        super().__init__(color=(0, 0, 0, 1), font_size=dp(14), padding=(dp(12), dp(10)), size_hint=(None, None), **kw)
        self._close = close
        with self.canvas.before:
            Color(1, 1, .8, 1)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_):
        self._rect.pos, self._rect.size = self.pos, self.size

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        self._close()
        return True


class KindSwitch(BoxLayout):
    """Música | Video en cristal: una sola pieza de vidrio con una cápsula que se desliza hasta lo elegido."""

    def __init__(self, theme, **kw):
        super().__init__(size_hint_y=None, height=dp(48), padding=dp(4), **kw)
        self.right_side = False
        cristal.Vidrio(self, theme)
        with self.canvas.before:
            Color(1, 1, 1, .30)
            self._pill = RoundedRectangle(radius=[dp(20)])
        self.bind(pos=self._sync, size=self._sync)

    def _place(self):
        width = (self.width - dp(8)) / 2
        return (self.x + dp(4) + (width if self.right_side else 0), self.y + dp(4)), (width, self.height - dp(8))

    def _sync(self, *_):
        Animation.cancel_all(self._pill)
        self._pill.pos, self._pill.size = self._place()

    def choose(self, right_side):
        if right_side != self.right_side:
            self.right_side = right_side
            Animation.cancel_all(self._pill)
            Animation(pos=self._place()[0], d=.35, t="out_back").start(self._pill)


class Card(BoxLayout):
    def __init__(self, theme, **kw):
        kw.setdefault("orientation", "vertical")
        kw.setdefault("size_hint_y", None)
        kw.setdefault("padding", dp(10))
        kw.setdefault("spacing", dp(4))
        super().__init__(**kw)
        self.bind(minimum_height=self.setter("height"))
        with self.canvas.before:
            Color(*theme["tarjetota"])
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[theme["esquina_sin_filo"]])
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_):
        self._rect.pos, self._rect.size = self.pos, self.size


PAGINA = 10  # descargas que se dibujan de una vez: con cientos, el celular se pegaba


class JobCard(Card):
    def __init__(self, app, job):
        super().__init__(app.t)
        if "pared_loca" in app.t and job.package is None:  # dentro de un paquete ya hay vidrio
            cristal.Vidrio(self, app.t)
        self.app, self.job = app, job
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        self.check = CheckBox(active=job.include, size_hint_x=None, width=dp(34), color=app.t["letrota" if "pared_loca" in app.t else "color_presumido"])
        self.check.bind(active=lambda _w, v: setattr(job, "include", v))
        row.add_widget(self.check)
        self.title = Line(height=44, color=app.t["letrota"], font_size=dp(15), bold=True)
        row.add_widget(self.title)
        remove = RButton(app.t["boton_gordito"], radius=app.t["esquina_sin_filo"], text="X", size_hint_x=None, width=dp(44), color=app.t["letrota"])
        remove.bind(on_release=lambda *_: app.ctl.remove(job))
        row.add_widget(remove)
        self.add_widget(row)
        self.info = Line(color=app.t["letrita_timida"], font_size=dp(12))
        self.bar = Bar(app.t)
        self.add_widget(self.info)
        self.add_widget(self.bar)
        self.lyrics_btn = app._button("Ver letra", lambda: app.show_lyrics(job), size_hint_y=None, height=dp(36))
        self._lyrics_shown = False
        self.cover_btn = app._button("Ver carátula", lambda: app.show_cover(job), size_hint_y=None, height=dp(36))
        self._cover_shown = False
        self.update()

    def update(self):
        j, t = self.job, self.app.t
        wants = j.status == M.DONE and j.has_lyrics
        if wants != self._lyrics_shown:
            (self.add_widget if wants else self.remove_widget)(self.lyrics_btn)
            self._lyrics_shown = wants
        wants = j.status == M.DONE and j.cover_embedded
        if wants != self._cover_shown:
            (self.add_widget if wants else self.remove_widget)(self.cover_btn)
            self._cover_shown = wants
        name = j.title if j.meta_state == "ok" else ("Leyendo datos…" if j.meta_state == "loading" else "Sin datos: " + j.url)
        self.title.text = name or j.url
        if j.status == M.RUNNING and j.phase:
            info = j.phase
        elif j.status == M.RUNNING and j.converting:
            info = "Convirtiendo a MP3…"
        elif j.status == M.RUNNING and j.live:
            info = f"Grabando {M.hms(j.rec_seconds)} · {M.human_size(j.loaded)}"
        elif j.status == M.RUNNING:
            info = f"{j.progress:.0f}% · {M.human_size(M.job_loaded_bytes(j))} / {M.human_size(M.job_total_bytes(j))}"
            info += f" · {M.human_speed(j.speed)}" + (f" · ETA {M.human_eta(j.eta)}" if j.eta else "")
        elif j.status == M.ERROR:
            info = "Error: " + (j.error or "desconocido")
        else:
            info = f"{UI_STATUS[j.status]} · {self.app.format_name(j)}" + (f" · {M.human_size(M.job_total_bytes(j))}" if M.job_total_bytes(j) else "")
            if j.status == M.DONE and j.cover_embedded:
                info += " · con carátula"
            if j.status == M.DONE and j.has_lyrics:
                info += " · con letra"
            if j.status == M.DONE and j.note:
                info += " · " + j.note
        self.info.text = info
        self.info.color = t["ya_valio"] if j.status == M.ERROR else (t["ya_quedo"] if j.status == M.DONE else t["letrita_timida"])
        self.bar.set(100 if j.status == M.DONE else j.progress)


class PackageCard(Card):
    def __init__(self, app, package):
        super().__init__(app.t)
        if "pared_loca" in app.t:
            cristal.Vidrio(self, app.t)
        self.app, self.package = app, package
        self.head = RButton(app.t["boton_gordito"], radius=app.t["esquina_sin_filo"], text="", size_hint_y=None, height=dp(44), color=app.t["letrota"])
        self.head.bind(on_release=self._toggle)
        self.add_widget(self.head)
        self.info = Line(color=app.t["letrita_timida"], font_size=dp(12))
        self.add_widget(self.info)
        self.children_cards = []
        self.shown, self.more_btn = PAGINA, None
        self.update()

    def show_more(self):
        self.shown += PAGINA
        self.update(force=True)

    def _toggle(self, *_):
        self.package.expanded = not self.package.expanded
        self.shown = PAGINA
        self.update(force=True)

    def update(self, force=False):
        p = self.package
        done = sum(1 for j in p.items if j.status == M.DONE)
        self.head.text = ("v " if p.expanded else "> ") + f"{p.name}  [{len(p.items)}]"
        self.info.text = f"{done}/{len(p.items)} completados · se guarda en Música o Videos / {p.name}"
        visible = p.items[:self.shown] if p.expanded else []
        hidden = len(p.items) - len(visible) if p.expanded else 0
        want = [j.uid for j in visible]
        if force or want != [c.job.uid for c in self.children_cards]:
            for card in self.children_cards:
                self.remove_widget(card)
            self.children_cards = []
            if self.more_btn:
                self.remove_widget(self.more_btn)
                self.more_btn = None
            for job in visible:
                card = JobCard(self.app, job)
                self.children_cards.append(card)
                self.add_widget(card)
            if hidden:
                self.more_btn = self.app._button(f"Ver más ({hidden})", self.show_more, size_hint_y=None, height=dp(44))
                self.add_widget(self.more_btn)
        for card in self.children_cards:
            card.update()


class YTLoaderApp(App):
    title = "YTLoader"
    icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")

    # ------------------------------------------------------------ arranque
    def build(self):
        bridge.use_certifi()
        engine = DownloadEngine(ffmpeg=bridge.find_ffmpeg())
        self.has_mds = mds.available()
        engine.whisper = bridge.find_whisper()
        engine.js = bridge.find_js()
        engine.quick = rapido.datos
        engine.cache_dir = os.path.join(self.user_data_dir, "yt-dlp")
        engine.npu = bridge.find_npu()
        if engine.npu:
            threading.Thread(target=engine.check_npu, daemon=True).start()
        engine.models_dir = os.path.join(self.user_data_dir, "whisper")
        self.ctl = Controller(engine, bridge.default_download_dir(), os.path.join(self.user_data_dir, "settings.json"))
        self.ctl.on_start = self._batch_started
        self.ctl.on_finish = self._batch_finished
        self._saver = self._notifier = None  # hilos: el que copia a la música o los videos y el de la notificación de avance
        bridge.prepare_progress()
        self._background = False
        self._completed = []  # tandas completas aún sin anunciar: se anuncian juntas cuando no queda nada
        self.cards, self._order, self._seen, self._dialogs, self._popup = {}, None, -1, [], None
        self.shown = PAGINA  # cuántas tarjetas sueltas se ven
        self._updating = False
        self.container = FloatLayout()
        self.wall = None  # la foto de detrás, solo en cristal
        self._load_theme()
        self.companion = self.bubble = self._hush = self._sound = None
        self._robots = []  # los que se están moviendo
        self._spot = (1, 0)  # dónde está el compañero: 0-1 de izquierda a derecha y de abajo arriba
        self.tips = companero.Consejos()
        self.container.bind(size=lambda *_: self._place_companion())
        self.welcome = None  # carrusel de bienvenida, mientras está abierto
        self._build_ui()
        Window.bind(on_keyboard=self._on_key, on_request_close=self._on_request_close)
        Clock.schedule_interval(self._tick, 0.4)
        Clock.schedule_interval(lambda _dt: [robot.tick() for robot in self._robots], 1 / companero.FPS)
        if self.ctl.settings["welcome_done"]:
            bridge.request_permissions()
        else:
            self.show_welcome()
        bridge.bind_new_intent(lambda data: Clock.schedule_once(lambda _dt: self.receive(data), 0))
        return self.container

    def tap_logo(self, image, touch):
        """Huevo de pascua: siete toques seguidos al logo."""
        if not image.collide_point(*touch.pos):
            return False
        now = touch.time_start  # cuándo empezó este toque
        self._taps = [t for t in getattr(self, "_taps", []) if now - t < 3] + [now]
        if len(self._taps) >= 7:
            self._taps = []
            self.message("¡Un headcrab!", "Menos mal que traías la palanca.", "HALF_LIFE_3:HOPE")
        return True

    def check_update(self):
        found = update.newer()
        if not found:
            return
        version, url = found
        Clock.schedule_once(lambda _dt: self.dialog("Hay una versión nueva", [
            f"YTLoader {version} ya está disponible (tienes la {update.VERSION}).",
            "La descargo yo y luego te pregunto si la quieres instalar."],
            [("Después", None), ("Descargar", lambda: self.get_update(version, url))]), 0)

    def get_update(self, version, url):
        if not bridge.IS_ANDROID:
            bridge.open_url(url)
            return
        if self._updating:
            return
        self._updating = True
        self.say(f"Descargando YTLoader {version}… El avance está en las notificaciones.")

        def work():
            found = bridge.download_update(url)
            good = bool(found) and update.intacto(found[1], url)
            Clock.schedule_once(lambda _dt: self.update_ready(version, url, found[0] if good else None), 0)

        threading.Thread(target=work, daemon=True).start()

    def update_ready(self, version, url, ident):
        self._updating = False
        if ident is None:
            self.dialog("No se pudo actualizar", ["La descarga falló o el archivo llegó mal."],
                        [("Cerrar", None), ("Abrir en el navegador", lambda: bridge.open_url(url))])
            return

        def install():
            if not bridge.install_update(ident):
                bridge.open_url(url)

        self.dialog(f"YTLoader {version} descargada", [
            "¿Deseas instalar esta app?",
            "Si Android lo pide, permite que YTLoader instale apps."], [("Después", None), ("Instalar", install)])

    def check_half_life(self):
        """Avisa una sola vez, el día que Steam diga que Half-Life 3 ya se puede jugar."""
        if not halflife.salio():
            return

        def tell(_dt):
            self.ctl.settings["hl3_avisado"] = True
            self.ctl.save_settings()
            self.message("HALF_LIFE_3:TRUE", halflife.MENSAJE)

        Clock.schedule_once(tell, 0)

    def on_start(self):
        threading.Thread(target=self.check_update, daemon=True).start()
        if not self.ctl.settings["hl3_avisado"]:
            threading.Thread(target=self.check_half_life, daemon=True).start()
        shared = bridge.get_shared()
        if shared:
            self.receive(shared)
        elif not self.welcome:
            self.say(f"¡Hola! Soy {self.companion_name}. Pega o comparte un enlace y pulsa «Iniciar»: yo te aviso.", "Saludar")

    def receive(self, data):
        """Lo que llega de otra app: enlaces (texto) o una lista .ytl (bytes)."""
        if data and self.welcome:
            self.close_welcome(done=False)  # primero lo compartido; la bienvenida sale la próxima vez
        self.ask_import(data) if isinstance(data, bytes) else self.ask_format(data)

    def on_pause(self):
        self._background = True
        return True  # imprescindible en Android: sin esto la app se destruye al pasar a segundo plano

    def on_resume(self):
        self._background = False
        self._seen = -1

    # ------------------------------------------------------------ bienvenida
    def show_welcome(self, page=0):
        """Carrusel de la primera vez. Se vuelve a ver desde «Más»."""
        t = self.t
        self.welcome = Carousel(direction="right", loop=False)
        self._leave_companion()
        self.folder_text = Wrap(text="", color=t["letrita_timida"], font_size=dp(14), halign="center")
        self._paint_folder()
        folders = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        folders.add_widget(self._button("Para música", self.pick_music_folder))
        folders.add_widget(self._button("Para videos", self.pick_video_folder))
        theme = self.ctl.settings["theme"]
        themes = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        for name, label in THEME_NAMES.items():
            themes.add_widget(self._button(label.capitalize(), lambda n=name: self._welcome_theme(n), primary=name == theme))
        chosen = self.ctl.settings["companion"]
        pair = BoxLayout(size_hint_y=None, height=dp(170), spacing=dp(8))
        names = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        for who, (name, _about) in companero.COMPANEROS.items():
            robot = PickRobot(who=who)
            robot.bind(on_release=lambda _w, w=who: self._welcome_companion(w))
            self._robots.append(robot)
            pair.add_widget(robot)
            names.add_widget(self._button(name, lambda w=who: self._welcome_companion(w), primary=who == chosen))
            if who == chosen:
                robot.play("Saludar")
        for picture, title, text, extra in (
                ("", "Bienvenido a YTLoader", "Guarda música y videos en tu celular para disfrutarlos sin internet.", []),
                (None, "Tu compañero de descarga", companero.COMPANEROS[chosen][1], [names]),
                ("compartir", "Comparte y descarga", "En YouTube u otra app, toca Compartir y elige YTLoader. También puedes pegar el enlace aquí.", []),
                ("musica", "Tus descargas, donde quieras", "Elige las carpetas donde se guardan tus canciones y tus videos.",
                 [self.folder_text, folders]),
                ("tema", "A tu gusto", "Elige el tema. Lo demás está en el engranaje: logo, carátulas y subtítulos.", [themes])):
            slide = BoxLayout(orientation="vertical", padding=(dp(28), 0), spacing=dp(14))
            slide.add_widget(Widget())
            if picture:
                image = Image(source=os.path.join(os.path.dirname(self.icon), f"bienvenida_{picture}.png"), color=t["color_presumido"], mipmap=True)
            elif picture is None:
                image = pair
            elif logo.PI:
                image = Image(texture=to_texture(self.build_logo(self.ctl.settings["logo"], 256)))
            else:
                image = Image(source=self.icon)
            if image is not pair:
                image.fit_mode, image.size_hint_y, image.height = "contain", None, dp(120)
            slide.add_widget(image)
            slide.add_widget(Widget(size_hint_y=None, height=dp(6)))
            slide.add_widget(Wrap(text=title, bold=True, color=t["letrota"], font_size=dp(24), halign="center"))
            slide.add_widget(Wrap(text=text, color=t["letrita_timida"], font_size=dp(16), halign="center"))
            for widget in extra:
                slide.add_widget(widget)
            slide.add_widget(Widget())
            self.welcome.add_widget(slide)

        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        root.add_widget(self.welcome)
        bar = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        self.skip_btn = self._button("Saltar", self.close_welcome, glass=True, size_hint_x=None, width=dp(110))
        self.next_btn = self._button("", self._welcome_next, primary=True, size_hint_x=None, width=dp(110))
        self.dots = [Dot() for _ in self.welcome.slides]
        bar.add_widget(self.skip_btn)
        bar.add_widget(Widget())
        for dot in self.dots:
            bar.add_widget(dot)
        bar.add_widget(Widget())
        bar.add_widget(self.next_btn)
        root.add_widget(bar)
        self.container.clear_widgets()
        self.container.add_widget(root)
        self.welcome.bind(index=lambda *_: self._paint_welcome())
        self.welcome.index = page
        self._paint_welcome()

    def _paint_welcome(self):
        page, last = self.welcome.index or 0, len(self.dots) - 1
        for n, dot in enumerate(self.dots):
            dot.paint(self.t["color_presumido"] if n == page else self.t["boton_gordito"])
        self.next_btn.text = "Empezar" if page == last else "Siguiente"
        self.skip_btn.disabled = page == last
        self.skip_btn.opacity = 0 if page == last else 1

    def _paint_folder(self):
        self.folder_text.text = f"Música: {self._folder_name('music')}\nVideos: {self._folder_name('video')}"

    def _folder_name(self, kind):
        default = bridge.default_music_name() if kind == "music" else bridge.default_video_name()
        return self.ctl.settings[f"{kind}_folder"].get("name") or default

    def _welcome_next(self):
        if self.welcome.index >= len(self.dots) - 1:
            self.close_welcome()
        else:
            self.welcome.load_next()

    def _welcome_theme(self, theme):
        if theme != self.ctl.settings["theme"]:
            page = self.welcome.index
            self.set_theme(theme)
            self.show_welcome(page)

    def _welcome_companion(self, who):
        self.ctl.settings["companion"] = who
        self.ctl.save_settings()
        self.show_welcome(self.welcome.index)

    def close_welcome(self, done=True):
        self.welcome = None
        if done:
            self.ctl.settings["welcome_done"] = True
            self.ctl.save_settings()
        self._build_ui()
        if done:
            self.say(companero.AQUI.format(self.companion_name), "Saludar")
        bridge.request_permissions()

    # ------------------------------------------------------------ compañero (YTLBOT o YTLBETTY)
    @property
    def companion_name(self):
        return companero.COMPANEROS[self.ctl.settings["companion"]][0]

    def _leave_companion(self):
        """Lo saca de la pantalla (y al globo)."""
        self.hush()
        if self.companion:
            self.container.remove_widget(self.companion)
        self.companion, self._robots = None, []

    def _enter_companion(self):
        self._leave_companion()
        on = self.ctl.settings["companion_on"] and not self.welcome
        self.list_box.padding = (0, 0, 0, dp(116) if on else 0)  # que lo último de la lista no quede debajo de él
        if on:
            self.companion = Companion(self, self.ctl.settings["companion"])
            self._robots = [self.companion]
            self.container.add_widget(self.companion)
            self._place_companion()

    def _room(self):
        """(izquierda, abajo, ancho, alto) por donde se puede mover: sin tapar los botones de abajo."""
        left, bottom = dp(8), dp(70)
        return left, bottom, max(1, self.container.width - left * 2 - self.companion.width), \
            max(1, self.container.height - bottom - dp(8) - self.companion.height)

    def _place_companion(self):
        if self.companion:
            left, bottom, width, height = self._room()
            self.companion.pos = (left + self._spot[0] * width, bottom + self._spot[1] * height)
            self._place_bubble()

    def move_companion(self, x, y):
        left, bottom, width, height = self._room()
        self._spot = (min(1, max(0, (x - left) / width)), min(1, max(0, (y - bottom) / height)))
        self._place_companion()

    def _place_bubble(self, *_):
        if self.bubble and self.companion:
            bubble, robot = self.bubble, self.companion
            bubble.width = min(dp(270), self.container.width - dp(16))
            above = robot.top + bubble.height + dp(4) <= self.container.height
            bubble.pos = (max(dp(8), robot.right - bubble.width), robot.top if above else robot.y - bubble.height)

    def say(self, text, anim="Reposo", loops=1):
        """Globo + animación, y la voz si esa frase está grabada."""
        if not self.companion:
            return
        self.hush()
        self.companion.play(anim, loops)
        self.bubble = Bubble(self.hush, text=text)
        self.bubble.bind(height=self._place_bubble)
        self.container.add_widget(self.bubble)
        self._place_bubble()
        self._hush = Clock.schedule_once(lambda _dt: self.hush(), 10)
        path = companero.voz(BASE, self.ctl.settings["companion"], text) if self.ctl.settings["companion_voice"] else None
        if path:
            try:
                from kivy.core.audio import SoundLoader

                self._sound = SoundLoader.load(path)
                if self._sound:
                    self._sound.play()
            except Exception as exc:  # noqa: BLE001 - sin voz, pero el globo sale igual
                self.ctl.log(f"Voz del compañero: {exc}")

    def hush(self):
        if self._hush:
            self._hush.cancel()
        if self._sound:
            self._sound.stop()
            self._sound.unload()
        if self.bubble:
            self.container.remove_widget(self.bubble)
        self._hush = self._sound = self.bubble = None

    def show_companion(self):
        cfg = self.ctl.settings
        other = next(w for w in companero.COMPANEROS if w != cfg["companion"])
        buttons = [("Dame un consejo", lambda: self.say(self.tips.otro(), "Saludar")),
                   ("Bailar", lambda: self.companion.play(random.choice(companero.BAILES), 3))] if self.companion else []
        self.dialog(self.companion_name, [companero.COMPANEROS[cfg["companion"]][1]], buttons + [
            (f"Cambiar a {companero.COMPANEROS[other][0]}", lambda: self._set_companion("companion", other)),
            ("Voz: " + ("sí" if cfg["companion_voice"] else "no"), lambda: self._set_companion("companion_voice", not cfg["companion_voice"])),
            ("Ocultar" if cfg["companion_on"] else "Mostrar", lambda: self._set_companion("companion_on", not cfg["companion_on"])),
            ("Cerrar", None)], vertical=True)

    def _set_companion(self, key, value):
        self.ctl.settings[key] = value
        self.ctl.save_settings()
        if key == "companion_voice":
            self.show_companion()
            return
        self._enter_companion()
        self.say(companero.OTRO if key == "companion" else companero.AQUI.format(self.companion_name), "Saludar")

    # ------------------------------------------------------------ interfaz
    def _glass(self, widget, radius=None, panel=False):
        """Le pone vidrio detrás; en los otros temas no hace nada."""
        if self.wall:
            cristal.Vidrio(widget, self.t, radius, panel)
        return widget

    def _button(self, text, callback, primary=False, glass=False, **kw):
        """glass: pieza suelta sobre el fondo. Los de dentro de una tarjeta o un diálogo son un brillo sobre su vidrio."""
        t = self.t
        glass = glass and self.wall and not primary
        fill = (0, 0, 0, 0) if glass else t["color_presumido"] if primary else t["boton_gordito"]
        b = RButton(fill, radius=dp(22) if self.wall else None, text=text, bold=primary,
                    color=t["letra_del_presumido"] if primary else t["letrota"], **kw)
        if glass:
            self._glass(b, dp(23))
        b.bind(on_release=lambda *_: callback())
        return b

    def _build_ui(self):
        t = self.t
        Window.clearcolor = t["fondillo"]
        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        head = BoxLayout(size_hint_y=None, height=dp(48 if self.wall else 36), spacing=dp(10))
        if logo.PI:
            self.logo_image = Image(texture=to_texture(self.build_logo(self.ctl.settings["logo"], 128)), fit_mode="contain", size_hint_x=None, width=dp(36))
        else:
            self.logo_image = Image(source=self.icon, fit_mode="contain", size_hint_x=None, width=dp(36))
        self.logo_image.bind(on_touch_down=self.tap_logo)
        head.add_widget(self.logo_image)
        head.add_widget(Line(text="YTLoader", font_size=dp(22), bold=True, color=t["letrota" if self.wall else "color_presumido"], height=48 if self.wall else 36))
        gear = LogoButton("Ajustes", source=os.path.join(os.path.dirname(self.icon), "ajustes.png"), mipmap=True,
                          color=t["letrota"], size_hint_x=None, width=dp(48))
        if self.wall:
            icon = Image(source=gear.source, mipmap=True, color=t["letrota"], fit_mode="contain")
            gear = GlassIcon(padding=dp(11), size_hint_x=None, width=dp(48))
            self._glass(gear, dp(24)).add_widget(icon)
        gear.bind(on_release=lambda *_: self.show_settings())
        head.add_widget(gear)
        root.add_widget(head)

        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        self.url = TextInput(multiline=False, hint_text="Pega un enlace", background_normal="", background_active="",
                             padding=(dp(18 if self.wall else 12), dp(13)), font_size=dp(15),
                             background_color=t["pega_aqui"], foreground_color=t["letrota"], hint_text_color=t["letrita_timida"],
                             cursor_color=t["color_presumido"], write_tab=False)
        self._glass(self.url, dp(23))
        self.url.bind(on_text_validate=lambda *_: self.add_from_field())
        row.add_widget(self.url)
        row.add_widget(self._button("Pegar", self.paste, glass=True, size_hint_x=None, width=dp(72)))
        row.add_widget(self._button("Añadir", self.add_from_field, primary=True, size_hint_x=None, width=dp(78)))
        root.add_widget(row)

        mode = KindSwitch(t) if self.wall else BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        self.mode_row = mode
        self.music_btn = self._button("Música", lambda: self.set_kind("music"))
        self.video_btn = self._button("Video", lambda: self.set_kind("video"))
        mode.add_widget(self.music_btn)
        mode.add_widget(self.video_btn)
        self.quality_btn = self._button("", self.cycle_quality, glass=True, size_hint_y=None, height=dp(44))
        root.add_widget(mode)
        root.add_widget(self.quality_btn)
        self._paint_mode()

        self.global_bar = Bar(t)
        self.global_text = Line(text="", color=t["letrita_timida"], font_size=dp(12))
        root.add_widget(self.global_bar)
        root.add_widget(self.global_text)

        scroll = ScrollView()
        self.list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        scroll.add_widget(self.list_box)
        root.add_widget(scroll)

        bar = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        if self.wall:
            bar.height, bar.padding, bar.spacing = dp(58), dp(6), 0
            self._glass(bar, dp(29))
        self.start_btn = self._button("Iniciar", self.start, primary=True)
        bar.add_widget(self.start_btn)
        self.pause_btn = self._button("Pausar", self.pause_or_resume)
        bar.add_widget(self.pause_btn)
        bar.add_widget(self._button("Detener", self.stop_downloads))
        bar.add_widget(self._button("Más", self.show_menu, size_hint_x=None, width=dp(70)))
        if self.wall:  # sobre el vidrio de la barra van solo las letras
            for button in bar.children:
                if button.text != "Iniciar":
                    button.paint((0, 0, 0, 0), t["letrota"])
        root.add_widget(bar)
        self._leave_companion()
        self.container.clear_widgets()
        self.container.add_widget(root)
        self._enter_companion()
        self.cards.clear()
        self._order, self._seen = None, -1

    def _paint_mode(self):
        t = self.t
        kind = self.ctl.settings["kind"]
        for btn, own in ((self.music_btn, "music"), (self.video_btn, "video")):
            if self.wall:
                btn.paint((0, 0, 0, 0), t["letrota"])
                btn.bold = own == kind
            else:
                btn.paint(t["color_presumido"] if own == kind else t["boton_gordito"], t["letra_del_presumido"] if own == kind else t["letrota"])
        if self.wall:
            self.mode_row.choose(kind == "video")
        table = MUSIC_QUALITIES if kind == "music" else VIDEO_QUALITIES
        self.quality_btn.text = "Calidad: " + table[self.ctl.quality_for(kind)]

    # ------------------------------------------------------------ acciones
    def paste(self):
        self.url.text = (Clipboard.paste() or "").strip()
        self.add_from_field()

    def add_from_field(self):
        self.add_links(self.url.text)

    def add_links(self, text):
        added, errors = self.ctl.add_text(text, self.ctl.settings["kind"])
        if added:
            self.url.text = ""
            self.say(f"¡Anotado! {added} enlace(s) en la lista. Cuando quieras, pulsa «Iniciar».")
        if errors and not added:
            self.dialog("No se pudo añadir", errors[:4], [("Aceptar", None)])
        self._seen = -1

    # ------------------------------------------------------------ «Compartir → YTLoader»: ¿MP4 o MP3? ¿qué calidad?
    def audio_name(self):
        return MUSIC_FORMATS[self.ctl.settings["music_format"]] if self.ctl.engine.ffmpeg else "M4A"  # sin ffmpeg no se puede convertir: no se promete MP3

    def format_name(self, job):
        if job.kind == "music":
            name = os.path.splitext(job.files[0])[1][1:].upper() if job.files else (job.fmt.upper() or self.audio_name())
            return name + (f" {MUSIC_QUALITIES[job.quality]}" if self.ctl.engine.ffmpeg and name != "M4A" else "")
        return (job.fmt or "mp4").upper() + " " + (job.got or f"{VIDEO_QUALITIES[job.quality]} hasta {job.fps} fps")

    def ask_format(self, text):
        urls = extract_urls(text or "")
        if not (text or "").strip():
            return
        if not urls:
            self.dialog("No se pudo añadir", ["Lo que compartiste no tiene ningún enlace."], [("Aceptar", None)])
            return
        t, cfg = self.t, self.ctl.settings
        choice = {"kind": cfg["kind"], "music": cfg["music_quality"], "video": cfg["video_quality"],
                  "cover": cfg["music_cover"], "subs": cfg["subs"], "fps": cfg["fps"],
                  "music_format": cfg["music_format"], "video_format": cfg["video_format"]}
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        box.bind(minimum_height=box.setter("height"))
        kinds = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(6))
        options = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        options.bind(minimum_height=options.setter("height"))

        def mark(btn, on):
            btn.paint(t["color_presumido"] if on else t["boton_gordito"], t["letra_del_presumido"] if on else t["letrota"])

        def pick(key, value):
            choice[key] = value
            paint()

        def add_choices(key, items, columns=2):
            for i in range(0, len(items), columns):
                row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
                for value, label in items[i:i + columns]:
                    btn = self._button(label, lambda v=value: pick(key, v))
                    mark(btn, choice[key] == value)
                    row.add_widget(btn)
                options.add_widget(row)

        def hint(text):
            options.add_widget(Wrap(text=text, color=t["letrita_timida"], font_size=dp(13)))

        def add_cover_row():
            options.add_widget(Line(height=26, text="Carátula", color=t["letrota"], font_size=dp(14)))
            add_choices("cover", [(True, "Con carátula"), (False, "Sin carátula")])

        def add_subs_rows():
            options.add_widget(Line(height=26, text="Subtítulos con IA (Whisper)", color=t["letrota"], font_size=dp(14)))
            add_choices("subs", [("", "No"), ("base", "Rápido"), ("small", "Preciso")], columns=3)
            model = choice["subs"]
            if model:
                npu = self.ctl.engine.npu_ready
                need = not model_path(self.ctl.engine.models_dir, model).is_file()
                hint("En el idioma del video. " + ("Usará la NPU del celular." if npu else "Tarda más y gasta batería.") +
                     (f" La primera vez descarga unos {MODEL_MB[model]} MB." if need else ""))

        def paint():
            kind = choice["kind"]
            mark(video, kind == "video")
            mark(music, kind == "music")
            options.clear_widgets()
            if kind == "music" and not self.ctl.engine.ffmpeg:
                options.add_widget(Wrap(text="Se guarda el audio original, sin convertir.", color=t["letrita_timida"], font_size=dp(14)))
                add_cover_row()
                return
            items = list((MUSIC_QUALITIES if kind == "music" else VIDEO_QUALITIES).items())
            add_choices(kind, items, columns=2 if kind == "music" else 4)
            options.add_widget(Line(height=26, text="Formato", color=t["letrota"], font_size=dp(14)))
            add_choices(f"{kind}_format", list((MUSIC_FORMATS if kind == "music" else VIDEO_FORMATS).items()))
            video.text = f"Video {VIDEO_FORMATS[choice['video_format']]}"
            music.text = f"Música {MUSIC_FORMATS[choice['music_format']]}"
            if kind == "music":
                if choice["music_format"] == "m4a":
                    hint("M4A guarda el audio original, sin convertir: la calidad elegida solo vale para MP3.")
                add_cover_row()
                return
            if choice["video"] in ("4320", "2160"):
                hint("Pesa mucho y no todos los celulares lo reproducen.")
            options.add_widget(Line(height=26, text="Fluidez (hasta)", color=t["letrota"], font_size=dp(14)))
            add_choices("fps", list(FPS_OPTIONS.items()), columns=3)
            if choice["fps"] == "120":
                hint("Solo si el video los tiene; YouTube llega a 60.")
            if self.ctl.engine.can_subtitle:
                add_subs_rows()

        video = self._button("Video MP4", lambda: pick("kind", "video"))
        music = self._button(f"Música {self.audio_name()}", lambda: pick("kind", "music"))
        kinds.add_widget(video)
        kinds.add_widget(music)
        box.add_widget(Line(text=urls[0] if len(urls) == 1 else f"{len(urls)} enlaces", color=t["letrita_timida"], font_size=dp(13)))
        box.add_widget(kinds)
        box.add_widget(Line(text="Calidad", color=t["letrota"], font_size=dp(14)))
        box.add_widget(options)
        paint()

        def accept():
            kind = choice["kind"]
            cfg.update(kind=kind, music_quality=choice["music"], video_quality=choice["video"],
                       music_cover=choice["cover"], subs=choice["subs"], fps=choice["fps"],
                       music_format=choice["music_format"], video_format=choice["video_format"])  # se recuerda
            self.ctl.save_settings()
            self._paint_mode()
            added, errors = self.ctl.add_text(text, kind, choice[kind])
            if errors and not added:
                self.dialog("No se pudo añadir", errors[:4], [("Aceptar", None)])
            self._seen = -1

        self.dialog("¿Cómo lo quieres?", [], [("Añadir a la lista", accept), ("Cancelar", None)], vertical=True, extra=box, primary=True)

    def stop_downloads(self):
        if self.ctl.running:
            self.say(companero.CANCELADAS)
        self.ctl.stop()

    def set_kind(self, kind):
        self.ctl.settings["kind"] = kind
        self.ctl.save_settings()
        self._paint_mode()

    def cycle_quality(self):
        kind = self.ctl.settings["kind"]
        key = "music_quality" if kind == "music" else "video_quality"
        keys = list(MUSIC_QUALITIES if kind == "music" else VIDEO_QUALITIES)
        self.ctl.settings[key] = keys[(keys.index(self.ctl.settings[key]) + 1) % len(keys)]
        self.ctl.save_settings()
        self._paint_mode()

    def reading(self) -> bool:
        """¿Queda algún enlace del que aún se estén leyendo los datos?"""
        return any(j.meta_state == "loading" and j.include and j.status != M.DONE for j in list(self.ctl.jobs.values()))

    def start(self):
        if self.reading():
            self.say("Un momento: todavía estoy leyendo los datos del video.")
        elif not self.ctl.start():
            self.dialog("Nada que descargar", ["Añade enlaces o pulsa Reanudar si hay descargas pausadas."], [("Aceptar", None)])
        else:
            self._say_start()

    def _say_start(self):
        self.say(f"¡Allá vamos! Descargando {len(self.ctl.batch)} archivo(s)…", "Saludar")

    def pause_or_resume(self):
        if self.ctl.running:
            reason = self.ctl.pause()
            if reason:
                self.dialog("No se puede pausar", [reason], [("Aceptar", None)])
            else:
                self.say(companero.PAUSA)
        else:
            self.ctl.resume()

    def _load_theme(self):
        cfg = self.ctl.settings
        if self.wall:
            self.wall.quitar()
            self.wall = None
        self.t = THEMES[cfg["theme"]]
        if cfg["theme"] == "cristal":
            wall = cfg["wall"]
            if wall == fondo.NOMBRE and not fondo.listo(self.wall_folder):
                wall = "aurora"  # la foto ya no está
            self.wall = cristal.Pared(self.container, wall, self.wall_folder if wall == fondo.NOMBRE else cristal.CARPETA)
            self.t = dict(self.t, **WALL_COLORS[wall], pared_loca=self.wall)

    def set_theme(self, theme):
        self.ctl.settings["theme"] = theme
        self.ctl.save_settings()
        self._load_theme()
        self._build_ui()

    def toggle_theme(self):
        names = list(THEMES)
        self.set_theme(names[(names.index(self.ctl.settings["theme"]) + 1) % len(names)])
        self.show_settings()  # se reabre para ver el cambio

    def cycle_wall(self):
        names = [n for n in cristal.PAREDES if n != fondo.NOMBRE or fondo.listo(self.wall_folder)]
        current = self.ctl.settings["wall"] if self.ctl.settings["wall"] in names else names[0]
        self.ctl.settings["wall"] = names[(names.index(current) + 1) % len(names)]
        self.set_theme("cristal")
        self.show_settings()

    @property
    def wall_folder(self) -> str:
        return os.path.join(self.user_data_dir, "pared")

    def use_as_wall(self, data) -> bool:
        """Pone una foto (o una carátula) de fondo y pasa al modo cristal."""
        if not data or len(data) > WALL_LIMIT or not fondo.crear(data, self.wall_folder):
            self.message("No se pudo poner", "Elige una imagen más pequeña o de otro tipo (JPG o PNG).")
            return False
        self.ctl.settings["wall"] = fondo.NOMBRE
        self.set_theme("cristal")
        return True

    def pick_wall(self):
        def done(data):
            if data is not None:
                Clock.schedule_once(lambda _dt: self.use_as_wall(data), 0)

        if not bridge.pick_file("image/*", WALL_LIMIT, done):
            self.message("No se pudo abrir", "No se pudo abrir el selector de fotos.")

    def show_cover(self, job):
        data = covers.read_cover(job.files[0]) if job.files else None
        try:
            from PIL import Image as PILImage

            picture = PILImage.open(io.BytesIO(data))
            picture.load()
        except Exception:
            self.message("Sin carátula", "No se pudo leer la carátula de esa canción.")
            return
        view = Image(texture=to_texture(picture), fit_mode="contain", size_hint_y=None,
                     height=min(Window.width * .8, Window.height * .55))
        self.dialog("Carátula", [f"{picture.width} × {picture.height}"],
                    [("Usar de fondo", lambda: self.use_as_wall(data)), ("Cerrar", None)], fixed=view)

    def toggle_cover(self):
        """Vale para lo que se añada a partir de ahora."""
        self.ctl.settings["music_cover"] = not self.ctl.settings["music_cover"]
        self.ctl.save_settings()
        self.show_settings()  # se reabre para ver el cambio

    def show_lyrics(self, job):
        self.dialog(f"Letra ({job.lyrics_source})", letras.readable(job.lyrics_text).splitlines(), [("Cerrar", None), ("Quitar letra", lambda: self.remove_lyrics(job))])

    def remove_lyrics(self, job):
        """Para cuando la letra no es la de la canción: se quita de la canción y de sus copias."""
        if self._saver and self._saver.is_alive():
            self.message("Un momento", "Todavía se están guardando las canciones. Prueba otra vez en unos segundos.")
            return
        try:
            for path in job.files:
                letras.remove(path)
        except Exception:
            log.exception("No se pudo quitar la letra")
            self.message("No se pudo quitar", "La letra sigue en la canción.")
            return
        failed = [uri for path, uri in job.copies if not bridge.replace_copy(uri, path)]
        if job.lyrics_copy:
            bridge.delete_copy(job.lyrics_copy)
        if job.lyrics_file and os.path.isfile(job.lyrics_file):
            os.remove(job.lyrics_file)
        job.has_lyrics, job.lyrics_file, job.lyrics_copy, job.lyrics_text = False, "", "", ""
        self.ctl.touch()
        self.message("Letra quitada", "La copia de tu carpeta no se pudo cambiar." if failed else "La canción quedó sin letra.")

    def toggle_lyrics(self):
        """Vale para lo que se añada a partir de ahora."""
        self.ctl.settings["lyrics"] = not self.ctl.settings["lyrics"]
        self.ctl.save_settings()
        self.show_settings()

    def cycle_fps(self):
        keys = list(FPS_OPTIONS)
        self.ctl.settings["fps"] = keys[(keys.index(self.ctl.settings["fps"]) + 1) % len(keys)]
        self.ctl.save_settings()
        self.show_settings()

    def toggle_engine(self):
        self.ctl.settings["engine"] = "classic" if self.ctl.settings["engine"] == "ytl-mds" else "ytl-mds"
        self.ctl.save_settings()
        self.ctl.log("Motor de descarga: " + ENGINES[self.ctl.settings["engine"]])
        self.show_settings()

    def cycle_subs(self):
        keys = list(SUBS_OPTIONS)
        self.ctl.settings["subs"] = keys[(keys.index(self.ctl.settings["subs"]) + 1) % len(keys)]
        self.ctl.save_settings()
        self.show_settings()

    def show_menu(self):
        """Botón «Más»: acciones sobre la lista."""
        self.dialog("Más", [], [
            ("Listas .ytl: abrir o guardar", self.show_lists),
            ("Limpiar completados", self.ctl.clear_done),
            ("Cancelar y borrar parciales", lambda: self.confirm_discard()),
            ("Ver registro", self.show_log),
            ("Ver la bienvenida", self.show_welcome),
            ("Cerrar", None)], vertical=True)

    def show_settings(self):
        """Engranaje: lo que la app recuerda."""
        cfg = self.ctl.settings
        subs = [("Subtítulos en el video: " + (SUBS_OPTIONS[cfg["subs"]] if cfg["subs"] else "no"),
                 self.cycle_subs)] if self.ctl.engine.can_subtitle else []
        formats = [("Formato de la música: " + MUSIC_FORMATS[cfg["music_format"]], lambda: self.cycle_format("music")),
                   ("Formato de los videos: " + VIDEO_FORMATS[cfg["video_format"]], lambda: self.cycle_format("video"))] if self.ctl.engine.ffmpeg else []
        self.dialog("Ajustes", [], subs + formats + [
            (f"Fluidez del video: hasta {cfg['fps']} fps", self.cycle_fps),
            ("Carpeta de la música: " + self._folder_name("music"), self.show_music_folder),
            ("Carpeta de los videos: " + self._folder_name("video"), self.show_video_folder),
            ("Carátula en la música: " + ("sí" if cfg["music_cover"] else "no"), self.toggle_cover),
            ("Letra de las canciones: " + ("sí" if cfg["lyrics"] else "no"), self.toggle_lyrics),
            ("Tema: " + THEME_NAMES[cfg["theme"]], self.toggle_theme)] + (
            [("Fondo del cristal: " + cristal.PAREDES[cfg["wall"]], self.cycle_wall),
             ("Poner una foto de fondo", self.pick_wall)] if self.wall else []) + (
            [("Logo de la app", self.show_logo)] if logo.PI else []) + (
            [("Motor: " + ENGINES[cfg["engine"]], self.toggle_engine)] if self.has_mds else []) + [
            (f"Compañero: {self.companion_name}" + ("" if cfg["companion_on"] else " (oculto)"), self.show_companion),
            ("Cerrar", None)], vertical=True)

    def cycle_format(self, kind):
        """Vale para lo que se añada a partir de ahora."""
        names = list(MUSIC_FORMATS if kind == "music" else VIDEO_FORMATS)
        key = f"{kind}_format"
        self.ctl.settings[key] = names[(names.index(self.ctl.settings[key]) + 1) % len(names)]
        self.ctl.save_settings()
        self.show_settings()  # se reabre para ver el cambio

    def show_music_folder(self):
        self._show_folder("music")

    def show_video_folder(self):
        self._show_folder("video")

    def pick_music_folder(self):
        self._pick_folder("music")

    def pick_video_folder(self):
        self._pick_folder("video")

    def set_music_folder(self, folder):
        self._set_folder("music", folder)

    def set_video_folder(self, folder):
        self._set_folder("video", folder)

    def _show_folder(self, kind):
        """Dónde se guarda la música o los videos al terminar."""
        chosen = self.ctl.settings[f"{kind}_folder"]
        default = bridge.default_music_name() if kind == "music" else bridge.default_video_name()
        self.dialog("Carpeta de la música" if kind == "music" else "Carpeta de los videos",
                    [f"Ahora se guarda en: {self._folder_name(kind)}", "El cambio vale para lo que descargues desde ahora."],
                    [("Elegir carpeta", lambda: self._pick_folder(kind))] +
                    ([("Volver a " + default, lambda: self._set_folder(kind, {}))] if chosen else []) +
                    [("Cancelar", None)], vertical=True, primary=True)

    def _pick_folder(self, kind):
        def done(folder):
            if folder:
                Clock.schedule_once(lambda _dt: self._set_folder(kind, folder), 0)

        if not bridge.pick_folder(done):
            self.message("No se pudo abrir", "No se pudo abrir el selector de carpetas.")

    def _set_folder(self, kind, folder):
        self.ctl.settings[f"{kind}_folder"] = folder
        self.ctl.save_settings()
        if self.welcome:
            self._paint_folder()  # se ve en la propia página
            return
        if kind == "music":
            self.message("Carpeta de la música", f"Tu música se guardará en: {self._folder_name(kind)}")
        else:
            self.message("Carpeta de los videos", f"Tus videos se guardarán en: {self._folder_name(kind)}")

    # ------------------------------------------------------------ listas .ytl (las mismas del YTLoader de PC)
    def message(self, title, *lines):
        self.dialog(title, list(lines), [("Aceptar", None)])

    def show_lists(self):
        self.dialog("Listas .ytl", ["Sirven para pasar tus enlaces a otro celular o al YTLoader de PC."], [
            ("Abrir una lista", self.open_list), ("Guardar mi lista", self.ask_export), ("Cancelar", None)], vertical=True)

    def open_list(self):
        def done(data):
            if data is not None:
                Clock.schedule_once(lambda _dt: self.ask_import(data), 0)

        if not bridge.pick_file("*/*", bridge.LIST_LIMIT, done):
            self.message("No se pudo abrir", "No se pudo abrir el selector de archivos.")

    def ask_import(self, content):
        try:
            data = lista.leer(content)
        except ValueError as exc:
            self.message("No se pudo abrir la lista", str(exc))
            return
        new = len(self.ctl.new_in_list(data))
        repeated = len(data["elementos"]) - new
        lines = [f"«{data['nombre']}» ({'música' if data['tipo'] == 'music' else 'video'})", f"{new} enlace(s) nuevo(s)"]
        if repeated:
            lines.append(f"{repeated} ya estaban en tu lista")
        if data["omitidos"]:
            lines.append(f"{data['omitidos']} omitido(s): repetidos o de páginas no admitidas")
        if not new:
            self.message("Nada nuevo que añadir", *lines)
            return

        def accept():
            self.ctl.import_list(data)
            self._seen = -1

        self.dialog("¿Añadir esta lista?", lines + ["Abre solo listas de personas de confianza."], [
            ("Añadir a la lista", accept), ("Cancelar", None)],
            vertical=True, primary=True)

    def ask_export(self):
        kind = self.ctl.settings["kind"]
        label = "música" if kind == "music" else "video"
        suggested, jobs = self.ctl.exportable(kind)
        if not jobs:
            self.message("Nada que guardar", f"No tienes enlaces de {label} en la lista.")
            return
        t = self.t
        name = TextInput(text=suggested, multiline=False, size_hint_y=None, height=dp(46), padding=(dp(12), dp(13)), font_size=dp(15),
                         background_normal="", background_active="", background_color=t["pega_aqui"], foreground_color=t["letrota"],
                         cursor_color=t["color_presumido"], write_tab=False)

        def save():
            title = lista.nombre_seguro(name.text, "Mi lista")

            def done(ok):
                Clock.schedule_once(lambda _dt: self.message("Lista guardada", f"{title}.ytl: {len(jobs)} enlace(s)")
                                    if ok else self.message("No se guardó", "No se guardó la lista."), 0)

            if not bridge.save_file(title + ".ytl", self.ctl.export_list(title, jobs), done):
                self.message("No se pudo guardar", "No se pudo abrir el selector de archivos.")

        self.dialog("Guardar mi lista", [f"{len(jobs)} enlace(s) de {label}. Nombre de la lista:"],
                    [("Guardar", save), ("Cancelar", None)], extra=name, primary=True)

    # ------------------------------------------------------------ logo (el mismo sistema que en el PC)
    def build_logo(self, spec, size):
        return logo.construir(logo.normalizar(spec), size, self.user_data_dir)

    def show_logo(self, spec=None):
        t = self.t
        sel = logo.normalizar(spec or self.ctl.settings["logo"])
        target = {"field": "c1"}  # a qué color se aplica la paleta
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        box.bind(minimum_height=box.setter("height"))
        marks, thumbs = [], []

        def refresh(shapes=False):
            preview.texture = to_texture(self.build_logo(sel, 192))
            name.text = sel["nombre"]
            for button, on in marks:
                button.paint(t["color_presumido"] if on() else t["boton_gordito"], t["letra_del_presumido"] if on() else t["letrota"])
            for thumb, item in thumbs:
                thumb.mark(t["color_presumido"] if sel["id"] == item["id"] else (0, 0, 0, 0))
                if shapes:
                    thumb.texture = to_texture(self.build_logo(dict(item, forma=sel["forma"]), 80))

        def template(item):
            sel.update(logo.normalizar(dict(item, forma=sel["forma"])))
            refresh()

        def custom(**changes):
            sel.update(changes, id=logo.PERSONAL, nombre="Personalizado")
            refresh()

        def shape(value):
            sel["forma"] = value
            refresh(shapes=True)

        def aim(field):
            target["field"] = field
            refresh()

        def title(text):
            box.add_widget(Line(height=26, text=text, color=t["letrota"], font_size=dp(14)))

        def choices(items, columns):
            """items: (texto, acción, ¿está elegido?)"""
            for i in range(0, len(items), columns):
                row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
                for text, action, on in items[i:i + columns]:
                    button = self._button(text, action)
                    marks.append((button, on))
                    row.add_widget(button)
                box.add_widget(row)

        def pick_photo():
            def done(data):
                if data is not None:
                    Clock.schedule_once(lambda _dt: use_photo(data), 0)

            if not bridge.pick_file("image/*", logo.MAX_IMAGEN, done):
                name.text = "No se pudo abrir el selector"

        def use_photo(data):
            try:
                logo.guardar_fondo(data, self.user_data_dir)
            except (ValueError, OSError) as exc:
                name.text = str(exc)
                return
            custom(imagen=True)

        def draw():
            self._popup.dismiss()
            self.show_draw(sel)

        top = BoxLayout(size_hint_y=None, height=dp(100), spacing=dp(12))
        preview = Image(fit_mode="contain", size_hint_x=None, width=dp(100))
        name = Wrap(text="", color=t["letrota"], font_size=dp(16), size_hint_y=1, valign="middle")
        top.add_widget(preview)
        top.add_widget(name)
        box.add_widget(top)
        title("Plantillas")
        for i in range(0, len(logo.PLANTILLAS), 5):
            row = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(4))
            for item in logo.PLANTILLAS[i:i + 5]:
                thumb = LogoButton(item["nombre"])
                thumb.bind(on_release=lambda _w, it=item: template(it))
                thumbs.append((thumb, item))
                row.add_widget(thumb)
            box.add_widget(row)
        title("Forma")
        choices([({"redondeado": "Redondeado"}.get(k, v), lambda k=k: shape(k), lambda k=k: sel["forma"] == k)
                 for k, v in logo.FORMAS.items()], 3)
        title("Colores")
        choices([(text, lambda f=f: aim(f), lambda f=f: target["field"] == f)
                 for f, text in (("c1", "Fondo 1"), ("c2", "Fondo 2"), ("simbolo", "Símbolo"))], 3)
        for i in range(0, len(logo.COLORES), 8):
            row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
            for color in logo.COLORES[i:i + 8]:
                swatch = RButton([c / 255 for c in bytes.fromhex(color[1:])] + [1], text="")
                swatch.color_hex = color
                swatch.bind(on_release=lambda _w, c=color: custom(**{target["field"]: c}))
                row.add_widget(swatch)
            box.add_widget(row)
        title("Gorro")
        choices([(v, lambda k=k: custom(gorro=k), lambda k=k: sel["gorro"] == k) for k, v in logo.GORROS.items()], 3)
        title("Foto de fondo")
        choices([("Elegir foto", pick_photo, lambda: sel["imagen"]),
                 ("Sin foto", lambda: custom(imagen=False), lambda: not sel["imagen"])], 2)
        title("Símbolo de en medio")
        has_drawing = logo.cargar_dibujo(self.user_data_dir) is not None
        choices([("YTLoader", lambda: custom(dibujo=False), lambda: not sel["dibujo"])] +
                ([("Mi dibujo", lambda: custom(dibujo=True), lambda: sel["dibujo"])] if has_drawing else []) +
                [("Editar dibujo" if has_drawing else "Dibujar", draw, lambda: False)], 3)
        box.add_widget(Wrap(text="En el menú de apps, Android solo permite las plantillas, y cada celular pone su forma. "
                                 "Un logo personalizado se ve dentro de la app y en el acceso directo.",
                            color=t["letrita_timida"], font_size=dp(13)))
        refresh(shapes=True)
        buttons = [("Aplicar", lambda: self.apply_logo(sel))]
        if bridge.can_pin():
            buttons.append(("Aplicar y crear acceso directo", lambda: self.apply_logo(sel, pin=True)))
        self.dialog("Logo de la app", [], buttons + [("Cancelar", None)], vertical=True, extra=box, primary=True)

    def apply_logo(self, spec, pin=False):
        self.ctl.settings["logo"] = logo.normalizar(spec)
        self.ctl.save_settings()
        self.logo_image.texture = to_texture(self.build_logo(spec, 128))
        if spec["id"] != logo.PERSONAL:
            bridge.set_launcher_icon(spec["id"], [p["id"] for p in logo.PLANTILLAS])
        if pin:
            path = os.path.join(self.user_data_dir, "logo_acceso.png")
            self.build_logo(spec, 256).save(path)
            if not bridge.pin_shortcut(path):
                self.message("No se pudo crear", "Tu celular no dejó crear el acceso directo.")

    def show_draw(self, spec):
        """Editor para dibujar el símbolo. Al guardar o cancelar se vuelve al selector de logo."""
        t = self.t
        drawing = logo.Dibujo(logo.cargar_dibujo(self.user_data_dir))
        box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(260 + 4 * 46), spacing=dp(6))
        pad = DrawPad(drawing, size_hint_y=None, height=dp(260))
        box.add_widget(pad)
        tools = {}

        def paint():
            for key, button in tools.items():
                on = drawing.herramienta == key
                button.paint(t["color_presumido"] if on else t["boton_gordito"], t["letra_del_presumido"] if on else t["letrota"])
            size.text = f"Grosor {drawing.grosor}"
            pad.refresh()

        def tool(key):
            drawing.herramienta = key
            paint()

        def thickness():
            sizes = [8, 18, 30, 46]
            drawing.grosor = sizes[(sizes.index(drawing.grosor) + 1) % len(sizes)]
            paint()

        def run(action):
            action()
            pad.refresh()

        def add_row(buttons):
            row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
            for button in buttons:
                row.add_widget(button)
            box.add_widget(row)

        for key, text in drawing.HERRAMIENTAS.items():
            tools[key] = self._button(text, lambda k=key: tool(k))
        size = self._button("", thickness)
        row = list(tools.values()) + [size]
        add_row(row[:4])
        add_row(row[4:])
        add_row([self._button("Deshacer", lambda: run(drawing.deshacer)), self._button("Rehacer", lambda: run(drawing.rehacer)),
                 self._button("Borrar todo", lambda: run(drawing.limpiar))])
        box.add_widget(Line(text="Lo blanco es el símbolo; luego se pinta del color que elijas.", color=t["letrita_timida"], font_size=dp(12)))
        paint()

        def save():
            if not drawing.vacio():
                drawing.guardar(self.user_data_dir)
                spec.update(id=logo.PERSONAL, nombre="Personalizado", dibujo=True)
            self.show_logo(spec)

        self.dialog("Dibujar símbolo", [], [("Guardar", save), ("Cancelar", lambda: self.show_logo(spec))], fixed=box, primary=True)

    def confirm_discard(self):
        self.dialog("Cancelar y borrar el progreso", ["Se cancelarán las descargas y se borrarán SOLO sus archivos parciales.",
                                                      "No se tocan archivos completos ni ajenos."],
                    [("Continuar", self.ctl.cancel_and_discard), ("Volver", None)])

    @staticmethod
    def gpu_name() -> str:
        """El nombre que da OpenGL (hay que preguntarlo desde el hilo de la interfaz)."""
        try:
            from kivy.graphics.opengl import GL_RENDERER, glGetString

            name = glGetString(GL_RENDERER)
            return (name.decode(errors="replace") if isinstance(name, bytes) else str(name or "")) or "?"
        except Exception:
            return "?"

    def terminal_text(self) -> str:
        """El registro como en una terminal: cada renglón con su «$»."""
        lines = [line for text in list(self.ctl.log_lines) for line in str(text).splitlines()]
        info = bridge.device_info()
        parts = bridge.components(self.user_data_dir)
        head = ["YTLOADER TERMINAL DEBUG", "only for nerds", "", f"root    : {info['root']}", f"version : YTLoader {update.VERSION}",
                f"system  : {info['system']}", f"kernel  : {info['kernel']}", "",
                "components", f"  ram    : {parts['ram']}", f"  cpu    : {parts['cpu']}", f"  gpu    : {self.gpu_name()}",
                f"  storage: {parts['space']}", "",
                # solo es «true» cuando Steam ya dijo que se puede jugar (ver check_half_life)
                f"{HALF_LIFE_3.split(':')[0]}: {'true' if self.ctl.settings['hl3_avisado'] else 'false'}", ""]
        mark = "#" if info["root"] == "sí" else "$"  # como en Linux: «#» es el usuario root
        return "\n".join(head + [f"{mark} {line}" for line in lines] + [f"{mark} "])

    def show_log(self):
        """Registro con aspecto de Termux: negro, letra blanca de ancho fijo y texto que se puede seleccionar."""
        text = self.terminal_text()
        # readonly: no saca el teclado, pero mantener el dedo encima deja seleccionar y copiar
        screen = TextInput(text=text, readonly=True, font_name="data/fonts/RobotoMono-Regular.ttf", font_size=dp(12),
                           background_normal="", background_active="", background_color=(0, 0, 0, 1),
                           foreground_color=(1, 1, 1, 1), cursor_color=(1, 1, 1, 1), size_hint_y=None, height=Window.height * 0.62)

        def release(*_):
            """El menú de copiar y las bolitas de selección van sobre la ventana, no dentro del diálogo: hay que quitarlos."""
            screen.focus = False
            for name in ("cancel_selection", "_hide_cut_copy_paste", "_hide_handles"):
                getattr(screen, name, lambda: None)()

        def copy(data=""):  # «Copiar» del menú que sale al mantener el dedo
            data = data or getattr(screen, "selection_text", "")
            if data:
                Clipboard.copy(data)
            release()

        screen.copy = copy

        def copy_all():
            Clipboard.copy(text)
            release()

        self.dialog("Registro", [], [("Copiar todo", copy_all), ("Cerrar", release)], fixed=screen)
        Clock.schedule_once(lambda _dt: setattr(screen, "cursor", (0, text.count("\n"))), 0.2)  # al final, lo más nuevo

    # ------------------------------------------------------------ cerrar / segundo plano
    def _on_key(self, _window, key, *_args):
        if key == 27:  # botón «atrás» de Android
            if self.welcome and self.welcome.index and self._popup is None:
                self.welcome.load_previous()
                return True
            return self._ask_close()
        return False

    def _on_request_close(self, *_args):
        return self._ask_close()

    def _ask_close(self):
        if not self.ctl.running:
            return False  # nada en curso: se cierra normal
        self.dialog("Hay descargas en curso", [self.global_text.text, "", "¿Qué quieres hacer?"], [
            ("Seguir en segundo plano", lambda: (bridge.move_to_background())),
            ("Cancelar y cerrar", lambda: self._cancel_and_exit(False)),
            ("Cancelar y borrar el progreso", lambda: self._cancel_and_exit(True)),
            ("Volver", None)], vertical=True)
        return True  # bloquea el cierre hasta que el usuario elija

    def _cancel_and_exit(self, discard):
        (self.ctl.cancel_and_discard if discard else self.ctl.stop)()
        self._waiting = 0
        Clock.schedule_interval(self._exit_when_idle, 0.2)

    def _exit_when_idle(self, _dt):
        self._waiting += 1
        if self.ctl.running and self._waiting < 50:  # hasta ~10 s sin bloquear la interfaz
            return True
        self.stop()
        return False

    # ------------------------------------------------------------ diálogos (en cola, de uno en uno)
    def dialog(self, title, lines, buttons, vertical=False, default=None, extra=None, primary=False, fixed=None):
        """extra: contenido que se desplaza. fixed: contenido fijo (un lienzo no puede ir dentro de algo que se desplaza)."""
        self._dialogs.append((title, lines, buttons, vertical, default, extra, primary, fixed))
        self._next_dialog()

    def _next_dialog(self):
        if self._popup is not None or not self._dialogs:
            return
        title, lines, buttons, vertical, default, extra, primary, fixed = self._dialogs.pop(0)
        t = self.t
        body = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView()
        inner = BoxLayout(orientation="vertical", size_hint_y=None, height=0, spacing=dp(4))
        inner.bind(minimum_height=inner.setter("height"))
        for line in lines:
            inner.add_widget(Wrap(text=line, color=t["letrota"], font_size=dp(14)))
        if extra is not None:
            inner.add_widget(extra)
        scroll.add_widget(inner)
        body.add_widget(scroll)
        if fixed is not None:
            body.add_widget(fixed)
        row = BoxLayout(orientation="vertical" if vertical else "horizontal", size_hint_y=None, spacing=dp(6),
                        height=dp(50 * len(buttons) - 6 if vertical else 44))
        state = {"chosen": False}
        popup = Popup(title=title, content=body, size_hint=(0.92, None), auto_dismiss=False, background="",
                      background_color=t["tarjetota"], separator_color=t["color_presumido"], title_color=t["color_presumido"], title_size=dp(18))
        if self.wall:
            popup.background_color, popup.overlay_color = (0, 0, 0, 0), (.02, .03, .12, .4)
            popup.title_color = t["letrota"]
            self._glass(popup.children[0], dp(32), panel=True)  # children[0] = título y contenido, del tamaño del diálogo

        def fit(*_):  # tan alto como su contenido, sin salirse de la pantalla
            popup.height = min(inner.height + row.height + (fixed.height + dp(8) if fixed is not None else 0) + dp(100), Window.height * 0.9)

        inner.bind(height=fit)
        fit()

        def close(callback):
            state["chosen"] = True
            popup.dismiss()
            if callback:
                callback()

        for n, (label, callback) in enumerate(buttons):
            row.add_widget(self._button(label, lambda cb=callback: close(cb), primary=primary and n == 0))
        room = Window.height * 0.9 - dp(110)
        if vertical and row.height > room:  # muchos botones (Ajustes) en una pantalla baja: se deslizan
            row.size_hint_y = None
            holder = ScrollView(size_hint_y=None, height=room)
            holder.add_widget(row)
            body.add_widget(holder)
        else:
            body.add_widget(row)

        def dismissed(*_):
            self._popup = None
            if not state["chosen"] and default:
                default()  # cerrar sin elegir = opción segura (p. ej. conservar el directo)
            Clock.schedule_once(lambda _dt: self._next_dialog(), 0.1)

        popup.bind(on_dismiss=dismissed)
        self._popup = popup
        popup.open()

    # ------------------------------------------------------------ actualización periódica
    def _tick(self, _dt):
        ctl = self.ctl
        pct, text = ctl.global_progress()
        self.global_text.text = text
        self.global_bar.set(pct)
        busy = self.reading()
        self.start_btn.disabled, self.start_btn.opacity = busy, .4 if busy else 1
        self.pause_btn.text = "Reanudar" if (not ctl.running and any(j.status == M.PAUSED for j in ctl.jobs.values())) else "Pausar"
        if ctl.version != self._seen:
            self._seen = ctl.version
            self._refresh_list()
        while ctl.notices:
            self._handle_notice(ctl.notices.popleft())
        if self._completed and not ctl.running:
            self._announce_completed()

    def show_more(self):
        self.shown += PAGINA
        self._refresh_list()

    def _refresh_list(self):
        ctl = self.ctl
        order = [("pkg", p.pid) for p in ctl.packages.values()] + \
                [("job", j.uid) for j in ctl.jobs.values() if j.package is None]
        hidden = max(len(order) - self.shown, 0)
        order = order[:self.shown]
        if (order, hidden) != self._order:
            self.list_box.clear_widgets()
            for kind, ident in order:
                card = self.cards.get((kind, ident))
                if card is None:
                    card = PackageCard(self, ctl.packages[ident]) if kind == "pkg" else JobCard(self, ctl.jobs[ident])
                    self.cards[(kind, ident)] = card
                self.list_box.add_widget(card)
            for key in [k for k in self.cards if k not in order]:
                del self.cards[key]
            if hidden:
                self.list_box.add_widget(self._button(f"Ver más ({hidden})", self.show_more, size_hint_y=None, height=dp(44)))
            self._order = (order, hidden)
        for card in self.cards.values():
            card.update()

    def _handle_notice(self, notice):
        if notice.get("type") != "batch":
            return
        for item in self.ctl.describe_batch(notice):
            if item["type"] == "complete":
                kinds = {j.kind for j in notice["finished"]}
                # La carpeta donde se VE el archivo: la de la app (Android/data) no se puede abrir sin root
                names = [self._folder_name(kind) for kind in sorted(kinds)]
                if names and "la carpeta de la app" not in names:
                    item["folder"] = " y ".join(names)
                self._completed.append(item)
            elif item["type"] == "live":
                job = item["job"]
                lines = [f"Archivo: {os.path.basename(item['files'][0])}", f"Tamaño final: {M.human_size(item['size'], 2)}",
                         "", "¿Quieres conservar este directo?"]
                self.dialog("Grabación del directo completa", lines,
                            [("Sí, conservar", None), ("No, eliminar", lambda j=job: self.ctl.delete_recording(j))],
                            default=None)  # cerrar sin elegir = conservar
            elif item["type"] == "error":
                lines = ["No se pudo completar la descarga:", ""] + [f"- {(j.title or j.url)[:50]}: {j.error}" for j in item["jobs"][:4]]
                self.say(f"No pude con {len(item['jobs'])} descarga(s). Mira qué pasó en el mensaje.")
                self.dialog("Error en la descarga", lines, [("Aceptar", None)])

    def _announce_completed(self):
        """Un solo mensaje cuando ya no queda nada descargando ni en espera."""
        done, self._completed = self._completed, []
        names = [os.path.basename(f) for item in done for f in item["files"]]
        folders = list(dict.fromkeys(item["folder"] for item in done))
        failed = sum(item["failed"] for item in done)
        lines = [f"Archivos ({len(names)}):"] + ["  " + n for n in names[:6]]
        lines += ([f"  ... y {len(names) - 6} más"] if len(names) > 6 else [])
        lines += ["", f"Tamaño final: {M.human_size(sum(item['size'] for item in done), 2)}"]
        lines += [f"Carpeta: {folder}" for folder in folders[:3]]
        if failed:
            lines.append(f"{failed} elemento(s) fallaron.")
        self.say(f"¡Listo! {len(names)} descarga(s) terminadas. ¡A disfrutar!" if not failed else
                 f"Terminé, pero {failed} descarga(s) fallaron.", "Bailar" if not failed else "Reposo", 3)
        self.dialog("Descargas completadas", lines, [("Aceptar", None)])

    def _batch_started(self):
        self._notifier = threading.Thread(target=self._show_progress, daemon=True)  # el anterior se retira solo
        self._notifier.start()

    def _show_progress(self):
        """Notificación de avance. Va en su hilo porque con la app de fondo la interfaz está parada."""
        me = threading.current_thread()
        while self.ctl.running or (self._saver and self._saver.is_alive()):
            button = bridge.show_progress(*self.ctl.notification())
            if button == "pausar":
                self.ctl.pause()
            elif button == "cancelar":
                self.ctl.stop()
            time.sleep(1)
            if self._notifier is not me:
                return  # empezó otra tanda y ya la lleva otro hilo
        if self._notifier is me:
            bridge.hide_progress()

    def _batch_finished(self, notice):
        """Desde el hilo de descarga: con la app de fondo la interfaz está parada, pero esto sí corre."""
        self._saver = threading.Thread(target=self._publish, args=(notice["finished"],), daemon=True)
        self._saver.start()
        done = next((i for i in self.ctl.describe_batch(notice) if i["type"] == "complete"), None)
        if done and self._background:
            text = f"{len(done['files'])} archivo(s) listos"
            text += f", {done['failed']} con error" if done["failed"] else ""
            bridge.notify("Descargas completadas", text)
        elif notice.get("paused") and self._background:
            bridge.notify("Descarga en pausa", "Abre YTLoader para reanudarla.")

    def _publish(self, jobs):
        folders = {kind: self.ctl.settings[f"{kind}_folder"] for kind in ("music", "video")}
        failed = {"music": 0, "video": 0}
        hidden = 0
        for job in jobs:
            folder = folders.get(job.kind)
            for path in job.files:
                if folder:
                    copy = bridge.copy_to_folder(path, folder["uri"])
                    if copy:
                        job.copies.append((path, copy))
                        continue
                    failed[job.kind] += 1  # la carpeta ya no está, sin espacio…: al menos queda donde siempre
                copy = bridge.publish_to_media_store(path, job.kind)
                if copy:
                    job.copies.append((path, copy))
                elif bridge.needs_public_copy() and not folder:
                    hidden += 1
            if job.lyrics_file and folder:  # Android no admite .lrc en Música/YTLoader: solo en una carpeta elegida
                job.lyrics_copy = bridge.copy_to_folder(job.lyrics_file, folder["uri"])
        if hidden:
            Clock.schedule_once(lambda _dt: self.message(
                "No se pudo copiar a tu carpeta", f"{hidden} archivo(s) se quedaron dentro de la app y no se ven sin root.",
                "Elige una carpeta en Ajustes y descárgalos otra vez."), 0)
        for kind, count in failed.items():
            if count:
                default = bridge.default_music_name() if kind == "music" else bridge.default_video_name()
                lines = (f"{count} archivo(s) no se pudieron guardar en {folders[kind]['name']}. Están en {default}.",
                         "Elige la carpeta otra vez en Ajustes.")
                Clock.schedule_once(lambda _dt, lines=lines: self.message("No se pudo usar tu carpeta", *lines), 0)


if __name__ == "__main__":
    YTLoaderApp().run()

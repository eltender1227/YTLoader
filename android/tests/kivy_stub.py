"""Kivy FALSO: permite ejecutar la lógica de main.py sin pantalla (NO prueba el dibujado)."""
import sys, types

class _Ctx:
    def __enter__(self): return self
    def remove(self, item): pass
    def __exit__(self, *a): return False
class _Canvas:
    before = _Ctx()
    def __init__(self): pass
class W:
    def __init__(self, **kw):
        self.children = []; self._b = {}; self.canvas = _Canvas()
        self.width, self.height, self.size, self.pos, self.texture_size, self.minimum_height = 100, 20, (100, 20), (0, 0), (10, 10), 0
        self.x = self.y = self.top = self.right = 0; self.text = ""; self.state = "normal"; self.value = 0; self.active = False
        for k, v in kw.items(): setattr(self, k, v)
    def add_widget(self, w): self.children.append(w)
    def remove_widget(self, w): self.children.remove(w)
    def clear_widgets(self): self.children.clear()
    def bind(self, **kw):
        for k, v in kw.items(): self._b.setdefault(k, []).append(v)
    def unbind(self, **kw):
        for k, v in kw.items(): self._b[k].remove(v)
    def setter(self, name): return lambda *a: setattr(self, name, a[-1])
    def fire(self, ev, *a):
        for cb in list(self._b.get(ev, [])): cb(self, *a)
    def walk(self):
        yield self
        for c in self.children:
            if hasattr(c, "walk"): yield from c.walk()
            else: yield c
class Carousel(W):
    index = 0
    slides = property(lambda self: self.children)
    def _go(self, n): self.index = n; self.fire("index", n)
    def load_next(self): self._go(self.index + 1)
    def load_previous(self): self._go(self.index - 1)
class Popup(W):
    opened = []
    def __init__(self, **kw): super().__init__(**kw); self.children = [W()]
    def open(self): Popup.opened.append(self)
    def dismiss(self): self.fire("on_dismiss")
class _Clock:
    def __init__(self): self.intervals = []; self.once = []
    def schedule_interval(self, fn, dt): self.intervals.append(fn); return fn
    def schedule_once(self, fn, dt=0):
        self.once.append(fn); return types.SimpleNamespace(cancel=lambda: self.once.remove(fn) if fn in self.once else None)
class _Window(W):
    clearcolor = None
class App:
    user_data_dir = "/tmp"
    def stop(self): self.stopped = True
    def run(self): pass

def install():
    mods = {n: types.ModuleType(n) for n in (
        "kivy", "kivy.app", "kivy.clock", "kivy.core", "kivy.core.clipboard", "kivy.core.window", "kivy.graphics", "kivy.graphics.texture", "kivy.graphics.context_instructions", "kivy.graphics.shader", "kivy.animation", "kivy.metrics", "kivy.uix.behaviors", "kivy.uix.image", "kivy.uix.floatlayout", "kivy.core.image",
        "kivy.uix", "kivy.uix.boxlayout", "kivy.uix.button", "kivy.uix.carousel", "kivy.uix.checkbox", "kivy.uix.label", "kivy.uix.popup",
        "kivy.uix.scrollview", "kivy.uix.textinput", "kivy.uix.widget")}
    mods["kivy.app"].App = App
    clock = _Clock(); mods["kivy.clock"].Clock = clock
    mods["kivy.core.clipboard"].Clipboard = types.SimpleNamespace(paste=lambda: "https://youtu.be/dQw4w9WgXcQ")
    window = _Window(); mods["kivy.core.window"].Window = window
    mods["kivy.graphics"].Rectangle = mods["kivy.graphics"].Line = mods["kivy.graphics.context_instructions"].BindTexture = lambda **kw: types.SimpleNamespace(**kw)
    mods["kivy.graphics.context_instructions"].ChangeState = lambda **kw: types.SimpleNamespace(changes=kw)
    mods["kivy.graphics.shader"].Shader = lambda vs, fs: types.SimpleNamespace(success=1)
    window.render_context = type("RC", (dict,), {"shader": types.SimpleNamespace()})()
    mods["kivy.animation"].Animation = type("Animation", (), {"__init__": lambda self, **kw: None, "start": lambda self, w: None, "cancel_all": staticmethod(lambda w: None)})
    mods["kivy.graphics"].Color = lambda *a: types.SimpleNamespace(rgba=a)
    mods["kivy.graphics"].RoundedRectangle = lambda **kw: types.SimpleNamespace(**kw)
    mods["kivy.graphics.texture"].Texture = types.SimpleNamespace(create=lambda size, colorfmt: types.SimpleNamespace(
        size=size, blit_buffer=lambda *a, **k: None, flip_vertical=lambda: None))
    mods["kivy.uix.behaviors"].ButtonBehavior = type("ButtonBehavior", (), {})
    mods["kivy.metrics"].dp = lambda v: v
    for mod, cls in (("boxlayout", "BoxLayout"), ("button", "Button"), ("checkbox", "CheckBox"), ("label", "Label"), ("image", "Image"), ("floatlayout", "FloatLayout"),
                     ("popup", "Popup"), ("scrollview", "ScrollView"),
                     ("textinput", "TextInput"), ("widget", "Widget")):
        setattr(mods[f"kivy.uix.{mod}"], cls, Popup if cls == "Popup" else W)
    mods["kivy.core.image"].Image = lambda path, **kw: types.SimpleNamespace(texture=types.SimpleNamespace(
        path=open(path, "rb").name, height=720, size=(720, 1560), get_region=lambda *a: a))
    mods["kivy.uix.carousel"].Carousel = Carousel
    sys.modules.update(mods)
    return clock, window

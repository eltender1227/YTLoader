"""Cola de descargas con límite de simultáneas según el perfil, pausa y cancelación."""
import itertools
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from .control import ControlTarea
from .descargadores import Cancelada
from .eventos import Evento, EstadoDescarga
from .perfiles import PERFILES


@dataclass
class Tarea:
    id: int
    url: str
    modo: str = "musica"
    formato: Optional[str] = None
    calidad: str = "mejor"
    album: Optional[str] = None
    numero_pista: Optional[int] = None
    subtitulos: tuple = ()
    titulo: Optional[str] = None
    estado: EstadoDescarga = EstadoDescarga.EN_ESPERA
    ruta: Optional[str] = None
    error: Optional[str] = None
    control: ControlTarea = field(default_factory=ControlTarea)


def _bateria_baja():
    try:
        import psutil
        b = psutil.sensors_battery()
        return bool(b and not b.power_plugged and b.percent < 20)
    except Exception:
        return False


class ColaDescargas:
    ESPERA_BATERIA = 30.0     # segundos entre comprobaciones de batería con el perfil "ahorro"

    def __init__(self, motor, perfil="equilibrado", al_evento: Optional[Callable[[Evento], None]] = None):
        self._revision_bateria = None
        self.motor = motor
        self.al_evento_usuario = al_evento or (lambda e: None)
        motor.al_evento = self._recibir
        self._ids = itertools.count(1)
        self._tareas = {}
        self._pendientes = deque()
        self._activas = set()
        self._candado = threading.RLock()
        self._inactiva = threading.Condition(self._candado)
        self.cambiar_perfil(perfil)

    # --------------------------------------------------------------- perfil
    def cambiar_perfil(self, nombre):
        with self._candado:
            self.perfil = PERFILES[nombre]
            self.motor.perfil = self.perfil          # afecta a las descargas que empiecen después
        self._despachar()

    # -------------------------------------------------------------- eventos
    def _recibir(self, ev: Evento):
        t = self._tareas.get(ev.id_tarea)
        if t:
            t.estado = ev.estado
            if ev.titulo:
                t.titulo = ev.titulo
            if ev.estado is EstadoDescarga.ERROR and ev.mensaje:
                t.error = ev.mensaje
        self.al_evento_usuario(ev)

    # ------------------------------------------------------------ operaciones
    def agregar(self, url, modo="musica", formato=None, calidad="mejor", album=None,
                numero_pista=None, subtitulos=(), titulo=None) -> Tarea:
        t = Tarea(next(self._ids), url, modo, formato, calidad, album, numero_pista,
                  tuple(subtitulos), titulo)
        with self._candado:
            self._tareas[t.id] = t
            self._pendientes.append(t)
        self.al_evento_usuario(Evento(EstadoDescarga.EN_ESPERA, url, id_tarea=t.id, titulo=titulo))
        self._despachar()
        return t

    def agregar_enlace(self, url, **opciones) -> List[Tarea]:
        """Resuelve el enlace (expande playlists) y encola cada pista. Llamar desde un hilo si hay UI."""
        pistas = self.motor.resolver(url)
        return [self.agregar(p["url"], album=p.get("album"), numero_pista=p.get("numero_pista"),
                             titulo=p.get("titulo"), **opciones) for p in pistas]

    def cancelar(self, id_tarea):
        with self._candado:
            t = self._tareas.get(id_tarea)
            if not t:
                return
            if t in self._pendientes:
                self._pendientes.remove(t)
                t.estado = EstadoDescarga.CANCELADO
                self.al_evento_usuario(Evento(EstadoDescarga.CANCELADO, t.url, id_tarea=t.id))
                self._inactiva.notify_all()
                return
        t.control.cancelar()

    def pausar(self, id_tarea):
        t = self._tareas.get(id_tarea)
        if t:
            t.control.pausar()

    def reanudar(self, id_tarea):
        t = self._tareas.get(id_tarea)
        if t:
            t.control.reanudar()

    def mover(self, id_tarea, posicion):
        with self._candado:
            t = self._tareas.get(id_tarea)
            if t in self._pendientes:
                self._pendientes.remove(t)
                self._pendientes.insert(max(0, min(posicion, len(self._pendientes))), t)

    def tareas(self):
        return list(self._tareas.values())

    def esperar_todas(self, tiempo=None):
        with self._inactiva:
            return self._inactiva.wait_for(lambda: not self._pendientes and not self._activas, tiempo)

    # ---------------------------------------------------------------- hilos
    def _despachar(self):
        with self._candado:
            while self._pendientes and len(self._activas) < self.perfil.simultaneas:
                if self.perfil.pausar_con_bateria_baja and _bateria_baja():
                    # Sin esto la cola se quedaba parada para siempre aunque se enchufara el cargador
                    if self._revision_bateria is None:
                        self._revision_bateria = threading.Timer(self.ESPERA_BATERIA, self._revisar_bateria)
                        self._revision_bateria.daemon = True
                        self._revision_bateria.start()
                    break
                t = self._pendientes.popleft()
                self._activas.add(t.id)
                threading.Thread(target=self._ejecutar, args=(t,), daemon=True,
                                 name=f"ytl-mds-{t.id}").start()

    def _revisar_bateria(self):
        with self._candado:
            self._revision_bateria = None
        self._despachar()

    def _ejecutar(self, t: Tarea):
        try:
            t.ruta = self.motor.descargar(
                t.url, modo=t.modo, formato=t.formato, calidad=t.calidad, id_tarea=t.id,
                control=t.control, album=t.album, numero_pista=t.numero_pista, subtitulos=t.subtitulos)
        except Cancelada:
            t.estado = EstadoDescarga.CANCELADO
        except Exception as exc:
            t.error = t.error or str(exc)
            if t.estado is not EstadoDescarga.BLOQUEADO:
                t.estado = EstadoDescarga.ERROR
        finally:
            with self._candado:
                self._activas.discard(t.id)
                self._inactiva.notify_all()
            self._despachar()

"""Control de una tarea: cancelar, pausar y reanudar (compartido por todos los descargadores)."""
import threading


class ControlTarea:
    def __init__(self):
        self._cancelado = threading.Event()
        self._en_marcha = threading.Event()
        self._en_marcha.set()
        self._descargadores = []
        self._candado = threading.Lock()

    @property
    def cancelado(self):
        return self._cancelado.is_set()

    @property
    def pausada(self):
        return not self._en_marcha.is_set()

    def vincular(self, descargador):
        """Registra un descargador propio para que cancelar/pausar le lleguen."""
        with self._candado:
            self._descargadores.append(descargador)
            if self.cancelado:
                descargador.cancelar()
            elif self.pausada:
                descargador.pausar()

    def desvincular(self, descargador):
        with self._candado:
            if descargador in self._descargadores:
                self._descargadores.remove(descargador)

    def cancelar(self):
        self._cancelado.set()
        self._en_marcha.set()
        with self._candado:
            for d in self._descargadores:
                d.cancelar()

    def pausar(self):
        self._en_marcha.clear()
        with self._candado:
            for d in self._descargadores:
                d.pausar()

    def reanudar(self):
        self._en_marcha.set()
        with self._candado:
            for d in self._descargadores:
                d.reanudar()

    def esperar_si_pausada(self):
        """Bloquea mientras esté pausada. Devuelve False si se canceló."""
        self._en_marcha.wait()
        return not self.cancelado

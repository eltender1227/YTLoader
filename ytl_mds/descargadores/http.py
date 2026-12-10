"""Descargador HTTP propio: rangos en paralelo (workers), reintentos y reanudación.

Si el servidor no acepta rangos, descarga en un solo hilo (también reanudable).
El estado de las partes ya completadas se guarda en <destino>.part.json.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Callable, Optional

from ..eventos import Evento, EstadoDescarga


class Cancelada(Exception):
    """La descarga fue cancelada por el usuario."""


@dataclass
class OpcionesHTTP:
    workers: int = 4
    tamaño_parte: int = 4 * 1024 * 1024
    reintentos: int = 5
    espera_reintento: float = 2.0
    tamaño_bloque: int = 256 * 1024
    timeout: float = 15.0
    cabeceras: dict = field(default_factory=lambda: {"User-Agent": "YTLoader/ytl-mds"})


class DescargadorHTTP:
    AVISO_BYTES = 512 * 1024

    def __init__(self, opciones: Optional[OpcionesHTTP] = None,
                 al_evento: Optional[Callable[[Evento], None]] = None,
                 id_tarea: Optional[int] = None):
        self.opciones = opciones or OpcionesHTTP()
        self.al_evento = al_evento or (lambda e: None)
        self.id_tarea = id_tarea
        self._cancelado = threading.Event()
        self._abortar = threading.Event()    # un worker falló: detener al resto
        self._reanudar = threading.Event()
        self._reanudar.set()                 # set = en marcha, clear = pausada
        self._candado = threading.Lock()
        self._descargado = 0
        self._total: Optional[int] = None
        self._t0 = 0.0
        self._base = 0
        self._ultimo_aviso = 0.0

    # ------------------------------------------------------------- control
    def cancelar(self):
        self._cancelado.set()
        self._reanudar.set()                 # despierta hilos pausados

    def pausar(self):
        self._reanudar.clear()

    def reanudar(self):
        self._reanudar.set()

    def _comprobar(self):
        if self._cancelado.is_set():
            raise Cancelada()
        if self._abortar.is_set():
            raise RuntimeError("Descarga abortada por un error en otra parte")
        if not self._reanudar.is_set():
            self._emitir(EstadoDescarga.PAUSADA)
            self._reanudar.wait()
            if self._cancelado.is_set():
                raise Cancelada()

    # ------------------------------------------------------------- eventos
    def _emitir(self, estado, **kw):
        self.al_evento(Evento(estado, self._url, id_tarea=self.id_tarea, **kw))

    def _progreso(self, forzar=False):
        ahora = time.monotonic()
        if not forzar and ahora - self._ultimo_aviso < 0.25:
            return
        self._ultimo_aviso = ahora
        dt = max(ahora - self._t0, 1e-6)
        vel = (self._descargado - self._base) / dt
        eta = (self._total - self._descargado) / vel if self._total and vel > 0 else None
        self._emitir(EstadoDescarga.DESCARGANDO, descargado=self._descargado,
                     total=self._total, velocidad=vel, eta=eta)

    # ------------------------------------------------------------ servidor
    def _sonda(self, url):
        """Devuelve (tamaño total o None, acepta_rangos)."""
        for metodo in ("HEAD", "GET"):
            try:
                cab = dict(self.opciones.cabeceras)
                if metodo == "GET":
                    cab["Range"] = "bytes=0-0"
                req = urllib.request.Request(url, headers=cab, method=metodo)
                with urllib.request.urlopen(req, timeout=self.opciones.timeout) as r:
                    rango = r.headers.get("Content-Range")
                    if rango and "/" in rango and r.status == 206:
                        total = rango.rsplit("/", 1)[1]
                        return (int(total) if total.isdigit() else None), True
                    largo = r.headers.get("Content-Length")
                    acepta = "bytes" in (r.headers.get("Accept-Ranges") or "").lower()
                    if metodo == "HEAD" and largo:
                        return int(largo), acepta
                    if metodo == "GET":
                        return (int(largo) if largo and r.status == 200 else None), False
            except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError):
                continue
        return None, False

    # ------------------------------------------------------------- publico
    def descargar(self, url: str, destino: str) -> str:
        self._url = url
        os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
        parcial = destino + ".part"
        total, acepta = self._sonda(url)
        self._total = total
        self._t0 = time.monotonic()
        paralelo = bool(acepta and total and total > 2 * self.opciones.tamaño_parte
                        and self.opciones.workers > 1)
        try:
            if paralelo:
                self._descarga_paralela(url, parcial, total)
            else:
                self._descarga_simple(url, parcial)
        except Cancelada:
            self._emitir(EstadoDescarga.CANCELADO)
            raise
        if self._total is not None and os.path.getsize(parcial) != self._total:
            raise IOError(f"Tamaño incorrecto: {os.path.getsize(parcial)} de {self._total} bytes")
        os.replace(parcial, destino)
        if os.path.exists(parcial + ".json"):
            os.remove(parcial + ".json")
        self._progreso(forzar=True)
        return destino

    # --------------------------------------------------------- un solo hilo
    def _descarga_simple(self, url, parcial):
        for intento in range(1, self.opciones.reintentos + 1):
            try:
                self._comprobar()
                inicio = os.path.getsize(parcial) if os.path.exists(parcial) else 0
                cab = dict(self.opciones.cabeceras)
                if inicio:
                    cab["Range"] = f"bytes={inicio}-"
                req = urllib.request.Request(url, headers=cab)
                with urllib.request.urlopen(req, timeout=self.opciones.timeout) as r:
                    if inicio and r.status != 206:
                        inicio = 0                       # el servidor no reanuda
                    if self._total is None:
                        largo = r.headers.get("Content-Length")
                        self._total = int(largo) + inicio if largo else None
                    self._descargado = self._base = inicio
                    self._t0 = time.monotonic()
                    buf = bytearray(self.opciones.tamaño_bloque)
                    vista = memoryview(buf)
                    with open(parcial, "ab" if inicio else "wb") as f:
                        while True:
                            self._comprobar()
                            n = r.readinto(buf)
                            if not n:
                                break
                            f.write(vista[:n])
                            self._descargado += n
                            self._progreso()
                return
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                self._reintento(intento, exc)

    # ------------------------------------------------------------ paralelo
    def _descarga_paralela(self, url, parcial, total):
        t = self.opciones.tamaño_parte
        partes = [(i, i * t, min((i + 1) * t, total) - 1) for i in range((total + t - 1) // t)]
        estado_ruta = parcial + ".json"
        hechas = set()
        if os.path.exists(parcial) and os.path.exists(estado_ruta):
            try:
                with open(estado_ruta, encoding="utf-8") as f:
                    datos = json.load(f)
                if datos.get("total") == total and datos.get("tamaño_parte") == t:
                    hechas = set(datos.get("hechas", []))
            except (OSError, ValueError):
                hechas = set()
        if not hechas or not os.path.exists(parcial):
            hechas = set()
            with open(parcial, "wb") as f:
                f.truncate(total)                          # archivo prerreservado
        self._descargado = self._base = sum(
            (fin - ini + 1) for i, ini, fin in partes if i in hechas)

        def guardar_estado():
            with open(estado_ruta, "w", encoding="utf-8") as f:
                json.dump({"total": total, "tamaño_parte": t, "hechas": sorted(hechas)}, f)

        def trabajar(parte):
            i, ini, fin = parte
            for intento in range(1, self.opciones.reintentos + 1):
                contado = 0
                try:
                    self._comprobar()
                    cab = dict(self.opciones.cabeceras)
                    cab["Range"] = f"bytes={ini}-{fin}"
                    req = urllib.request.Request(url, headers=cab)
                    with urllib.request.urlopen(req, timeout=self.opciones.timeout) as r:
                        if r.status != 206:
                            raise IOError("El servidor dejó de aceptar rangos")
                        pos = ini
                        buf = bytearray(self.opciones.tamaño_bloque)   # un único búfer reutilizado
                        vista = memoryview(buf)
                        sin_avisar = 0
                        with open(parcial, "r+b") as f:
                            f.seek(ini)
                            while pos <= fin:
                                self._comprobar()
                                n = r.readinto(vista[:min(len(buf), fin - pos + 1)])
                                if not n:
                                    raise IOError("Parte incompleta")
                                f.write(vista[:n])
                                pos += n
                                sin_avisar += n
                                # el candado y el aviso de progreso solo cada ~512 KB, no en cada bloque
                                if sin_avisar >= self.AVISO_BYTES or pos > fin:
                                    with self._candado:
                                        self._descargado += sin_avisar
                                        self._progreso()
                                    contado += sin_avisar
                                    sin_avisar = 0
                    with self._candado:
                        hechas.add(i)
                        guardar_estado()
                    return
                except (urllib.error.URLError, TimeoutError, ConnectionError, IOError) as exc:
                    with self._candado:
                        self._descargado -= contado
                    self._reintento(intento, exc, parte=i)

        pendientes = [p for p in partes if p[0] not in hechas]
        with ThreadPoolExecutor(max_workers=self.opciones.workers) as pool:
            futuros = [pool.submit(trabajar, p) for p in pendientes]
            try:
                for fut in as_completed(futuros):
                    fut.result()
            except BaseException:
                self._abortar.set()                         # detiene al resto
                raise

    def _reintento(self, intento, exc, parte=None):
        if intento >= self.opciones.reintentos:
            self._emitir(EstadoDescarga.ERROR, mensaje=str(exc))
            raise exc
        extra = f" (parte {parte})" if parte is not None else ""
        self._emitir(EstadoDescarga.REINTENTANDO, mensaje=f"Intento {intento}{extra}: {exc}")
        espera = self.opciones.espera_reintento * (2 ** (intento - 1))
        fin = time.monotonic() + espera
        while time.monotonic() < fin:
            self._comprobar()
            time.sleep(0.1)

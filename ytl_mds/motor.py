"""Motor de ytl-mds: resuelve enlaces, descarga, verifica, une metadatos, escanea y mueve."""
import hashlib
import os
import re
import shutil
import sys
import tempfile
from typing import Callable, Optional
from urllib.parse import urlparse

from . import metadatos, verificacion
from .antivirus import ProveedorEscaneo, ResultadoEscaneo
from .bloqueo import motivo_bloqueo
from .control import ControlTarea
from .descargadores import DescargadorHTTP, OpcionesHTTP, Cancelada
from .eventos import Evento, EstadoDescarga
from .perfiles import PERFILES, Perfil

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT_DIRECTAS = {".mp3", ".m4a", ".flac", ".ogg", ".opus", ".wav", ".aac",
                ".mp4", ".mkv", ".webm", ".mov", ".avi"}
FORMATOS_AUDIO = {"m4a", "mp3", "flac", "opus", "wav", "ogg"}
FORMATOS_VIDEO = {"mp4", "mkv", "webm"}


class ErrorMotor(Exception):
    pass


class Bloqueada(ErrorMotor):
    pass


def _runtimes_js():
    """Runtime de JavaScript para YouTube que YTLoader exporta como YTL_JS_RUNTIME="nombre:ruta".
    Sin la variable se deja a yt-dlp su valor por defecto (deno en el PATH)."""
    valor = os.environ.get("YTL_JS_RUNTIME", "")
    nombre, _, ruta = valor.partition(":")
    if nombre in ("deno", "node", "bun") and ruta:
        return {"js_runtimes": {nombre: {"path": ruta}}}
    return {}


def _importar_yt_dlp():
    """Usa yt-dlp clonado en vendor/yt-dlp si existe; si no, el instalado con pip."""
    local = os.path.join(RAIZ, "vendor", "yt-dlp")
    if os.path.isdir(os.path.join(local, "yt_dlp")) and local not in sys.path:
        sys.path.insert(0, local)
    try:
        import yt_dlp
        return yt_dlp
    except ImportError:
        raise ErrorMotor("No se encontró yt-dlp. Ejecuta preparar_yt_dlp (git clone) o 'pip install yt-dlp'.")


def nombre_seguro(texto, maximo=120):
    texto = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", texto or "sin_titulo").strip(" .")
    return texto[:maximo] or "sin_titulo"


def ruta_unica(ruta):
    if not os.path.exists(ruta):
        return ruta
    base, ext = os.path.splitext(ruta)
    n = 1
    while os.path.exists(f"{base} ({n}){ext}"):
        n += 1
    return f"{base} ({n}){ext}"


class MotorYTL:
    def __init__(self, carpeta_destino, carpeta_temporal=None, perfil="equilibrado",
                 al_evento: Optional[Callable[[Evento], None]] = None,
                 antivirus: Optional[ProveedorEscaneo] = None,
                 carpeta_ffmpeg=None, conservar_auxiliares=False, workers=None, fluido=True):
        self.carpeta_destino = carpeta_destino
        self.carpeta_temporal = carpeta_temporal or os.path.join(tempfile.gettempdir(), "ytl-mds")
        self.perfil: Perfil = PERFILES[perfil] if isinstance(perfil, str) else perfil
        # Conexiones por archivo: las del perfil o un número a medida (1-16)
        self.workers = max(1, min(16, int(workers))) if workers else self.perfil.workers
        # fluido: VP9 antes que AV1/HDR (la mayoría de PCs decodifican VP9 por hardware; AV1 4K60 se traba sin él)
        self.fluido = fluido
        self.al_evento = al_evento or (lambda e: None)
        self.antivirus = antivirus or ProveedorEscaneo()
        self.ffmpeg = verificacion.buscar_ffmpeg(carpeta_ffmpeg)
        self.conservar_auxiliares = conservar_auxiliares
        os.makedirs(self.carpeta_temporal, exist_ok=True)

    # ------------------------------------------------------------- utilidades
    def _emitir(self, estado, url, id_tarea=None, **kw):
        self.al_evento(Evento(estado, url, id_tarea=id_tarea, **kw))

    @staticmethod
    def es_enlace_directo(url):
        ruta = urlparse(url).path.lower()
        return os.path.splitext(ruta)[1] in EXT_DIRECTAS

    # --------------------------------------------------------------- resolver
    def resolver(self, url):
        """Devuelve una lista de pistas {url, titulo, album, numero_pista}. Expande playlists."""
        motivo = motivo_bloqueo(url)
        if motivo:
            raise Bloqueada(motivo)
        if self.es_enlace_directo(url):
            return [{"url": url, "titulo": nombre_seguro(os.path.basename(urlparse(url).path)),
                     "album": None, "numero_pista": None}]
        yt_dlp = _importar_yt_dlp()
        opciones = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist",
                    "skip_download": True, **_runtimes_js()}
        with yt_dlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(url, download=False)
        if not info:
            raise ErrorMotor("No se pudo obtener información del enlace")
        if info.get("_type") == "playlist" or info.get("entries"):
            album = info.get("title")
            pistas = []
            for n, e in enumerate(info.get("entries") or [], 1):
                if not e:
                    continue
                enlace = e.get("url") or e.get("webpage_url")
                if enlace and not enlace.startswith("http") and e.get("id"):
                    enlace = f"https://www.youtube.com/watch?v={e['id']}"
                if enlace:
                    pistas.append({"url": enlace, "titulo": e.get("title"), "album": album, "numero_pista": n})
            return pistas
        return [{"url": info.get("webpage_url") or url, "titulo": info.get("title"),
                 "album": None, "numero_pista": None}]

    # --------------------------------------------------------------- descargar
    def descargar(self, url, modo="musica", formato=None, calidad="mejor", id_tarea=None,
                  control: Optional[ControlTarea] = None, album=None, numero_pista=None,
                  subcarpeta=None, subtitulos=(), fps=0):
        """Ejecuta el ciclo completo de una pista. Devuelve la ruta final.
        calidad: «mejor» o la altura («4320», «2160p»…). fps: 0 = lo que haya; 60/120 = se prefiere esa fluidez
        (si el video no la tiene, se baja la mejor disponible)."""
        control = control or ControlTarea()
        # Carpeta estable por enlace: permite reanudar un .part en otra sesión
        carpeta = os.path.join(self.carpeta_temporal, "tarea_" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12])
        os.makedirs(carpeta, exist_ok=True)
        titulo = None
        try:
            motivo = motivo_bloqueo(url)
            if motivo:
                raise Bloqueada(motivo)

            self._emitir(EstadoDescarga.RESOLVIENDO, url, id_tarea)
            if self.es_enlace_directo(url):
                ruta_descargada, info_yt = self._descarga_directa(url, carpeta, id_tarea, control)
            else:
                ruta_descargada, info_yt = self._descarga_yt_dlp(
                    url, carpeta, modo, formato, calidad, id_tarea, control, subtitulos, fps)
            self.info_yt = info_yt                  # lo usa YTLoader para buscar la letra
            titulo = info_yt.get("title")
            if control.cancelado:
                raise Cancelada()

            # --- JSON de información + portada (se crean antes de la unión)
            base = os.path.splitext(ruta_descargada)[0]
            ruta_portada = self._bajar_portada(info_yt, base, id_tarea, control)
            info = metadatos.crear_info(info_yt, url, ruta_descargada, ruta_portada, album, numero_pista)
            info["archivo"]["formato_audio"] = os.path.splitext(ruta_descargada)[1].lstrip(".")
            info["estado"]["descarga"] = "completada"
            ruta_json = base + ".info.json"
            metadatos.guardar_info(info, ruta_json)

            # --- verificación
            self._emitir(EstadoDescarga.VERIFICANDO, url, id_tarea, titulo=titulo)
            ok, motivo = verificacion.verificar_tamaño(ruta_descargada)
            if ok:
                ok, motivo = verificacion.verificar_contenedor(ruta_descargada, self.ffmpeg)
            info["estado"]["verificacion"] = "ok" if ok else f"error: {motivo}"
            if not ok:
                metadatos.guardar_info(info, ruta_json)
                return self._cuarentena(ruta_descargada, url, id_tarea, f"Verificación fallida: {motivo}")

            # --- unión de metadatos (solo audio)
            if os.path.splitext(ruta_descargada)[1].lower() in verificacion.EXT_AUDIO:
                self._emitir(EstadoDescarga.UNIENDO, url, id_tarea, titulo=titulo)
                valido, errores, avisos = metadatos.validar_para_union(info)
                if not valido:
                    info["estado"]["uniones"] = "error: " + "; ".join(errores)
                else:
                    try:
                        avisos += metadatos.escribir_etiquetas(ruta_descargada, info)
                        info["estado"]["uniones"] = "completada"
                    except Exception as exc:
                        info["estado"]["uniones"] = f"error: {exc}"
                        self._emitir(EstadoDescarga.UNIENDO, url, id_tarea, titulo=titulo,
                                     mensaje=f"Metadatos sin escribir: {exc}")
                for a in avisos:
                    self._emitir(EstadoDescarga.UNIENDO, url, id_tarea, titulo=titulo, mensaje=a)

            # --- escaneo antivirus
            self._emitir(EstadoDescarga.ESCANEANDO, url, id_tarea, titulo=titulo)
            resultado, detalle = self.antivirus.escanear(ruta_descargada)
            info["estado"]["escaneo"] = f"{resultado.value}: {detalle}"
            metadatos.guardar_info(info, ruta_json)
            if resultado is ResultadoEscaneo.INFECTADO:
                return self._cuarentena(ruta_descargada, url, id_tarea, detalle)

            # --- mover a destino
            final = self._mover(ruta_descargada, subcarpeta or (nombre_seguro(album) if album else None))
            if self.conservar_auxiliares:
                for aux in (ruta_json, ruta_portada):
                    if aux and os.path.exists(aux):
                        shutil.move(aux, ruta_unica(os.path.join(os.path.dirname(final), os.path.basename(aux))))
            self._emitir(EstadoDescarga.COMPLETADO, url, id_tarea, titulo=titulo, ruta=final)
            return final
        except Cancelada:
            self._emitir(EstadoDescarga.CANCELADO, url, id_tarea, titulo=titulo)
            raise
        except Bloqueada as exc:
            self._emitir(EstadoDescarga.BLOQUEADO, url, id_tarea, mensaje=str(exc))
            raise
        except Exception as exc:
            if control.cancelado:
                self._emitir(EstadoDescarga.CANCELADO, url, id_tarea, titulo=titulo)
                raise Cancelada()
            self._emitir(EstadoDescarga.ERROR, url, id_tarea, titulo=titulo, mensaje=str(exc))
            raise
        finally:
            self._limpiar_si_vacia(carpeta)

    # -------------------------------------------------------------- fases
    def _opciones_http(self):
        return OpcionesHTTP(workers=self.workers)

    def _descarga_directa(self, url, carpeta, id_tarea, control):
        nombre = nombre_seguro(os.path.basename(urlparse(url).path))
        destino = os.path.join(carpeta, nombre)
        d = DescargadorHTTP(self._opciones_http(), al_evento=self.al_evento, id_tarea=id_tarea)
        control.vincular(d)
        try:
            d.descargar(url, destino)
        finally:
            control.desvincular(d)
        return destino, {"title": os.path.splitext(nombre)[0], "extractor_key": "HTTP directo"}

    def _bajar_portada(self, info_yt, base, id_tarea, control):
        url = info_yt.get("thumbnail")
        if not url:
            return None
        ext = os.path.splitext(urlparse(url).path)[1].lower()
        ext = ext if ext in (".jpg", ".jpeg", ".png", ".webp") else ".jpg"
        destino = base + ".portada" + ext
        d = DescargadorHTTP(OpcionesHTTP(workers=1, reintentos=2), id_tarea=id_tarea)
        control.vincular(d)
        try:
            d.descargar(url, destino)
            return destino
        except Cancelada:
            raise
        except Exception:
            return None                                  # sin portada no es motivo de fallo
        finally:
            control.desvincular(d)

    def _descarga_yt_dlp(self, url, carpeta, modo, formato, calidad, id_tarea, control, subtitulos, fps=0):
        yt_dlp = _importar_yt_dlp()
        plantilla = os.path.join(carpeta, "%(title).80B [%(id)s].%(ext)s")

        def gancho(d):
            if not control.esperar_si_pausada():
                raise Cancelada()
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                self._emitir(EstadoDescarga.DESCARGANDO, url, id_tarea,
                             descargado=d.get("downloaded_bytes"), total=total,
                             velocidad=d.get("speed"), eta=d.get("eta"))

        opciones = {
            "outtmpl": plantilla, "quiet": True, "no_warnings": True, "noplaylist": True,
            "noprogress": True,          # el progreso lo informa el gancho; sin esto yt-dlp lo imprime igual
            "progress_hooks": [gancho], "retries": 5, "fragment_retries": 5,
            "concurrent_fragment_downloads": self.workers,
            "continuedl": True, "restrictfilenames": False, "windowsfilenames": True,
            **_runtimes_js(),
        }
        if self.ffmpeg:
            opciones["ffmpeg_location"] = self.ffmpeg
        if subtitulos:
            opciones.update({"writesubtitles": True, "writeautomaticsub": True,
                             "subtitleslangs": list(subtitulos), "subtitlesformat": "srt/vtt/best"})

        if modo == "musica":
            formato = (formato or "m4a").lower()
            if formato not in FORMATOS_AUDIO:
                raise ErrorMotor(f"Formato de audio no soportado: {formato}")
            opciones["format"] = "bestaudio[ext=m4a]/bestaudio/best"
            extraer = {"key": "FFmpegExtractAudio", "preferredcodec": formato}
            if str(calidad) not in ("mejor", "best", ""):
                # "0" = máxima (VBR) · "192K" → "192": como biblioteca, yt-dlp no quita la K (la línea de comandos sí)
                extraer["preferredquality"] = str(calidad).strip().rstrip("kK")
            if formato != "m4a":
                if not self.ffmpeg:
                    raise ErrorMotor(f"Convertir a {formato} requiere ffmpeg. Usa m4a o instala ffmpeg.")
                opciones["postprocessors"] = [extraer]
            elif self.ffmpeg:
                opciones["postprocessors"] = [extraer]
        else:
            formato = (formato or "mp4").lower()
            if formato not in FORMATOS_VIDEO:
                raise ErrorMotor(f"Formato de video no soportado: {formato}")
            alto = None if str(calidad) in ("mejor", "best") else int(str(calidad).rstrip("p"))
            filtro = f"[height<={alto}]" if alto else ""
            fps = int(fps or 0)
            if self.ffmpeg:
                # 2.0: primero la fluidez pedida (120 → 60 → la que haya), sin bajar de resolución por ello
                fluidez = [f"bv*{filtro}[fps>={f}]+ba/" for f in (120, 60) if fps and f <= fps]
                opciones["format"] = "".join(fluidez) + f"bv*{filtro}+ba/b{filtro}/b"
                opciones["merge_output_format"] = formato
                orden = ["res", "fps"] if fps else ["res"]
                # audio estéreo antes que 5.1 (E-AC-3/Dolby): muchos reproductores dejan mudo el multicanal
                codec = ["vcodec:vp9"] if self.fluido else []
                opciones["format_sort"] = orden + codec + ["channels:2"]
                if formato == "mp4":
                    # A igual resolución, H.264/AAC (AV1/Opus en MP4 no abre en muchos reproductores). Por encima
                    # de 1080p H.264 no existe: se acepta VP9/AV1 para que 2K, 4K y 8K sean de verdad.
                    opciones["format_sort"] = orden + ["vcodec:h264", "channels:2", "acodec:aac"] if not alto or alto <= 1080 \
                        else orden + codec + ["vcodec:h264", "channels:2", "acodec:aac"]
            else:
                opciones["format"] = f"b{filtro}/b"       # sin ffmpeg no se pueden unir pistas
                self._emitir(EstadoDescarga.DESCARGANDO, url, id_tarea,
                             mensaje="Sin ffmpeg: la calidad se limita a formatos con audio incluido (≈720p)")

        with yt_dlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(url, download=False)
            motivo = motivo_bloqueo(url, info)
            if motivo:
                raise Bloqueada(motivo)
            info = ydl.extract_info(url, download=True)
        descargas = info.get("requested_downloads") or []
        ruta = descargas[0].get("filepath") if descargas else None
        if not ruta or not os.path.exists(ruta):
            raise ErrorMotor("yt-dlp terminó pero no se encontró el archivo descargado")
        return ruta, info

    # ------------------------------------------------------------- destino
    def _mover(self, ruta, subcarpeta=None):
        destino_dir = os.path.join(self.carpeta_destino, subcarpeta) if subcarpeta else self.carpeta_destino
        os.makedirs(destino_dir, exist_ok=True)
        final = ruta_unica(os.path.join(destino_dir, os.path.basename(ruta)))
        shutil.move(ruta, final)
        return final

    def _cuarentena(self, ruta, url, id_tarea, motivo):
        q = os.path.join(self.carpeta_temporal, "cuarentena")
        os.makedirs(q, exist_ok=True)
        destino = ruta_unica(os.path.join(q, os.path.basename(ruta)))
        shutil.move(ruta, destino)
        self._emitir(EstadoDescarga.ERROR, url, id_tarea, ruta=destino,
                     mensaje=f"{motivo}. Archivo en cuarentena: {destino}")
        raise ErrorMotor(f"{motivo} (cuarentena: {destino})")

    def _limpiar_si_vacia(self, carpeta):
        try:
            restantes = [f for f in os.listdir(carpeta)]
            if not restantes or (not self.conservar_auxiliares and
                                 all(f.endswith((".json", ".webp", ".jpg", ".jpeg", ".png", ".part")) or ".portada." in f
                                     for f in restantes)):
                # se conservan los .part por si hay que reanudar tras una cancelación
                if not any(f.endswith(".part") or f.endswith(".part.json") for f in restantes):
                    shutil.rmtree(carpeta, ignore_errors=True)
        except OSError:
            pass

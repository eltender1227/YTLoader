"""Enlaces de Spotify: lee los datos PÚBLICOS de la canción y elige la misma canción en YouTube.

El audio de Spotify va cifrado (DRM) y aquí no se toca: solo se usan el título, los artistas, la duración y la
carátula que Spotify enseña en su reproductor incrustable, sin cuenta ni claves.
"""
import html
import json
import re
import unicodedata
import urllib.error
import urllib.request
from urllib.parse import urlparse

TIPOS_LISTA = ("playlist", "album", "artist")
_RUTA = re.compile(r"/(track|playlist|album|artist|episode|show)/([A-Za-z0-9]{22})(?![A-Za-z0-9])")
_DOMINIOS_CORTOS = ("spotify.link", "spoti.fi")
_DOMINIOS_IMAGEN = ("scdn.co", "spotifycdn.com")
_CABECERAS = {"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}
_MAX_PAGINA = 8_000_000


class ErrorSpotify(Exception):
    """Mensaje pensado para enseñarse tal cual al usuario."""


# ------------------------------------------------------------------- enlaces
def _en_dominio(url, dominios):
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return any(host == d or host.endswith("." + d) for d in dominios)


def partes(url):
    """(tipo, id) de un enlace de open.spotify.com (con /intl-es/, /embed/ o /user/… delante), o ("", "")."""
    if not _en_dominio(url, ("spotify.com",)):
        return "", ""
    m = _RUTA.search(urlparse(url).path)
    return (m.group(1), m.group(2)) if m else ("", "")


def limpiar_url(url):
    """El enlace sin «?si=…» ni idioma, para reconocer los repetidos. Si no lo entiende, lo deja igual."""
    tipo, ident = partes(url)
    return f"https://open.spotify.com/{tipo}/{ident}" if tipo else url


def _bajar(url, maximo=_MAX_PAGINA):
    """(texto, dirección final) de una página."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=_CABECERAS), timeout=20) as r:
            return r.read(maximo).decode("utf-8", "replace"), r.geturl()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ErrorSpotify("Ese enlace de Spotify no existe o es privado.") from None
        if exc.code == 429:
            raise ErrorSpotify("Spotify pide esperar un rato: demasiadas consultas seguidas.") from None
        raise ErrorSpotify(f"Spotify respondió con un error ({exc.code}).") from None
    except (OSError, ValueError) as exc:
        raise ErrorSpotify(f"No se pudo conectar con Spotify ({exc}).") from None


def _abrir_corto(url):
    """spotify.link/… → el enlace normal."""
    texto, final = _bajar(url)
    if partes(final)[0]:
        return final
    m = re.search(r"https://open\.spotify\.com/[^\s\"'<>\\]+", html.unescape(texto))
    if m and partes(m.group(0))[0]:
        return m.group(0)
    raise ErrorSpotify("No se pudo abrir el enlace corto de Spotify. Copia el enlace completo de open.spotify.com.")


# --------------------------------------------------------------------- datos
def _entidad(pagina):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', pagina, re.S)
    try:
        props = json.loads(m.group(1))["props"]["pageProps"]
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ErrorSpotify("Spotify cambió su página y no se pudieron leer los datos.") from None
    entidad = ((props.get("state") or {}).get("data") or {}).get("entity")
    if isinstance(entidad, dict):
        return entidad
    if props.get("forbiddenReason") == "NOT_AVAILABLE_IN_MARKET":
        raise ErrorSpotify("Spotify no ofrece ese contenido en tu país.")
    raise ErrorSpotify("Ese enlace de Spotify no existe o es privado.")


def _portada(entidad):
    """La imagen más grande, solo si está en un servidor de Spotify."""
    fotos = [f for f in ((entidad.get("visualIdentity") or {}).get("image") or [])
             if isinstance(f, dict) and str(f.get("url", "")).startswith("https://")
             and _en_dominio(f["url"], _DOMINIOS_IMAGEN)]
    return max(fotos, key=lambda f: f.get("maxWidth") or 0)["url"] if fotos else ""


def _segundos(ms):
    return ms / 1000 if isinstance(ms, (int, float)) and ms > 0 else 0.0


def _texto(valor):
    return " ".join(str(valor or "").split())        # Spotify separa artistas con espacios duros


def leer(url):
    """Datos de una canción, o de una playlist, álbum o artista con sus «pistas». Lanza ErrorSpotify."""
    if _en_dominio(url, _DOMINIOS_CORTOS):
        url = _abrir_corto(url)
    tipo, ident = partes(url)
    if tipo in ("episode", "show"):
        raise ErrorSpotify("Los podcasts de Spotify no son compatibles: solo canciones, álbumes, playlists y artistas.")
    if not tipo:
        raise ErrorSpotify("Ese enlace de Spotify no es de una canción, un álbum, una playlist ni un artista.")
    entidad = _entidad(_bajar(f"https://open.spotify.com/embed/{tipo}/{ident}")[0])
    datos = {"tipo": tipo, "url": limpiar_url(url), "portada": _portada(entidad),
             "titulo": _texto(entidad.get("title") or entidad.get("name"))}
    if tipo == "track":
        fecha = str((entidad.get("releaseDate") or {}).get("isoString") or "")
        datos.update(artistas=[_texto(a.get("name")) for a in entidad.get("artists") or [] if a.get("name")],
                     duracion=_segundos(entidad.get("duration")),
                     anio=fecha[:4] if fecha[:4].isdigit() else "")
        return datos
    datos["pistas"] = []
    for p in entidad.get("trackList") or []:
        m = re.fullmatch(r"spotify:track:([A-Za-z0-9]{22})", str(p.get("uri", "")))
        if m:                                        # fuera los episodios y los archivos locales
            datos["pistas"].append({"url": f"https://open.spotify.com/track/{m.group(1)}",
                                    "titulo": _texto(p.get("title")), "artistas": _texto(p.get("subtitle")),
                                    "duracion": _segundos(p.get("duration"))})
    if not datos["pistas"]:
        raise ErrorSpotify("Esa lista de Spotify está vacía o es privada.")
    return datos


def leer_album(url):
    """{"album", "numero"} de una canción: están en su página normal, no en el reproductor. Nunca lanza."""
    try:
        pagina = _bajar(limpiar_url(url))[0]
    except ErrorSpotify:
        return {}
    desc = re.search(r'<meta property="og:description" content="([^"]*)"', pagina)
    numero = re.search(r'<meta name="music:album:track" content="(\d+)"', pagina)
    trozos = html.unescape(desc.group(1)).split(" · ") if desc else []       # artistas · álbum · Song · año
    return {"album": _texto(" · ".join(trozos[1:-2])) if len(trozos) >= 4 else "",
            "numero": numero.group(1) if numero else ""}


def bajar_portada(url):
    """Los bytes de la carátula, o None."""
    if not url or not _en_dominio(url, _DOMINIOS_IMAGEN):
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=_CABECERAS), timeout=20) as r:
            return r.read(10_000_000) or None
    except (OSError, ValueError):
        return None


def nombre(datos):
    """«Artistas - Título»."""
    return " - ".join(x for x in (", ".join(datos["artistas"]), datos["titulo"]) if x)


# ------------------------------------------------- la misma canción en YouTube
# Si una de estas palabras está solo en uno de los dos títulos, no es la misma versión
_VERSIONES = {
    "directo": r"live|en vivo|en directo|ao vivo|concert|concierto|tour",
    "remix": r"remix|rmx|mashup|bootleg",
    "karaoke": r"karaoke|instrumental|backing track|minus one|pista",
    "cover": r"cover|tribute|version de|tutorial|lesson|reaction|reaccion|guitar|piano|drum",
    "velocidad": r"sped up|speed up|slowed|reverb|nightcore|8d|bass boosted",
    "acustico": r"acoustic|acustico|acustica|unplugged",
    "actuacion": r"stage mix|dance practice|dance performance|performance video|choreography|fancam",
    "larga": r"1 hour|10 hours?|1 hora|loop|full album|album completo",
}
_VERSIONES = {k: re.compile(rf"\b(?:{v})\b") for k, v in _VERSIONES.items()}


def _normal(texto):
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", re.sub(r"['’`]", "", sin_tildes.casefold())).split())


def _titulo_base(titulo):
    """Sin «(feat. …)» ni «- 2011 Remaster», que en YouTube casi nunca están."""
    t = re.sub(r"\s*[(\[](?:feat|ft|with|con)\b[^)\]]*[)\]]", "", titulo, flags=re.I)
    t = re.sub(r"\s*(?:[-–]\s*|[(\[])[^-–()\[\]]*\bremaster(?:ed|izado)?\b[^-–()\[\]]*[)\]]?", "", t, flags=re.I)
    return t.strip() or titulo


def consulta(datos):
    return f"{' '.join(datos['artistas'][:2])} {_titulo_base(datos['titulo'])}".strip()


def _parecido(buscado, texto):
    """Qué parte de las palabras de «buscado» está en «texto» (0-1)."""
    palabras = set(buscado.split())
    if not palabras:
        return 0.0
    if buscado.replace(" ", "") in texto.replace(" ", ""):       # y para idiomas sin espacios
        return 1.0
    return len(palabras & set(texto.split())) / len(palabras)


def puntuar(datos, candidato, video=False):
    """Puntos de un resultado de YouTube {"titulo", "canal", "duracion"}; None si no es la misma canción."""
    titulo, canal = _normal(candidato["titulo"]), _normal(candidato["canal"])
    buscado = _normal(_titulo_base(datos["titulo"]))
    t = _parecido(buscado, titulo)
    a = max((_parecido(_normal(x), f"{titulo} {canal}") for x in datos["artistas"]), default=0.0)
    if t < 0.6:
        return None
    puntos = 40 * t + 25 * a
    real, visto = datos["duracion"], candidato["duracion"]
    dif = abs(real - visto) if real and visto else None
    if dif is not None:
        # un videoclip suele llevar introducción: se le deja más margen que a una canción
        if dif > (max(120, real * 0.6) if video else max(30, real * 0.15)):
            return None
        puntos += 30 if dif <= 3 else 22 if dif <= 8 else 8 if dif <= 20 else 0
    if a < 0.5 and not (t == 1 and dif is not None and dif <= 3):
        return None                                  # mismo título, otro artista
    completo = _normal(datos["titulo"])
    artistas = _normal(" ".join(datos["artistas"]))
    for patron in _VERSIONES.values():
        # si la palabra es parte del nombre del artista (p. ej. «Tribute»), no cuenta
        if bool(patron.search(completo)) != bool(patron.search(titulo)) and not patron.search(artistas):
            puntos -= 40
    if candidato["canal"].endswith(" - Topic"):      # el audio que sube la propia discográfica
        puntos += 0 if video else 12
    elif canal and any(_normal(x).replace(" ", "") in canal.replace(" ", "") for x in datos["artistas"] if _normal(x)):
        puntos += 8
    if re.search(r"\bofficial (?:music )?video\b|\bvideo ?clip\b|\bvideo oficial\b", titulo):
        puntos += 25 if video else 0
    elif re.search(r"\baudio\b", titulo):
        puntos += 0 if video else 6
    return puntos


def elegir(datos, candidatos, video=False):
    """El mejor resultado, o None si ninguno es fiable: mejor avisar que bajar otra canción."""
    mejor, tope = None, 50.0
    for orden, c in enumerate(candidatos):           # a igualdad, el que YouTube puso antes
        puntos = puntuar(datos, c, video)
        if puntos is not None and puntos - orden * 0.5 > tope:
            mejor, tope = c, puntos - orden * 0.5
    return mejor


# ----------------------------------------------------------------- etiquetas
def etiquetar(ruta, datos):
    """Escribe título, artistas, álbum, año y número de pista de Spotify en el audio (la carátula va aparte)."""
    import mutagen
    from mutagen.id3 import TALB, TDRC, TIT2, TPE1, TRCK
    valores = {"title": datos["titulo"], "artist": ", ".join(datos["artistas"]), "album": datos.get("album"),
               "date": datos.get("anio"), "tracknumber": datos.get("numero")}
    valores = {k: str(v) for k, v in valores.items() if v}
    ext = str(ruta).lower().rsplit(".", 1)[-1]
    id3 = ext in ("mp3", "wav", "aiff")
    audio = mutagen.File(ruta, easy=not id3)
    if audio is None:
        raise ValueError("formato sin etiquetas")
    if audio.tags is None:
        audio.add_tags()
    if id3:
        marcos = {"title": TIT2, "artist": TPE1, "album": TALB, "date": TDRC, "tracknumber": TRCK}
        for k, v in valores.items():
            audio.tags.setall(marcos[k].__name__, [marcos[k](encoding=3, text=v)])
    else:
        for k, v in valores.items():
            audio[k] = v
    if ext == "mp3":
        audio.save(v2_version=3)
    else:
        audio.save()

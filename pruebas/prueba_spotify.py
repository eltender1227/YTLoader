"""Enlaces de Spotify (sin red): lectura de los datos, elección en YouTube y etiquetas."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ytl_mds import spotify

ID = "11dFghVXANMlKmJXsNCbNl"
ID2 = "2iblMMIgSznA464mNov7A8"


def pagina(props):
    return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": props}}) + "</script>"


def entidad(**e):
    return pagina({"state": {"data": {"entity": e}}})


def falla(f, texto):
    try:
        f()
    except spotify.ErrorSpotify as exc:
        assert texto in str(exc), exc
    else:
        raise AssertionError("debía fallar: " + texto)


# 1) enlaces
for u in (f"https://open.spotify.com/track/{ID}?si=abc", f"https://open.spotify.com/intl-es/track/{ID}",
          f"https://open.spotify.com/embed/track/{ID}"):
    assert spotify.limpiar_url(u) == f"https://open.spotify.com/track/{ID}", u
assert spotify.partes(f"https://open.spotify.com/user/yo/playlist/{ID}") == ("playlist", ID)
for u in (f"https://malo.com/track/{ID}", f"https://open.spotify.com.malo.com/track/{ID}", "https://youtu.be/abc",
          "https://open.spotify.com/track/corto"):
    assert spotify.partes(u) == ("", "") and spotify.limpiar_url(u) == u, u
print("1) enlaces OK")

# 2) canción, lista y errores
paginas = {}
spotify._bajar = lambda url, maximo=0: (paginas[url], url)
E = "https://open.spotify.com/embed/"
imagen = [{"url": "https://i.scdn.co/a", "maxWidth": 64}, {"url": "https://i.scdn.co/b", "maxWidth": 640},
          {"url": "https://malo.com/c", "maxWidth": 9000}]
paginas[E + "track/" + ID] = entidad(type="track", title="Canción", artists=[{"name": "Uno"}, {"name": "Dos"}],
                                     releaseDate={"isoString": "2017-05-26T00:00:00Z"}, duration=207946,
                                     visualIdentity={"image": imagen})
d = spotify.leer(f"https://open.spotify.com/intl-es/track/{ID}?si=1")
assert (d["titulo"], d["artistas"], d["anio"], d["portada"]) == ("Canción", ["Uno", "Dos"], "2017", "https://i.scdn.co/b"), d
assert abs(d["duracion"] - 207.946) < 0.001 and spotify.nombre(d) == "Uno, Dos - Canción"
paginas[E + "playlist/" + ID] = entidad(type="playlist", title="Lista", releaseDate=None, trackList=[
    {"uri": "spotify:track:" + ID2, "title": "A", "subtitle": "Uno,\u00a0Dos", "duration": 1000},
    {"uri": "spotify:episode:" + ID2, "title": "Podcast"}, {"uri": "spotify:local:x", "title": "Local"}])
d = spotify.leer("https://open.spotify.com/playlist/" + ID)
assert d["pistas"] == [{"url": "https://open.spotify.com/track/" + ID2, "titulo": "A", "artistas": "Uno, Dos",
                        "duracion": 1.0}], d
paginas[E + "track/" + ID2] = pagina({"status": 403, "forbiddenReason": "NOT_AVAILABLE_IN_MARKET"})
falla(lambda: spotify.leer("https://open.spotify.com/track/" + ID2), "país")
paginas[E + "track/" + ID2] = "<html>otra cosa</html>"
falla(lambda: spotify.leer("https://open.spotify.com/track/" + ID2), "cambió")
falla(lambda: spotify.leer("https://open.spotify.com/episode/" + ID), "podcasts")
paginas["https://open.spotify.com/track/" + ID] = (
    '<meta property="og:description" content="Uno, Dos · Disco &amp; más · Song · 2017"/>'
    '<meta name="music:album:track" content="3"/>')
assert spotify.leer_album("https://open.spotify.com/track/" + ID) == {"album": "Disco & más", "numero": "3"}
print("2) datos y errores OK")


# 3) elegir la misma canción
def c(titulo, canal, duracion):
    return {"id": titulo, "titulo": titulo, "canal": canal, "duracion": duracion}


shape = {"titulo": "Shape of You", "artistas": ["Ed Sheeran"], "duracion": 233.7}
clip = c("Ed Sheeran - Shape of You (Official Music Video)", "Ed Sheeran", 264)
topic = c("Shape of You", "Ed Sheeran - Topic", 234)
vivo = c("Ed Sheeran - Shape of You (Live)", "Ed Sheeran", 234)
karaoke = c("Ed Sheeran - Shape of You (Karaoke Version)", "Sing King", 234)
otra = c("Ed Sheeran - Perfect", "Ed Sheeran", 234)
todos = [vivo, karaoke, otra, clip, topic]
assert spotify.elegir(shape, todos) is topic
assert spotify.elegir(shape, todos, video=True) is clip
assert spotify.elegir(shape, [otra, c("Shape of You", "Otra Persona", 200), c("x", "y", 0)]) is None
assert spotify.elegir(shape, []) is None
remix = {"titulo": "Shape of You - Remix", "artistas": ["Ed Sheeran"], "duracion": 233}
remix_yt = c("Ed Sheeran - Shape of You (Remix)", "Ed Sheeran", 233)
assert spotify.elegir(remix, [topic, remix_yt]) is remix_yt
jp = {"titulo": "夜の踊り子", "artistas": ["サカナクション"], "duracion": 303}
assert spotify.elegir(jp, [c("サカナクション / 夜の踊り子 -Music Video-", "サカナクション", 305)])
assert spotify._titulo_base("Hey Jude - Remastered 2015") == "Hey Jude"
assert spotify._titulo_base("Party (feat. X) - Y Remix") == "Party - Y Remix"
print("3) elección OK")

# 4) etiquetas de verdad en cada formato
import mutagen
tmp = tempfile.mkdtemp()
datos = {"titulo": "Título", "artistas": ["Uno", "Dos"], "album": "Disco", "anio": "2017", "numero": "3"}
for ext in ("mp3", "m4a", "flac", "opus", "ogg", "wav"):
    ruta = os.path.join(tmp, "a." + ext)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1",
                    *(["-c:a", "libvorbis"] if ext == "ogg" else []), ruta], check=True)
    spotify.etiquetar(ruta, datos)
    if ext == "wav":
        t = mutagen.File(ruta).tags
        leido = [str(t[k]) for k in ("TIT2", "TPE1", "TALB", "TDRC", "TRCK")]
    else:
        t = mutagen.File(ruta, easy=True)
        leido = [t[k][0] for k in ("title", "artist", "album", "date", "tracknumber")]
    assert leido == ["Título", "Uno, Dos", "Disco", "2017", "3"], (ext, leido)
print("4) etiquetas OK")
print("TODO OK")

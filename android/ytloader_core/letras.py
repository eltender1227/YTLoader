# -*- coding: utf-8 -*-
"""
Letra sincronizada desde LRCLIB (https://lrclib.net), una base gratuita y sin clave. Se manda solo título y artista.
La letra va dentro del .mp3/.m4a y además en un .lrc junto al archivo. Si algo falla, la canción queda igual.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

log = logging.getLogger("ytloader.letras")
API = "https://lrclib.net/api/search"
MARGEN = 4.0  # segundos de diferencia: con más, los tiempos ya no cuadran
_RUIDO = re.compile(r"\s*[\(\[【][^\)\]】]*(official|oficial|video|audio|lyric|letra|visuali[sz]er|remaster|\bhd\b|\b4k\b|\bm/?v\b)[^\)\]】]*[\)\]】]", re.I)
_MARCA = re.compile(r"\[(\d{1,3}):(\d{2}(?:\.\d{1,3})?)\]")
_CREDITOS = re.compile(r"(作词|作曲|编曲|制作人|纯音乐|(lyrics|composed|written|produced|arranged) by)\s*[:：]?", re.I)


def title_and_artist(info: dict) -> tuple[str, str]:
    """Los datos de música de la página; si no vienen, «Artista - Título» sacado del nombre del video."""
    title = str(info.get("track") or "").strip()
    artist = str(info.get("artist") or "").split(",")[0].strip()
    if not title:
        title = _RUIDO.sub("", str(info.get("title") or "")).strip()
        parts = re.split(r"\s+[-–—]\s+", title, maxsplit=1)
        if len(parts) == 2:
            artist, title = artist or parts[0].strip(), parts[1].strip()
    if not artist:
        artist = re.sub(r"\s*(- Topic|VEVO|Official)$", "", str(info.get("uploader") or info.get("channel") or ""), flags=re.I).strip()
    return title, artist


def _get(url: str, body: dict | None = None, timeout: float = 10.0):
    headers = {"User-Agent": "YTLoader"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (https fijo)
        return json.loads(response.read(2_000_000))


def _url(base: str, **query) -> str:
    return base + "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v != ""})


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in text if c.isalnum())


def _same(a: str, b: str) -> bool:
    """¿Es el mismo título? Evita poner la letra de otra canción que dure parecido."""
    a, b = _norm(a), _norm(b)
    return bool(a and b) and (a in b or b in a)


def _lrclib_items(title: str, artist: str, fetch):
    for query in ({"track_name": title, "artist_name": artist}, {"q": f"{artist} {title}".strip()}):
        yield [i for i in fetch(_url(API, **query)) or [] if isinstance(i, dict)]


def _lrclib(title, artist, duration, fetch) -> str:
    for items in _lrclib_items(title, artist, fetch):
        fits = [(abs(float(i.get("duration") or 0) - duration), str(i["syncedLyrics"])) for i in items if i.get("syncedLyrics")]
        fits = [f for f in fits if f[0] <= MARGEN]
        if fits:
            return min(fits)[1]
    return ""


def _netease(title, artist, duration, fetch) -> str:
    found = fetch(_url("https://music.163.com/api/search/get", s=f"{artist} {title}".strip(), type=1, limit=10))
    for song in ((found or {}).get("result") or {}).get("songs") or []:
        if abs(float(song.get("duration") or 0) / 1000 - duration) <= MARGEN and _same(title, song.get("name", "")):
            data = fetch(_url("https://music.163.com/api/song/lyric", id=song["id"], lv=1, tv=-1))
            lrc = str(((data or {}).get("lrc") or {}).get("lyric") or "")
            lrc = "\n".join(line for line in lrc.splitlines() if not _CREDITOS.search(line))
            if len(timed_lines(lrc)) > 3:
                return lrc
    return ""


def _kugou(title, artist, duration, fetch) -> str:
    found = fetch(_url("https://krcs.kugou.com/search", ver=1, man="yes", client="mobi",
                       keyword=f"{artist} - {title}", duration=int(duration * 1000)))
    for item in (found or {}).get("candidates") or []:
        if abs(float(item.get("duration") or 0) / 1000 - duration) <= MARGEN and _same(title, item.get("song", "")):
            data = fetch(_url("https://lyrics.kugou.com/download", ver=1, client="pc", id=item["id"],
                              accesskey=item["accesskey"], fmt="lrc", charset="utf8"))
            lrc = base64.b64decode((data or {}).get("content") or "").decode("utf-8-sig", "replace")
            lrc = "\n".join(line for line in lrc.splitlines() if _MARCA.match(line) and not _CREDITOS.search(line))
            if len(timed_lines(lrc)) > 3:
                return lrc
    return ""


def _lrclib_plain(title, artist, duration, fetch) -> str:
    for items in _lrclib_items(title, artist, fetch):
        for item in items:
            if item.get("plainLyrics") and _same(title, item.get("trackName", "")):
                return str(item["plainLyrics"])
    return ""


def _ovh(title, artist, duration, fetch) -> str:
    if not artist:
        return ""
    path = "/".join(urllib.parse.quote(x, safe="") for x in (artist, title))
    return str((fetch("https://api.lyrics.ovh/v1/" + path) or {}).get("lyrics") or "").strip()


def _all(node, key):
    """Todos los valores de `key` en una respuesta, esté donde esté (YouTube cambia la forma a menudo)."""
    if isinstance(node, dict):
        if key in node:
            yield node[key]
        for value in node.values():
            yield from _all(value, key)
    elif isinstance(node, list):
        for value in node:
            yield from _all(value, key)


def _lrc_time(ms: int) -> str:
    return f"[{ms // 60_000:02d}:{ms % 60_000 / 1000:05.2f}]"


def ytm_ask(fetch, endpoint: str, client: str = "WEB_REMIX", version: str = "1.20250101.01.00", **body):
    """Una pregunta a YouTube Music (sin cuenta ni clave)."""
    context = {"client": {"clientName": client, "clientVersion": version, "hl": "es"}}
    return fetch(f"https://music.youtube.com/youtubei/v1/{endpoint}?prettyPrint=false", {"context": context, **body})


_SOLO_CANCIONES = "EgWKAQIIAWoKEAkQBRAKEAMQBA=="  # filtro «Canciones» del buscador de YouTube Music


def _big_art(node) -> str:
    """La portada de una ficha de YouTube Music, pedida en grande. "" si es la miniatura de un video (no cuadrada)."""
    for thumbs in _all(node, "thumbnails"):
        url = str(thumbs[-1].get("url", "")) if thumbs else ""
        if re.match(r"https://[\w.-]+\.googleusercontent\.com/", url) and re.search(r"=w\d+-h\d+", url):
            return re.sub(r"=w\d+-h\d+.*$", "=w1200-h1200-l90-rj", url)
    return ""


def _search_art(title: str, artist: str, fetch) -> str:
    """Portada de esa misma canción buscándola por nombre: solo si coinciden el título y el artista."""
    found = ytm_ask(fetch, "search", query=f"{artist} {title}", params=_SOLO_CANCIONES)
    for row in _all(found, "musicResponsiveListItemRenderer"):
        columns = [[str(run.get("text", "")) for runs in _all(column, "runs") for run in runs]
                   for column in row.get("flexColumns") or []]
        if len(columns) < 2 or not columns[0] or not _same("".join(columns[0]), title):
            continue
        if any(_same(piece, artist) for piece in columns[1]):
            art = _big_art(row.get("thumbnail") or {})
            if art:
                return art
    return ""


def album_art(video_id: str, title: str = "", artist: str = "", fetch=None) -> str:
    """Portada del álbum en grande que YouTube Music tiene para este video o para su canción. "" si no hay."""
    fetch = fetch or _get
    watch = ytm_ask(fetch, "next", videoId=video_id)
    for wrapper in _all(watch, "playlistPanelVideoWrapperRenderer"):  # video oficial ↔ su canción
        if video_id in _all(wrapper.get("primaryRenderer"), "videoId"):
            art = _big_art(wrapper.get("counterpart"))
            if art:
                return art
    for row in _all(watch, "playlistPanelVideoRenderer"):
        if row.get("videoId") == video_id:
            art = _big_art(row.get("thumbnail"))
            if art:
                return art
    return _search_art(title, artist, fetch) if title and artist else ""


def _ytm(video_id: str, fetch) -> str:
    """La letra que muestra YouTube Music para esta misma canción (sin cuenta ni clave)."""
    watch = ytm_ask(fetch, "next", videoId=video_id)
    browse = next((i for i in _all(watch, "browseId") if str(i).startswith("MPLY")), None)
    if not browse:
        return ""
    page = ytm_ask(fetch, "browse", "ANDROID_MUSIC", "7.21.50", browseId=browse)  # este cliente la da con tiempos
    for rows in _all(page, "timedLyricsData"):
        lines = [_lrc_time(int((r.get("cueRange") or {}).get("startTimeMilliseconds") or 0)) + str(r.get("lyricLine") or "")
                 for r in rows]
        if len(lines) > 3:
            return "\n".join(lines)
    page = ytm_ask(fetch, "browse", browseId=browse)
    for shelf in _all(page, "musicDescriptionShelfRenderer"):
        return "".join(str(run.get("text", "")) for run in (shelf.get("description") or {}).get("runs") or []).strip()
    return ""


SYNCED = (("LRCLIB", _lrclib), ("NetEase", _netease), ("Kugou", _kugou))
PLAIN = (("LRCLIB", _lrclib_plain), ("lyrics.ovh", _ovh))


def find(info: dict, fetch=_get) -> tuple[str, str]:
    """(letra, servicio). Con marcas de tiempo si alguno la tiene; si no, el texto solo. ("", "") si nadie la tiene.
    Si no se encontró y algún servicio falló, sale su error."""
    title, artist = title_and_artist(info)
    duration = float(info.get("duration") or 0)
    error, own = None, ""
    if str(info.get("extractor_key", "")).lower().startswith("youtube") and info.get("id"):
        try:
            own = _ytm(str(info["id"]), fetch)
        except Exception as exc:  # noqa: BLE001
            error = exc
            log.warning("YouTube Music falló: %s", exc)
        if timed_lines(own):
            return own, "YouTube Music"
    if not title or duration <= 0:
        return (own, "YouTube Music") if own else ("", "")
    for name, service in SYNCED + PLAIN:
        if own and (name, service) in PLAIN:
            return own, "YouTube Music"
        try:
            text = service(title, artist, duration, fetch)
        except urllib.error.HTTPError as exc:
            if exc.code != 404:  # «no la tengo»
                error = exc
                log.warning("%s falló: %s", name, exc)
            continue
        except Exception as exc:  # noqa: BLE001 (un servicio caído no impide preguntar al siguiente)
            error = exc
            log.warning("%s falló: %s", name, exc)
            continue
        if text:
            return text, name
    if own:
        return own, "YouTube Music"
    if error:
        raise error
    return "", ""


def timed_lines(lrc: str) -> list[tuple[str, int]]:
    """[(texto, milisegundos)] para la etiqueta SYLT."""
    lines = []
    for raw in lrc.splitlines():
        marks = _MARCA.findall(raw)
        text = _MARCA.sub("", raw).strip()
        lines += [(text, int(int(m) * 60_000 + float(s) * 1000)) for m, s in marks]
    return sorted(lines, key=lambda x: x[1])


def save(path: str, lrc: str) -> str:
    """Mete la letra en la canción y escribe el .lrc. Devuelve la ruta del .lrc ("" si no se pudo escribir)."""
    try:
        if path.lower().endswith(".mp3"):
            from mutagen.id3 import ID3, SYLT, USLT, ID3NoHeaderError

            try:
                tags = ID3(path)
            except ID3NoHeaderError:
                tags = ID3()
            tags.setall("USLT", [USLT(encoding=3, lang="und", desc="", text=lrc)])
            tags.delall("SYLT")
            if timed_lines(lrc):
                tags.add(SYLT(encoding=3, lang="und", format=2, type=1, desc="", text=timed_lines(lrc)))
            tags.save(path, v2_version=3)
        elif path.lower().endswith((".m4a", ".mp4")):
            from mutagen.mp4 import MP4

            tags = MP4(path)
            if tags.tags is None:
                tags.add_tags()
            tags["\xa9lyr"] = [lrc]
            tags.save()
    except Exception:
        log.exception("No se pudo guardar la letra dentro de %s", path)
    if not timed_lines(lrc):
        return ""  # sin tiempos no hay .lrc que valga
    target = os.path.splitext(path)[0] + ".lrc"
    try:
        if not os.path.exists(target):
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(lrc)
            return target
    except OSError:
        log.exception("No se pudo escribir %s", target)
    return ""


def readable(lrc: str) -> str:
    """La letra para leerla en pantalla: sin las marcas de tiempo."""
    return "\n".join(_MARCA.sub("", line).strip() for line in lrc.splitlines())


def remove(path: str) -> None:
    """Quita la letra de dentro de la canción (cuando no es la que toca)."""
    if path.lower().endswith(".mp3"):
        from mutagen.id3 import ID3

        tags = ID3(path)
        tags.delall("USLT")
        tags.delall("SYLT")
        tags.save(path, v2_version=3)
    elif path.lower().endswith((".m4a", ".mp4")):
        from mutagen.mp4 import MP4

        tags = MP4(path)
        if tags.tags is not None and "\xa9lyr" in tags:
            del tags["\xa9lyr"]
            tags.save()

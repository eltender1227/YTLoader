# -*- coding: utf-8 -*-
"""
Letra de las canciones, en este orden: YouTube Music (si el enlace es de YouTube), LRCLIB, NetEase y Kugou (con
tiempos); si nadie los tiene, el texto de YouTube Music, LRCLIB o lyrics.ovh.
Viene de la versión de Android (android/ytloader_core/letras.py). Cambios de la de PC: el título y la duración se
comprueban en TODOS los demás servicios (YouTube Music va por el ID del video), a Kugou ya no se le manda la
duración, y si no se puede guardar, se dice. A los servicios solo se les manda el título, el artista o el ID del video.
Si algo falla, la canción queda igual.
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

log = logging.getLogger("ytl_mds.letras")
API = "https://lrclib.net/api/search"
MARGEN = 4.0  # segundos de diferencia: con más, los tiempos ya no cuadran
_RUIDO = re.compile(r"\s*[\(\[【][^\)\]】]*(official|oficial|video|audio|lyric|letra|visuali[sz]er|remaster|\bhd\b|\b4k\b|\bm/?v\b)[^\)\]】]*[\)\]】]", re.I)
_MARCA = re.compile(r"\[(\d{1,3}):(\d{2}(?:\.\d{1,3})?)\]")
_COLA = {"official", "oficial", "video", "videoclip", "clip", "audio", "lyric", "lyrics", "letra", "visualizer", "visualiser",
         "remaster", "remastered", "remasterizado", "version", "hd", "hq", "4k", "mv", "music"}
_FEAT = re.compile(r"\s+(feat|ft|featuring)\b\.?.*$", re.I)
_CANAL = re.compile(r"\s*(- Topic|VEVO|Official)$", re.I)
CON_ETIQUETA = (".mp3", ".m4a", ".mp4")  # donde la letra cabe dentro del archivo
_CREDITOS = re.compile(r"(作词|作曲|编曲|制作人|纯音乐|(lyrics|composed|written|produced|arranged) by)\s*[:：]?", re.I)


def title_and_artist(info: dict) -> tuple[str, str]:
    """Los datos de música de la página; si no vienen, «Artista - Título» sacado del nombre del video."""
    title = str(info.get("track") or "").strip()
    artist = str(info.get("artist") or "").split(",")[0].strip()
    if not title:
        title = _RUIDO.sub("", str(info.get("title") or "")).strip()
        title = _sin_cola(re.split(r"\s*[|｜]\s*", title)[0]) or title
        parts = re.split(r"\s+[-–—]\s+", title, maxsplit=1)
        if len(parts) == 2:
            artist, title = artist or parts[0].strip(), parts[1].strip()
    if not artist:
        artist = _CANAL.sub("", str(info.get("uploader") or info.get("channel") or "")).strip()
    return title, artist


def _sin_cola(text: str) -> str:
    """«Ojos Así Official Video» → «Ojos Así» (sin dejarlo nunca vacío)."""
    words = text.split()
    while len(words) > 1 and (words[-1].strip("-–—.,:").lower() in _COLA or not _norm(words[-1])
                              or (words[-1].isdigit() and words[-2].lower().startswith("remaster"))):
        words.pop()
    return " ".join(words)


def _get(url: str, body: dict | None = None, timeout: float = 8.0):
    headers = {"User-Agent": "YTLoader"}
    data = None
    if body is not None:  # YouTube Music pregunta con POST
        data = json.dumps(body).encode()
        headers.update({"Content-Type": "application/json", "Origin": "https://music.youtube.com"})
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (https fijo)
        return json.loads(response.read(2_000_000))


def _url(base: str, **query) -> str:
    return base + "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v != ""})


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text).lower())
    return "".join(c for c in text if c.isalnum())


# ---- YouTube Music (la misma API que usa su web y su app; no hace falta sesión ni clave)
_YTM = "https://music.youtube.com/youtubei/v1/"
_YTM_WEB = ("WEB_REMIX", "1.20241211.01.00")
_YTM_APP = ("ANDROID_MUSIC", "7.21.50")  # la app es la que da los tiempos
_ID = re.compile(r"(?:youtu\.be/|/shorts/|/live/|[?&]v=)([\w-]{11})(?![\w-])")


def video_id(url: str) -> str:
    """El ID de un enlace de un video de YouTube ("" si no es de YouTube)."""
    host = (urllib.parse.urlsplit(str(url)).hostname or "").lower()
    if not (host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")):
        return ""
    found = _ID.search(str(url))
    return found.group(1) if found else ""


def _walk(node, key: str):
    """Todos los valores de una clave, a cualquier profundidad (la respuesta cambia de forma a menudo)."""
    if isinstance(node, dict):
        if key in node:
            yield node[key]
        for value in node.values():
            yield from _walk(value, key)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value, key)


def _ytm(endpoint: str, client: tuple, fetch, **body):
    body["context"] = {"client": {"clientName": client[0], "clientVersion": client[1], "hl": "en"}}
    return fetch(f"{_YTM}{endpoint}?prettyPrint=false", body)


def _ytm_page(vid: str, client: tuple, fetch):
    """La pestaña «Letra» del video en YouTube Music (None si no tiene)."""
    watch = _ytm("next", _YTM_WEB, fetch, videoId=vid)
    page = next((b for b in _walk(watch, "browseId") if str(b).startswith("MPLY")), "")
    return _ytm("browse", client, fetch, browseId=page) if page else None


def _ytm_timed(vid: str, fetch) -> str:
    for rows in _walk(_ytm_page(vid, _YTM_APP, fetch), "timedLyricsData"):
        lines = []
        for row in rows:
            cs = int((row.get("cueRange") or {}).get("startTimeMilliseconds") or 0) // 10
            text = str(row.get("lyricLine") or "").strip()
            lines.append(f"[{cs // 6000:02}:{cs // 100 % 60:02}.{cs % 100:02}]{'' if text == '♪' else text}")
        if len(timed_lines("\n".join(lines))) > 1 and any(x.split("]", 1)[1] for x in lines):
            return "\n".join(lines)
    return ""


def _ytm_plain(vid: str, fetch) -> str:
    for client in (_YTM_APP, _YTM_WEB):
        for shelf in _walk(_ytm_page(vid, client, fetch), "musicDescriptionShelfRenderer"):
            runs = ((shelf or {}).get("description") or {}).get("runs") or []
            text = "".join(str(run.get("text") or "") for run in runs).replace("\r\n", "\n").strip()
            if text:
                return text
    return ""


def _clave(title: str) -> str:
    """El título sin paréntesis, «feat.» ni coletillas, para compararlo."""
    text = _FEAT.sub("", re.sub(r"[\(\[（【][^\)\]）】]*[\)\]）】]", " ", str(title)))
    return _norm(_sin_cola(text)) or _norm(title)


def _same(a: str, b: str) -> bool:
    """¿Es el mismo título? Igual, no «parecido»: «One» no es «One More Time» aunque duren lo mismo."""
    return bool(_clave(a)) and _clave(a) == _clave(b)


def _fits(items, title, artist, duration, read) -> list:
    """Los resultados con el mismo título y duración; primero los del mismo artista y los de tiempo más justo.
    read(item) -> (título, artista, segundos)."""
    good = []
    for item in items or []:
        name, singer, seconds = read(item)
        diff = abs(float(seconds or 0) - duration)
        if diff <= MARGEN and _same(title, name):
            a, b = _norm(artist), _norm(singer)
            good.append((not (a and b and (a in b or b in a)), diff, len(good), item))
    return [g[3] for g in sorted(good, key=lambda g: g[:3])]


def _lrclib_items(title: str, artist: str, fetch):
    for query in ({"track_name": title, "artist_name": artist}, {"q": f"{artist} {title}".strip()}):
        yield [i for i in fetch(_url(API, **query)) or [] if isinstance(i, dict)]


def _de_lrclib(item):
    return item.get("trackName") or "", item.get("artistName") or "", item.get("duration")


def _lrclib(title, artist, duration, fetch) -> str:
    for items in _lrclib_items(title, artist, fetch):
        for item in _fits(items, title, artist, duration, _de_lrclib):
            if timed_lines(str(item.get("syncedLyrics") or "")):
                return str(item["syncedLyrics"])
    return ""


def _netease(title, artist, duration, fetch) -> str:
    found = fetch(_url("https://music.163.com/api/search/get", s=f"{artist} {title}".strip(), type=1, limit=10))
    songs = ((found or {}).get("result") or {}).get("songs")
    for song in _fits(songs, title, artist, duration, lambda s: (
            s.get("name") or "", " ".join(str(a.get("name") or "") for a in s.get("artists") or []),
            float(s.get("duration") or 0) / 1000)):
        data = fetch(_url("https://music.163.com/api/song/lyric", id=song["id"], lv=1, tv=-1))
        lrc = str(((data or {}).get("lrc") or {}).get("lyric") or "")
        lrc = "\n".join(line for line in lrc.splitlines() if not _CREDITOS.search(line))
        if len(timed_lines(lrc)) > 3:
            return lrc
    return ""


def _kugou(title, artist, duration, fetch) -> str:
    found = fetch(_url("https://krcs.kugou.com/search", ver=1, man="yes", client="mobi",
                       keyword=f"{artist} - {title}" if artist else title))
    for item in _fits((found or {}).get("candidates"), title, artist, duration, lambda i: (
            i.get("song") or "", i.get("singer") or "", float(i.get("duration") or 0) / 1000)):
        data = fetch(_url("https://lyrics.kugou.com/download", ver=1, client="pc", id=item["id"],
                          accesskey=item["accesskey"], fmt="lrc", charset="utf8"))
        lrc = base64.b64decode((data or {}).get("content") or "").decode("utf-8-sig", "replace")
        lrc = "\n".join(line for line in lrc.splitlines() if _MARCA.match(line) and not _CREDITOS.search(line))
        if len(timed_lines(lrc)) > 3:
            return lrc
    return ""


def _lrclib_plain(title, artist, duration, fetch) -> str:
    for items in _lrclib_items(title, artist, fetch):
        for item in _fits(items, title, artist, duration, _de_lrclib):
            if item.get("plainLyrics"):
                return str(item["plainLyrics"])
    return ""


def _ovh(title, artist, duration, fetch) -> str:
    if not artist:
        return ""
    # La letra viene sin duración: antes se mira en su buscador que exista esa canción con ese título y esa duración.
    found = fetch("https://api.lyrics.ovh/suggest/" + urllib.parse.quote(f"{artist} {title}", safe=""))
    if not _fits((found or {}).get("data"), title, artist, duration, lambda s: (
            s.get("title") or "", (s.get("artist") or {}).get("name") or "", s.get("duration"))):
        return ""
    path = "/".join(urllib.parse.quote(x, safe="") for x in (artist, title))
    return str((fetch("https://api.lyrics.ovh/v1/" + path) or {}).get("lyrics") or "").strip()


YTM = "YouTube Music"  # va por el ID del video: no necesita título ni duración
SYNCED = ((YTM, _ytm_timed), ("LRCLIB", _lrclib), ("NetEase", _netease), ("Kugou", _kugou))
PLAIN = ((YTM, _ytm_plain), ("LRCLIB", _lrclib_plain), ("lyrics.ovh", _ovh))


class SinConexion(Exception):
    """Nadie tenía la letra y algún servicio no contestó; el texto dice cuáles."""


def find(info: dict, fetch=_get, detener=lambda: False, skip=()) -> tuple[str, str]:
    """(letra, servicio). Con marcas de tiempo si alguno la tiene; si no, el texto solo. ("", "") si nadie la tiene.
    Si no se encontró y algún servicio falló, SinConexion. Si detener() dice que sí, no se pregunta a nadie más."""
    title, artist = title_and_artist(info)
    duration = float(info.get("duration") or 0)
    vid = str(info.get("video_id") or "")
    by_title = bool(title) and duration > 0
    if not by_title and not vid:
        return "", ""
    failed: list[str] = []
    memo: dict = {}

    def ask(url: str, body: dict | None = None):
        """Cada dirección se pide una sola vez, conteste o falle (LRCLIB se usa dos veces)."""
        if detener():
            raise InterruptedError
        key = url if body is None else url + json.dumps(body, sort_keys=True)
        if key not in memo:
            try:
                memo[key] = fetch(url) if body is None else fetch(url, body)
            except Exception as exc:  # noqa: BLE001
                memo[key] = exc
        if isinstance(memo[key], Exception):
            raise memo[key]
        return memo[key]

    for name, service in SYNCED + PLAIN:
        if name in skip or not (vid if name == YTM else by_title):
            continue
        try:
            text = service(vid, ask) if name == YTM else service(title, artist, duration, ask)
        except InterruptedError:
            break
        except Exception as exc:  # noqa: BLE001 (un servicio caído no impide preguntar al siguiente)
            if not (isinstance(exc, urllib.error.HTTPError) and exc.code == 404):  # 404 = «no la tengo»
                if name not in failed:
                    failed.append(name)
                log.info("%s falló: %s", name, exc)
            continue
        if text:
            return text, name
    if failed:
        raise SinConexion(", ".join(failed))
    return "", ""


def timed_lines(lrc: str) -> list[tuple[str, int]]:
    """[(texto, milisegundos)] para la etiqueta SYLT."""
    lines = []
    for raw in lrc.splitlines():
        marks = _MARCA.findall(raw)
        text = _MARCA.sub("", raw).strip()
        lines += [(text, int(int(m) * 60_000 + float(s) * 1000)) for m, s in marks]
    return sorted(lines, key=lambda x: x[1])


def save(path: str, lrc: str) -> tuple[bool, str]:
    """Mete la letra en la canción y escribe el .lrc si tiene tiempos (sin tocar uno que ya exista).
    Devuelve (quedó dentro del archivo, ruta del .lrc creado o ""). Si no se puede escribir, sale el error."""
    ext = os.path.splitext(path)[1].lower()
    lines = timed_lines(lrc)
    target = ""
    if lines:
        try:
            with open(os.path.splitext(path)[0] + ".lrc", "x", encoding="utf-8", newline="\n") as handle:
                handle.write(lrc)
            target = handle.name
        except FileExistsError:
            pass
    try:
        if ext == ".mp3":
            from mutagen.id3 import ID3, SYLT, USLT, ID3NoHeaderError

            try:
                tags = ID3(path)
            except ID3NoHeaderError:
                tags = ID3()
            tags.setall("USLT", [USLT(encoding=3, lang="und", desc="", text=lrc)])
            tags.delall("SYLT")
            if lines:
                tags.add(SYLT(encoding=3, lang="und", format=2, type=1, desc="", text=lines))
            tags.save(path, v2_version=3)
        elif ext in (".m4a", ".mp4"):
            from mutagen.mp4 import MP4

            tags = MP4(path)
            if tags.tags is None:
                tags.add_tags()
            tags["\xa9lyr"] = [lrc]
            tags.save()
    except Exception:  # noqa: BLE001 (abierto en otro programa, disco lleno, archivo raro…)
        log.exception("No se pudo guardar la letra dentro de %s", path)
        return False, target
    return ext in CON_ETIQUETA, target


def readable(lrc: str) -> str:
    """La letra para leerla en pantalla: sin las marcas de tiempo ni las líneas de datos ([ar:…], [ti:…])."""
    return "\n".join(_MARCA.sub("", line).strip() for line in lrc.splitlines()
                     if not re.fullmatch(r"\s*\[[a-z#]+:.*\]\s*", line, re.I)).strip()


def remove(path: str, lrc_file: str = "", lrc: str = "") -> None:
    """Quita la letra de dentro de la canción (cuando no es la que toca). El .lrc que creó save() se borra solo si
    sigue igual: si lo cambiaste, es tuyo."""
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
    _drop_lrc(lrc_file, lrc)


def _keep(record: dict, text: str, source: str) -> None:
    """Guarda la letra elegida y apunta en la ficha lo que haya que contar."""
    path, notes = record["path"], record["notes"]
    record.update(text=text, source=source)
    if source not in record["tried"]:
        record["tried"].append(source)
    inside, record["lrc"] = save(path, text)
    ext = os.path.splitext(path)[1].lower()
    if not inside:
        notes.append(f"La letra no se puede guardar dentro de un archivo {ext[1:].upper()}."
                     if ext not in CON_ETIQUETA else "No se pudo guardar la letra dentro del archivo.")
    if not timed_lines(text):
        notes.append("Esta letra no tiene tiempos: no se creó .lrc.")
    elif not record["lrc"]:
        notes.append("Ya había un .lrc junto a la canción: no se tocó.")


def another(record: dict, info: dict, fetch=None, detener=lambda: False) -> bool:
    """«Probar otra»: la letra de un servicio que aún no se ha probado. Si ninguno la tiene, se queda la que había."""
    try:
        try:
            text, source = find(info, fetch or _get, detener, skip=record["tried"])
        except SinConexion as exc:
            record["notes"] = [f"No se pudo preguntar a: {exc}. Revisa tu conexión."]
            return False
        if not text:
            record["notes"] = ["No hay otra letra en los demás servicios."]
            return False
        _drop_lrc(record["lrc"], record["text"])
        record.update(lrc="", notes=[])
        _keep(record, text, source)
        return True
    except Exception as exc:  # noqa: BLE001
        log.exception("Otra letra para %s", record["path"])
        record["notes"] = [f"No se pudo guardar la letra: {str(exc)[:120]}"]
        return False


def _drop_lrc(lrc_file: str, lrc: str) -> None:
    """Borra el .lrc que creó YTLoader, solo si sigue igual: si lo cambiaste, es tuyo."""
    if lrc_file and os.path.isfile(lrc_file):
        with open(lrc_file, encoding="utf-8", errors="replace") as handle:
            same = handle.read().splitlines() == lrc.splitlines()
        if same:
            os.remove(lrc_file)


def apply(path: str, info: dict, fetch=None, detener=lambda: False) -> dict:
    """Busca y guarda la letra de una canción ya bajada. Nunca lanza: lo que pasó queda en «notes»."""
    record = {"path": str(path), "source": "", "text": "", "lrc": "", "notes": [], "tried": []}
    notes = record["notes"]
    try:
        try:
            text, source = find(info, fetch or _get, detener)
        except SinConexion as exc:
            notes.append(f"No se pudo preguntar a: {exc}. Revisa tu conexión.")
            return record
        if not text:
            notes.append("Búsqueda cancelada." if detener() else "No se encontró la letra de esta canción.")
            return record
        _keep(record, text, source)
    except Exception as exc:  # noqa: BLE001 (la descarga ya está bien; la letra es un extra)
        log.exception("Letra de %s", path)
        notes.append(f"No se pudo guardar la letra: {str(exc)[:120]}")
    return record

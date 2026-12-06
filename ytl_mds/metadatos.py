"""JSON de información por pista y escritura de etiquetas/portada (mutagen)."""
import io
import json
import os
import re
from datetime import datetime, timezone

VERSION_ESQUEMA = 1
OBLIGATORIOS = ("titulo",)


def _limpiar(texto):
    if texto is None:
        return ""
    texto = re.sub(r"[\x00-\x1f\x7f]", "", str(texto))
    return texto.strip()


def limpiar_titulo(titulo):
    """Quita sufijos típicos: (Official Video), [HD], (Lyric Video), etc."""
    t = _limpiar(titulo)
    t = re.sub(r"\s*[\(\[][^\)\]]*(official|video|audio|lyric|lyrics|hd|4k|hq|visualizer)[^\)\]]*[\)\]]",
               "", t, flags=re.I)
    return t.strip(" -–—")


def separar_artista_titulo(titulo):
    if " - " in titulo:
        artista, resto = titulo.split(" - ", 1)
        return _limpiar(artista), _limpiar(resto)
    return "", titulo


def crear_info(info_yt, url, ruta_temporal, ruta_portada=None, album=None, numero_pista=None):
    titulo_crudo = info_yt.get("track") or info_yt.get("title") or ""
    titulo = limpiar_titulo(titulo_crudo)
    artista = info_yt.get("artist") or info_yt.get("creator") or ""
    if not artista:
        artista, titulo = separar_artista_titulo(titulo) if not info_yt.get("track") else ("", titulo)
    if not artista:
        artista = _limpiar(info_yt.get("uploader") or info_yt.get("channel") or "")
    anio = None
    fecha = str(info_yt.get("release_year") or info_yt.get("upload_date") or "")
    if len(fecha) >= 4 and fecha[:4].isdigit():
        anio = int(fecha[:4])
    return {
        "version_esquema": VERSION_ESQUEMA,
        "origen": {
            "url": url,
            "extractor": info_yt.get("extractor_key") or info_yt.get("extractor") or "",
            "fecha_consulta": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "pista": {
            "titulo": _limpiar(titulo),
            "artista": _limpiar(artista),
            "album": _limpiar(album or info_yt.get("album") or info_yt.get("playlist_title") or ""),
            "anio": anio,
            "numero_pista": numero_pista or info_yt.get("track_number"),
            "genero": _limpiar(info_yt.get("genre") or ""),
            "duracion_segundos": info_yt.get("duration"),
            "comentario": url,
        },
        "portada": {
            "url_original": info_yt.get("thumbnail") or "",
            "archivo_local": ruta_portada or "",
            "origen": "miniatura_extractor" if ruta_portada else "",
        },
        "archivo": {"formato_audio": "", "ruta_temporal": ruta_temporal},
        "estado": {"descarga": "pendiente", "verificacion": "pendiente",
                   "uniones": "pendiente", "escaneo": "pendiente"},
    }


def guardar_info(info, ruta_json):
    tmp = ruta_json + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    os.replace(tmp, ruta_json)


def leer_info(ruta_json):
    with open(ruta_json, encoding="utf-8") as f:
        return json.load(f)


def validar_para_union(info):
    """Devuelve (ok, errores, advertencias)."""
    errores, avisos = [], []
    pista = info.get("pista", {})
    for campo in OBLIGATORIOS:
        if not pista.get(campo):
            errores.append(f"Falta pista.{campo}")
    ruta = info.get("archivo", {}).get("ruta_temporal")
    if not ruta or not os.path.exists(ruta):
        errores.append("No existe archivo.ruta_temporal")
    if info.get("estado", {}).get("descarga") != "completada":
        errores.append("estado.descarga no está en 'completada'")
    for campo in ("artista", "album"):
        if not pista.get(campo):
            avisos.append(f"Sin pista.{campo}")
    return (not errores), errores, avisos


def preparar_portada(ruta_imagen, lado=500):
    """Recorta a cuadrado y reduce a lado×lado (JPEG). Devuelve bytes o None."""
    if not ruta_imagen or not os.path.exists(ruta_imagen):
        return None
    try:
        from PIL import Image
    except ImportError:
        with open(ruta_imagen, "rb") as f:
            return f.read()
    try:
        with Image.open(ruta_imagen) as im:
            im = im.convert("RGB")
            w, h = im.size
            m = min(w, h)
            im = im.crop(((w - m) // 2, (h - m) // 2, (w - m) // 2 + m, (h - m) // 2 + m))
            if m > lado:
                im = im.resize((lado, lado))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=92)
            return buf.getvalue()
    except Exception:
        return None


def escribir_etiquetas(ruta_audio, info):
    """Escribe etiquetas y portada con mutagen. Devuelve lista de advertencias."""
    try:
        import mutagen
        from mutagen.id3 import ID3, ID3NoHeaderError, TIT2, TPE1, TALB, TDRC, TRCK, TCON, COMM, APIC
        from mutagen.mp4 import MP4, MP4Cover
        from mutagen.flac import FLAC, Picture
    except ImportError:
        raise RuntimeError("Falta 'mutagen' (pip install mutagen)")

    pista = info["pista"]
    portada = preparar_portada(info.get("portada", {}).get("archivo_local"))
    avisos = []
    ext = os.path.splitext(ruta_audio)[1].lower()
    destino_tmp = ruta_audio + ".union"
    import shutil
    shutil.copy2(ruta_audio, destino_tmp)          # se escribe en copia; luego se reemplaza
    try:
        if ext == ".mp3":
            try:
                et = ID3(destino_tmp)
            except ID3NoHeaderError:
                et = ID3()
            et.delall("APIC")
            et.add(TIT2(encoding=3, text=pista["titulo"]))
            if pista.get("artista"): et.add(TPE1(encoding=3, text=pista["artista"]))
            if pista.get("album"): et.add(TALB(encoding=3, text=pista["album"]))
            if pista.get("anio"): et.add(TDRC(encoding=3, text=str(pista["anio"])))
            if pista.get("numero_pista"): et.add(TRCK(encoding=3, text=str(pista["numero_pista"])))
            if pista.get("genero"): et.add(TCON(encoding=3, text=pista["genero"]))
            if pista.get("comentario"): et.add(COMM(encoding=3, lang="spa", desc="", text=pista["comentario"]))
            if portada:
                et.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=portada))
            et.save(destino_tmp, v2_version=3)
        elif ext in (".m4a", ".mp4", ".m4b"):
            et = MP4(destino_tmp)
            et["\xa9nam"] = [pista["titulo"]]
            if pista.get("artista"): et["\xa9ART"] = [pista["artista"]]
            if pista.get("album"): et["\xa9alb"] = [pista["album"]]
            if pista.get("anio"): et["\xa9day"] = [str(pista["anio"])]
            if pista.get("genero"): et["\xa9gen"] = [pista["genero"]]
            if pista.get("numero_pista"): et["trkn"] = [(int(pista["numero_pista"]), 0)]
            if pista.get("comentario"): et["\xa9cmt"] = [pista["comentario"]]
            if portada:
                et["covr"] = [MP4Cover(portada, imageformat=MP4Cover.FORMAT_JPEG)]
            et.save()
        elif ext == ".flac":
            et = FLAC(destino_tmp)
            et["title"] = pista["titulo"]
            if pista.get("artista"): et["artist"] = pista["artista"]
            if pista.get("album"): et["album"] = pista["album"]
            if pista.get("anio"): et["date"] = str(pista["anio"])
            if portada:
                img = Picture(); img.type = 3; img.mime = "image/jpeg"; img.data = portada
                et.clear_pictures(); et.add_picture(img)
            et.save()
        else:
            avisos.append(f"Formato {ext} sin soporte de etiquetas; se deja sin cambios")
            os.remove(destino_tmp)
            return avisos
        os.replace(destino_tmp, ruta_audio)
    except Exception:
        if os.path.exists(destino_tmp):
            os.remove(destino_tmp)
        raise
    if not portada:
        avisos.append("Sin portada: se dejó el archivo sin carátula")
    return avisos

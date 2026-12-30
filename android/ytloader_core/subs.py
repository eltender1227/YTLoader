# -*- coding: utf-8 -*-
"""
Subtítulos con IA: Whisper (whisper.cpp, sin internet) escucha el video y ffmpeg mete el texto como pista del MP4.
Mismo método que la versión de PC. El modelo se descarga UNA vez y se queda en el almacenamiento de la app.
Si algo falla, el video queda como estaba.
Con NPU compatible (Hexagon, Snapdragon) el cálculo va en ella; si falla, se repite con el procesador.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.request
from pathlib import Path

log = logging.getLogger("ytloader.subs")
SUBS_OPTIONS = {"": "Sin subtítulos", "base": "Rápido", "small": "Preciso (más lento)"}
MODEL_MB = {"base": 60, "small": 190}  # tamaño aproximado de la descarga
MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{}"
ISO3 = {"es": "spa", "en": "eng", "pt": "por", "fr": "fra", "it": "ita", "de": "deu", "nl": "nld", "ru": "rus",
        "ja": "jpn", "zh": "zho", "ko": "kor", "ar": "ara", "tr": "tur", "pl": "pol", "uk": "ukr", "ca": "cat",
        "sv": "swe", "hi": "hin", "id": "ind", "vi": "vie"}


class SubsError(RuntimeError):
    """Motivo, en palabras del usuario, por el que no hay subtítulos."""


class SubsCancelled(Exception):
    pass


def model_path(folder, model: str) -> Path:
    return Path(folder) / f"ggml-{model}-q5_1.bin"


def _open(url: str):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)  # noqa: S310


def ensure_model(folder, model: str, cancelled, progress, opener=_open) -> Path:
    """Devuelve el modelo; si falta, lo descarga (a un .part, y solo vale si llegó entero)."""
    if model not in MODEL_MB:
        raise SubsError("modelo de subtítulos desconocido")
    final = model_path(folder, model)
    if final.is_file():
        return final
    part = Path(str(final) + ".part")
    try:
        final.parent.mkdir(parents=True, exist_ok=True)
        with opener(MODEL_URL.format(final.name)) as response, open(part, "wb") as out:
            total, got = int(response.headers.get("Content-Length") or 0), 0
            while True:
                if cancelled():
                    raise SubsCancelled
                block = response.read(1 << 18)
                if not block:
                    break
                out.write(block)
                got += len(block)
                progress("Descargando Whisper (solo la primera vez)", got * 100 / total if total else 0)
        with open(part, "rb") as fh:
            magic = fh.read(4)
        if (total and got != total) or magic != b"lmgg":
            raise SubsError("la descarga de Whisper llegó incompleta")
        os.replace(part, final)
        return final
    except OSError as exc:
        raise SubsError(f"no se pudo descargar Whisper ({exc})") from exc
    finally:
        if part.exists():
            part.unlink()


def npu_works(npu: dict) -> bool:
    try:
        run = subprocess.run([npu["probe"]], stdin=subprocess.DEVNULL, capture_output=True, timeout=20, env={**os.environ, **npu["env"]})
        return run.returncode == 0 and b"npu:" in run.stdout
    except (OSError, subprocess.SubprocessError):
        return False


def _run(cmd: list[str], cancelled, on_line=None, env: dict | None = None) -> tuple[int, str]:
    """Ejecuta leyendo la salida; se puede cancelar aunque el programa no escriba nada."""
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env={**os.environ, **env} if env else None)
    tail: list[str] = []

    def read() -> None:
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").strip()
            tail.append(line)
            del tail[:-20]
            if on_line is not None:
                on_line(line)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    while True:
        try:
            proc.wait(timeout=0.2)
            break
        except subprocess.TimeoutExpired:
            if cancelled():
                proc.kill()
                proc.wait()
                raise SubsCancelled from None
    reader.join(5)
    return proc.returncode, "\n".join(t for t in tail if t)


def add_subtitles(video: str, *, whisper: str, ffmpeg: str, models_dir, model: str, cancelled, progress,
                  opener=_open, npu: dict | None = None) -> tuple[str, bool]:
    """Añade al MP4 una pista de subtítulos en el idioma que se habla. Devuelve (código del idioma, ¿lo hizo la NPU?)."""
    path = Path(video)
    model_file = ensure_model(models_dir, model, cancelled, progress, opener)
    tmp = Path(tempfile.mkdtemp(prefix="ytl_whisper_", dir=models_dir))
    output = path.with_name(path.stem + ".ytl-subs" + (path.suffix or ".mp4"))
    try:
        progress("Preparando el audio", 0)
        wav, srt = tmp / "audio.wav", tmp / "subs.srt"
        code, text = _run([ffmpeg, "-y", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1",
                           "-ar", "16000", "-c:a", "pcm_s16le", str(wav)], cancelled)
        if code != 0 or not wav.is_file():
            log.warning("ffmpeg (audio): %s", text)
            raise SubsError("el video no tiene audio que se pueda leer")
        found = {"lang": "und", "npu": False}
        label = {"text": "Creando subtítulos"}

        def on_line(line: str) -> None:
            lang = re.search(r"auto-detected language:\s*([a-z]{2,3})", line)
            if lang:
                found["lang"] = lang.group(1)
            if re.search(r"using HTP\S* backend", line):
                found["npu"] = True
            pct = re.search(r"progress\s*=\s*(\d+)%", line)
            if pct:
                progress(label["text"], min(int(pct.group(1)), 100))

        threads = str(max(1, min(4, os.cpu_count() or 2)))  # más hilos usarían los núcleos lentos del celular
        args = ["-m", str(model_file), "-f", str(wav), "-l", "auto", "-osrt", "-of", str(tmp / "subs"), "-t", threads, "-pp"]
        code = 1
        if npu:
            label["text"] = "Creando subtítulos con la NPU"
            progress(label["text"], 0)
            try:
                code, text = _run([npu["cli"], *args], cancelled, on_line, npu["env"])
            except OSError as exc:
                text = str(exc)
            if code != 0 or not srt.is_file() or "-->" not in srt.read_text(encoding="utf-8", errors="replace"):
                log.warning("la NPU falló, se sigue con el procesador: %s", text)
                code = 1
                srt.unlink(missing_ok=True)
        if code != 0:
            found.update(lang="und", npu=False)
            label["text"] = "Creando subtítulos"
            progress(label["text"], 0)
            code, text = _run([whisper, *args], cancelled, on_line)
        if code != 0 or not srt.is_file():
            log.warning("whisper: %s", text)
            raise SubsError("Whisper falló en este dispositivo (puede faltar memoria)")
        if "-->" not in srt.read_text(encoding="utf-8", errors="replace"):
            raise SubsError("no se oye ninguna voz en el video")
        lang = found["lang"]
        code, text = _run([ffmpeg, "-y", "-nostdin", "-v", "error", "-i", str(path), "-i", str(srt), "-map", "0:v", "-map", "0:a",
                           "-map", "1:0", "-c", "copy", "-c:s", "srt" if path.suffix == ".mkv" else "mov_text",
                           "-metadata:s:s:0", f"language={ISO3.get(lang, lang)}", "-disposition:s:0", "default",
                           *([] if path.suffix == ".mkv" else ["-movflags", "+faststart"]), str(output)], cancelled)
        if code != 0 or not output.is_file() or output.stat().st_size <= 0:
            log.warning("ffmpeg (subtítulos): %s", text)
            raise SubsError("no se pudieron meter en el video")
        os.replace(output, path)
        return lang, found["npu"]
    except OSError as exc:
        raise SubsError(str(exc)) from exc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if output.exists():
            output.unlink()

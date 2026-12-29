#!/usr/bin/env python3
"""YTLoader Echo: tus canciones y su letra en la pantalla del Echo Show, por tu propio Wi-Fi.

Uso:  python3 ytl_echo.py /ruta/de/tu/musica
Luego, en el Echo Show: "Alexa, abre Silk" y escribe la dirección que aparece.
Mientras está abierto, cualquiera en tu mismo Wi-Fi puede ver y oír esa carpeta.
"""
from __future__ import annotations

import json
import os
import re
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AUDIO = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".opus": "audio/ogg",
         ".wav": "audio/wav", ".flac": "audio/flac"}
_MARCA = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


def songs(folder: str) -> list[str]:
    found = []
    for base, _, names in os.walk(folder):
        found += [os.path.join(base, n) for n in names if os.path.splitext(n)[1].lower() in AUDIO]
    return sorted(found, key=lambda p: os.path.basename(p).lower())


def parse(lrc: str) -> list[list]:
    """[[segundos, renglón]]; si no hay tiempos, los renglones van con None."""
    timed = []
    for raw in lrc.splitlines():
        text = _MARCA.sub("", raw).strip()
        timed += [[int(m) * 60 + float(s), text] for m, s in _MARCA.findall(raw)]
    return sorted(timed, key=lambda x: x[0]) or [[None, line] for line in lrc.strip().splitlines()]


def lyrics(path: str) -> list[list]:
    """El .lrc de al lado manda; si no, la letra guardada dentro de la canción."""
    try:
        with open(os.path.splitext(path)[0] + ".lrc", encoding="utf-8-sig", errors="replace") as handle:
            return parse(handle.read())
    except OSError:
        pass
    try:  # sin mutagen solo se pierden las letras metidas dentro
        if path.lower().endswith(".mp3"):
            from mutagen.id3 import ID3

            tags = ID3(path)
            for frame in tags.getall("SYLT"):
                if frame.format == 2 and frame.text:
                    return [[ms / 1000, text.strip()] for text, ms in frame.text]
            for frame in tags.getall("USLT"):
                return parse(frame.text)
        elif path.lower().endswith(".m4a"):
            from mutagen.mp4 import MP4

            return parse((MP4(path).tags or {}).get("\xa9lyr", [""])[0])
    except Exception:  # noqa: BLE001  (archivo sin etiquetas o dañado)
        pass
    return []


PAGE = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>YTLoader Echo</title>
<style>
*{box-sizing:border-box;margin:0}
html,body{height:100%;background:#0d0d12;color:#fff;font-family:sans-serif}
body{display:flex;flex-direction:column}
#lista{overflow:auto;flex:1;padding:8px}
#lista button{display:block;width:100%;text-align:left;font-size:22px;padding:16px;margin-bottom:6px;background:#1c1c25;color:#fff;border:0;border-radius:12px}
#sonando{display:none;flex-direction:column;flex:1;min-height:0;text-align:center}
#titulo{color:#aaa;font-size:18px;padding:10px}
#letra{flex:1;overflow:hidden;padding:40vh 24px;position:relative}
#letra p{font-size:30px;line-height:1.3;color:#666;padding:8px 0;min-height:1em}
#letra p.ya{color:#fff;font-size:40px;font-weight:bold}
#letra.fija{overflow:auto;padding-top:10px;padding-bottom:10px}
#letra.fija p{color:#ddd}
#mandos{display:flex;gap:8px;padding:8px}
#mandos button{flex:1;font-size:22px;padding:14px;border:0;border-radius:12px;background:#e53935;color:#fff}
</style>
<div id="lista"></div>
<div id="sonando"><div id="titulo"></div><div id="letra"></div>
<div id="mandos"><button id="volver">Canciones</button><button id="antes">Anterior</button>
<button id="pausa">Pausa</button><button id="sigue">Siguiente</button></div></div>
<audio id="audio"></audio>
<script>
const $ = id => document.getElementById(id), audio = $('audio'), box = $('letra');
let songs = [], now = -1, lines = [], current = -1;
async function play(i) {
  now = (i + songs.length) % songs.length;
  $('lista').style.display = 'none'; $('sonando').style.display = 'flex';
  $('titulo').textContent = songs[now];
  audio.src = 'audio/' + now; audio.play().catch(() => {});  // dentro del toque: el navegador lo permite
  const mine = now, data = await (await fetch('letra/' + mine)).json();
  if (mine !== now) return;
  lines = data.length ? data : [[null, 'Esta canción no tiene letra']];
  current = -1; box.textContent = ''; box.scrollTop = 0;
  box.className = lines[0][0] === null ? 'fija' : '';
  for (const [, text] of lines) box.appendChild(document.createElement('p')).textContent = text || '♪';
}
audio.ontimeupdate = () => {
  if (!lines.length || lines[0][0] === null) return;
  let i = -1;
  while (i + 1 < lines.length && lines[i + 1][0] <= audio.currentTime + 0.2) i++;
  if (i === current) return;
  if (box.children[current]) box.children[current].className = '';
  current = i;
  const p = box.children[i];
  if (p) { p.className = 'ya'; box.scrollTop = p.offsetTop - box.clientHeight / 2 + p.clientHeight / 2; }
  else box.scrollTop = 0;
};
audio.onended = () => play(now + 1);
audio.onplay = () => $('pausa').textContent = 'Pausa';
audio.onpause = () => $('pausa').textContent = 'Seguir';
$('pausa').onclick = () => audio.paused ? audio.play() : audio.pause();
$('antes').onclick = () => play(now - 1);
$('sigue').onclick = () => play(now + 1);
$('volver').onclick = () => { $('sonando').style.display = 'none'; $('lista').style.display = 'block'; };
fetch('canciones').then(r => r.json()).then(list => {
  songs = list;
  list.forEach((name, i) => { const b = $('lista').appendChild(document.createElement('button'));
    b.textContent = name; b.onclick = () => play(i); });
  if (!list.length) $('lista').textContent = 'No hay música en esa carpeta.';
});
</script></html>
"""


def make_server(folder: str, port: int = 8765) -> ThreadingHTTPServer:
    paths = songs(folder)  # solo se sirve lo que está en esta lista, por número

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def send(self, data: bytes, kind: str):
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def send_json(self, value):
            self.send(json.dumps(value).encode(), "application/json")

        def do_GET(self):
            what, _, number = self.path.split("?")[0].lstrip("/").partition("/")
            if what == "":
                return self.send(PAGE.encode(), "text/html; charset=utf-8")
            if what == "canciones":
                return self.send_json([os.path.splitext(os.path.basename(p))[0] for p in paths])
            if what not in ("letra", "audio") or not number.isdecimal() or int(number) >= len(paths):
                return self.send_error(404)
            path = paths[int(number)]
            if what == "letra":
                return self.send_json(lyrics(path))
            self.send_audio(path)

        def send_audio(self, path):
            size = os.path.getsize(path)
            start, end = 0, size - 1
            asked = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
            if asked and any(asked.groups()):
                first, last = asked.groups()
                if first:
                    start, end = int(first), min(int(last or end), end)
                else:
                    start = max(size - int(last), 0)
                if start > end:
                    return self.send_error(416)
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            else:
                self.send_response(200)
            self.send_header("Content-Type", AUDIO[os.path.splitext(path)[1].lower()])
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            self.end_headers()
            try:
                with open(path, "rb") as handle:
                    handle.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = handle.read(min(65536, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass  # el navegador salta de canción y corta la descarga

    return ThreadingHTTPServer(("0.0.0.0", port), Handler)


def local_ip() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.168.1.1", 9))  # UDP: no envía nada, solo elige la interfaz
            return probe.getsockname()[0]
        except OSError:
            return "127.0.0.1"


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    server = make_server(folder)
    print(f"{len(songs(folder))} canciones. En el Echo Show abre:  http://{local_ip()}:{server.server_port}")
    print("Para cerrar: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

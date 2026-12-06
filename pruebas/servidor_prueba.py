"""Servidor HTTP de prueba: con rangos, sin rangos y con fallos inyectados."""
import hashlib, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATOS = os.urandom(23 * 1024 * 1024 + 123)       # 23 MB + resto
HASH = hashlib.sha256(DATOS).hexdigest()
fallos = {"restantes": 0}


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _enviar(self, rango_ok):
        ini, fin = 0, len(DATOS) - 1
        cab = self.headers.get("Range")
        if rango_ok and cab and cab.startswith("bytes="):
            a, b = cab[6:].split("-")
            ini = int(a); fin = int(b) if b else fin
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {ini}-{fin}/{len(DATOS)}")
        else:
            self.send_response(200)
        self.send_header("Content-Length", str(fin - ini + 1))
        if rango_ok:
            self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        if self.command == "HEAD":
            return
        if fallos["restantes"] > 0 and ini > 0:
            fallos["restantes"] -= 1
            self.wfile.write(DATOS[ini:ini + 1000])      # corta a mitad
            self.wfile.flush(); self.connection.close(); return
        try:
            self.wfile.write(DATOS[ini:fin + 1])
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        self._enviar(rango_ok=not self.path.startswith("/sinrangos"))
    do_HEAD = do_GET


def iniciar():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"

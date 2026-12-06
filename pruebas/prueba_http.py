import hashlib, os, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pruebas import servidor_prueba as sp
from ytl_mds.descargadores import DescargadorHTTP, OpcionesHTTP, Cancelada

srv, base = sp.iniciar()
tmp = tempfile.mkdtemp()
sha = lambda r: hashlib.sha256(open(r, "rb").read()).hexdigest()
eventos = []

# 1) paralelo con rangos
d = DescargadorHTTP(OpcionesHTTP(workers=4), al_evento=eventos.append)
ruta = d.descargar(base + "/archivo.bin", os.path.join(tmp, "a.bin"))
assert sha(ruta) == sp.HASH, "hash paralelo distinto"
print("1) paralelo OK, eventos:", len(eventos))

# 2) servidor sin rangos -> un solo hilo
d = DescargadorHTTP(OpcionesHTTP(workers=4))
ruta = d.descargar(base + "/sinrangos.bin", os.path.join(tmp, "b.bin"))
assert sha(ruta) == sp.HASH
print("2) sin rangos OK")

# 3) fallos inyectados -> reintentos
sp.fallos["restantes"] = 3
ev = []
d = DescargadorHTTP(OpcionesHTTP(workers=4, espera_reintento=0.05), al_evento=ev.append)
ruta = d.descargar(base + "/archivo.bin", os.path.join(tmp, "c.bin"))
assert sha(ruta) == sp.HASH
reint = [e for e in ev if e.estado.name == "REINTENTANDO"]
print("3) reintentos OK:", len(reint), "reintentos")

# 4) cancelar a mitad y reanudar con el estado guardado
destino = os.path.join(tmp, "d.bin")
d = DescargadorHTTP(OpcionesHTTP(workers=2, tamaño_parte=1024*1024, tamaño_bloque=8192))
def cancelar_pronto():
    time.sleep(0.05); d.cancelar()
threading.Thread(target=cancelar_pronto).start()
try:
    d.descargar(base + "/archivo.bin", destino)
    print("4) (terminó antes de cancelar; ok)")
except Cancelada:
    print("4a) cancelada; .part existe:", os.path.exists(destino + ".part"),
          " estado:", os.path.exists(destino + ".part.json"))
    d2 = DescargadorHTTP(OpcionesHTTP(workers=2, tamaño_parte=1024*1024))
    ruta = d2.descargar(base + "/archivo.bin", destino)
    assert sha(ruta) == sp.HASH
    print("4b) reanudada OK")

# 5) pausa y reanudar
d = DescargadorHTTP(OpcionesHTTP(workers=2, tamaño_bloque=8192))
d.pausar()
threading.Thread(target=lambda: (time.sleep(0.3), d.reanudar())).start()
t0 = time.monotonic()
ruta = d.descargar(base + "/archivo.bin", os.path.join(tmp, "e.bin"))
assert sha(ruta) == sp.HASH and time.monotonic() - t0 >= 0.3
print("5) pausa/reanudar OK")
srv.shutdown()

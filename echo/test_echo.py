import json, os, tempfile, threading, urllib.error, urllib.request
import ytl_echo

with tempfile.TemporaryDirectory() as d:
    open(os.path.join(d, "Canción.mp3"), "wb").write(bytes(range(100)))
    open(os.path.join(d, "Canción.lrc"), "w", encoding="utf-8").write("[00:01.00]uno\n[01:02.50]dos\n")
    open(os.path.join(d, "secreto.txt"), "w").write("no")
    server = ytl_echo.make_server(d, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    get = lambda p, h={}: urllib.request.urlopen(urllib.request.Request(base + p, headers=h), timeout=5)
    assert json.load(get("canciones")) == ["Canción"]
    assert json.load(get("letra/0")) == [[1.0, "uno"], [62.5, "dos"]]
    part = get("audio/0", {"Range": "bytes=10-19"})
    assert part.status == 206 and part.read() == bytes(range(10, 20))
    assert get("audio/0", {"Range": "bytes=-5"}).read() == bytes(range(95, 100))
    assert get("audio/0").read() == bytes(range(100))
    for bad in ("audio/1", "audio/-1", "audio/../secreto.txt", "secreto.txt"):
        try:
            get(bad)
            raise AssertionError(bad)
        except urllib.error.HTTPError as exc:
            assert exc.code == 404, bad
    server.shutdown()
assert ytl_echo.parse("hola\nadiós") == [[None, "hola"], [None, "adiós"]]
print("BIEN")

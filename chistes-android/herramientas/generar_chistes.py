#!/usr/bin/env python3
"""Une datos/*.txt en app/src/main/assets/chistes.json (sin duplicados).

Formato de cada línea:  Categoría|Texto del chiste
Dentro del texto, « // » separa la pregunta de la respuesta (o los turnos del diálogo).
"""
import json, pathlib, sys

raiz = pathlib.Path(__file__).resolve().parent.parent
vistos, salida = set(), []
for f in sorted((raiz / "datos").glob("*.txt")):
    for n, linea in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        if not linea.strip():
            continue
        if "|" not in linea:
            sys.exit(f"{f.name}:{n}: falta «Categoría|»")
        cat, texto = (p.strip() for p in linea.split("|", 1))
        clave = " ".join(texto.lower().split())
        if clave in vistos:
            continue
        vistos.add(clave)
        partes = [p.strip() for p in texto.split(" // ")]
        salida.append({"c": cat, "t": partes})

destino = raiz / "app/src/main/assets/chistes.json"
destino.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
cats = {}
for j in salida:
    cats[j["c"]] = cats.get(j["c"], 0) + 1
print(f"{len(salida)} chistes ->", destino.relative_to(raiz))
for c, k in sorted(cats.items(), key=lambda x: -x[1]):
    print(f"  {c}: {k}")

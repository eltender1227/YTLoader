# -*- coding: utf-8 -*-
"""
YTLOADER MEMORYDUMP INFORMER: enseña qué falló. Es un programa aparte, para que salga aunque YTLoader se haya caído.
Uso:  memorydump_informer.pyw informe.txt
No envía nada a ningún sitio: el informe solo sale de tu PC si tú lo copias.
"""
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

TITULO = "YTLOADER MEMORYDUMP INFORMER"


def leer(ruta: str) -> str:
    try:
        return Path(ruta).read_text(encoding="utf-8", errors="replace")[-100_000:]
    except OSError as exc:
        return f"No se pudo leer el informe:\n{exc}"


def que_fallo(texto: str) -> str:
    """La última línea del error, que es la que dice qué pasó."""
    lineas = [ln.strip() for ln in texto.splitlines() if ln.strip()]
    return lineas[-1] if lineas else "Sin detalles."


def ventana(texto: str) -> tk.Tk:
    root = tk.Tk()
    root.title(TITULO)
    root.geometry("760x460")
    root.configure(bg="#000000")
    tk.Label(root, text=TITULO, bg="#000000", fg="#ff4d4d", font=("Consolas", 14, "bold"),
             anchor="w").pack(fill="x", padx=10, pady=(10, 0))
    tk.Label(root, text="YTLoader falló: " + que_fallo(texto), bg="#000000", fg="#ffffff", font=("Consolas", 10),
             anchor="w", justify="left", wraplength=730).pack(fill="x", padx=10, pady=(4, 8))
    pie = tk.Frame(root, bg="#000000")
    pie.pack(side="bottom", fill="x", padx=10, pady=10)
    cuerpo = tk.Text(root, bg="#000000", fg="#ffffff", font=("Consolas", 9), wrap="word", relief="solid", bd=1,
                     selectbackground="#ffffff", selectforeground="#000000")
    barra = tk.Scrollbar(root, command=cuerpo.yview)
    barra.pack(side="right", fill="y", pady=(0, 0))
    cuerpo.configure(yscrollcommand=barra.set)
    cuerpo.pack(side="left", fill="both", expand=True, padx=(10, 0))
    cuerpo.insert("1.0", texto)
    cuerpo.see("end")
    cuerpo.configure(state="disabled")
    cuerpo.bind("<Button-1>", lambda _e: cuerpo.focus_set(), add="+")

    def copiar() -> None:
        root.clipboard_clear()
        root.clipboard_append(texto)
        boton.configure(text="Copiado ✔")

    def guardar() -> None:
        ruta = filedialog.asksaveasfilename(parent=root, defaultextension=".txt",
                                            initialfile="ytloader_memorydump.txt")
        if ruta:
            Path(ruta).write_text(texto, encoding="utf-8")

    boton = tk.Button(pie, text="Copiar", width=14, command=copiar)
    boton.pack(side="left")
    tk.Button(pie, text="Guardar…", width=14, command=guardar).pack(side="left", padx=8)
    tk.Button(pie, text="Cerrar", width=14, command=root.destroy).pack(side="right")
    return root


if __name__ == "__main__":
    ventana(leer(sys.argv[1]) if len(sys.argv) > 1 else "No se recibió ningún informe.").mainloop()

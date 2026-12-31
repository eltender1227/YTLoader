# -*- coding: utf-8 -*-
"""Datos del equipo para la cabecera del registro. Todo se queda en el equipo; lo que no se pueda leer sale «?»."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys


def es_admin() -> bool:
    try:
        if os.name == "nt":
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:  # noqa: BLE001
        return False


def _salida(*cmd: str) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=20, errors="replace",
                          stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


def _ram() -> str:
    if os.name == "nt":
        import ctypes

        class Estado(ctypes.Structure):
            _fields_ = [("largo", ctypes.c_ulong), ("carga", ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ("total", "libre", "pt", "pl", "vt", "vl", "ext")]

        estado = Estado()
        estado.largo = ctypes.sizeof(estado)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado))
        total = estado.total
    elif sys.platform == "darwin":
        total = int(_salida("sysctl", "-n", "hw.memsize"))
    else:
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    return f"{total // 1048576} MB"


def _cpu() -> str:
    nombre = ""
    if os.name == "nt":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            nombre = str(winreg.QueryValueEx(key, "ProcessorNameString")[0])
    elif sys.platform == "darwin":
        nombre = _salida("sysctl", "-n", "machdep.cpu.brand_string")
    else:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as fh:
            nombre = next((ln.split(":", 1)[1] for ln in fh if ln.startswith("model name")), "")
    return f"{(nombre.strip() or platform.machine())} ({os.cpu_count() or '?'} núcleos)"


def _gpu() -> str:
    nombres: list[str] = []
    if os.name == "nt":
        import winreg
        clase = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, clase) as key:
            for i in range(16):
                try:
                    with winreg.OpenKey(key, f"{i:04d}") as sub:
                        nombres.append(str(winreg.QueryValueEx(sub, "DriverDesc")[0]))
                except OSError:
                    continue
    elif sys.platform == "darwin":
        nombres = [ln.split(":", 1)[1] for ln in _salida("system_profiler", "SPDisplaysDataType").splitlines()
                   if "Chipset Model:" in ln]
    else:
        nombres = [ln.split(": ", 1)[-1] for ln in _salida("lspci").splitlines()
                   if "VGA" in ln or "3D controller" in ln]
    return ", ".join(dict.fromkeys(n.strip() for n in nombres if n.strip())) or "?"


def _disco(carpeta: str) -> str:
    uso = shutil.disk_usage(carpeta if os.path.isdir(carpeta) else ".")
    return f"{uso.free // 1073741824} GB libres de {uso.total // 1073741824} GB"


def datos(carpeta: str) -> dict:
    """{root, system, kernel, ram, cpu, gpu, storage}"""
    def intento(funcion, *args) -> str:
        try:
            return funcion(*args)
        except Exception:  # noqa: BLE001
            return "?"

    sistema = f"{platform.system()} {platform.release()}"
    if sys.platform == "darwin":
        sistema = f"macOS {platform.mac_ver()[0]}"
    elif os.name != "nt":
        sistema = intento(lambda: platform.freedesktop_os_release()["PRETTY_NAME"])
    elif sys.getwindowsversion().build >= 22000:
        sistema = "Windows 11"          # platform.release() sigue diciendo «10»
    return {"root": es_admin(), "system": sistema,
            "kernel": platform.version() if os.name == "nt" else platform.release(),
            "ram": intento(_ram), "cpu": intento(_cpu), "gpu": intento(_gpu), "storage": intento(_disco, carpeta)}

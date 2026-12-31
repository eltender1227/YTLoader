# -*- coding: utf-8 -*-
"""
Gancho de python-for-android. Android solo deja cambiar el icono del menú de apps entre los que ya van en el APK, así que
mete las 20 plantillas del logo, cada una como un «alias» de la actividad principal. bridge.set_launcher_icon() activa uno.
También declara el servicio de la notificación de avance: buildozer no tiene opción para los que no son de Python.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ADAPTABLE = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/{0}_fondo"/>
    <foreground android:drawable="@drawable/{0}_dibujo"/>
</adaptive-icon>
"""
# «.Logo_x» = paquete de la app + Logo_x (el paquete lo pone Gradle)
ALIAS = """
        <activity-alias android:name=".{clase}" android:targetActivity="{destino}" android:exported="true"
                        android:enabled="{activo}" android:icon="@mipmap/{res}" android:label="@string/app_name">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity-alias>"""
LANZADOR = re.compile(r'<intent-filter>\s*<action android:name="android\.intent\.action\.MAIN" />\s*'
                      r'<category android:name="android\.intent\.category\.LAUNCHER" />\s*</intent-filter>')


def poner_alias(xml: str) -> str:
    from ytloader_core.logo import DEFECTO, PLANTILLAS

    if "<activity-alias" in xml:
        return xml
    destino = re.search(r'<activity\s+android:name="([^"]+)"', xml).group(1)
    xml, veces = LANZADOR.subn("", xml)
    if veces != 1:
        raise RuntimeError(f"El manifiesto cambió: {veces} filtros de inicio en vez de 1")
    alias = "".join(ALIAS.format(destino=destino, clase=clase(p["id"]), res=clase(p["id"]).lower(),
                                 activo=str(p["id"] == DEFECTO).lower()) for p in PLANTILLAS)
    return xml.replace("</application>", alias + "\n    </application>", 1)


SERVICIO = """
        <service android:name="org.ytloader.Descargando" android:exported="false"
                 android:foregroundServiceType="dataSync" />"""


def poner_servicio(xml: str) -> str:
    return xml if "org.ytloader.Descargando" in xml else xml.replace("</application>", SERVICIO + "\n    </application>", 1)


def clase(ident: str) -> str:
    return "Logo_" + ident.replace("-", "_")


def poner_imagenes(res: str) -> None:
    from ytloader_core.logo import DEFECTO, PLANTILLAS, capas_adaptables, normalizar, solo_simbolo

    for carpeta in ("mipmap", "mipmap-anydpi-v26", "drawable-xxxhdpi"):
        os.makedirs(os.path.join(res, carpeta), exist_ok=True)
    for p in PLANTILLAS:
        spec, nombre = normalizar(p), clase(p["id"]).lower()
        simbolo = solo_simbolo(spec)  # lo que se ve en Android 7
        simbolo.save(os.path.join(res, "mipmap", nombre + ".png"))
        if p["id"] == DEFECTO:
            simbolo.save(os.path.join(res, "mipmap", "icon.png"))
        fondo, dibujo = capas_adaptables(spec)
        fondo.save(os.path.join(res, "drawable-xxxhdpi", nombre + "_fondo.png"))
        dibujo.save(os.path.join(res, "drawable-xxxhdpi", nombre + "_dibujo.png"))
        with open(os.path.join(res, "mipmap-anydpi-v26", nombre + ".xml"), "w", encoding="utf-8") as fh:
            fh.write(ADAPTABLE.format(nombre))


# python-for-android tira lo compartido si la app aún está cargando (nadie escucha todavía). Guardándolo con setIntent,
# la app lo encuentra al terminar de abrir (bridge.get_shared).
ACTIVIDAD = os.path.join("src", "main", "java", "org", "kivy", "android", "PythonActivity.java")
SIN_OYENTES = "if (this.newIntentListeners == null) return;\n        this.onResume();"
GUARDAR = ("if (this.newIntentListeners == null) { setIntent(intent); return; }  // YTLoader: no perder lo compartido\n"
           "        this.onResume();")


def guardar_compartido(java: str) -> str:
    if GUARDAR in java:
        return java
    if java.count(SIN_OYENTES) != 1:
        raise RuntimeError("PythonActivity cambió: no se encontró onNewIntent")
    return java.replace(SIN_OYENTES, GUARDAR)


def before_apk_assemble(_toolchain) -> None:  # la carpeta actual es la del proyecto de Gradle
    ruta = os.path.join("src", "main", "AndroidManifest.xml")
    with open(ruta, encoding="utf-8") as fh:
        xml = poner_servicio(poner_alias(fh.read()))
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write(xml)
    poner_imagenes(os.path.join("src", "main", "res"))
    with open(ACTIVIDAD, encoding="utf-8") as fh:
        java = guardar_compartido(fh.read())
    with open(ACTIVIDAD, "w", encoding="utf-8") as fh:
        fh.write(java)

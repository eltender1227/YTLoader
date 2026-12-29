"""
El ffmpeg de python-for-android, sin lo de Android que la app no usa (aceleración de video y cámara). Con eso activado,
el programa arrastra bibliotecas del fabricante que pueden chocar con las de la app (p. ej. libcrypto) y no arrancar.
Aquí solo se convierte y se une audio y video, así que le bastan las bibliotecas básicas.
"""
from os.path import dirname, join

from pythonforandroid.recipes import ffmpeg as base

FUERA = ("--enable-jni", "--enable-mediacodec", "--enable-hwaccels")
DENTRO = ("--disable-jni", "--disable-mediacodec", "--disable-indev=android_camera")


def ajustar(flags):
    return [f for f in flags if f not in FUERA] + list(DENTRO)


class FFMpegSimple(base.FFMpegRecipe):
    patches = [join(dirname(base.__file__), p) for p in base.FFMpegRecipe.patches]  # los parches siguen en p4a

    def build_arch(self, arch):
        original = base.shprint

        def shprint(command, *args, **kwargs):
            if "--target-os=android" in args:  # la llamada a ./configure
                args = ajustar(args)
            return original(command, *args, **kwargs)

        base.shprint = shprint
        try:
            super().build_arch(arch)
        finally:
            base.shprint = original


recipe = FFMpegSimple()

"""
El ffmpeg de python-for-android, sin lo de Android que la app no usa (aceleración de video y cámara). Con eso activado,
el programa arrastra bibliotecas del fabricante que pueden chocar con las de la app (p. ej. libcrypto) y no arrancar.
Aquí solo se convierte y se une audio y video, así que le bastan las bibliotecas básicas.
OpenSSL (para https) va metido dentro: así ffmpeg no necesita libssl.so ni libcrypto.so, que se llaman como las del
sistema.
"""
from os import makedirs
from os.path import abspath, dirname, join
from shutil import copy

from pythonforandroid.recipe import Recipe
from pythonforandroid.recipes import ffmpeg as base

FUERA = ("--enable-jni", "--enable-mediacodec", "--enable-hwaccels")
DENTRO = ("--disable-jni", "--disable-mediacodec", "--disable-indev=android_camera")


def ajustar(flags):
    return [f for f in flags if f not in FUERA] + list(DENTRO)


class FFMpegSimple(base.FFMpegRecipe):
    patches = [join(dirname(base.__file__), p) for p in base.FFMpegRecipe.patches]  # los parches siguen en p4a

    def build_arch(self, arch):
        original = base.shprint
        # Una carpeta solo con las versiones estáticas, puesta la primera: el enlazador las encuentra antes que las .so
        estaticas = abspath(join(self.get_build_dir(arch.arch), "openssl-estatico"))
        makedirs(estaticas, exist_ok=True)
        openssl = Recipe.get_recipe("openssl", self.ctx).get_build_dir(arch.arch)
        for name in ("libssl.a", "libcrypto.a"):
            copy(join(openssl, name), estaticas)

        def shprint(command, *args, **kwargs):
            if "--target-os=android" in args:  # la llamada a ./configure
                args = ajustar(args)
                env = kwargs["_env"]  # el mismo entorno lo usa luego make
                env["LDFLAGS"] = f"-L{estaticas} -Wl,--exclude-libs,libssl.a:libcrypto.a " + env["LDFLAGS"]
            return original(command, *args, **kwargs)

        base.shprint = shprint
        try:
            super().build_arch(arch)
        finally:
            base.shprint = original


recipe = FFMpegSimple()

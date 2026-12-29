"""
whisper.cpp (subtítulos con IA) para python-for-android. Genera ejecutables, no bibliotecas: se llaman lib*.so porque
Android solo permite ejecutar archivos de la carpeta de bibliotecas nativas.
  libwhisperbin.so   cualquier procesador
  libwhisperfast.so  procesadores con fp16 + dotprod (casi todos desde 2018): varias veces más rápido
"""
from multiprocessing import cpu_count
from os.path import join

import sh
from pythonforandroid.logger import shprint
from pythonforandroid.recipe import Recipe
from pythonforandroid.util import current_directory, ensure_dir


class WhisperCppRecipe(Recipe):
    version = "1.9.6"
    url = "https://github.com/ggml-org/whisper.cpp/archive/refs/tags/v{version}.tar.gz"
    built_libraries = {"libwhisperbin.so": "out", "libwhisperfast.so": "out"}

    def build_arch(self, arch):
        source = self.get_build_dir(arch.arch)
        env = self.get_recipe_env(arch)
        for name in ("CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS", "CC", "CXX", "LDSHARED"):
            env.pop(name, None)  # lo decide el toolchain oficial del NDK
        ensure_dir(join(source, "out"))
        variants = {"libwhisperbin.so": [], "libwhisperfast.so": []}
        if arch.arch == "arm64-v8a":
            variants["libwhisperfast.so"] = ["-DGGML_CPU_ARM_ARCH=armv8.2-a+fp16+dotprod"]
        with current_directory(source):
            for output, extra in variants.items():
                folder = "build-" + output[3:-3]
                shprint(sh.Command("cmake"), "-S", ".", "-B", folder,
                        "-DCMAKE_TOOLCHAIN_FILE=" + join(self.ctx.ndk_dir, "build", "cmake", "android.toolchain.cmake"),
                        f"-DANDROID_ABI={arch.arch}", f"-DANDROID_PLATFORM=android-{self.ctx.ndk_api}",
                        "-DANDROID_STL=c++_static", "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF",
                        "-DGGML_NATIVE=OFF", "-DGGML_OPENMP=OFF", "-DWHISPER_BUILD_TESTS=OFF",
                        "-DWHISPER_BUILD_SERVER=OFF", *extra, _env=env)
                shprint(sh.Command("cmake"), "--build", folder, "--target", "whisper-cli", "-j", str(cpu_count()), _env=env)
                shprint(sh.cp, join(folder, "bin", "whisper-cli"), join("out", output))


recipe = WhisperCppRecipe()

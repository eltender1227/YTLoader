"""
QuickJS-ng para python-for-android: el motor de JavaScript que yt-dlp necesita para YouTube. Genera un ejecutable con
nombre de biblioteca porque Android solo permite ejecutar archivos de la carpeta de bibliotecas nativas.
"""
from multiprocessing import cpu_count
from os.path import join

import sh
from pythonforandroid.logger import shprint
from pythonforandroid.recipe import Recipe
from pythonforandroid.util import current_directory, ensure_dir


class QuickJsRecipe(Recipe):
    version = "0.19.0"
    url = "https://github.com/quickjs-ng/quickjs/archive/refs/tags/v{version}.tar.gz"
    sha256sum = "99e20b45dc75293abad3a795957de1a5302e16bdbc707c93550aaf20c9891baf"
    built_libraries = {"libqjsbin.so": "out"}

    def build_arch(self, arch):
        source = self.get_build_dir(arch.arch)
        env = self.get_recipe_env(arch)
        for name in ("CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS", "CC", "CXX", "LDSHARED"):
            env.pop(name, None)  # lo decide el toolchain oficial del NDK
        ensure_dir(join(source, "out"))
        with current_directory(source):
            shprint(sh.Command("cmake"), "-S", ".", "-B", "build-qjs",
                    "-DCMAKE_TOOLCHAIN_FILE=" + join(self.ctx.ndk_dir, "build", "cmake", "android.toolchain.cmake"),
                    f"-DANDROID_ABI={arch.arch}", f"-DANDROID_PLATFORM=android-{self.ctx.ndk_api}",
                    "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF", _env=env)
            shprint(sh.Command("cmake"), "--build", "build-qjs", "--target", "qjs_exe", "-j", str(cpu_count()), _env=env)
            shprint(sh.cp, join("build-qjs", "qjs"), join("out", "libqjsbin.so"))


recipe = QuickJsRecipe()

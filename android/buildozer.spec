[app]
title = YTLoader
package.name = ytloader
package.domain = org.ytloader
source.dir = .
source.include_exts = py,png,jpg,json,xml
source.exclude_dirs = tests, recipes, npu, libs, bin, .buildozer
version = 0.2.0

# yt-dlp y mutagen son Python puro. «ffmpeg» + «av_codecs» compilan ffmpeg con libshine (MP3) dentro del APK:
# permite MP3 y video 1080p. Sin esas dos recetas la app sigue funcionando (música en M4A, video ya mezclado).
requirements = python3,kivy==2.3.1,pyjnius,android,openssl,certifi,mutagen,yt-dlp,av_codecs,ffmpeg,whispercpp

orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/icon.png

android.permissions = INTERNET,ACCESS_NETWORK_STATE,POST_NOTIFICATIONS
android.api = 34
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True
# versión fija de python-for-android, para que la compilación no cambie sola
p4a.branch = v2026.05.09
# whisper.cpp (subtítulos con IA)
# NPU de Snapdragon: lo genera npu/compilar.sh (sin esos archivos la app usa el procesador)
android.add_libs_arm64_v8a = libs/arm64-v8a/*.so
p4a.local_recipes = ./recipes
android.manifest.intent_filters = intent_filters.xml

[buildozer]
log_level = 2
warn_on_root = 1

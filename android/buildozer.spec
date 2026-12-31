[app]
title = YTLoader
package.name = YTLoader
package.domain = com.eltender1227
source.dir = .
source.include_exts = py,png,jpg,json,xml,mp3,txt
source.exclude_dirs = tests, recipes, java, npu, libs, bin, .buildozer
# 0.5.0: letra de las canciones (YouTube Music, LRCLIB, NetEase, Kugou, lyrics.ovh)
version = 0.5.3

# yt-dlp y mutagen son Python puro. «ffmpeg» + «av_codecs» compilan ffmpeg con libshine (MP3) dentro del APK:
# permite MP3 y video 1080p. Sin esas dos recetas la app sigue funcionando (música en M4A, video ya mezclado).
requirements = python3,kivy==2.3.1,pillow,pyjnius,android,openssl,certifi,mutagen,yt-dlp==2026.12.12,yt-dlp-ejs==0.9.0,av_codecs,ffmpeg,whispercpp,quickjs

orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/icon.png
icon.adaptive_foreground.filename = %(source.dir)s/icon_dibujo.png
icon.adaptive_background.filename = %(source.dir)s/icon_fondo.png
presplash.filename = %(source.dir)s/presplash.png
android.presplash_color = #121214

android.permissions = INTERNET,ACCESS_NETWORK_STATE,POST_NOTIFICATIONS,FOREGROUND_SERVICE,FOREGROUND_SERVICE_DATA_SYNC,WAKE_LOCK,REQUEST_INSTALL_PACKAGES
# notificación con el avance (el servicio lo declara logo_hook.py)
android.add_src = java
android.api = 34
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True
# versión fija de python-for-android, para que la compilación no cambie sola
p4a.branch = v2026.05.09
# whisper.cpp (subtítulos con IA)
# NPU de Snapdragon: lo genera npu/compilar.sh (sin esos archivos la app usa el procesador)
android.add_libs_arm64_v8a = libs/arm64-v8a/*.so
# mete en el APK los iconos de las plantillas del logo
p4a.hook = ./logo_hook.py
p4a.local_recipes = ./recipes
android.manifest.intent_filters = intent_filters.xml

[buildozer]
log_level = 2
warn_on_root = 1

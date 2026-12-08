[app]
title = YTLoader
package.name = minionpapoi
package.domain = com.ElTender1227
source.dir = .
source.include_exts = py,png,jpg,json,xml,txt
source.exclude_dirs = tests, bin, .buildozer, javasrc
version = 0.1.0

# yt-dlp y mutagen son Python puro. Sin ffmpeg: MP3 con jump3r y video 1080p+ unido con MediaMuxer (javasrc/).
# Opcional: añade «pillow» para recortar la carátula a cuadrado (necesita compilarse y alarga la construcción).
requirements = python3,kivy==2.3.1,filetype,pyjnius,android,certifi,mutagen,yt-dlp

orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/icon.png

android.permissions = INTERNET,ACCESS_NETWORK_STATE,POST_NOTIFICATIONS,WRITE_EXTERNAL_STORAGE
android.api = 34
android.build_tools_version = 34.0.0
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.ndk = 25b
p4a.branch = v2024.01.21
android.accept_sdk_license = True
android.manifest.intent_filters = intent_filters.xml

# Alternativa a ffmpeg: unir video+audio (MediaMuxer) y convertir a MP3 (LAME en Java, jump3r, LGPL)
android.add_src = javasrc
android.gradle_dependencies = de.sciss:jump3r:1.0.5

[buildozer]
log_level = 2
warn_on_root = 1

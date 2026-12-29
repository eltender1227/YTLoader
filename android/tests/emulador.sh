#!/usr/bin/env bash
# Instala el APK en el emulador, comparte un enlace como lo haría YouTube y guarda capturas y registro.
set -euo pipefail
APP=com.eltender1227.YTLoader
mkdir -p capturas
foto() { adb exec-out screencap -p > "capturas/$1.png"; }
trap 'adb logcat -d -s python:* AndroidRuntime:* > capturas/registro.txt || true' EXIT
adb install -g apk/*.apk
adb shell cmd package resolve-activity --brief -c android.intent.category.LAUNCHER $APP | grep Logo_clasico  # el icono del menú abre la app
adb shell am start -W -n $APP/org.kivy.android.PythonActivity
sleep 45; foto 1-inicio
adb shell am start -W -a android.intent.action.SEND -t text/plain \
  --es android.intent.extra.TEXT "https://youtu.be/jNQXAC9IVRw" -n $APP/org.kivy.android.PythonActivity
sleep 8; foto 2-compartir
adb shell pidof $APP   # falla si la app se cerró

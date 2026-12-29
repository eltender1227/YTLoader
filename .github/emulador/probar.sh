#!/usr/bin/env bash
# Celular virtual: instala un APK ya compilado, prueba ffmpeg dentro de la app y comparte un enlace como lo haría YouTube.
set -uo pipefail
APP=org.ytloader.ytloader
mkdir -p capturas
exec > >(tee capturas/resultado.txt) 2>&1
foto() { adb exec-out screencap -p > "capturas/$1.png"; }
falla=0
echo "== Android $(adb shell getprop ro.build.version.release), ABI $(adb shell getprop ro.product.cpu.abilist)"
adb install -g apk/*.apk || { echo "NO SE INSTALA"; exit 1; }
LIB="$(adb shell pm dump $APP | grep -m1 nativeLibraryDir | cut -d= -f2 | tr -d '\r')/arm64"
adb shell ls "$LIB" | grep -q ffmpegbin || LIB="${LIB%/arm64}"
echo "== bibliotecas en $LIB"
python3 - <<'P'
import math, struct, wave
w = wave.open("tono.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b"".join(struct.pack("<hh", *[int(9000 * math.sin(i * 440 * 6.283185 / 44100))] * 2) for i in range(44100 * 3))); w.close()
P
adb push tono.wav /data/local/tmp/tono.wav >/dev/null; adb shell chmod 644 /data/local/tmp/tono.wav
en_app() { adb shell "run-as $APP sh -c 'LD_LIBRARY_PATH=$LIB $*'"; echo "  (código $?)"; }
echo "== ffmpeg: codificadores"; en_app "$LIB/libffmpegbin.so -hide_banner -encoders 2>&1 | grep -iE \"mp3|CANNOT|error\""
echo "== ffmpeg: convertir a MP3"; en_app "$LIB/libffmpegbin.so -y -nostdin -v error -i /data/local/tmp/tono.wav -c:a libshine -b:a 192k prueba.mp3 2>&1; wc -c prueba.mp3"
adb shell "run-as $APP sh -c 'test -s prueba.mp3'" && echo "FFMPEG: BIEN" || { echo "FFMPEG: FALLA"; falla=1; }
echo "== QuickJS"; en_app "$LIB/libqjsbin.so -e \"console.log(1+1)\" 2>&1"

echo "== la app: compartir un enlace y descargar"
adb logcat -c
adb shell am start -W -n $APP/org.kivy.android.PythonActivity >/dev/null
sleep 60; foto 1-inicio
adb shell am start -W -a android.intent.action.SEND -t text/plain \
  --es android.intent.extra.TEXT "https://youtu.be/jNQXAC9IVRw" -n $APP/org.kivy.android.PythonActivity >/dev/null
sleep 12; foto 2-compartir
# «Descargar» es el botón de color más ancho y más bajo del diálogo
TOQUE=$(python3 - <<'P'
from PIL import Image
im = Image.open("capturas/2-compartir.png").convert("RGB"); W, H = im.size
filas = [y for y in range(H) if sum(1 for x in range(0, W, 4) if all(abs(a - b) < 14 for a, b in zip(im.getpixel((x, y)), (43, 212, 166)))) * 4 > W * .6]
if filas:
    y = max(filas); ini = y
    while ini - 1 in filas: ini -= 1
    print(W // 2, (ini + y) // 2)
P
)
echo "tocar Descargar en: ${TOQUE:-no encontrado}"
if [ -n "$TOQUE" ]; then adb shell input tap $TOQUE; sleep 20; foto 3-descargando; sleep 100; foto 4-final; fi
adb shell pidof $APP >/dev/null && echo "la app sigue abierta" || { echo "LA APP SE CERRÓ"; falla=1; }
echo "== archivos"; adb shell "run-as $APP find files -name '*.mp3' -o -name '*.m4a' -o -name '*.part'" ; adb shell ls -R /sdcard/Music
adb logcat -d -s python:* AndroidRuntime:* > capturas/registro.txt
grep -iE 'ffmpeg|error|Traceback' capturas/registro.txt | tail -30
exit $falla

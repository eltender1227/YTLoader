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
LIB="$(adb shell pm path $APP | grep -m1 base.apk | sed 's/^package://; s#/base.apk##' | tr -d '\r')/lib/arm64"
echo "== bibliotecas en $LIB"; adb shell ls "$LIB" | tr '\n' ' '; echo
python3 - <<'P'
import math, struct, wave
w = wave.open("tono.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b"".join(struct.pack("<hh", *[int(9000 * math.sin(i * 440 * 6.283185 / 44100))] * 2) for i in range(44100 * 3))); w.close()
P
adb push tono.wav /data/local/tmp/tono.wav >/dev/null; adb shell chmod 644 /data/local/tmp/tono.wav
echo "== la app: compartir un enlace y descargar"
# Una foto reducida dentro del registro, para verla sin bajar el artefacto
mini() { python3 -c 'import base64,io,sys; from PIL import Image; im=Image.open(sys.argv[1]).convert("RGB"); im.thumbnail((360,800)); b=io.BytesIO(); im.save(b,"JPEG",quality=60); print("FOTO", sys.argv[2], base64.b64encode(b.getvalue()).decode())' "capturas/$1.png" "$1"; }
canciones() { { adb shell "run-as $APP find files -name '*.mp3' -o -name '*.m4a'" | grep -v companeros; adb shell "find /sdcard/Music /sdcard/Download /sdcard/Android/data/$APP -name '*.mp3' -o -name '*.m4a' 2>/dev/null"; } | tr -d '\r'; }
# YouTube bloquea los servidores de GitHub ("no eres un bot"), así que se prueba con otras páginas admitidas
n=0; bajo=
for URL in https://soundcloud.com/ethmusic/lostin-powers-she-so-heavy https://soundcloud.com/the80m/the-following \
    https://www.dailymotion.com/video/x2iuewm_steam-machine-models-pricing-listed-on-steam-store-ign-news_videogames https://youtu.be/jNQXAC9IVRw; do
  n=$((n+1)); echo "-- enlace $n: $URL"
  adb logcat -c; adb shell am force-stop $APP
  adb shell am start -W -n $APP/org.kivy.android.PythonActivity >/dev/null
  sleep 40; foto $n-1-inicio
  adb shell am start -W -a android.intent.action.SEND -t text/plain \
    --es android.intent.extra.TEXT "$URL" -n $APP/org.kivy.android.PythonActivity >/dev/null
  sleep 25; foto $n-2-compartir
  # «Descargar» es el botón de color más ancho y más bajo del diálogo
  TOQUE=$(python3 - "capturas/$n-2-compartir.png" <<'P'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB"); W, H = im.size
filas = [y for y in range(H) if sum(1 for x in range(0, W, 4) if all(abs(a - b) < 14 for a, b in zip(im.getpixel((x, y)), (43, 212, 166)))) * 4 > W * .6]
if filas:
    y = max(filas); ini = y
    while ini - 1 in filas: ini -= 1
    print(W // 2, (ini + y) // 2)
P
)
  echo "tocar Descargar en: ${TOQUE:-no encontrado}"
  if [ -n "$TOQUE" ]; then
    adb shell input tap $TOQUE; sleep 8; foto $n-3-descargando
    # esperar al MP3: el archivo original aparece antes, y en el celular virtual convertir va lento
    for i in $(seq 60); do canciones | grep -q '\.mp3$' && break; adb logcat -d -s python:* | grep -qE "Descarga fallida|ffmpeg no" && break; sleep 6; done
    sleep 8
  fi
  foto $n-4-final; mini $n-4-final
  adb shell pidof $APP >/dev/null && echo "la app sigue abierta" || { echo "LA APP SE CERRÓ"; falla=1; }
  adb logcat -d -s python:* AndroidRuntime:* > capturas/registro-$n.txt
  grep -E 'WARNING|ERROR|Traceback|Exception' capturas/registro-$n.txt | grep -v extracting | tail -15 | cut -c1-600
  bajo="$(canciones)"; [ -n "$bajo" ] && break
done
# Igual que la app: solo las bibliotecas de ffmpeg (las versiones viejas usaban toda la carpeta)
LIBS=/data/user/0/$APP/files/ffmpeg_libs
adb shell "run-as $APP sh -c 'test -e $LIBS/libavcodec.so'" || LIBS=$LIB
echo "== buscar bibliotecas en $LIBS"
adb shell "run-as $APP sh -c 'ls -lZ $LIBS'"
en_app() { adb shell "run-as $APP sh -c 'LD_LIBRARY_PATH=$LIBS $*'"; echo "  (código $?)"; }
echo "== ffmpeg: codificadores"; en_app "$LIB/libffmpegbin.so -hide_banner -encoders 2>&1 | grep -iE \"mp3|CANNOT|error\""
echo "== ffmpeg: convertir a MP3"; en_app "$LIB/libffmpegbin.so -y -nostdin -v error -i /data/local/tmp/tono.wav -c:a libshine -b:a 192k prueba.mp3 2>&1; wc -c prueba.mp3"
adb shell "run-as $APP sh -c 'test -s prueba.mp3'" && echo "FFMPEG: BIEN" || { echo "FFMPEG: FALLA"; falla=1; }
echo "== QuickJS"; en_app "$LIB/libqjsbin.so -e \"console.log(1+1)\" 2>&1"

echo "== archivos"; echo "$bajo"
if echo "$bajo" | grep -q '\.mp3$'; then echo "DESCARGA: BIEN"; else echo "DESCARGA: FALLA"; falla=1; fi
exit $falla

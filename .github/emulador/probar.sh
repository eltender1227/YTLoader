#!/usr/bin/env bash
# Celular virtual: instala un APK ya compilado, comparte un enlace como lo haría YouTube y exige que la app entregue un MP3.
set -uo pipefail
APP=com.eltender1227.YTLoader
mkdir -p capturas
exec > >(tee capturas/resultado.txt) 2>&1
foto() { adb exec-out screencap -p > "capturas/$1.png"; }
falla=0
echo "== Android $(adb shell getprop ro.build.version.release), ABI $(adb shell getprop ro.product.cpu.abilist)"
adb install -g apk/*.apk || { echo "NO SE INSTALA"; exit 1; }
adb shell settings put global hide_error_dialogs 1  # avisos del propio celular virtual (como «Pixel Launcher no responde») tapan la app
adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS >/dev/null 2>&1
LIB="$(adb shell pm path $APP | grep -m1 base.apk | sed 's/^package://; s#/base.apk##' | tr -d '\r')/lib/arm64"
echo "== bibliotecas en $LIB"; adb shell ls "$LIB" | tr '\n' ' '; echo
echo "== QuickJS"
adb shell am start -W -n $APP/org.kivy.android.PythonActivity >/dev/null 2>&1
[ "$(adb shell "run-as $APP sh -c '$LIB/libqjsbin.so -e \"console.log(1+1)\"'" | tr -d '\r')" = 2 ] && echo "QuickJS: BIEN" || { echo "QuickJS: FALLA"; falla=1; }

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
  if [ $n = 1 ]; then sleep 3; foto 0-cargando; mini 0-cargando; fi
  sleep 40; foto $n-1-inicio
  adb shell am start -W -a android.intent.action.SEND -t text/plain \
    --es android.intent.extra.TEXT "$URL" -n $APP/org.kivy.android.PythonActivity >/dev/null
  sleep 25; foto $n-2-compartir
  # El botón de color: en el diálogo, «Añadir a la lista» (ancho); en la pantalla, «Iniciar» (el de más abajo)
  buscar() { python3 - "$1" "$2" <<'P'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB"); W, H = im.size
def verde(x, y): return all(abs(a - b) < 14 for a, b in zip(im.getpixel((x, y)), (43, 212, 166)))
minimo = float(sys.argv[2])
filas = [y for y in range(H) if sum(1 for x in range(0, W, 4) if verde(x, y)) * 4 > W * minimo]
if filas:
    y = max(filas); ini = y
    while ini - 1 in filas: ini -= 1
    medio = (ini + y) // 2
    xs = [x for x in range(0, W, 4) if verde(x, medio)]
    print((min(xs) + max(xs)) // 2, medio)
P
  }
  ANADIR=$(buscar "capturas/$n-2-compartir.png" .6)
  echo "tocar Añadir en: ${ANADIR:-no encontrado}"
  TOQUE=
  if [ -n "$ANADIR" ]; then
    adb shell input tap $ANADIR; sleep 30; foto $n-2b-en-la-lista; mini $n-2b-en-la-lista
    TOQUE=$(buscar "capturas/$n-2b-en-la-lista.png" .12)
  fi
  echo "tocar Iniciar en: ${TOQUE:-no encontrado}"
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
echo "== archivos"; echo "$bajo"
# sacar el MP3 del celular y comprobar que de verdad lo es (no basta con el nombre)
MP3="$(echo "$bajo" | grep -m1 '^/sdcard.*\.mp3$')"
[ -n "$MP3" ] && adb pull "$MP3" capturas/cancion.mp3 >/dev/null
if python3 -c 'from mutagen.mp3 import MP3; i=MP3("capturas/cancion.mp3").info; print(f"MP3 de {i.length:.0f} s a {i.bitrate//1000} kbps"); assert i.length > 5'; then
  echo "DESCARGA: BIEN"; else echo "DESCARGA: FALLA"; falla=1; fi
python3 -c 'from mutagen.id3 import ID3; a=ID3("capturas/cancion.mp3").getall("APIC"); print("CARATULA: BIEN", len(a[0].data), "bytes") if a else print("CARATULA: FALTA")'
python3 -c 'from mutagen.id3 import ID3; t=ID3("capturas/cancion.mp3"); u=t.getall("USLT"); print("LETRA: SI,", len(u[0].text), "letras, con tiempos" if t.getall("SYLT") else "letras, sin tiempos") if u else print("LETRA: no tiene")'
grep -hiE 'letra' capturas/registro-*.txt | tail -5 | cut -c1-300
rm -f capturas/cancion.mp3  # no se sube la canción
exit $falla

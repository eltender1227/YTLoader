# YTLoader para Android (Kivy)

## Contenido
```
main.py               Interfaz Kivy (solo vista)
android_bridge.py     Lo específico de Android: carpeta, permisos, «Compartir», MediaStore, segundo plano
ytloader_core/        Lógica SIN interfaz: motor yt-dlp, cola, pausa/cancelar, progreso, validación de enlaces
buildozer.spec        Empaquetado del APK            intent_filters.xml  «Compartir → YTLoader»
icon.png              Icono                          tests/              Pruebas (no van en el APK)
```

## Compilar el APK (Linux o WSL2; en Windows puro no funciona)
```
sudo apt install -y git zip unzip openjdk-17-jdk python3-pip autoconf libtool pkg-config zlib1g-dev \
     libncurses5-dev libffi-dev libssl-dev
pip install --user buildozer cython
buildozer android debug          # la 1.ª vez descarga SDK/NDK (~ 20-40 min)
adb install -r bin/ytloader-0.2.0-arm64-v8a-debug.apk
```

## Probar la lógica en tu ordenador (sin Android ni Kivy)
```
python tests/test_core.py        # motor, cola, pausa, cancelar, directos, errores, ajustes (yt-dlp simulado)
python tests/test_mp3.py         # conversión a MP3 con ffmpeg real
python tests/test_mds.py         # motor ytl-mds con ffmpeg real
python tests/test_ui_smoke.py    # lógica de main.py con Kivy simulado
```
Para probar con yt-dlp REAL en el PC: `pip install yt-dlp mutagen kivy` y `python main.py`.

## Cómo se comporta en Android
- Descarga a la carpeta propia de la app (no pide permisos) y, al terminar, COPIA a Música/YTLoader o
  Películas/YTLoader (Android 10+). El original se conserva en la carpeta de la app.
- **YTLBOT y YTLBETTY** acompañan como en el PC: tocar = consejo, mantener = menú y bailes, arrastrar = moverlo. Sus archivos
  (`companeros/`) salen de `juego/` con `preparar_companeros.py`. No traen la IA con la que se habla en el PC.
- Al terminar todo sale «Descargas completadas»; si la app está en segundo plano, llega como notificación.
- La primera vez sale un carrusel de bienvenida (se repite desde **Más → Ver la bienvenida**).
- **Ajustes → Carpeta de la música** cambia Música/YTLoader por la carpeta que elijas (también en la tarjeta SD).
- **Compartir → YTLoader** pregunta el formato (Video MP4 o Música MP3) y la calidad, y descarga al momento. En música también
  pregunta si va con carátula (se recorta cuadrada). Recuerda la última elección.
- ffmpeg va dentro del APK: la música se convierte a MP3 (libshine) y el video puede llegar a 4K u 8K. Si ffmpeg no
  estuviera, la app ofrece M4A en vez de MP3 y video ya mezclado.
- Video: hasta 8K y hasta 30, 60 o 120 fps. Son máximos: si el video no los tiene se baja lo más parecido y la tarjeta muestra la
  resolución y los fps reales. Manda la resolución. YouTube no pasa de 60 fps, y 4K/8K van en VP9 o AV1 (no todo celular los abre).
- Pausar = detener conservando el .part; Reanudar continúa. Un directo no se pausa: «Detener» lo finaliza (.ts).

## Subtítulos con IA
Al compartir un video se puede elegir **Subtítulos con IA**: whisper.cpp va dentro del APK (receta `recipes/whispercpp`), escucha
el video sin internet y ffmpeg añade el texto como pista del MP4, en el idioma que se habla (no traduce). El modelo se descarga una
vez: Rápido (`base`, ~60 MB) o Preciso (`small`, ~190 MB). La pista se activa en el reproductor (VLC, MX Player…); no va dibujada
en la imagen. Si algo falla, el video se conserva sin subtítulos y la tarjeta dice por qué.

**NPU.** En Snapdragon con Hexagon v73 o posterior (8 Gen 2 en adelante y parecidos) los subtítulos se calculan en la NPU. La app la
arranca al abrirse para saber si responde; si no responde o falla a mitad, usa el procesador. whisper.cpp no admite las NPU de
MediaTek, Exynos ni Tensor. Esa parte la compila `npu/compilar.sh` (Docker, herramientas de Qualcomm). **Sin probar en un celular.**

## Logo de la app
**Ajustes (engranaje) → Logo de la app**: el mismo sistema que en el PC (`ytloader_core/logo.py`): 20 plantillas, 9 formas, colores, gorro, foto de
fondo y símbolo dibujado. Android solo deja cambiar el icono del menú de apps entre los que ya van en el APK: `logo_hook.py` mete las
20 plantillas al compilar. Un logo personalizado se ve dentro de la app y en un acceso directo de la pantalla de inicio (Android 8+).
En Android 7 los iconos son solo la bandeja con el play, sin fondo. La app necesita Android 7 o posterior.

## Listas .ytl
**Más → Listas .ytl** abre y guarda las mismas listas que el YTLoader de PC; también se pueden abrir o compartir desde otra app.
Pregunta antes de añadir y descarta los enlaces de páginas no admitidas. Los temas `.ytltema` no se leen.

## Motor de descarga
**Ajustes → Motor** cambia entre el clásico y **ytl-mds**, el motor propio del YTLoader de PC (`../ytl_mds`, sin cambios).
ytl-mds bloquea contenido para adultos, comprueba cada archivo antes de guardarlo y escribe más etiquetas. Los directos van
siempre con el clásico. Para compilar a mano: `cp -r ../ytl_mds ytl_mds` antes de `buildozer`.

## Limitaciones conocidas (léelas)
1. **YouTube** cambia a menudo. El APK trae QuickJS (`recipes/quickjs`) para resolver su protección y, si responde 403,
   repite y prueba otras vías. Si todas fallan, el registro (**Más → Ver registro**) dice qué respondió cada una.
2. **Segundo plano**: mientras descarga hay una notificación con el avance y los botones Pausar y Cancelar
   (`java/org/ytloader/Descargando.java`); es la que evita que Android congele la app. Si cierras la app deslizándola
   en «Recientes», la descarga se detiene; al volver a añadir el enlace sigue desde lo ya bajado.
3. **Google Play** suele rechazar descargadores de YouTube: distribuye el APK por instalación directa.
4. No se probó en un dispositivo: `android_bridge.py` y el dibujado de Kivy están SIN verificar.

## Compilar el APK en la nube
El flujo `.github/workflows/android-apk.yml` se ejecuta con cada cambio en `android/`: pasa las pruebas, compila el APK y lo
abre en un emulador. En **Actions → YTLoader Android (APK)**, entra en la ejecución y descarga **YTLoader-Android-apk**.

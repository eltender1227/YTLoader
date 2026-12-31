<div align="center">

<img src="icon.png" alt="YTLoader" width="96">

# YTLoader

**Fast, Portable & Seamless Downloader**

Descargador de música y video para Windows y Linux, con interfaz gráfica.

[![Release](https://img.shields.io/github/v/release/eltender1227/YTLoader?style=for-the-badge&color=2ea44f)](https://github.com/eltender1227/YTLoader/releases)
[![Descargas](https://img.shields.io/github/downloads/eltender1227/YTLoader/total?style=for-the-badge&color=1f6feb)](https://github.com/eltender1227/YTLoader/releases)
[![Issues](https://img.shields.io/github/issues/eltender1227/YTLoader?style=for-the-badge&color=d29922)](https://github.com/eltender1227/YTLoader/issues)
![Plataforma](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-64%20y%2032%20bits-FCC624?style=for-the-badge&logo=linux&logoColor=black)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![yt-dlp](https://img.shields.io/badge/Motor-yt--dlp-FF0000?style=for-the-badge)

[Descargar](https://github.com/eltender1227/YTLoader/releases/latest) ·
[Reportar un error](https://github.com/eltender1227/YTLoader/issues/new) ·
[Ver novedades](https://github.com/eltender1227/YTLoader/releases) ·
[Ver el video](https://github.com/eltender1227/YTLoader/blob/main/YTLoader-motion.mp4) ·
[YTLoader Flasher (versión ligera)](https://github.com/eltender1227/YTLoaderFlasher)

> **¿PC vieja o lenta?** Prueba [YTLoader Flasher](https://github.com/eltender1227/YTLoaderFlasher): una versión reescrita en Rust que pesa unos 33 MB y usa unos 25 MB de memoria. Es un proyecto aparte, con menos funciones y todavía en desarrollo.

<br>

<img src="banner.png" alt="Banner de YTLoader" width="600">

</div>

---

## Capturas

<div align="center">

| Modo claro | Modo oscuro | Estilo JDownloader 2 |
|:---:|:---:|:---:|
| <img src="captura-claro.png" width="260"> | <img src="captura-oscuro.png" width="260"> | <img src="captura-jd2.png" width="260"> |

</div>

## Qué es

YTLoader usa [yt-dlp](https://github.com/yt-dlp/yt-dlp) como motor de descarga y [ffmpeg](https://ffmpeg.org/) para convertir formatos. Está hecho en Python y Tkinter. No necesita instalación obligatoria: puedes llevarlo en una carpeta o en una memoria USB.

## Características

| Área | Qué ofrece |
|---|---|
| **Descarga** | Apartados separados de música y video. Enlaces sueltos y playlists, con miniatura, título, tamaño y duración antes de descargar. |
| **Motores** | **Archivo → Motor de descarga**: el clásico (`yt-dlp.exe`) o **ytl-mds** (experimental), un motor propio que usa yt-dlp como biblioteca, verifica cada archivo y escribe etiquetas y carátula con mutagen. Lo que ytl-mds no cubre (directos, subtítulos, multiaudio, cookies y formatos extra) pasa solo al motor clásico. |
| **Calidad** | Video desde 360p hasta **4K experimental** (2160p, mejor en MKV o WEBM). |
| **Formatos** | Audio en MP3, WAV y otros. Video en MP4, MKV, MOV y otros. Carátula incrustada en la música. |
| **Organización** | Las playlists se guardan como carpetas. Paquetes, mover y renombrar. |
| **Control** | Descargas en segundo plano con pausa, reanudación y cancelación, con borrado de parciales. |
| **Seguridad** | Escaneo de cada descarga con Windows Defender. |
| **Apariencia** | Modo claro y oscuro, varios temas (incluido «YTLoader azul y amarillo») y una vista al estilo JDownloader 2. |
| **Temas de la comunidad** | **Ver → Tema → Crear tema…**: editor de 20 colores y de la fuente, con vista previa en vivo. Se comparte como archivo `.ytltema` (un zip con un `tema.json`) y se carga con *Importar tema…* o dejándolo en la carpeta `temas`. Un tema solo lleva datos (colores y nombre de una fuente), nunca código. |
| **Listas de descargas** | **Archivo → Exportar/Importar lista de descargas (.ytl)**: un JSON pequeño con el nombre de la carpeta, el formato, la calidad y los enlaces, para compartirlo (por ejemplo `musica-cristiana.ytl`). Al importarlo se crea la carpeta lista para descargar. Solo acepta enlaces `http`/`https` y pasa por el mismo bloqueo de contenido para adultos. En Windows, doble clic en un `.ytl` lo abre en YTLoader. |
| **Monitoreo** | Ventana de registro, gráficas de velocidad y disco. |
| **Actualizaciones** | Botón para actualizar yt-dlp y buscador de nuevas versiones de YTLoader. |

## Instalación

1. Ve a [Releases](https://github.com/eltender1227/YTLoader/releases/latest).
2. Descarga el instalador de tu Windows y ejecútalo:
   - `YTLoader-<versión>-setup-x64.exe` para Windows de 64 bits (lo normal).
   - `YTLoader-<versión>-setup-x32.exe` para Windows de 32 bits. Trae su propio ffmpeg de 32 bits y usa node.exe como runtime de JavaScript para YouTube (deno solo existe en 64 bits).

Si ya tienes YTLoader instalado, el instalador de la nueva versión te propone la misma carpeta, se pone encima y conserva tu configuración.
3. Abre YTLoader desde el escritorio o el menú Inicio.

El instalador no pide permisos de administrador: instala para tu usuario en `%LOCALAPPDATA%\Programs\YTLoader`, porque YTLoader guarda su configuración y sus temporales junto al programa.

> [!NOTE]
> Windows SmartScreen puede mostrar una advertencia: desde la 1.3.1 el instalador va firmado, pero con un certificado propio, no de una autoridad reconocida. Pulsa "Más información" y luego "Ejecutar de todos modos". Puedes comprobar el SHA-256 de cada archivo en la release.

## Instalación en Linux

Descarga el `.tar.gz` de tu equipo desde [Releases](https://github.com/eltender1227/YTLoader/releases/latest):

- `YTLoader-<versión>-linux-x64-ubuntu.tar.gz`: 64 bits, compilado en Ubuntu 22.04 (sirve para la mayoría de distribuciones).
- `YTLoader-<versión>-linux-x64-arch.tar.gz`: 64 bits, compilado en Arch Linux.
- `YTLoader-<versión>-linux-x32-debian.tar.gz`: 32 bits, compilado en Debian i386. Aquí `yt-dlp` va en su versión de Python, así que hace falta `python3`; para YouTube instala también `nodejs` (deno no existe para 32 bits).

```bash
tar -xzf YTLoader-*-linux-*.tar.gz
cd YTLoader-*-linux-*
./YTLoader            # ejecutar sin instalar
./instalar.sh         # o instalar para tu usuario (sin sudo) y añadirlo al menú de aplicaciones
```

Necesita un entorno gráfico (X11 o Wayland con XWayland). Cada archivo trae su `.sha256`: `sha256sum -c archivo.tar.gz.sha256`.

> [!WARNING]
> La versión de Linux es **nueva** y aún no se ha probado en distintas distribuciones: se compila automáticamente en GitHub Actions (`.github/workflows/linux.yml`). Si algo falla, abre un [issue](https://github.com/eltender1227/YTLoader/issues/new) con tu distribución y el contenido de `error_log.txt`. En Linux no hay escaneo con Windows Defender ni GetCompress; el bloqueo de contenido para adultos sí funciona.

## Sin publicar todavía (mejoras traídas de la versión de Android)

- **Lectura rápida**: al añadir un video suelto de YouTube solo se piden título y miniatura; el resto se lee al descargar.
- **Hasta 3 descargas a la vez** (motor clásico): primero la música; dos con el mismo nombre van una detrás de otra y los videos con subtítulos, solos.
- **Carátula de YouTube Music**, cuadrada y en grande, cuando la hay (no si tienes «Carátulas completas»). Botón **Ver carátula** en cada canción terminada.
- **Registro como una terminal**, con los datos de tu equipo (no se envían a ningún sitio).
- Avisa una sola vez si Steam dice que ya salió Half-Life 3.
- Pruebas sin internet: `python pruebas/prueba_mejoras.py`.

## Novedades en 1.4.1 (letra de las canciones)

- **Letra de las canciones**: al bajar música se busca en YouTube Music (enlaces de YouTube), LRCLIB, NetEase y Kugou; si nadie la tiene con tiempos, se usa el texto solo (YouTube Music, LRCLIB o lyrics.ovh). Se guarda dentro del MP3 o M4A y, si tiene tiempos, en un `.lrc` junto a la canción (nunca se pisa uno que ya exista). En la columna **Letra** puedes verla, quitarla o, si no es la buena, pedir la de otro servicio con **Probar otra**. A esos servicios solo se les envía el título, el artista o el ID del video. Se desactiva en *Ver → 📝 Letra de las canciones*. Pruebas sin internet: `python pruebas/prueba_letras.py`.

## Novedades en 1.4.0 (modo cool)

- **YTLBOT COOL y YTLBETTY COOL**: al pasar al modo oscuro, tu compañero se cambia de ropa y de frases; en modo claro vuelve a la normalidad.
- **Editor de carátulas** (*Herramientas*, o clic derecho sobre una canción): cambia la imagen o el tamaño de la carátula de tus canciones (MP3, M4A, FLAC, OGG, Opus y WAV), o usa la miniatura completa del video.
- **Carátulas completas**: en *Ver → 🖼 Carátulas completas* las canciones nuevas guardan la miniatura entera, sin recortarla.
- **La IA es opcional**: el instalador pregunta si quieres el chat con IA y los subtítulos con IA. Después puedes activarlos, desactivarlos, desinstalarlos o volver a instalarlos en *Ver → ✨ Funciones con IA*.
- **Vista JDownloader**: «Aplicar formato y destino actuales» también está en esta vista.
- **Arranque más rápido** y modo claro redibujado.
- **Aviso de REDcania**, otro programa del mismo autor. Se cierra para siempre con «No mostrármelo más» y no sale si ya lo tienes instalado.
- **Icono nuevo** para el instalador.

**Corregido**
- En Windows ya no aparece el aviso falso de una actualización que en realidad era la versión de Linux.

**Quitado**
- El cortador de clips ya no viene en YTLoader.

## Novedades en 1.3.5 (idiomas)

- **19 idiomas**: español, English, Português, Français, Italiano, Deutsch, Nederlands, Polski, Русский, Українська, Türkçe, Català, Română, Čeština, Svenska, Bahasa Indonesia, 日本語, 한국어 y 中文. YTLoader arranca en el idioma de tu sistema y se cambia en *Ver → 🌐 Idioma*. El inglés está revisado a mano; los demás se tradujeron automáticamente, con las palabras principales escritas a mano. Si ves algo raro, avísanos con un issue.
- **Asistente de bienvenida**: la primera vez que abres YTLoader te guía en 9 pasos. El primero es el idioma; después, aspecto, carpetas, música, video, subtítulos, velocidad y sistema.
- **Subtítulos con IA**: si un video no trae subtítulos, YTLoader los crea sin internet con Whisper y los une al video con ffmpeg. También los puede traducir (traducción sin internet; solo Windows de 64 bits). Whisper va dentro del instalador de Windows; en Linux y macOS hace falta tener instalado `whisper-cli` (whisper.cpp).
- **YTL-MDS 2.0**: hasta **8K, 4K y 2K a 60 o 120 fps** (si el video los tiene) y número de conexiones configurable en las opciones.
- **Velocidad de descarga elegible**: Ahorro (2 conexiones), Equilibrado (4) o Rápido (8).
- **Audio estéreo o mono** en las opciones de audio.
- **Extensión «Enviar a YTLoader»** para Edge, Chrome, Brave, Opera y Vivaldi (Windows): en YouTube o cualquier sitio, un botón del navegador, el clic derecho o Alt+Shift+M / Alt+Shift+V añaden el video o la canción a la lista de YTLoader. Se instala desde *Herramientas → 🧩 Instalar extensión del navegador…*, que abre la página de extensiones y te guía.
- **Mensajes nuevos**: barras de progreso a elegir (Windows 7, Windows XP, Futurista, Frutiger Aero, Metro o Retro), icono propio o dibujado por ti, y la ventana de **«¡Descarga completa!»** rehecha con el estilo de los mensajes (abrir, reproducir, reintentar los fallidos y ver el registro).
- **Temas `.ytltema`**: guardan toda la personalización, incluidos el icono y sus formas, la pantalla de carga y el estilo de los mensajes.
- **Una sola ventana de YTLoader**: si ya está abierto, te avisa y comparte con él el Servicio de mensajes, que sigue funcionando aunque cierres la ventana principal.
- **Tips nuevos** en los mensajes.

## Novedades en 1.3.4.1 (parche)

- **Pantalla de carga**: en la versión instalada no aparecía la pantalla de carga original, porque la imagen va dentro del programa y no junto a él. Ahora se encuentra, y si no hubiera ninguna imagen se muestra la pantalla diseñada.

## Novedades en 1.3.4

- **Panel «🎨 Personalizar…»** (menú *Ver*): toda la personalización en un solo sitio, con pestañas Apariencia, Avisos, Mensajes, Pantalla de carga y Sonidos.
- **Avisos con estilo propio**: cada tipo de aviso (información, atención, error, pregunta) tiene su sonido y su icono. Elige entre 10 formas, el símbolo de en medio y sus colores, o pon tu propia imagen (.ico, .png…).
- **Dibuja tus símbolos**: un pequeño editor de dibujo para crear símbolos propios, que sirven para los avisos y para el icono de la app.
- **Sonidos editables**: en Windows aparecen en *Panel de control → Sonido*; en Linux y macOS, en una ventana «Sonido» propia. Puedes guardar perfiles de sonido.
- **Pantalla de carga personalizable**: la original, una imagen o GIF animado tuyo, una diseñada (título, colores y estilo) o ninguna, con duración y barra de carga.
- **Servicio de mensajes para YTLoader**: notificaciones abajo a la derecha con barra de progreso y tips. Estilos Clásico, Futurista, Frutiger Aero, Metro y Retro, colores a tu gusto y un editor para mover y cambiar el tamaño de cada parte.
- **Icono en la bandeja del sistema** (Windows): YTLoader se queda en la bandeja con un menú para abrir, ocultar, pausar o reanudar descargas, personalizar y buscar actualizaciones. Se puede quitar en *Ver*.
- **Actualizaciones**: el aviso al abrir YTLoader también te dice si hay una versión nueva de yt-dlp.
- **Iniciar con el sistema** (opcional, en *Personalizar → Apariencia*): YTLoader arranca al encender Windows, oculto en la bandeja. En Linux arranca al iniciar sesión; en macOS, minimizado.
- **Instalador de Windows con imagen nueva**.

## Novedades en 1.3.3

- **Día de los Inocentes** 🎭: una sorpresa que **solo se activa el 28 de diciembre**; el resto del año YTLoader funciona igual que la 1.3.2. Es inofensiva: no cobra nada, no pide datos de pago y no toca tus archivos. Al día siguiente se explica todo.
- **Enlaces `ytloader://`**: el instalador de Windows los registra para que la web pueda comunicarse con la app durante la broma.

## Novedades en 1.3.2

- **Icono de la aplicación**: en *Ver → Icono de la aplicación…* eliges el icono de YTLoader. En Windows, al pulsar «Aplicar» también cambia el icono de los accesos directos (escritorio, menú Inicio y barra de tareas). Al abrir la app solo se actualizan los accesos que siguen con el icono de fábrica, así que un icono puesto a mano en Propiedades se respeta.
- **Instalador**: muestra siempre la página «Carpeta de destino», con la carpeta anterior ya escrita, para poder instalar en otra ruta (por ejemplo, una USB).
- **Sin «Carpeta temporal»**: las descargas se guardan siempre en la carpeta que elijas (por defecto, Música o Videos).

## Novedades en 1.3.1

- **Correcciones**: el botón de descargar se bloquea mientras se lee una playlist; se corrigen detalles al importar listas `.ytl` y temas.
- **Firma**: los instaladores de Windows van firmados con un certificado propio (no de una autoridad reconocida).
- **macOS (experimental)**: paquetes para Mac Intel y Apple Silicon, compilados en GitHub Actions (`.github/workflows/macos.yml`), sin firmar ni probar en un Mac real.

## Novedades en 1.3.0

- **Temas de la comunidad**: creador de temas con selectores de color y de fuente, archivos `.ytltema` para compartirlos y un nuevo tema integrado «YTLoader (azul y amarillo)». Los temas son solo datos: se rechazan archivos corruptos, enormes o con colores mal escritos, y no se ejecuta nada.
- **Listas de descargas `.ytl`**: exporta e importa listas de enlaces para compartirlas. El instalador de Windows asocia la extensión `.ytl`.
- **Linux (64 y 32 bits)**: primera versión para Linux, compilada en GitHub Actions (Ubuntu, Arch Linux y Debian i386). Ver «Instalación en Linux».
- **Página de descargas** con selector de versión y enlace para comprobar los archivos en VirusTotal: <https://eltender1227.github.io/YTLoader/>.

## Novedades en 1.1.1 (parche)

- **Vídeo y audio separados**: el instalador trae ffmpeg 9.1, así que la unión de vídeo y audio vuelve a funcionar.
- **YouTube en Windows de 32 bits**: se usa node.exe (Node 22) como runtime de JavaScript; bun también sirve si está instalado.
- **Usar otro ffmpeg**: en *Archivo → Usar otro ffmpeg…* puedes elegir otro ejecutable de ffmpeg (una versión anterior o una nightly). YTLoader lo comprueba con `-version` antes de usarlo. *Archivo → Volver al ffmpeg incluido* deshace el cambio.
- **Motor ytl-mds**: si no se indica la carpeta de ffmpeg, se busca primero junto al programa y el PATH va al final. Así no se usa por error un ffmpeg antiguo que no une pistas.
- **Herramientas → Comprimir / convertir con HandBrake…** (HandBrake 1.11.2, solo 64 bits) y **Comprimir con GetCompress…** (opcional; GetCompress es de pago y no se redistribuye).

## Requisitos

- Windows 10 u 11, o Linux con entorno gráfico (los paquetes `.tar.gz` ya traen todo lo demás).
- `yt-dlp.exe` junto al programa (`yt-dlp` en Linux).
- `ffmpeg.exe` para convertir formatos.
- `deno.exe` junto a `yt-dlp.exe`, necesario para YouTube en versiones recientes de yt-dlp.

## Ejecutar desde el código fuente

```bash
pip install pillow psutil pystray opencv-python "yt-dlp[default]" mutagen
python YTLoader.pyw
```

Las librerías son opcionales: sin ellas se desactivan las miniaturas, las gráficas de disco o el motor ytl-mds, según corresponda.

Pruebas: `python pruebas/prueba_http.py`, `python pruebas/prueba_motor.py` y `python pruebas/prueba_actualizador.py` (sin red). `python pruebas/prueba_interfaz.py <fase> <carpeta>` abre la ventana real y descarga contenido libre de derechos (fases: `menu_descargas`, `pausa`, `playlist`, `respaldo`, `bloqueo`, `4k`).

Compilar: `powershell -ExecutionPolicy Bypass -File construir_parche.ps1` compila YTLoader de 64 y 32 bits con PyInstaller y crea los dos instaladores con Inno Setup 6 (`instalador\YTLoader.iss`). Requiere las dependencias en `deps\x64` y `deps\x86` (ver el encabezado de `instalador\YTLoader.iss`). Con `-Solo x64` o `-Solo x86` compila una sola arquitectura.

## Uso rápido

1. Elige la pestaña de **Música** o **Video**.
2. Pega uno o varios enlaces.
3. Elige formato y carpeta de destino.
4. Pulsa descargar.

## Actualizaciones

YTLoader consulta la última release de este repositorio al abrir y desde **Ayuda → Buscar actualizaciones de YTLoader**.

## Contribuir

Los reportes de errores y las ideas son bienvenidos en [Issues](https://github.com/eltender1227/YTLoader/issues). Si reportas un error, incluye tu versión de Windows, la versión de YTLoader y el contenido de `error_log.txt`.

## Aviso legal

Usa esta herramienta solo para contenido que tengas derecho a descargar. Respeta los términos de servicio de cada plataforma y las leyes de derechos de autor de tu país.

<div align="center">

Hecho con Python y Tkinter por [eltender1227](https://github.com/eltender1227)

</div>

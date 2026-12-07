<div align="center">

<img src="icon.png" alt="YTLoader" width="96">

# YTLoader

**Fast, Portable & Seamless Downloader**

Descargador de música y video para Windows, portable y con interfaz gráfica.

[![Release](https://img.shields.io/github/v/release/eltender1227/YTLoader-elTender1227?style=for-the-badge&color=2ea44f)](https://github.com/eltender1227/YTLoader-elTender1227/releases)
[![Descargas](https://img.shields.io/github/downloads/eltender1227/YTLoader-elTender1227/total?style=for-the-badge&color=1f6feb)](https://github.com/eltender1227/YTLoader-elTender1227/releases)
[![Issues](https://img.shields.io/github/issues/eltender1227/YTLoader-elTender1227?style=for-the-badge&color=d29922)](https://github.com/eltender1227/YTLoader-elTender1227/issues)
![Plataforma](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![yt-dlp](https://img.shields.io/badge/Motor-yt--dlp-FF0000?style=for-the-badge)

[Descargar](https://github.com/eltender1227/YTLoader-elTender1227/releases/latest) ·
[Reportar un error](https://github.com/eltender1227/YTLoader-elTender1227/issues/new) ·
[Ver novedades](https://github.com/eltender1227/YTLoader-elTender1227/releases) ·
[Ver el video](https://github.com/eltender1227/YTLoader-elTender1227/blob/main/YTLoader-motion.mp4)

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
| **Cortador de clips** | Quita la intro o el final desde un archivo local o desde una URL, y recorta también los subtítulos. |
| **Seguridad** | Escaneo de cada descarga con Windows Defender. |
| **Apariencia** | Modo claro y oscuro, varios temas y una vista al estilo JDownloader 2. |
| **Monitoreo** | Ventana de registro, gráficas de velocidad y disco. |
| **Actualizaciones** | Botón para actualizar yt-dlp y buscador de nuevas versiones de YTLoader. |

## Instalación

1. Ve a [Releases](https://github.com/eltender1227/YTLoader-elTender1227/releases/latest).
2. Descarga el instalador de tu Windows y ejecútalo:
   - `YTLoader-<versión>-setup-x64.exe` para Windows de 64 bits (lo normal).
   - `YTLoader-<versión>-setup-x32.exe` para Windows de 32 bits. Trae su propio ffmpeg de 32 bits y usa node.exe como runtime de JavaScript para YouTube (deno solo existe en 64 bits).

Si ya tienes YTLoader instalado, el instalador de la nueva versión se pone encima y conserva tu configuración.
3. Abre YTLoader desde el escritorio o el menú Inicio.

El instalador no pide permisos de administrador: instala para tu usuario en `%LOCALAPPDATA%\Programs\YTLoader`, porque YTLoader guarda su configuración y sus temporales junto al programa.

> [!NOTE]
> Windows SmartScreen puede mostrar una advertencia porque el instalador aún no está firmado digitalmente. Pulsa "Más información" y luego "Ejecutar de todos modos".

## Novedades en 1.1.1 (parche)

- **Vídeo y audio separados**: el instalador trae ffmpeg 9.1, así que la unión de vídeo y audio vuelve a funcionar.
- **YouTube en Windows de 32 bits**: se usa node.exe (Node 22) como runtime de JavaScript; bun también sirve si está instalado.
- **Usar otro ffmpeg**: en *Archivo → Usar otro ffmpeg…* puedes elegir otro ejecutable de ffmpeg (una versión anterior o una nightly). YTLoader lo comprueba con `-version` antes de usarlo. *Archivo → Volver al ffmpeg incluido* deshace el cambio.
- **Motor ytl-mds**: si no se indica la carpeta de ffmpeg, se busca primero junto al programa y el PATH va al final. Así no se usa por error un ffmpeg antiguo que no une pistas.
- **Herramientas → Comprimir / convertir con HandBrake…** (HandBrake 1.11.2, solo 64 bits) y **Comprimir con GetCompress…** (opcional; GetCompress es de pago y no se redistribuye).

## Requisitos

- Windows 10 u 11.
- `yt-dlp.exe` junto al programa.
- `ffmpeg.exe` para convertir formatos.
- `deno.exe` junto a `yt-dlp.exe`, necesario para YouTube en versiones recientes de yt-dlp.

## Ejecutar desde el código fuente

```bash
pip install pillow psutil pystray opencv-python moviepy "yt-dlp[default]" mutagen
python YTLoader.pyw
```

Las librerías son opcionales: sin ellas se desactivan las miniaturas, las gráficas de disco, el cortador de clips o el motor ytl-mds, según corresponda.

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

Los reportes de errores y las ideas son bienvenidos en [Issues](https://github.com/eltender1227/YTLoader-elTender1227/issues). Si reportas un error, incluye tu versión de Windows, la versión de YTLoader y el contenido de `error_log.txt`.

## Aviso legal

Usa esta herramienta solo para contenido que tengas derecho a descargar. Respeta los términos de servicio de cada plataforma y las leyes de derechos de autor de tu país.

<div align="center">

Hecho con Python y Tkinter por [eltender1227](https://github.com/eltender1227)

</div>

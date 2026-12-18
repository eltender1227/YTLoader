#!/usr/bin/env bash
# Compila YTLoader para Linux (x86_64) y lo empaqueta en un .tar.gz con yt-dlp, ffmpeg y deno.
# Lo usa .github/workflows/linux.yml (Ubuntu y Arch Linux); también se puede lanzar a mano en cualquier Linux
# que tenga python3 con tkinter (en Arch: «pacman -S python tk»; en Debian/Ubuntu: «apt install python3-tk python3-venv»).
# Uso:  bash instalador/linux/construir_linux.sh <etiqueta>      (por ejemplo: ubuntu o arch)
set -euo pipefail

ETIQUETA="${1:-linux}"
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
VERSION="$(sed -n 's/^APP_VERSION = "\([^"]*\)".*/\1/p' YTLoader.pyw | head -n1)"
[ -n "$VERSION" ] || { echo "No se pudo leer APP_VERSION"; exit 1; }
# 64 bits (x86_64) o 32 bits (i686; en Docker se lanza con «linux32» para que uname lo diga)
case "$(uname -m)" in
    i?86) ARQ="i686";   ARQ_TXT="x32" ;;
    *)    ARQ="x86_64"; ARQ_TXT="x64" ;;
esac
NOMBRE="YTLoader-${VERSION}-linux-${ARQ_TXT}-${ETIQUETA}"
TRABAJO="$RAIZ/build/linux-$ETIQUETA"
SALIDA="$RAIZ/dist/linux"
rm -rf "$TRABAJO"; mkdir -p "$TRABAJO/paquete/$NOMBRE" "$SALIDA"
echo "== YTLoader $VERSION ($ETIQUETA, $ARQ) =="

# 1) Entorno de Python con las dependencias (tkinter viene con el Python del sistema)
python3 -c "import tkinter" || { echo "Falta tkinter en este Python"; exit 1; }
python3 -m venv --system-site-packages "$TRABAJO/venv"
# shellcheck disable=SC1091
source "$TRABAJO/venv/bin/activate"
pip install --upgrade pip
pip install pyinstaller pillow mutagen psutil pystray yt-dlp yt-dlp-ejs
# Opcionales: en 32 bits algunos no tienen paquete precompilado; la app arranca igual sin ellos
for opcional in opencv-python-headless moviepy imageio-ffmpeg; do
    pip install "$opcional" || echo "AVISO: «$opcional» no se pudo instalar en $ARQ; se omite"
done
OPCIONES=()
for modulo in moviepy imageio_ffmpeg; do
    if python3 -c "import $modulo" 2>/dev/null; then OPCIONES+=(--collect-all "$modulo"); fi
done

# 2) PyInstaller (en Linux el separador de --add-data es «:»)
pyinstaller --noconfirm --clean --onefile \
    --name YTLoader \
    --distpath "$TRABAJO/dist" --workpath "$TRABAJO/pyi" --specpath "$TRABAJO/pyi" \
    --add-data "$RAIZ/banner.png:." \
    --add-data "$RAIZ/icon.ico:." \
    --add-data "$RAIZ/idiomas:idiomas" \
    --add-data "$RAIZ/juego:juego" \
    "${OPCIONES[@]}" --collect-all yt_dlp --collect-all yt_dlp_ejs \
    --collect-submodules mutagen --collect-submodules ytl_mds \
    --add-data "$RAIZ/ytl_mds/bloqueo_dominios.txt:ytl_mds" \
    --paths "$RAIZ" \
    "$RAIZ/YTLoader.pyw"

PAQ="$TRABAJO/paquete/$NOMBRE"
cp "$TRABAJO/dist/YTLoader" "$PAQ/YTLoader"
cp "$RAIZ/icon.ico" "$PAQ/icon.ico"
[ -d "$RAIZ/temas" ]  && cp -r "$RAIZ/temas"  "$PAQ/temas"
[ -d "$RAIZ/listas" ] && cp -r "$RAIZ/listas" "$PAQ/listas"

# 3) Herramientas externas: el mismo juego que lleva la versión de Windows (nombres sin .exe)
mkdir -p "$TRABAJO/ffmpeg"
if [ "$ARQ" = "x86_64" ]; then
    curl -fL --retry 3 -o "$PAQ/yt-dlp" "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux"
    curl -fL --retry 3 -o "$TRABAJO/ffmpeg.tar.xz" \
        "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz"
    tar -xJf "$TRABAJO/ffmpeg.tar.xz" -C "$TRABAJO/ffmpeg" --strip-components=1
    cp "$TRABAJO/ffmpeg/bin/ffmpeg" "$TRABAJO/ffmpeg/bin/ffprobe" "$PAQ/"
    curl -fL --retry 3 -o "$TRABAJO/deno.zip" \
        "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip"
    unzip -o "$TRABAJO/deno.zip" -d "$PAQ" >/dev/null
else
    # 32 bits: yt-dlp no publica binario; se usa su versión en Python (pide python3 en el sistema).
    # ffmpeg estático i686. Deno no existe para 32 bits: para YouTube hace falta «nodejs» instalado en el sistema.
    curl -fL --retry 3 -o "$PAQ/yt-dlp" "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp"
    curl -fL --retry 3 -o "$TRABAJO/ffmpeg.tar.xz" \
        "https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-i686-static.tar.xz"
    tar -xJf "$TRABAJO/ffmpeg.tar.xz" -C "$TRABAJO/ffmpeg" --strip-components=1
    cp "$TRABAJO/ffmpeg/ffmpeg" "$TRABAJO/ffmpeg/ffprobe" "$PAQ/"
fi
chmod +x "$PAQ/YTLoader" "$PAQ/yt-dlp" "$PAQ/ffmpeg" "$PAQ/ffprobe"
[ -f "$PAQ/deno" ] && chmod +x "$PAQ/deno"

# 4) Instalador sencillo (copia a ~/.local/share/YTLoader y crea el acceso del menú de aplicaciones)
cat > "$PAQ/instalar.sh" <<'EOF'
#!/usr/bin/env bash
# Instala YTLoader solo para tu usuario (sin sudo): ~/.local/share/YTLoader + acceso en el menú de aplicaciones.
set -e
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESTINO="$HOME/.local/share/YTLoader"
mkdir -p "$DESTINO" "$HOME/.local/share/applications"
cp -a "$AQUI/." "$DESTINO/"
cat > "$HOME/.local/share/applications/ytloader.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=YTLoader
Comment=Descarga música y videos
Exec="$DESTINO/YTLoader" %f
Path=$DESTINO
Terminal=false
Categories=AudioVideo;Network;
MimeType=application/x-ytl;
DESK
echo "Listo: busca «YTLoader» en el menú de aplicaciones, o ejecuta $DESTINO/YTLoader"
EOF
chmod +x "$PAQ/instalar.sh"
cat > "$PAQ/LEEME.txt" <<EOF
YTLoader $VERSION para Linux ($ARQ_TXT = $ARQ, compilado en $ETIQUETA)
Ejecutar sin instalar:  ./YTLoader
Instalar para tu usuario: ./instalar.sh
Necesita un entorno gráfico (X11 o Wayland con XWayland).
En 64 bits todo va incluido (yt-dlp, ffmpeg, deno). En 32 bits yt-dlp es la versión de Python, así que
hace falta python3 instalado; para YouTube instala también nodejs (deno no existe para 32 bits).
EOF

# 5) Comprimido final + suma de comprobación
tar -C "$TRABAJO/paquete" -czf "$SALIDA/$NOMBRE.tar.gz" "$NOMBRE"
( cd "$SALIDA" && sha256sum "$NOMBRE.tar.gz" > "$NOMBRE.tar.gz.sha256" )
ls -lh "$SALIDA"

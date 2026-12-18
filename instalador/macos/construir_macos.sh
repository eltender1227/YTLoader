#!/usr/bin/env bash
# Compila YTLoader para macOS (Intel o Apple Silicon, según la máquina) y lo empaqueta en un .zip
# con yt-dlp, ffmpeg y deno. EXPERIMENTAL: sin firmar, solo probado en el entorno de GitHub Actions.
# Lo usa .github/workflows/macos.yml. Requiere python3 con tkinter (el de python.org o setup-python).
# Uso:  bash instalador/macos/construir_macos.sh
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
VERSION="$(sed -n 's/^APP_VERSION = "\([^"]*\)".*/\1/p' YTLoader.pyw | head -n1)"
[ -n "$VERSION" ] || { echo "No se pudo leer APP_VERSION"; exit 1; }
case "$(uname -m)" in
    arm64) ARQ_TXT="arm64"; DENO="aarch64-apple-darwin"; FF="arm64" ;;
    *)     ARQ_TXT="intel"; DENO="x86_64-apple-darwin";  FF="amd64" ;;
esac
NOMBRE="YTLoader-${VERSION}-macos-${ARQ_TXT}"
TRABAJO="$RAIZ/build/macos-$ARQ_TXT"
SALIDA="$RAIZ/dist/macos"
rm -rf "$TRABAJO"; mkdir -p "$TRABAJO/paquete/$NOMBRE" "$SALIDA"
echo "== YTLoader $VERSION (macOS $ARQ_TXT) =="

python3 -c "import tkinter; print('Tk', tkinter.TkVersion)" || { echo "Falta tkinter en este Python"; exit 1; }
python3 -m venv "$TRABAJO/venv"
# shellcheck disable=SC1091
source "$TRABAJO/venv/bin/activate"
pip install --upgrade pip
pip install pyinstaller pillow mutagen psutil yt-dlp yt-dlp-ejs
for opcional in opencv-python-headless moviepy imageio-ffmpeg; do
    pip install "$opcional" || echo "AVISO: «$opcional» no se pudo instalar; se omite"
done
OPCIONES=()
for modulo in moviepy imageio_ffmpeg; do
    if python3 -c "import $modulo" 2>/dev/null; then OPCIONES+=(--collect-all "$modulo"); fi
done

pyinstaller --noconfirm --clean --onefile \
    --name YTLoader \
    --distpath "$TRABAJO/dist" --workpath "$TRABAJO/pyi" --specpath "$TRABAJO/pyi" \
    --add-data "$RAIZ/banner.png:." \
    --add-data "$RAIZ/icon.ico:." \
    --add-data "$RAIZ/idiomas:idiomas" \
    --add-data "$RAIZ/juego:juego" \
    --add-data "$RAIZ/juego:juego" \
    ${OPCIONES[@]+"${OPCIONES[@]}"} --collect-all yt_dlp --collect-all yt_dlp_ejs \
    --collect-submodules mutagen --collect-submodules ytl_mds \
    --add-data "$RAIZ/ytl_mds/bloqueo_dominios.txt:ytl_mds" \
    --paths "$RAIZ" \
    "$RAIZ/YTLoader.pyw"

PAQ="$TRABAJO/paquete/$NOMBRE"
cp "$TRABAJO/dist/YTLoader" "$PAQ/YTLoader"
cp "$RAIZ/icon.ico" "$PAQ/icon.ico"
[ -f "$RAIZ/icon.png" ] && cp "$RAIZ/icon.png" "$PAQ/icon.png"
[ -d "$RAIZ/temas" ]  && cp -r "$RAIZ/temas"  "$PAQ/temas"
[ -d "$RAIZ/listas" ] && cp -r "$RAIZ/listas" "$PAQ/listas"

# Herramientas externas (binarios de macOS de la misma arquitectura)
curl -fL --retry 3 -o "$PAQ/yt-dlp" "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_macos"
for bin in ffmpeg ffprobe; do
    curl -fL --retry 3 -o "$TRABAJO/$bin.zip" "https://ffmpeg.martin-riedl.de/redirect/latest/macos/$FF/release/$bin.zip"
    unzip -o "$TRABAJO/$bin.zip" -d "$PAQ" >/dev/null
done
curl -fL --retry 3 -o "$TRABAJO/deno.zip" "https://github.com/denoland/deno/releases/latest/download/deno-$DENO.zip"
unzip -o "$TRABAJO/deno.zip" -d "$PAQ" >/dev/null
chmod +x "$PAQ/YTLoader" "$PAQ/yt-dlp" "$PAQ/ffmpeg" "$PAQ/ffprobe" "$PAQ/deno"

# Lanzador con doble clic: quita la cuarentena de Apple de esta carpeta y abre YTLoader
cat > "$PAQ/Abrir YTLoader.command" <<'EOF'
#!/usr/bin/env bash
cd "$(dirname "$0")"
xattr -dr com.apple.quarantine . 2>/dev/null || true
exec ./YTLoader
EOF
chmod +x "$PAQ/Abrir YTLoader.command"
cat > "$PAQ/LEEME.txt" <<EOF
YTLoader $VERSION para macOS ($ARQ_TXT) - EXPERIMENTAL
Esta versión no está firmada ni notarizada por Apple y no se ha probado en todos los Mac.
1) Descomprime el .zip y deja la carpeta donde quieras (YTLoader guarda su configuración dentro de ella).
2) Haz doble clic en «Abrir YTLoader.command». Si macOS lo bloquea: clic derecho > Abrir > Abrir,
   o en Ajustes del Sistema > Privacidad y seguridad > «Abrir de todos modos».
   También sirve en la Terminal:  xattr -dr com.apple.quarantine <carpeta> && <carpeta>/YTLoader
Si algo falla, abre un issue con tu versión de macOS y el contenido de error_log.txt.
EOF

# ditto conserva permisos y atributos; shasum viene con macOS
( cd "$TRABAJO/paquete" && ditto -c -k --keepParent "$NOMBRE" "$SALIDA/$NOMBRE.zip" )
( cd "$SALIDA" && shasum -a 256 "$NOMBRE.zip" > "$NOMBRE.zip.sha256" )
ls -lh "$SALIDA"

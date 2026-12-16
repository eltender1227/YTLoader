@echo off
color 2
chcp 65001 >nul
title Instalar dependencias y construir YTLoader

cd /d "C:\Users\Administrador\Desktop\ytloaderbeta1"

set "PY=C:\Users\Administrador\AppData\Local\Programs\Python\Python313-32\python.exe"
if not exist "%PY%" set "PY=py"

set "MAIN=YTLoader.pyw"
set "EXE_NAME=YTLoader"

echo ==============================================
echo  1. Verificando Python
echo ==============================================
"%PY%" --version
if errorlevel 1 (
    echo ERROR: No se pudo ejecutar Python.
    pause
    exit /b 1
)

echo.
echo ==============================================
echo  2. Instalando dependencias
echo ==============================================
"%PY%" -m pip install --upgrade pip
"%PY%" -m pip install --upgrade pyinstaller pillow moviepy imageio-ffmpeg pystray "yt-dlp[default]" mutagen psutil
if errorlevel 1 (
    echo ERROR: Fallo la instalacion de dependencias.
    pause
    exit /b 1
)

echo.
echo ==============================================
echo  3. Construyendo %EXE_NAME%.exe
echo ==============================================
"%PY%" -m PyInstaller --noconfirm --onefile --windowed ^
    --name "%EXE_NAME%" ^
    --icon "icon.ico" ^
    --add-data "banner.png;." ^
    --add-data "idiomas;idiomas" ^
    --add-data "icon.ico;." ^
    --collect-all moviepy ^
    --collect-all imageio_ffmpeg ^
    --collect-all yt_dlp ^
    --collect-all yt_dlp_ejs ^
    --collect-submodules mutagen ^
    --collect-submodules ytl_mds ^
    --add-data "ytl_mds\bloqueo_dominios.txt;ytl_mds" ^
    "%MAIN%"
if errorlevel 1 (
    echo ERROR: Fallo la creacion del ejecutable.
    pause
    exit /b 1
)

echo.
echo ==============================================
echo  4. Copiando archivos auxiliares a dist
echo ==============================================
if exist "yt-dlp.exe" copy /Y "yt-dlp.exe" "dist\" >nul
if exist "ffmpeg" xcopy /E /I /Y "ffmpeg" "dist\ffmpeg" >nul
REM YTLoader busca ffmpeg.exe, ffprobe.exe y deno.exe junto al ejecutable (no en la subcarpeta ffmpeg)
for %%F in (ffmpeg.exe ffprobe.exe deno.exe) do if exist "%%F" copy /Y "%%F" "dist\" >nul

echo.
echo ==============================================
echo  5. Limpiando temporales
echo ==============================================
if exist build rmdir /s /q build
if exist "%EXE_NAME%.spec" del /q "%EXE_NAME%.spec"

echo.
echo Listo. Ejecutable: dist\%EXE_NAME%.exe
pause                                           
@echo off
REM Clona (o actualiza) el repositorio de yt-dlp dentro de vendor\yt-dlp
cd /d "%~dp0"
where git >nul 2>nul || (echo Instala Git: https://git-scm.com/download/win & exit /b 1)
if exist vendor\yt-dlp\.git (
    echo Actualizando yt-dlp...
    git -C vendor\yt-dlp pull --ff-only
) else (
    if exist .git (
        echo Agregando yt-dlp como submodulo...
        git submodule add --depth 1 https://github.com/yt-dlp/yt-dlp vendor/yt-dlp
    ) else (
        echo Clonando yt-dlp...
        git clone --depth 1 https://github.com/yt-dlp/yt-dlp vendor\yt-dlp
    )
)
REM yt-dlp genera yt_dlp\version.py al preparar la versión; hace falta al ejecutar desde el código fuente
if exist vendor\yt-dlp\devscripts\update-version.py python vendor\yt-dlp\devscripts\update-version.py
python -m pip install -r requisitos.txt
echo Listo.

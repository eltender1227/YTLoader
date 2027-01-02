# Compila YTLoader de 64 y 32 bits con PyInstaller y crea los dos instaladores con Inno Setup.
# Uso:  powershell -ExecutionPolicy Bypass -File construir_parche.ps1 [-Solo x64|x86] [-SinInstalador]
# Requiere que deps\x64 y deps\x86 ya tengan yt-dlp, ffmpeg y deno/node (ver instalador\YTLoader.iss).
param(
    [ValidateSet("x64", "x86", "")] [string] $Solo = "",
    [switch] $SinInstalador
)
$ErrorActionPreference = "Stop"
$Raiz = $PSScriptRoot
$Iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
$Pythons = @{
    x64 = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
    x86 = "$env:LOCALAPPDATA\Programs\Python\Python313-32\python.exe"
}
$Version = (Select-String -Path "$Raiz\YTLoader.pyw" -Pattern '^APP_VERSION = "([^"]+)"').Matches[0].Groups[1].Value
Write-Host "YTLoader $Version" -ForegroundColor Green

$archs = if ($Solo) { @($Solo) } else { @("x64", "x86") }
foreach ($arch in $archs) {
    $py = $Pythons[$arch]
    $dist = "$Raiz\dist\$arch"
    $work = "$Raiz\build\$arch"
    Write-Host "`n=== PyInstaller $arch ($py) ===" -ForegroundColor Cyan
    # Traductor de subtítulos sin internet (ctranslate2 + sentencepiece): solo si ese Python lo tiene (no existe en 32 bits)
    $extra = @()
    $ErrorActionPreference = "Continue"
    & $py -c "import ctranslate2, sentencepiece, sacremoses, subword_nmt" 2>&1 | Out-Null
    $hayTraductor = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = "Stop"
    if ($hayTraductor) { $extra = @("--collect-all", "ctranslate2", "--collect-all", "sentencepiece", "--collect-all", "sacremoses", "--collect-all", "subword_nmt") }
    else { Write-Host "   (sin traductor de subtítulos en $arch)" -ForegroundColor Yellow }
    & $py -m PyInstaller --noconfirm --clean --onedir --windowed `
        --name YTLoader `
        --distpath $dist --workpath $work --specpath $work `
        --icon "$Raiz\icon.ico" `
        --add-data "$Raiz\banner.png;." `
        --add-data "$Raiz\idiomas;idiomas" `
        --add-data "$Raiz\icon.ico;." `
        --collect-all yt_dlp `
        --collect-all yt_dlp_ejs `
        --collect-submodules mutagen `
        --collect-submodules pystray `
        @extra `
        --paths $Raiz `
        --collect-submodules ytl_mds `
        --add-data "$Raiz\ytl_mds\bloqueo_dominios.txt;ytl_mds" `
        "$Raiz\YTLoader.pyw"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller falló en $arch" }
    # Desde la 1.3.6.1 YTLoader va en carpeta (YTLoader.exe + _internal): ya no se desempaqueta en Temp al abrirlo
    $app = "$dist\YTLoader"

    # Copia portable: el .exe busca yt-dlp, ffmpeg, deno/node junto a sí mismo
    Copy-Item "$Raiz\deps\$arch\*.exe" $app -Force
    Copy-Item "$Raiz\deps\$arch\whisper" $app -Recurse -Force    # subtítulos con IA (whisper.cpp + modelo)
    Copy-Item "$Raiz\juego" $app -Recurse -Force               # juego, animaciones y voces del compañero

    # Programa aparte que enseña qué falló si YTLoader se cae
    & $py -m PyInstaller --noconfirm --clean --onefile --windowed --name "YTLOADER MEMORYDUMP INFORMER" `
        --distpath $app --workpath "$work\informer" --specpath "$work\informer" `
        --icon "$Raiz\icon.ico" "$Raiz\memorydump_informer.pyw"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller falló con el informador en $arch" }

    if (-not $SinInstalador) {
        Write-Host "`n=== Inno Setup $arch ===" -ForegroundColor Cyan
        & $Iscc "/DArch=$arch" "/DAppVersion=$Version" "/DExeDir=$app" "$Raiz\instalador\YTLoader.iss"
        if ($LASTEXITCODE -ne 0) { throw "Inno Setup falló en $arch" }
    }
}
Write-Host "`nListo. Instaladores en $Raiz\instalador\salida" -ForegroundColor Green

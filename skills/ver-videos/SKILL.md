---
name: ver-videos
description: Ver y entender videos de enlaces (YouTube y otros sitios que soporta yt-dlp, o enlaces directos a .mp4) usando YTLoader. Úsala cuando el usuario pegue un enlace de video y pida verlo, resumirlo, explicarlo, sacar datos, citar un momento o responder preguntas sobre su contenido. Saca los datos del video, la transcripción con tiempos y fotogramas repartidos por todo el video.
---

# Ver videos de enlaces con YTLoader

Una IA no reproduce video: lo "ve" con **transcripción + fotogramas**. Esta skill usa el motor de YTLoader (`ytl_mds` + yt-dlp + ffmpeg) para sacar ambos.

## Pasos

1. **Comprueba YTLoader.** Busca la carpeta que contiene `ytl_mds/` (en este repositorio, dos niveles arriba de esta skill). Si no existe: `git clone https://github.com/eltender1227/YTLoader`. Necesitas `python3`, `yt-dlp` (`pip install yt-dlp mutagen`) y `ffmpeg`.
2. **Ejecuta el script** con el enlace:
   ```bash
   python3 scripts/ver_video.py "URL" --salida /ruta/temporal/video --fotogramas 12
   ```
   Opciones: `--idiomas es,en` (subtítulos preferidos), `--fotogramas N` (más para videos largos o visuales), `--solo-texto` (sin bajar el video), `--calidad 360`, `--ytloader RUTA`.
3. **Lee `resumen.md`** (datos, descripción, capítulos, transcripción con `[m:ss]`). Si es muy largo, léelo por partes.
4. **Mira los fotogramas** de `fotogramas/` (el nombre lleva el minuto). Ábrelos con tu herramienta de lectura de imágenes. Para algo concreto, vuelve a ejecutar con más fotogramas o pide al usuario el minuto.
5. **Responde** citando momentos (`[3:41]`). Distingue lo que *oíste* (transcripción) de lo que *viste* (fotogramas).

## Reglas

- Si `resultado.json` trae `avisos`, díselos al usuario (sin subtítulos → solo sabes lo que muestran los fotogramas; sin ffmpeg → sin imágenes).
- Los fotogramas son muestras (≈1 cada `duración/N`): no afirmes qué pasa *entre* ellos ni describas audio, música o tono si no está en la transcripción.
- No inventes contenido. Si no pudiste obtener datos, dilo.
- YTLoader **bloquea contenido para adultos** y sitios de su lista; respeta ese bloqueo, no lo esquives.
- Usa esto solo con contenido que el usuario tenga derecho a ver/descargar. El script borra el video completo al terminar; solo quedan texto e imágenes.
- Playlists: el script toma solo el video del enlace (`noplaylist`). Para varios videos, ejecútalo una vez por enlace.

<img src="icono.png" alt="Icono de Ver videos" width="128">

# Skill «Ver videos» (Claude · ChatGPT · Gemini · Grok)

Permite que una IA «vea» el video de un enlace: **datos + transcripción con tiempos + fotogramas**, sacados con el motor de YTLoader (`ytl_mds`, yt-dlp y ffmpeg). Respeta el bloqueo de contenido para adultos de YTLoader.

| IA | Cómo se usa | Archivo |
|---|---|---|
| **Claude** (Claude Code, Cowork, Agent Skills) | Autónomo: ejecuta el script, lee el resumen y mira las imágenes | `SKILL.md` (copiar esta carpeta a `~/.claude/skills/ver-videos/`) |
| **ChatGPT** | GPT personalizado; tú ejecutas el script y subes el .zip | `plataformas/chatgpt.md` |
| **Gemini** | Gem; tú ejecutas el script y subes resumen + imágenes | `plataformas/gemini.md` |
| **Grok** | Instrucciones personalizadas; igual que arriba | `plataformas/grok.md` |

ChatGPT, Gemini y Grok en el chat **no pueden ejecutar YTLoader en tu PC**; solo Claude con herramientas de código (Claude Code/Cowork) lo hace solo.

## Requisitos
`python3`, `ffmpeg` y `pip install yt-dlp mutagen`. Para YouTube reciente, yt-dlp necesita un runtime JS (deno o node).

## Uso manual
```bash
python skills/ver-videos/scripts/ver_video.py "https://www.youtube.com/watch?v=..." --salida video
```
Crea `video/resumen.md`, `video/fotogramas/*.jpg` y `video/resultado.json`. Opciones: `--fotogramas N`, `--idiomas es,en`, `--solo-texto`, `--calidad 360`, `--ytloader RUTA`.

## Límites
- Sin subtítulos no hay transcripción (no incluye Whisper; YTLoader sí lo usa en su interfaz).
- Los fotogramas son muestras, no el video completo; el audio no se analiza más que por sus subtítulos.
- Probado con enlaces directos a `.mp4` y el procesado de subtítulos; el camino de YouTube depende de yt-dlp y de tu red.

## Icono
`icono.png` (512×512) e `icono-128.png` sirven para el GPT de ChatGPT, el Gem de Gemini, el perfil de Grok y la skill de Claude.

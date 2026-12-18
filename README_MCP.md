# YTLoader MCP

Servidor MCP (stdio) para que una IA **«vea» videos** de TikTok, YouTube, Instagram, X, etc. cuando no puede abrir el enlace.
Reutiliza lo que ya trae YTLoader: `yt-dlp`, `ffmpeg`, Whisper local (`whisper-cli`) y Gemma 3 4B (`llama.cpp`).

## Instalar dependencias

```bash
pip install mcp yt-dlp
```

Además necesita `ffmpeg` en el PATH (o junto a `YTLoader.pyw`). Para transcribir sin subtítulos, `whisper-cli` + un modelo
`ggml-base.bin` en la carpeta `whisper/` junto a `YTLoader.pyw`. `summarize_video_local` necesita la IA local, que se baja
una vez desde YTLoader (compañero con IA). YouTube necesita `deno` o `node`. Funciona con `mcp` 1.x (FastMCP) y 2.x (MCPServer).

## Registrar el servidor

Cambia la ruta por la de tu copia (en Windows, `C:\\ruta\\YTLoader\\ytloader_mcp.py`).

**Claude Desktop** — `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "ytloader": {
      "command": "python",
      "args": ["/ruta/a/YTLoader/ytloader_mcp.py"]
    }
  }
}
```

**Gemini CLI** — `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "ytloader": {
      "command": "python",
      "args": ["/ruta/a/YTLoader/ytloader_mcp.py"],
      "timeout": 600000
    }
  }
}
```

Si usas un entorno virtual, pon en `command` la ruta de su `python`. Reinicia el cliente tras editar el archivo.

## Herramientas

| Tool | Qué hace |
|---|---|
| `watch_video(url, max_height=720, include_frames=True, max_frames=6)` | Descarga (o reutiliza de la caché) el video ≤ `max_height`, y devuelve metadatos, transcripción con marcas de tiempo, la ruta del MP4 y hasta `max_frames` imágenes JPEG (≤768 px) repartidas uniformemente. Si el video combinado falla, usa solo audio + transcripción. |
| `summarize_video_local(url)` | Mismo pipeline sin imágenes; resume la transcripción con Gemma 3 4B local y devuelve solo texto corto. |

La transcripción usa los subtítulos del autor si existen; si no, Whisper local; como último recurso, los automáticos de la plataforma.

## Notas

- **stdout es solo protocolo MCP.** Los logs van a `stderr`; define `YTLOADER_MCP_LOG=/ruta/log.txt` para enviarlos a un archivo.
- Caché: `<carpeta temporal>/ytloader_mcp/<plataforma>_<id>/` (cámbiala con `YTLOADER_MCP_CACHE`).
- Los enlaces bloqueados por YTLoader (adultos) también se rechazan aquí.

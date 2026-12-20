# El libro de chistes (Android)

App de chistes en español con **más de 1000 chistes** con sabor latinoamericano (México, Centro y Sudamérica, Norteamérica), organizados por categorías: «¿Qué le dice…?», Pepito, Jaimito, colegio, médicos, colmos, informática, animales, comida, bar, matrimonio, trabajo, Navidad, deportes y más, y una sección aparte de **humor negro (+18)**, que no aparece en «Todos» y solo se ve al elegirla.

- Chiste aleatorio, botón «Otro chiste», deslizar para ir al siguiente/anterior, y volver al anterior.
- **«✨ Para ti»**: aprende qué chistes te gustan (👍/👎, o ♥) y te va enseñando más como ellos. Mira la categoría, el formato (frase, pregunta/respuesta, diálogo) y las palabras; al principio explora varias categorías y luego se afina. Todo queda en el móvil y se puede borrar.
- **🎙️ Narrador**: lee el chiste en voz alta (con la **voz de Google** si el móvil la tiene —«Servicios de voz de Google»—, y si no con la predeterminada; en español; hace una pausa antes de la respuesta) y al terminar suenan carcajadas (`assets/risas.mp3`). Se activa con el botón «Narrador», o se oye un chiste suelto con «🔊 Escuchar». Para que se oiga sin internet, hay que tener descargada la voz española de Google (Ajustes → Texto a voz → Google → Instalar datos de voz).
- Filtro por categoría y **favoritos** (se guardan en el móvil).
- Compartir el chiste con cualquier app.
- Funciona sin internet y sin permisos: todo va dentro del APK. Tema claro/oscuro automático.

## Añadir o editar chistes
Los chistes están en `datos/*.txt`, una línea por chiste: `Categoría|Texto`. Dentro del texto, ` // ` separa la pregunta de la respuesta (o los turnos de un diálogo). Después ejecuta:

```
python3 herramientas/generar_chistes.py
```

Eso regenera `app/src/main/assets/chistes.json` (quita duplicados y muestra el recuento por categoría).

## Compilar el APK
GitHub Actions lo compila (`.github/workflows/chistes-apk.yml`), o en local: `gradle assembleRelease` dentro de esta carpeta (JDK 17, Gradle 8.7).

# El payaso de los chistes (Android)

App de chistes en español con **más de 1000 chistes** (más de 1100), organizados por categorías: «¿Qué le dice…?», Pepito, Jaimito, colegio, médicos, colmos, informática, animales, comida, bar, matrimonio, trabajo, Navidad, deportes y más, y una sección aparte de **humor negro (+18)**, que no aparece en «Todos» y solo se ve al elegirla.

- Chiste aleatorio, botón «Otro chiste», deslizar para ir al siguiente/anterior, y volver al anterior.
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

# Administrador de tareas para Android

Como el de Windows: pestaña **Procesos** (con memoria en mapa de calor y "Finalizar tarea") y pestaña **Rendimiento** (RAM en vivo con gráfica, almacenamiento, batería, núcleos).

**Límite de Android:** sin root, el sistema no deja ver los procesos de otras apps. Por eso:
- **Con root:** lista todos los procesos con su memoria (RSS) y los finaliza con `kill -9`.
- **Sin root:** muestra tu propia app con su memoria real y las apps usadas en las últimas 24 h (requiere dar "Acceso de uso" en Ajustes); "Finalizar" usa `killBackgroundProcesses`.
- La RAM total/en uso del sistema se ve siempre.

**Obtener el APK:** GitHub → *Actions* → "Tareas (APK)" → *Run workflow* → descargar el artefacto `Tareas-apk`.
**Vista previa de la interfaz:** `preview.html`.

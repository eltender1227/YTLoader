# Clawd 3D inútil (Windows)

El mismo Clawd en 3D dibujado con todos los motores gráficos que Windows permite, con un medidor de FPS
estilo RivaTuner y un botón para compararlos.

Motores: Vulkan, OpenGL, DirectX 12, DirectX 11, DirectX 10, DirectX 9 (los tres primeros de DirectX
también en WARP, el rasterizador por CPU de Microsoft), Direct2D, GDI (CPU) y un rasterizador propio (CPU).
WebGPU y Metal aparecen en la lista pero marcan "no disponible": Metal es de Apple y WebGPU necesita un runtime que no se incluye.

Compilar (desde Linux con MinGW-w64): `sudo apt install g++-mingw-w64-x86-64-posix libvulkan-dev && make`.
El resultado es `build/Clawd3D-Windows.exe`, un único archivo sin dependencias.

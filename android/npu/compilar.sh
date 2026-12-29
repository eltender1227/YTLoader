#!/usr/bin/env bash
# Compila la parte de la NPU en la imagen oficial de herramientas de Snapdragon y la deja en android/libs/arm64-v8a.
# Uso: android/npu/compilar.sh      (necesita Docker)
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
VERSION=${WHISPER_VERSION:-v1.9.6}
IMAGEN=${IMAGEN:-ghcr.io/snapdragon-toolchain/arm64-android:v0.8}
OBRA=${OBRA:-$AQUI/obra}
SALIDA=$AQUI/../libs/arm64-v8a
mkdir -p "$OBRA" "$SALIDA"
[ -d "$OBRA/whisper" ] || git clone -q --depth 1 -b "$VERSION" https://github.com/ggml-org/whisper.cpp "$OBRA/whisper"
docker run --rm --platform linux/amd64 -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$AQUI:/npu:ro" -v "$OBRA:/obra" "$IMAGEN" bash -euc '
  cmake -S /npu -B /obra/b -G Ninja -DWHISPER_DIR=/obra/whisper \
    -DCMAKE_TOOLCHAIN_FILE=$ANDROID_NDK_ROOT/build/cmake/android.toolchain.cmake -DANDROID_ABI=arm64-v8a \
    -DANDROID_PLATFORM=android-31 -DANDROID_STL=c++_static -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
    -DCMAKE_C_FLAGS="-march=armv8.2-a+fp16+dotprod+i8mm" -DCMAKE_CXX_FLAGS="-march=armv8.2-a+fp16+dotprod+i8mm" \
    -DGGML_NATIVE=OFF -DGGML_OPENMP=OFF -DGGML_HEXAGON=ON -DPREBUILT_LIB_DIR=android_aarch64 \
    -DHEXAGON_SDK_ROOT=$HEXAGON_SDK_ROOT -DHEXAGON_TOOLS_ROOT=$HEXAGON_TOOLS_ROOT \
    -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_SERVER=OFF -DWHISPER_BUILD_EXAMPLES=ON
  cmake --build /obra/b --target whisper-cli npu-probe htp-v73 htp-v75 htp-v79 htp-v81 htp-v85
  $ANDROID_NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip $(find /obra/b -type f \( -name whisper-cli -o -name npu-probe \))'
cp "$(find "$OBRA/b" -type f -name whisper-cli)" "$SALIDA/libwhispernpu.so"
cp "$(find "$OBRA/b" -type f -name npu-probe)" "$SALIDA/libnpuprobe.so"
find "$OBRA/b" -name 'libggml-htp-v*.so' -path '*ggml-hexagon*' -not -path '*htp-v*-prefix*' -exec cp {} "$SALIDA/" \;
ls -la "$SALIDA"

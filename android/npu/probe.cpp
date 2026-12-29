// Sale con 0 y escribe el nombre del dispositivo si la NPU arranca de verdad (abre una sesión en ella).
#include "ggml-backend.h"
#include <cstdio>

int main() {
    for (size_t i = 0; i < ggml_backend_dev_count(); ++i) {
        ggml_backend_dev_t dev = ggml_backend_dev_get(i);
        if (ggml_backend_dev_type(dev) != GGML_BACKEND_DEVICE_TYPE_GPU) continue;  // Hexagon se anuncia así
        ggml_backend_t backend = ggml_backend_dev_init(dev, nullptr);
        if (!backend) continue;
        std::printf("npu: %s\n", ggml_backend_dev_name(dev));
        ggml_backend_free(backend);
        return 0;
    }
    return 1;
}

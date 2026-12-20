// Motores que existen en la lista pero que Windows no puede ejecutar (WebGPU, Metal).
#include "common.h"

namespace {
struct Unavail : Renderer {
    std::wstring why;
    explicit Unavail(const wchar_t* w) : why(w) {}
    bool init(HWND, int, int, std::wstring& err) override { err = why; return false; }
    bool frame(const Scene&) override { return false; }
};
}  // namespace

std::unique_ptr<Renderer> makeUnavailable(const wchar_t* why) { return std::unique_ptr<Renderer>(new Unavail(why)); }

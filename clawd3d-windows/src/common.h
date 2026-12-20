// Clawd 3D inutil para Windows: tipos y matematicas compartidas por todos los motores.
#pragma once
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

struct Mat { float m[16]; };   // columnas: m[col * 4 + fila]

inline Mat identity() { Mat r{}; r.m[0] = r.m[5] = r.m[10] = r.m[15] = 1.f; return r; }
inline Mat mul(const Mat& a, const Mat& b) {
    Mat r{};
    for (int c = 0; c < 4; c++)
        for (int row = 0; row < 4; row++) {
            float s = 0;
            for (int k = 0; k < 4; k++) s += a.m[k * 4 + row] * b.m[c * 4 + k];
            r.m[c * 4 + row] = s;
        }
    return r;
}
inline Mat translate(float x, float y, float z) { Mat r = identity(); r.m[12] = x; r.m[13] = y; r.m[14] = z; return r; }
inline Mat scale(float x, float y, float z) { Mat r = identity(); r.m[0] = x; r.m[5] = y; r.m[10] = z; return r; }
inline Mat rotX(float deg) {
    float a = deg * 3.14159265f / 180.f, c = std::cos(a), s = std::sin(a);
    Mat r = identity(); r.m[5] = c; r.m[6] = s; r.m[9] = -s; r.m[10] = c; return r;
}
inline Mat rotY(float deg) {
    float a = deg * 3.14159265f / 180.f, c = std::cos(a), s = std::sin(a);
    Mat r = identity(); r.m[0] = c; r.m[2] = -s; r.m[8] = s; r.m[10] = c; return r;
}

enum Proj { PROJ_GL, PROJ_D3D, PROJ_VK };
inline Mat perspective(Proj p, float fovDeg, float aspect, float zn, float zf) {
    float f = 1.f / std::tan(fovDeg * 3.14159265f / 360.f);
    Mat r{};
    r.m[0] = f / aspect;
    r.m[5] = (p == PROJ_VK) ? -f : f;
    r.m[11] = -1.f;
    if (p == PROJ_GL) { r.m[10] = (zf + zn) / (zn - zf); r.m[14] = 2.f * zf * zn / (zn - zf); }
    else { r.m[10] = zf / (zn - zf); r.m[14] = zf * zn / (zn - zf); }
    return r;
}

// ---- modelo de Clawd: cajas {x,y,z, w,h,d, r,g,b}, en unidades de mundo (y hacia arriba)
inline std::vector<std::array<float, 9>> makeBoxes() {
    auto b = [](float x, float y, float z, float w, float h, float d, int rgb) {
        return std::array<float, 9>{x / 100.f, -(y - 18.5f) / 100.f, z / 100.f, w / 100.f, h / 100.f, d / 100.f,
            ((rgb >> 16) & 255) / 255.f, ((rgb >> 8) & 255) / 255.f, (rgb & 255) / 255.f};
    };
    return {
        b(0, 0, 0, 180, 112, 112, 0xD97757),
        b(-38, -6, 57, 15, 34, 6, 0x2B1710), b(38, -6, 57, 15, 34, 6, 0x2B1710),
        b(-104, 14, 0, 30, 46, 46, 0xD97757), b(104, 14, 0, 30, 46, 46, 0xD97757),
        b(-66, 74, 0, 24, 38, 30, 0xD97757), b(-22, 74, 0, 24, 38, 30, 0xD97757),
        b(22, 74, 0, 24, 38, 30, 0xD97757), b(66, 74, 0, 24, 38, 30, 0xD97757),
    };
}
inline const std::vector<std::array<float, 9>>& boxes() { static auto v = makeBoxes(); return v; }

// cubo unitario: 36 vertices {pos(3), normal(3)}
inline std::vector<float> cubeVerts() {
    std::vector<float> d;
    const float sq[4][2] = {{-1, -1}, {1, -1}, {1, 1}, {-1, 1}};
    const int tri[6] = {0, 1, 2, 0, 2, 3};
    for (int a = 0; a < 3; a++)
        for (int s = -1; s <= 1; s += 2)
            for (int q : tri) {
                float p[3] = {0, 0, 0}, n[3] = {0, 0, 0};
                int u = (a + 1) % 3, v = (a + 2) % 3;
                p[a] = 0.5f * s; p[u] = 0.5f * sq[q][0]; p[v] = 0.5f * sq[q][1];
                n[a] = (float) s;
                d.insert(d.end(), {p[0], p[1], p[2], n[0], n[1], n[2]});
            }
    return d;
}

struct Scene { float rx = -12.f, ry = 28.f; int count = 1; };

const float SPACING = 2.6f;
inline int gridCols(int n) { return (int) std::ceil(std::sqrt((float) n)); }
inline int gridRows(int n) { return (n + gridCols(n) - 1) / gridCols(n); }
inline void gridPos(int i, int n, float& x, float& y) {
    int c = gridCols(n), r = gridRows(n);
    x = ((i % c) - (c - 1) / 2.f) * SPACING;
    y = ((r - 1) / 2.f - (i / c)) * SPACING;
}
inline float camZ(int n, float aspect) {
    float t = std::tan(22.5f * 3.14159265f / 180.f);
    float byH = gridRows(n) * SPACING / (2.f * t);
    float byW = gridCols(n) * SPACING / (2.f * t * aspect);
    return (byH > byW ? byH : byW) * 1.1f + 2.f;
}
inline Mat viewMat(const Scene& s, float aspect) { return translate(0, 0, -camZ(s.count, aspect)); }
inline Mat rotMat(const Scene& s) { return mul(rotX(s.rx), rotY(s.ry)); }

// matriz local (traslacion * escala) de cada caja, calculada una sola vez
inline const std::vector<Mat>& boxMats() {
    static std::vector<Mat> v = [] {
        std::vector<Mat> r;
        for (auto& b : boxes()) r.push_back(mul(translate(b[0], b[1], b[2]), scale(b[3], b[4], b[5])));
        return r;
    }();
    return v;
}

// planos cercano y lejano ajustados a la distancia de camara (con 100.000 Clawds la camara queda muy lejos)
inline void clipPlanes(const Scene& s, float aspect, float& zn, float& zf) {
    float cz = camZ(s.count, aspect);
    zn = std::max(0.1f, cz * 0.5f);
    zf = cz * 1.5f + 10.f;
}

// recorre todas las cajas de todos los Clawds: fn(world, caja)
template <class F> void forEachWorld(const Scene& s, F&& fn) {
    Mat R = rotMat(s);
    const auto& bm = boxMats();
    for (int i = 0; i < s.count; i++) {
        float gx, gy;
        gridPos(i, s.count, gx, gy);
        Mat W = mul(translate(gx, gy, 0), R);
        for (size_t k = 0; k < bm.size(); k++) fn(mul(W, bm[k]), boxes()[k]);
    }
}

// datos por caja para los shaders: mvp + rotacion (3 columnas) + color = 32 floats
struct DrawData { float mvp[16]; float r0[4], r1[4], r2[4]; float col[4]; };
template <class F> void forEachDraw(const Scene& s, float aspect, Proj pj, F&& fn) {
    float zn, zf;
    clipPlanes(s, aspect, zn, zf);
    Mat vp = mul(perspective(pj, 45.f, aspect, zn, zf), viewMat(s, aspect));
    Mat R = rotMat(s);
    const auto& bm = boxMats();
    DrawData d;
    d.r0[0] = R.m[0]; d.r0[1] = R.m[1]; d.r0[2] = R.m[2]; d.r0[3] = 0;
    d.r1[0] = R.m[4]; d.r1[1] = R.m[5]; d.r1[2] = R.m[6]; d.r1[3] = 0;
    d.r2[0] = R.m[8]; d.r2[1] = R.m[9]; d.r2[2] = R.m[10]; d.r2[3] = 0;
    for (int i = 0; i < s.count; i++) {
        float gx, gy;
        gridPos(i, s.count, gx, gy);
        Mat vpw = mul(vp, mul(translate(gx, gy, 0), R));
        for (size_t k = 0; k < bm.size(); k++) {
            Mat mvp = mul(vpw, bm[k]);
            std::memcpy(d.mvp, mvp.m, 64);
            const auto& b = boxes()[k];
            d.col[0] = b[6]; d.col[1] = b[7]; d.col[2] = b[8]; d.col[3] = 1;
            fn(d);
        }
    }
}

// ---- caras proyectadas para los motores por software (GDI y rasterizador propio)
struct Face { float x[4], y[4], inv[4]; uint32_t color; float depth; };
void projectFaces(const Scene& s, int w, int h, std::vector<Face>& out);

// ---- interfaz de motor
struct Renderer {
    std::wstring gpu;                      // nombre de la GPU / motor real
    virtual int limit() const { return 0x7fffffff; }   // maximo de Clawds que este motor puede dibujar con fluidez
    virtual bool init(HWND wnd, int w, int h, std::wstring& err) = 0;
    virtual void resize(int, int) {}
    virtual bool frame(const Scene& s) = 0;   // dibuja y presenta; false = error fatal
    virtual ~Renderer() {}
};
std::unique_ptr<Renderer> makeSoftware();
std::unique_ptr<Renderer> makeGdi();
std::unique_ptr<Renderer> makeGL();
std::unique_ptr<Renderer> makeD3D11(bool warp);
std::unique_ptr<Renderer> makeD3D12(bool warp);
std::unique_ptr<Renderer> makeD3D10(bool warp);
std::unique_ptr<Renderer> makeD3D9();
std::unique_ptr<Renderer> makeUnavailable(const wchar_t* why);
std::unique_ptr<Renderer> makeD2D();
std::unique_ptr<Renderer> makeVulkan();

// HLSL comun para Direct3D 11 y 12
extern const char* kHlsl;

inline std::wstring widen(const std::string& s) {
    if (s.empty()) return L"";
    int n = MultiByteToWideChar(CP_ACP, 0, s.c_str(), -1, nullptr, 0);
    std::wstring w(n > 0 ? n - 1 : 0, L'\0');
    if (n > 1) MultiByteToWideChar(CP_ACP, 0, s.c_str(), -1, &w[0], n);
    return w;
}
inline std::wstring hrText(const wchar_t* what, long hr) {
    wchar_t b[160];
    swprintf(b, 160, L"%ls (0x%08lX)", what, (unsigned long) hr);
    return b;
}

// Motores por CPU: "Software" (rasterizador propio con z-buffer) y "GDI" (poligonos de Windows).
#include "common.h"
#include <algorithm>
#include <unordered_map>

void projectFaces(const Scene& s, int w, int h, std::vector<Face>& out) {
    out.clear();
    float aspect = (float) w / (float) h;
    float cz = camZ(s.count, aspect);
    float k = h * 0.5f * 2.4142136f, cx0 = w / 2.f, cy0 = h / 2.f;
    Mat R = rotMat(s);
    auto rot = [&](float x, float y, float z, float* o) {
        o[0] = R.m[0] * x + R.m[4] * y + R.m[8] * z;
        o[1] = R.m[1] * x + R.m[5] * y + R.m[9] * z;
        o[2] = R.m[2] * x + R.m[6] * y + R.m[10] * z;
    };
    const float su[4] = {-1, 1, 1, -1}, sv[4] = {-1, -1, 1, 1};
    const float L[3] = {0.4f / 1.077033f, 0.8f / 1.077033f, 0.6f / 1.077033f};
    for (int i = 0; i < s.count; i++) {
        float gx, gy;
        gridPos(i, s.count, gx, gy);
        for (auto& b : boxes()) {
            float half[3] = {b[3] / 2, b[4] / 2, b[5] / 2};
            for (int a = 0; a < 3; a++)
                for (int sg = -1; sg <= 1; sg += 2) {
                    float nl[3] = {0, 0, 0}, nw[3];
                    nl[a] = (float) sg;
                    rot(nl[0], nl[1], nl[2], nw);
                    float fc[3] = {b[0], b[1], b[2]};
                    fc[a] += sg * half[a];
                    float cw[3];
                    rot(fc[0], fc[1], fc[2], cw);
                    cw[0] += gx; cw[1] += gy;
                    if (nw[0] * -cw[0] + nw[1] * -cw[1] + nw[2] * (cz - cw[2]) <= 0.f) continue;
                    Face f;
                    int u = (a + 1) % 3, v = (a + 2) % 3;
                    for (int q = 0; q < 4; q++) {
                        float p[3] = {fc[0], fc[1], fc[2]};
                        p[u] += su[q] * half[u];
                        p[v] += sv[q] * half[v];
                        float r3[3];
                        rot(p[0], p[1], p[2], r3);
                        float d = cz - r3[2];
                        f.x[q] = cx0 + (r3[0] + gx) * k / d;
                        f.y[q] = cy0 - (r3[1] + gy) * k / d;
                        f.inv[q] = 1.f / d;
                    }
                    float lit = 0.35f + 0.65f * std::max(nw[0] * L[0] + nw[1] * L[1] + nw[2] * L[2], 0.f);
                    f.color = ((uint32_t) (b[6] * lit * 255.f) << 16) | ((uint32_t) (b[7] * lit * 255.f) << 8) |
                              (uint32_t) (b[8] * lit * 255.f);
                    f.depth = cz - cw[2];
                    out.push_back(f);
                }
        }
    }
}

namespace {

const uint32_t kBg = 0x001F1E1D;

struct SoftR : Renderer {
    HWND wnd = nullptr;
    HDC dc = nullptr, mem = nullptr;
    HBITMAP bmp = nullptr, old = nullptr;
    uint32_t* px = nullptr;
    int w = 0, h = 0;
    std::vector<float> z;
    std::vector<Face> faces;

    void make(int ww, int hh) {
        w = std::max(1, ww); h = std::max(1, hh);
        BITMAPINFO bi{};
        bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
        bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = -h;
        bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32; bi.bmiHeader.biCompression = BI_RGB;
        bmp = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, (void**) &px, nullptr, 0);
        mem = CreateCompatibleDC(dc);
        old = (HBITMAP) SelectObject(mem, bmp);
        z.assign((size_t) w * h, 0.f);
    }
    void drop() {
        if (mem) { SelectObject(mem, old); DeleteDC(mem); }
        if (bmp) DeleteObject(bmp);
        mem = nullptr; bmp = nullptr; px = nullptr;
    }
    int limit() const override { return 3000; }
    bool init(HWND wd, int ww, int hh, std::wstring& err) override {
        wnd = wd; dc = GetDC(wnd);
        make(ww, hh);
        if (!px) { err = L"No se pudo crear el bitmap"; return false; }
        gpu = L"CPU: rasterizador propio con z-buffer";
        return true;
    }
    void resize(int ww, int hh) override { drop(); make(ww, hh); }
    ~SoftR() override { drop(); if (dc) ReleaseDC(wnd, dc); }

    void tri(float x0, float y0, float i0, float x1, float y1, float i1, float x2, float y2, float i2, uint32_t c) {
        float area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0);
        if (std::fabs(area) < 1e-6f) return;
        int minx = std::max(0, (int) std::floor(std::min({x0, x1, x2})));
        int maxx = std::min(w - 1, (int) std::ceil(std::max({x0, x1, x2})));
        int miny = std::max(0, (int) std::floor(std::min({y0, y1, y2})));
        int maxy = std::min(h - 1, (int) std::ceil(std::max({y0, y1, y2})));
        float ia = 1.f / area;
        for (int y = miny; y <= maxy; y++) {
            float py = y + 0.5f;
            for (int x = minx; x <= maxx; x++) {
                float pxx = x + 0.5f;
                float w0 = ((x1 - pxx) * (y2 - py) - (x2 - pxx) * (y1 - py)) * ia;
                float w1 = ((x2 - pxx) * (y0 - py) - (x0 - pxx) * (y2 - py)) * ia;
                float w2 = 1.f - w0 - w1;
                if (w0 < 0 || w1 < 0 || w2 < 0) continue;
                float inv = w0 * i0 + w1 * i1 + w2 * i2;
                size_t idx = (size_t) y * w + x;
                if (inv > z[idx]) { z[idx] = inv; px[idx] = c; }
            }
        }
    }

    bool frame(const Scene& s) override {
        if (!px) return false;
        std::fill(px, px + (size_t) w * h, kBg);
        std::fill(z.begin(), z.end(), 0.f);
        projectFaces(s, w, h, faces);
        for (auto& f : faces) {
            tri(f.x[0], f.y[0], f.inv[0], f.x[1], f.y[1], f.inv[1], f.x[2], f.y[2], f.inv[2], f.color);
            tri(f.x[0], f.y[0], f.inv[0], f.x[2], f.y[2], f.inv[2], f.x[3], f.y[3], f.inv[3], f.color);
        }
        BitBlt(dc, 0, 0, w, h, mem, 0, 0, SRCCOPY);
        return true;
    }
};

struct GdiR : Renderer {
    HWND wnd = nullptr;
    HDC dc = nullptr, mem = nullptr;
    HBITMAP bmp = nullptr, old = nullptr;
    HBRUSH bg = nullptr;
    int w = 0, h = 0;
    std::vector<Face> faces;
    std::unordered_map<uint32_t, HBRUSH> brushes;

    void make(int ww, int hh) {
        w = std::max(1, ww); h = std::max(1, hh);
        mem = CreateCompatibleDC(dc);
        bmp = CreateCompatibleBitmap(dc, w, h);
        old = (HBITMAP) SelectObject(mem, bmp);
        SelectObject(mem, GetStockObject(NULL_PEN));
    }
    void drop() {
        if (mem) { SelectObject(mem, old); DeleteDC(mem); }
        if (bmp) DeleteObject(bmp);
        mem = nullptr; bmp = nullptr;
    }
    int limit() const override { return 1500; }
    bool init(HWND wd, int ww, int hh, std::wstring& err) override {
        wnd = wd; dc = GetDC(wnd);
        make(ww, hh);
        bg = CreateSolidBrush(RGB(0x1F, 0x1E, 0x1D));
        gpu = L"CPU: GDI (Polygon de Windows)";
        (void) err;
        return mem && bmp;
    }
    void resize(int ww, int hh) override { drop(); make(ww, hh); }
    ~GdiR() override {
        drop();
        for (auto& kv : brushes) DeleteObject(kv.second);
        if (bg) DeleteObject(bg);
        if (dc) ReleaseDC(wnd, dc);
    }
    HBRUSH brush(uint32_t c) {
        uint32_t key = c & 0x00F8F8F8u;
        auto it = brushes.find(key);
        if (it != brushes.end()) return it->second;
        if (brushes.size() > 3000) { for (auto& kv : brushes) DeleteObject(kv.second); brushes.clear(); }
        HBRUSH b = CreateSolidBrush(RGB((key >> 16) & 255, (key >> 8) & 255, key & 255));
        brushes[key] = b;
        return b;
    }
    bool frame(const Scene& s) override {
        RECT r = {0, 0, w, h};
        FillRect(mem, &r, bg);
        projectFaces(s, w, h, faces);
        std::sort(faces.begin(), faces.end(), [](const Face& a, const Face& b) { return a.depth > b.depth; });
        for (auto& f : faces) {
            POINT p[4];
            for (int i = 0; i < 4; i++) { p[i].x = (LONG) std::lround(f.x[i]); p[i].y = (LONG) std::lround(f.y[i]); }
            SelectObject(mem, brush(f.color));
            Polygon(mem, p, 4);
        }
        BitBlt(dc, 0, 0, w, h, mem, 0, 0, SRCCOPY);
        return true;
    }
};

}  // namespace

std::unique_ptr<Renderer> makeSoftware() { return std::unique_ptr<Renderer>(new SoftR()); }
std::unique_ptr<Renderer> makeGdi() { return std::unique_ptr<Renderer>(new GdiR()); }

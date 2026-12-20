// Motor Direct2D: rellena cada cara como una geometria 2D acelerada por la GPU.
#include "common.h"
#include <algorithm>
#include <d2d1.h>

namespace {

template <class T> void rel(T*& p) { if (p) { p->Release(); p = nullptr; } }

struct D2 : Renderer {
    ID2D1Factory* fac = nullptr;
    ID2D1HwndRenderTarget* rt = nullptr;
    ID2D1SolidColorBrush* br = nullptr;
    std::vector<Face> faces;
    int w = 1, h = 1;

    int limit() const override { return 400; }
    bool init(HWND wnd, int ww, int hh, std::wstring& err) override {
        w = std::max(1, ww); h = std::max(1, hh);
        HRESULT hr = D2D1CreateFactory(D2D1_FACTORY_TYPE_SINGLE_THREADED, __uuidof(ID2D1Factory), nullptr, (void**) &fac);
        if (FAILED(hr)) { err = hrText(L"D2D1CreateFactory", hr); return false; }
        D2D1_RENDER_TARGET_PROPERTIES rtp{};
        rtp.type = D2D1_RENDER_TARGET_TYPE_DEFAULT;
        rtp.pixelFormat.format = DXGI_FORMAT_UNKNOWN;
        rtp.pixelFormat.alphaMode = D2D1_ALPHA_MODE_UNKNOWN;
        D2D1_HWND_RENDER_TARGET_PROPERTIES hp{};
        hp.hwnd = wnd;
        hp.pixelSize.width = w; hp.pixelSize.height = h;
        hp.presentOptions = D2D1_PRESENT_OPTIONS_IMMEDIATELY;
        hr = fac->CreateHwndRenderTarget(&rtp, &hp, &rt);
        if (FAILED(hr)) { err = hrText(L"CreateHwndRenderTarget", hr); return false; }
        D2D1_COLOR_F c = {1.f, 1.f, 1.f, 1.f};
        hr = rt->CreateSolidColorBrush(&c, nullptr, &br);
        if (FAILED(hr)) { err = hrText(L"CreateSolidColorBrush", hr); return false; }
        rt->SetAntialiasMode(D2D1_ANTIALIAS_MODE_PER_PRIMITIVE);
        gpu = L"Direct2D (geometrias 2D aceleradas)";
        return true;
    }
    void resize(int ww, int hh) override {
        w = std::max(1, ww); h = std::max(1, hh);
        if (rt) { D2D1_SIZE_U s = {(UINT32) w, (UINT32) h}; rt->Resize(&s); }
    }
    ~D2() override { rel(br); rel(rt); rel(fac); }

    bool frame(const Scene& s) override {
        rt->BeginDraw();
        D2D1_COLOR_F bg = {0.122f, 0.118f, 0.114f, 1.f};
        rt->Clear(&bg);
        projectFaces(s, w, h, faces);
        std::sort(faces.begin(), faces.end(), [](const Face& a, const Face& b) { return a.depth > b.depth; });
        for (auto& f : faces) {
            ID2D1PathGeometry* g = nullptr;
            if (FAILED(fac->CreatePathGeometry(&g))) continue;
            ID2D1GeometrySink* sk = nullptr;
            if (SUCCEEDED(g->Open(&sk))) {
                D2D1_POINT_2F p0 = {f.x[0], f.y[0]};
                sk->BeginFigure(p0, D2D1_FIGURE_BEGIN_FILLED);
                for (int i = 1; i < 4; i++) { D2D1_POINT_2F p = {f.x[i], f.y[i]}; sk->AddLine(p); }
                sk->EndFigure(D2D1_FIGURE_END_CLOSED);
                sk->Close();
                rel(sk);
                D2D1_COLOR_F c = {((f.color >> 16) & 255) / 255.f, ((f.color >> 8) & 255) / 255.f, (f.color & 255) / 255.f, 1.f};
                br->SetColor(&c);
                rt->FillGeometry(g, br, nullptr);
            }
            rel(g);
        }
        HRESULT hr = rt->EndDraw();
        return hr != D2DERR_RECREATE_TARGET;
    }
};

}  // namespace

std::unique_ptr<Renderer> makeD2D() { return std::unique_ptr<Renderer>(new D2()); }

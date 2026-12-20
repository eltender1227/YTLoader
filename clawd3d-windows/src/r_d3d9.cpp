// Motor Direct3D 9 (tuberia fija con iluminacion de hardware).
#include "common.h"
#include <algorithm>
#include <d3d9.h>

namespace {

template <class T> void rel(T*& p) { if (p) { p->Release(); p = nullptr; } }

struct D9 : Renderer {
    int w = 1, h = 1;
    HWND wnd = nullptr;
    IDirect3D9* d3d = nullptr;
    IDirect3DDevice9* dev = nullptr;
    IDirect3DVertexBuffer9* vb = nullptr;
    D3DPRESENT_PARAMETERS pp{};

    bool init(HWND wd, int ww, int hh, std::wstring& err) override {
        wnd = wd; w = std::max(1, ww); h = std::max(1, hh);
        d3d = Direct3DCreate9(D3D_SDK_VERSION);
        if (!d3d) { err = L"Direct3DCreate9 fallo"; return false; }
        pp.Windowed = TRUE; pp.SwapEffect = D3DSWAPEFFECT_DISCARD; pp.BackBufferFormat = D3DFMT_UNKNOWN;
        pp.BackBufferWidth = w; pp.BackBufferHeight = h;
        pp.EnableAutoDepthStencil = TRUE; pp.AutoDepthStencilFormat = D3DFMT_D16; pp.hDeviceWindow = wnd;
        pp.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
        HRESULT hr = d3d->CreateDevice(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, wnd, D3DCREATE_HARDWARE_VERTEXPROCESSING, &pp, &dev);
        if (FAILED(hr)) hr = d3d->CreateDevice(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, wnd, D3DCREATE_SOFTWARE_VERTEXPROCESSING, &pp, &dev);
        if (FAILED(hr)) { err = hrText(L"CreateDevice (Direct3D 9)", hr); return false; }
        D3DADAPTER_IDENTIFIER9 id;
        if (SUCCEEDED(d3d->GetAdapterIdentifier(D3DADAPTER_DEFAULT, 0, &id))) gpu = widen(id.Description);
        std::vector<float> cube = cubeVerts();
        UINT bytes = (UINT) (cube.size() * sizeof(float));
        hr = dev->CreateVertexBuffer(bytes, 0, D3DFVF_XYZ | D3DFVF_NORMAL, D3DPOOL_MANAGED, &vb, nullptr);
        if (FAILED(hr)) { err = hrText(L"CreateVertexBuffer", hr); return false; }
        void* p = nullptr;
        vb->Lock(0, bytes, &p, 0);
        std::memcpy(p, cube.data(), bytes);
        vb->Unlock();
        return true;
    }
    void resize(int ww, int hh) override {
        w = std::max(1, ww); h = std::max(1, hh);
        if (!dev) return;
        pp.BackBufferWidth = w; pp.BackBufferHeight = h;
        dev->Reset(&pp);
    }
    ~D9() override { rel(vb); rel(dev); rel(d3d); }

    bool frame(const Scene& s) override {
        HRESULT st = dev->TestCooperativeLevel();
        if (st == D3DERR_DEVICENOTRESET) { dev->Reset(&pp); return true; }
        if (FAILED(st)) return true;
        dev->Clear(0, nullptr, D3DCLEAR_TARGET | D3DCLEAR_ZBUFFER, D3DCOLOR_COLORVALUE(0.122f, 0.118f, 0.114f, 1.f), 1.f, 0);
        if (FAILED(dev->BeginScene())) return true;
        float aspect = (float) w / h;
        float zn, zf;
        clipPlanes(s, aspect, zn, zf);
        Mat P = perspective(PROJ_D3D, 45.f, aspect, zn, zf);
        Mat V = viewMat(s, aspect);
        dev->SetTransform(D3DTS_PROJECTION, (const D3DMATRIX*) P.m);
        dev->SetTransform(D3DTS_VIEW, (const D3DMATRIX*) V.m);
        dev->SetRenderState(D3DRS_LIGHTING, TRUE);
        dev->SetRenderState(D3DRS_NORMALIZENORMALS, TRUE);
        dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
        dev->SetRenderState(D3DRS_ZENABLE, TRUE);
        dev->SetRenderState(D3DRS_AMBIENT, D3DCOLOR_COLORVALUE(0.35f, 0.35f, 0.35f, 1.f));
        D3DLIGHT9 L{};
        L.Type = D3DLIGHT_DIRECTIONAL;
        float n = 1.077033f;
        L.Direction = {-0.4f / n, -0.8f / n, -0.6f / n};
        L.Diffuse = {0.65f, 0.65f, 0.65f, 1.f};
        dev->SetLight(0, &L);
        dev->LightEnable(0, TRUE);
        dev->SetFVF(D3DFVF_XYZ | D3DFVF_NORMAL);
        dev->SetStreamSource(0, vb, 0, 24);
        forEachWorld(s, [&](const Mat& world, const std::array<float, 9>& b) {
            dev->SetTransform(D3DTS_WORLD, (const D3DMATRIX*) world.m);
            D3DMATERIAL9 m{};
            m.Diffuse = {b[6], b[7], b[8], 1.f};
            m.Ambient = m.Diffuse;
            dev->SetMaterial(&m);
            dev->DrawPrimitive(D3DPT_TRIANGLELIST, 0, 12);
        });
        dev->EndScene();
        HRESULT hr = dev->Present(nullptr, nullptr, nullptr, nullptr);
        return hr != D3DERR_DRIVERINTERNALERROR;
    }
};

}  // namespace

std::unique_ptr<Renderer> makeD3D9() { return std::unique_ptr<Renderer>(new D9()); }

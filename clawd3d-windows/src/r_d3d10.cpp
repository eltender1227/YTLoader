// Motores Direct3D 10: en la GPU y en WARP10 (CPU).
#include "common.h"
#include <algorithm>
#include <d3d10.h>
#include <d3dcompiler.h>
#include <dxgi.h>

namespace {

template <class T> void rel(T*& p) { if (p) { p->Release(); p = nullptr; } }

struct D10 : Renderer {
    bool warp;
    explicit D10(bool w) : warp(w) {}
    int w = 1, h = 1;
    ID3D10Device* dev = nullptr;
    IDXGISwapChain* sc = nullptr;
    ID3D10RenderTargetView* rtv = nullptr;
    ID3D10Texture2D* depth = nullptr;
    ID3D10DepthStencilView* dsv = nullptr;
    ID3D10VertexShader* vs = nullptr;
    ID3D10PixelShader* ps = nullptr;
    ID3D10InputLayout* il = nullptr;
    ID3D10Buffer* vb = nullptr;
    ID3D10Buffer* cb = nullptr;
    ID3D10DepthStencilState* dss = nullptr;
    ID3D10RasterizerState* rs = nullptr;

    void makeTargets() {
        ID3D10Texture2D* back = nullptr;
        sc->GetBuffer(0, __uuidof(ID3D10Texture2D), (void**) &back);
        dev->CreateRenderTargetView(back, nullptr, &rtv);
        rel(back);
        D3D10_TEXTURE2D_DESC td{};
        td.Width = w; td.Height = h; td.MipLevels = 1; td.ArraySize = 1;
        td.Format = DXGI_FORMAT_D32_FLOAT; td.SampleDesc.Count = 1; td.BindFlags = D3D10_BIND_DEPTH_STENCIL;
        dev->CreateTexture2D(&td, nullptr, &depth);
        dev->CreateDepthStencilView(depth, nullptr, &dsv);
    }
    void dropTargets() {
        if (dev) dev->OMSetRenderTargets(0, nullptr, nullptr);
        rel(dsv); rel(depth); rel(rtv);
    }

    bool init(HWND wnd, int ww, int hh, std::wstring& err) override {
        w = std::max(1, ww); h = std::max(1, hh);
        DXGI_SWAP_CHAIN_DESC sd{};
        sd.BufferDesc.Width = w; sd.BufferDesc.Height = h; sd.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        sd.SampleDesc.Count = 1; sd.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        sd.BufferCount = 2; sd.OutputWindow = wnd; sd.Windowed = TRUE; sd.SwapEffect = DXGI_SWAP_EFFECT_DISCARD;
        HRESULT hr = D3D10CreateDeviceAndSwapChain(nullptr, warp ? D3D10_DRIVER_TYPE_WARP : D3D10_DRIVER_TYPE_HARDWARE,
            nullptr, 0, D3D10_SDK_VERSION, &sd, &sc, &dev);
        if (FAILED(hr)) { err = hrText(L"D3D10CreateDeviceAndSwapChain", hr); return false; }
        {
            IDXGIDevice* dd = nullptr; IDXGIAdapter* ad = nullptr;
            if (SUCCEEDED(dev->QueryInterface(__uuidof(IDXGIDevice), (void**) &dd)) && SUCCEEDED(dd->GetAdapter(&ad))) {
                DXGI_ADAPTER_DESC desc;
                if (SUCCEEDED(ad->GetDesc(&desc))) gpu = desc.Description;
            }
            rel(ad); rel(dd);
            if (warp) gpu = L"CPU: WARP10 (" + gpu + L")";
        }
        ID3DBlob *vsb = nullptr, *psb = nullptr, *eb = nullptr;
        hr = D3DCompile(kHlsl, strlen(kHlsl), nullptr, nullptr, nullptr, "vs", "vs_4_0", D3DCOMPILE_PACK_MATRIX_COLUMN_MAJOR, 0, &vsb, &eb);
        if (FAILED(hr)) { err = L"HLSL vertex: " + widen(eb ? (const char*) eb->GetBufferPointer() : "error"); return false; }
        hr = D3DCompile(kHlsl, strlen(kHlsl), nullptr, nullptr, nullptr, "ps", "ps_4_0", D3DCOMPILE_PACK_MATRIX_COLUMN_MAJOR, 0, &psb, &eb);
        if (FAILED(hr)) { err = L"HLSL pixel: " + widen(eb ? (const char*) eb->GetBufferPointer() : "error"); return false; }
        dev->CreateVertexShader(vsb->GetBufferPointer(), vsb->GetBufferSize(), &vs);
        dev->CreatePixelShader(psb->GetBufferPointer(), psb->GetBufferSize(), &ps);
        D3D10_INPUT_ELEMENT_DESC ied[2] = {
            {"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D10_INPUT_PER_VERTEX_DATA, 0},
            {"NORMAL", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 12, D3D10_INPUT_PER_VERTEX_DATA, 0}};
        hr = dev->CreateInputLayout(ied, 2, vsb->GetBufferPointer(), vsb->GetBufferSize(), &il);
        rel(vsb); rel(psb);
        if (FAILED(hr)) { err = hrText(L"CreateInputLayout", hr); return false; }

        std::vector<float> cube = cubeVerts();
        D3D10_BUFFER_DESC bd{};
        bd.ByteWidth = (UINT) (cube.size() * sizeof(float)); bd.Usage = D3D10_USAGE_IMMUTABLE; bd.BindFlags = D3D10_BIND_VERTEX_BUFFER;
        D3D10_SUBRESOURCE_DATA sr{cube.data(), 0, 0};
        dev->CreateBuffer(&bd, &sr, &vb);
        D3D10_BUFFER_DESC cd{};
        cd.ByteWidth = 128; cd.Usage = D3D10_USAGE_DYNAMIC; cd.BindFlags = D3D10_BIND_CONSTANT_BUFFER; cd.CPUAccessFlags = D3D10_CPU_ACCESS_WRITE;
        hr = dev->CreateBuffer(&cd, nullptr, &cb);
        if (FAILED(hr)) { err = hrText(L"constant buffer", hr); return false; }
        D3D10_DEPTH_STENCIL_DESC dd{};
        dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D10_DEPTH_WRITE_MASK_ALL; dd.DepthFunc = D3D10_COMPARISON_LESS;
        dev->CreateDepthStencilState(&dd, &dss);
        D3D10_RASTERIZER_DESC rd{};
        rd.FillMode = D3D10_FILL_SOLID; rd.CullMode = D3D10_CULL_NONE; rd.DepthClipEnable = TRUE;
        dev->CreateRasterizerState(&rd, &rs);
        makeTargets();
        return true;
    }
    void resize(int ww, int hh) override {
        w = std::max(1, ww); h = std::max(1, hh);
        if (!sc) return;
        dropTargets();
        sc->ResizeBuffers(0, w, h, DXGI_FORMAT_UNKNOWN, 0);
        makeTargets();
    }
    ~D10() override {
        if (dev) { dev->ClearState(); dev->Flush(); }
        dropTargets();
        rel(rs); rel(dss); rel(cb); rel(vb); rel(il); rel(ps); rel(vs); rel(sc); rel(dev);
    }
    bool frame(const Scene& s) override {
        const float clear[4] = {0.122f, 0.118f, 0.114f, 1.f};
        dev->OMSetRenderTargets(1, &rtv, dsv);
        D3D10_VIEWPORT vp{0, 0, (UINT) w, (UINT) h, 0.f, 1.f};
        dev->RSSetViewports(1, &vp);
        dev->ClearRenderTargetView(rtv, clear);
        dev->ClearDepthStencilView(dsv, D3D10_CLEAR_DEPTH, 1.f, 0);
        dev->IASetInputLayout(il);
        dev->IASetPrimitiveTopology(D3D10_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        UINT stride = 24, off = 0;
        dev->IASetVertexBuffers(0, 1, &vb, &stride, &off);
        dev->VSSetShader(vs);
        dev->PSSetShader(ps);
        dev->VSSetConstantBuffers(0, 1, &cb);
        dev->OMSetDepthStencilState(dss, 0);
        dev->RSSetState(rs);
        forEachDraw(s, (float) w / h, PROJ_D3D, [&](const DrawData& d) {
            void* p = nullptr;
            if (SUCCEEDED(cb->Map(D3D10_MAP_WRITE_DISCARD, 0, &p))) {
                std::memcpy(p, &d, 128);
                cb->Unmap();
            }
            dev->Draw(36, 0);
        });
        HRESULT hr = sc->Present(0, 0);
        return SUCCEEDED(hr) || hr == DXGI_STATUS_OCCLUDED;
    }
};

}  // namespace

std::unique_ptr<Renderer> makeD3D10(bool warp) { return std::unique_ptr<Renderer>(new D10(warp)); }

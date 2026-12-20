// Motores Direct3D 11: en la GPU y en WARP (el rasterizador por CPU de Microsoft).
#include "common.h"
#include <algorithm>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <dxgi.h>

const char* kHlsl = R"(
cbuffer CB : register(b0) { float4x4 mvp; float4 r0; float4 r1; float4 r2; float4 col; };
struct VSIn { float3 p : POSITION; float3 n : NORMAL; };
struct VSOut { float4 pos : SV_POSITION; float4 c : COLOR; };
VSOut vs(VSIn i) {
    VSOut o;
    float3 n = normalize(r0.xyz * i.n.x + r1.xyz * i.n.y + r2.xyz * i.n.z);
    float l = 0.35 + 0.65 * max(dot(n, normalize(float3(0.4, 0.8, 0.6))), 0.0);
    o.c = float4(col.rgb * l, 1.0);
    o.pos = mul(mvp, float4(i.p, 1.0));
    return o;
}
float4 ps(VSOut i) : SV_TARGET { return i.c; }
)";

namespace {

template <class T> void rel(T*& p) { if (p) { p->Release(); p = nullptr; } }

struct D11 : Renderer {
    bool warp;
    explicit D11(bool w) : warp(w) {}
    int w = 1, h = 1;
    ID3D11Device* dev = nullptr;
    ID3D11DeviceContext* ctx = nullptr;
    IDXGISwapChain* sc = nullptr;
    ID3D11RenderTargetView* rtv = nullptr;
    ID3D11Texture2D* depth = nullptr;
    ID3D11DepthStencilView* dsv = nullptr;
    ID3D11VertexShader* vs = nullptr;
    ID3D11PixelShader* ps = nullptr;
    ID3D11InputLayout* il = nullptr;
    ID3D11Buffer* vb = nullptr;
    ID3D11Buffer* cb = nullptr;
    ID3D11DepthStencilState* dss = nullptr;
    ID3D11RasterizerState* rs = nullptr;

    void makeTargets() {
        ID3D11Texture2D* back = nullptr;
        sc->GetBuffer(0, __uuidof(ID3D11Texture2D), (void**) &back);
        dev->CreateRenderTargetView(back, nullptr, &rtv);
        rel(back);
        D3D11_TEXTURE2D_DESC td{};
        td.Width = w; td.Height = h; td.MipLevels = 1; td.ArraySize = 1;
        td.Format = DXGI_FORMAT_D32_FLOAT; td.SampleDesc.Count = 1; td.BindFlags = D3D11_BIND_DEPTH_STENCIL;
        dev->CreateTexture2D(&td, nullptr, &depth);
        dev->CreateDepthStencilView(depth, nullptr, &dsv);
    }
    void dropTargets() {
        if (ctx) ctx->OMSetRenderTargets(0, nullptr, nullptr);
        rel(dsv); rel(depth); rel(rtv);
    }

    bool init(HWND wnd, int ww, int hh, std::wstring& err) override {
        w = std::max(1, ww); h = std::max(1, hh);
        DXGI_SWAP_CHAIN_DESC sd{};
        sd.BufferDesc.Width = w; sd.BufferDesc.Height = h; sd.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        sd.SampleDesc.Count = 1; sd.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        sd.BufferCount = 2; sd.OutputWindow = wnd; sd.Windowed = TRUE; sd.SwapEffect = DXGI_SWAP_EFFECT_DISCARD;
        D3D_FEATURE_LEVEL got;
        HRESULT hr = D3D11CreateDeviceAndSwapChain(nullptr, warp ? D3D_DRIVER_TYPE_WARP : D3D_DRIVER_TYPE_HARDWARE,
            nullptr, 0, nullptr, 0, D3D11_SDK_VERSION, &sd, &sc, &dev, &got, &ctx);
        if (FAILED(hr)) { err = hrText(L"D3D11CreateDeviceAndSwapChain", hr); return false; }
        {   // nombre del adaptador
            IDXGIDevice* dd = nullptr; IDXGIAdapter* ad = nullptr;
            if (SUCCEEDED(dev->QueryInterface(__uuidof(IDXGIDevice), (void**) &dd)) && SUCCEEDED(dd->GetAdapter(&ad))) {
                DXGI_ADAPTER_DESC desc;
                if (SUCCEEDED(ad->GetDesc(&desc))) gpu = desc.Description;
            }
            rel(ad); rel(dd);
            if (warp) gpu = L"CPU: WARP (" + gpu + L")";
        }
        ID3DBlob *vsb = nullptr, *psb = nullptr, *eb = nullptr;
        hr = D3DCompile(kHlsl, strlen(kHlsl), nullptr, nullptr, nullptr, "vs", "vs_4_0", D3DCOMPILE_PACK_MATRIX_COLUMN_MAJOR, 0, &vsb, &eb);
        if (FAILED(hr)) { err = L"HLSL vertex: " + widen(eb ? (const char*) eb->GetBufferPointer() : "error"); return false; }
        hr = D3DCompile(kHlsl, strlen(kHlsl), nullptr, nullptr, nullptr, "ps", "ps_4_0", D3DCOMPILE_PACK_MATRIX_COLUMN_MAJOR, 0, &psb, &eb);
        if (FAILED(hr)) { err = L"HLSL pixel: " + widen(eb ? (const char*) eb->GetBufferPointer() : "error"); return false; }
        dev->CreateVertexShader(vsb->GetBufferPointer(), vsb->GetBufferSize(), nullptr, &vs);
        dev->CreatePixelShader(psb->GetBufferPointer(), psb->GetBufferSize(), nullptr, &ps);
        D3D11_INPUT_ELEMENT_DESC ied[2] = {
            {"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0},
            {"NORMAL", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 12, D3D11_INPUT_PER_VERTEX_DATA, 0}};
        hr = dev->CreateInputLayout(ied, 2, vsb->GetBufferPointer(), vsb->GetBufferSize(), &il);
        rel(vsb); rel(psb);
        if (FAILED(hr)) { err = hrText(L"CreateInputLayout", hr); return false; }

        std::vector<float> cube = cubeVerts();
        D3D11_BUFFER_DESC bd{};
        bd.ByteWidth = (UINT) (cube.size() * sizeof(float)); bd.Usage = D3D11_USAGE_IMMUTABLE; bd.BindFlags = D3D11_BIND_VERTEX_BUFFER;
        D3D11_SUBRESOURCE_DATA sr{cube.data(), 0, 0};
        dev->CreateBuffer(&bd, &sr, &vb);
        D3D11_BUFFER_DESC cd{};
        cd.ByteWidth = 128; cd.Usage = D3D11_USAGE_DYNAMIC; cd.BindFlags = D3D11_BIND_CONSTANT_BUFFER; cd.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
        hr = dev->CreateBuffer(&cd, nullptr, &cb);
        if (FAILED(hr)) { err = hrText(L"constant buffer", hr); return false; }
        D3D11_DEPTH_STENCIL_DESC dd{};
        dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL; dd.DepthFunc = D3D11_COMPARISON_LESS;
        dev->CreateDepthStencilState(&dd, &dss);
        D3D11_RASTERIZER_DESC rd{};
        rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE;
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
    ~D11() override {
        if (ctx) { ctx->ClearState(); ctx->Flush(); }
        dropTargets();
        rel(rs); rel(dss); rel(cb); rel(vb); rel(il); rel(ps); rel(vs); rel(sc); rel(ctx); rel(dev);
    }
    bool frame(const Scene& s) override {
        const float clear[4] = {0.122f, 0.118f, 0.114f, 1.f};
        ctx->OMSetRenderTargets(1, &rtv, dsv);
        D3D11_VIEWPORT vp{0, 0, (float) w, (float) h, 0.f, 1.f};
        ctx->RSSetViewports(1, &vp);
        ctx->ClearRenderTargetView(rtv, clear);
        ctx->ClearDepthStencilView(dsv, D3D11_CLEAR_DEPTH, 1.f, 0);
        ctx->IASetInputLayout(il);
        ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        UINT stride = 24, off = 0;
        ctx->IASetVertexBuffers(0, 1, &vb, &stride, &off);
        ctx->VSSetShader(vs, nullptr, 0);
        ctx->PSSetShader(ps, nullptr, 0);
        ctx->VSSetConstantBuffers(0, 1, &cb);
        ctx->OMSetDepthStencilState(dss, 0);
        ctx->RSSetState(rs);
        forEachDraw(s, (float) w / h, PROJ_D3D, [&](const DrawData& d) {
            D3D11_MAPPED_SUBRESOURCE m;
            if (SUCCEEDED(ctx->Map(cb, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) {
                std::memcpy(m.pData, &d, 128);
                ctx->Unmap(cb, 0);
            }
            ctx->Draw(36, 0);
        });
        HRESULT hr = sc->Present(0, 0);
        return SUCCEEDED(hr) || hr == DXGI_STATUS_OCCLUDED;
    }
};

}  // namespace

std::unique_ptr<Renderer> makeD3D11(bool warp) { return std::unique_ptr<Renderer>(new D11(warp)); }

// Motores Direct3D 12: en la GPU y en WARP12 (CPU). Las constantes van como "root constants".
#include "common.h"
#include <algorithm>
#include <d3d12.h>
#include <d3dcompiler.h>
#include <dxgi1_4.h>

namespace {

template <class T> void rel(T*& p) { if (p) { p->Release(); p = nullptr; } }

struct D12 : Renderer {
    bool warp;
    explicit D12(bool w) : warp(w) {}
    int w = 1, h = 1;
    IDXGIFactory4* fac = nullptr;
    ID3D12Device* dev = nullptr;
    ID3D12CommandQueue* q = nullptr;
    IDXGISwapChain3* sc = nullptr;
    ID3D12DescriptorHeap *rtvHeap = nullptr, *dsvHeap = nullptr;
    ID3D12Resource* bb[2] = {nullptr, nullptr};
    ID3D12Resource* depth = nullptr;
    ID3D12CommandAllocator* alloc = nullptr;
    ID3D12GraphicsCommandList* cl = nullptr;
    ID3D12Fence* fence = nullptr;
    HANDLE ev = nullptr;
    UINT64 fv = 0;
    ID3D12RootSignature* rs = nullptr;
    ID3D12PipelineState* pso = nullptr;
    ID3D12Resource* vbuf = nullptr;
    D3D12_VERTEX_BUFFER_VIEW vbv{};
    UINT rtvSize = 0;

    void waitIdle() {
        if (!q || !fence) return;
        q->Signal(fence, ++fv);
        if (fence->GetCompletedValue() < fv) {
            fence->SetEventOnCompletion(fv, ev);
            WaitForSingleObject(ev, INFINITE);
        }
    }

    bool makeTargets() {
        D3D12_CPU_DESCRIPTOR_HANDLE rh = rtvHeap->GetCPUDescriptorHandleForHeapStart();
        for (UINT i = 0; i < 2; i++) {
            if (FAILED(sc->GetBuffer(i, IID_PPV_ARGS(&bb[i])))) return false;
            D3D12_CPU_DESCRIPTOR_HANDLE hh = rh;
            hh.ptr += (SIZE_T) i * rtvSize;
            dev->CreateRenderTargetView(bb[i], nullptr, hh);
        }
        D3D12_HEAP_PROPERTIES hp{};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC rd{};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = w; rd.Height = h; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
        rd.Format = DXGI_FORMAT_D32_FLOAT; rd.SampleDesc.Count = 1;
        rd.Layout = D3D12_TEXTURE_LAYOUT_UNKNOWN; rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL;
        D3D12_CLEAR_VALUE cv{};
        cv.Format = DXGI_FORMAT_D32_FLOAT; cv.DepthStencil.Depth = 1.f;
        if (FAILED(dev->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_DEPTH_WRITE, &cv, IID_PPV_ARGS(&depth)))) return false;
        dev->CreateDepthStencilView(depth, nullptr, dsvHeap->GetCPUDescriptorHandleForHeapStart());
        return true;
    }

    bool init(HWND wnd, int ww, int hh, std::wstring& err) override {
        w = std::max(1, ww); h = std::max(1, hh);
        HRESULT hr = CreateDXGIFactory1(IID_PPV_ARGS(&fac));
        if (FAILED(hr)) { err = hrText(L"CreateDXGIFactory1", hr); return false; }
        IDXGIAdapter* ad = nullptr;
        if (warp) {
            hr = fac->EnumWarpAdapter(IID_PPV_ARGS(&ad));
            if (FAILED(hr)) { err = hrText(L"EnumWarpAdapter", hr); return false; }
        }
        hr = D3D12CreateDevice(ad, D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&dev));
        if (ad) {
            DXGI_ADAPTER_DESC d;
            if (SUCCEEDED(ad->GetDesc(&d))) gpu = L"CPU: WARP12 (" + std::wstring(d.Description) + L")";
            rel(ad);
        }
        if (FAILED(hr)) { err = hrText(L"D3D12CreateDevice (necesita Windows 10 y una GPU compatible)", hr); return false; }
        if (!warp) {
            IDXGIAdapter* a2 = nullptr;
            if (SUCCEEDED(fac->EnumAdapterByLuid(dev->GetAdapterLuid(), IID_PPV_ARGS(&a2)))) {
                DXGI_ADAPTER_DESC d;
                if (SUCCEEDED(a2->GetDesc(&d))) gpu = d.Description;
                rel(a2);
            }
        }
        D3D12_COMMAND_QUEUE_DESC qd{};
        qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        hr = dev->CreateCommandQueue(&qd, IID_PPV_ARGS(&q));
        if (FAILED(hr)) { err = hrText(L"CreateCommandQueue", hr); return false; }

        DXGI_SWAP_CHAIN_DESC1 sd{};
        sd.Width = w; sd.Height = h; sd.Format = DXGI_FORMAT_R8G8B8A8_UNORM; sd.SampleDesc.Count = 1;
        sd.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; sd.BufferCount = 2; sd.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        IDXGISwapChain1* sc1 = nullptr;
        hr = fac->CreateSwapChainForHwnd(q, wnd, &sd, nullptr, nullptr, &sc1);
        if (FAILED(hr)) { err = hrText(L"CreateSwapChainForHwnd", hr); return false; }
        hr = sc1->QueryInterface(IID_PPV_ARGS(&sc));
        rel(sc1);
        if (FAILED(hr)) { err = hrText(L"IDXGISwapChain3", hr); return false; }
        fac->MakeWindowAssociation(wnd, DXGI_MWA_NO_ALT_ENTER);

        D3D12_DESCRIPTOR_HEAP_DESC hd{};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV; hd.NumDescriptors = 2;
        dev->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&rtvHeap));
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_DSV; hd.NumDescriptors = 1;
        dev->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&dsvHeap));
        rtvSize = dev->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_RTV);
        if (!makeTargets()) { err = L"No se pudieron crear los buffers"; return false; }

        D3D12_ROOT_PARAMETER rp{};
        rp.ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        rp.Constants.ShaderRegister = 0; rp.Constants.RegisterSpace = 0; rp.Constants.Num32BitValues = 32;
        rp.ShaderVisibility = D3D12_SHADER_VISIBILITY_VERTEX;
        D3D12_ROOT_SIGNATURE_DESC rsd{};
        rsd.NumParameters = 1; rsd.pParameters = &rp;
        rsd.Flags = D3D12_ROOT_SIGNATURE_FLAG_ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT;
        ID3DBlob *sb = nullptr, *eb = nullptr;
        hr = D3D12SerializeRootSignature(&rsd, D3D_ROOT_SIGNATURE_VERSION_1, &sb, &eb);
        if (FAILED(hr)) { err = hrText(L"SerializeRootSignature", hr); return false; }
        hr = dev->CreateRootSignature(0, sb->GetBufferPointer(), sb->GetBufferSize(), IID_PPV_ARGS(&rs));
        rel(sb);
        if (FAILED(hr)) { err = hrText(L"CreateRootSignature", hr); return false; }

        ID3DBlob *vsb = nullptr, *psb = nullptr;
        hr = D3DCompile(kHlsl, strlen(kHlsl), nullptr, nullptr, nullptr, "vs", "vs_5_0", D3DCOMPILE_PACK_MATRIX_COLUMN_MAJOR, 0, &vsb, &eb);
        if (FAILED(hr)) { err = L"HLSL vertex: " + widen(eb ? (const char*) eb->GetBufferPointer() : "error"); return false; }
        hr = D3DCompile(kHlsl, strlen(kHlsl), nullptr, nullptr, nullptr, "ps", "ps_5_0", D3DCOMPILE_PACK_MATRIX_COLUMN_MAJOR, 0, &psb, &eb);
        if (FAILED(hr)) { err = L"HLSL pixel: " + widen(eb ? (const char*) eb->GetBufferPointer() : "error"); return false; }
        D3D12_INPUT_ELEMENT_DESC ied[2] = {
            {"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA, 0},
            {"NORMAL", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 12, D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA, 0}};
        D3D12_GRAPHICS_PIPELINE_STATE_DESC pd{};
        pd.pRootSignature = rs;
        pd.VS = {vsb->GetBufferPointer(), vsb->GetBufferSize()};
        pd.PS = {psb->GetBufferPointer(), psb->GetBufferSize()};
        pd.InputLayout = {ied, 2};
        pd.RasterizerState.FillMode = D3D12_FILL_MODE_SOLID;
        pd.RasterizerState.CullMode = D3D12_CULL_MODE_NONE;
        pd.RasterizerState.DepthClipEnable = TRUE;
        pd.BlendState.RenderTarget[0].RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
        pd.DepthStencilState.DepthEnable = TRUE;
        pd.DepthStencilState.DepthWriteMask = D3D12_DEPTH_WRITE_MASK_ALL;
        pd.DepthStencilState.DepthFunc = D3D12_COMPARISON_FUNC_LESS;
        pd.SampleMask = 0xFFFFFFFFu;
        pd.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
        pd.NumRenderTargets = 1;
        pd.RTVFormats[0] = DXGI_FORMAT_R8G8B8A8_UNORM;
        pd.DSVFormat = DXGI_FORMAT_D32_FLOAT;
        pd.SampleDesc.Count = 1;
        hr = dev->CreateGraphicsPipelineState(&pd, IID_PPV_ARGS(&pso));
        rel(vsb); rel(psb);
        if (FAILED(hr)) { err = hrText(L"CreateGraphicsPipelineState", hr); return false; }

        dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&alloc));
        hr = dev->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, alloc, pso, IID_PPV_ARGS(&cl));
        if (FAILED(hr)) { err = hrText(L"CreateCommandList", hr); return false; }
        cl->Close();
        dev->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence));
        ev = CreateEventW(nullptr, FALSE, FALSE, nullptr);

        std::vector<float> cube = cubeVerts();
        UINT bytes = (UINT) (cube.size() * sizeof(float));
        D3D12_HEAP_PROPERTIES hp{};
        hp.Type = D3D12_HEAP_TYPE_UPLOAD;
        D3D12_RESOURCE_DESC rd{};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        rd.Width = bytes; rd.Height = 1; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
        rd.SampleDesc.Count = 1; rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        hr = dev->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_GENERIC_READ, nullptr, IID_PPV_ARGS(&vbuf));
        if (FAILED(hr)) { err = hrText(L"vertex buffer", hr); return false; }
        void* p = nullptr;
        D3D12_RANGE none{0, 0};
        vbuf->Map(0, &none, &p);
        std::memcpy(p, cube.data(), bytes);
        vbuf->Unmap(0, nullptr);
        vbv.BufferLocation = vbuf->GetGPUVirtualAddress();
        vbv.SizeInBytes = bytes; vbv.StrideInBytes = 24;
        return true;
    }

    void resize(int ww, int hh) override {
        w = std::max(1, ww); h = std::max(1, hh);
        if (!sc) return;
        waitIdle();
        rel(bb[0]); rel(bb[1]); rel(depth);
        sc->ResizeBuffers(0, w, h, DXGI_FORMAT_UNKNOWN, 0);
        makeTargets();
    }

    ~D12() override {
        waitIdle();
        rel(vbuf); rel(pso); rel(rs); rel(fence); rel(cl); rel(alloc);
        rel(bb[0]); rel(bb[1]); rel(depth);
        rel(dsvHeap); rel(rtvHeap); rel(sc); rel(q); rel(dev); rel(fac);
        if (ev) CloseHandle(ev);
    }

    static D3D12_RESOURCE_BARRIER barrier(ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b) {
        D3D12_RESOURCE_BARRIER x{};
        x.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        x.Transition.pResource = r;
        x.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        x.Transition.StateBefore = a; x.Transition.StateAfter = b;
        return x;
    }

    bool frame(const Scene& s) override {
        UINT i = sc->GetCurrentBackBufferIndex();
        alloc->Reset();
        cl->Reset(alloc, pso);
        D3D12_RESOURCE_BARRIER b1 = barrier(bb[i], D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_RENDER_TARGET);
        cl->ResourceBarrier(1, &b1);
        D3D12_CPU_DESCRIPTOR_HANDLE rh = rtvHeap->GetCPUDescriptorHandleForHeapStart();
        rh.ptr += (SIZE_T) i * rtvSize;
        D3D12_CPU_DESCRIPTOR_HANDLE dh = dsvHeap->GetCPUDescriptorHandleForHeapStart();
        cl->OMSetRenderTargets(1, &rh, FALSE, &dh);
        const float clear[4] = {0.122f, 0.118f, 0.114f, 1.f};
        cl->ClearRenderTargetView(rh, clear, 0, nullptr);
        cl->ClearDepthStencilView(dh, D3D12_CLEAR_FLAG_DEPTH, 1.f, 0, 0, nullptr);
        cl->SetGraphicsRootSignature(rs);
        D3D12_VIEWPORT vp{0, 0, (float) w, (float) h, 0.f, 1.f};
        D3D12_RECT sr{0, 0, w, h};
        cl->RSSetViewports(1, &vp);
        cl->RSSetScissorRects(1, &sr);
        cl->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        cl->IASetVertexBuffers(0, 1, &vbv);
        forEachDraw(s, (float) w / h, PROJ_D3D, [&](const DrawData& d) {
            cl->SetGraphicsRoot32BitConstants(0, 32, &d, 0);
            cl->DrawInstanced(36, 1, 0, 0);
        });
        D3D12_RESOURCE_BARRIER b2 = barrier(bb[i], D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_PRESENT);
        cl->ResourceBarrier(1, &b2);
        cl->Close();
        ID3D12CommandList* lists[] = {cl};
        q->ExecuteCommandLists(1, lists);
        HRESULT hr = sc->Present(0, 0);
        waitIdle();
        return SUCCEEDED(hr) || hr == DXGI_STATUS_OCCLUDED;
    }
};

}  // namespace

std::unique_ptr<Renderer> makeD3D12(bool warp) { return std::unique_ptr<Renderer>(new D12(warp)); }

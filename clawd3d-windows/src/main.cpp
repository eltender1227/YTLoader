// Clawd 3D inutil para Windows: el mismo modelo dibujado con todos los motores graficos posibles.
#include "common.h"
#include <algorithm>
#include <cstdio>

// ---------------------------------------------------------------- motores disponibles
struct Eng {
    const wchar_t* name;
    std::unique_ptr<Renderer> (*make)();
};
static const Eng ENGINES[] = {
    {L"Vulkan", [] { return makeVulkan(); }},
    {L"OpenGL", [] { return makeGL(); }},
    {L"DirectX 12", [] { return makeD3D12(false); }},
    {L"DirectX 12 (WARP, CPU)", [] { return makeD3D12(true); }},
    {L"DirectX 11", [] { return makeD3D11(false); }},
    {L"DirectX 11 (WARP, CPU)", [] { return makeD3D11(true); }},
    {L"DirectX 10", [] { return makeD3D10(false); }},
    {L"DirectX 10 (WARP, CPU)", [] { return makeD3D10(true); }},
    {L"DirectX 9", [] { return makeD3D9(); }},
    {L"Direct2D", [] { return makeD2D(); }},
    {L"GDI (CPU)", [] { return makeGdi(); }},
    {L"Software (CPU)", [] { return makeSoftware(); }},
    {L"WebGPU", [] { return makeUnavailable(L"WebGPU necesita un runtime (Dawn o wgpu) que esta app no incluye. En Windows funciona dentro del navegador."); }},
    {L"Metal", [] { return makeUnavailable(L"Metal es la API grafica de Apple (iPhone y Mac). No existe en Windows."); }},
};
static const int NE = (int) (sizeof(ENGINES) / sizeof(ENGINES[0]));
static const int COUNTS[] = {1, 10, 100, 1000, 10000, 100000};
static const int NC = 6;

// ---------------------------------------------------------------- medidor (datos reales)
struct Snap { double fps = 0, ms = 0, low = 0, cpu = 0; double graph[90]; int gn = 0; };

struct Meter {
    static const int N = 600;
    double dt[N];
    int head = 0, filled = 0;
    LARGE_INTEGER last{}, freq{};
    int cores = 1;
    double cpuPct = 0, lastCpu = 0;
    ULONGLONG lastWall = 0;
    bool benching = false;
    long long benchFrames = 0;
    ULONGLONG benchStart = 0;
    double benchCpu0 = 0;

    Meter() {
        QueryPerformanceFrequency(&freq);
        SYSTEM_INFO si; GetSystemInfo(&si);
        cores = std::max<int>(1, (int) si.dwNumberOfProcessors);
    }
    static double procCpuMs() {
        FILETIME c, e, k, u;
        GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &u);
        ULARGE_INTEGER a, b;
        a.LowPart = k.dwLowDateTime; a.HighPart = k.dwHighDateTime;
        b.LowPart = u.dwLowDateTime; b.HighPart = u.dwHighDateTime;
        return (double) (a.QuadPart + b.QuadPart) / 10000.0;
    }
    void reset() { head = 0; filled = 0; last.QuadPart = 0; }
    void frame() {
        LARGE_INTEGER now;
        QueryPerformanceCounter(&now);
        if (last.QuadPart) {
            dt[head] = (double) (now.QuadPart - last.QuadPart) * 1000.0 / (double) freq.QuadPart;
            head = (head + 1) % N;
            if (filled < N) filled++;
            if (benching) benchFrames++;
        }
        last = now;
    }
    Snap snapshot() {
        Snap s;
        double sum = 0;
        int cnt = 0;
        std::vector<double> win;
        for (int i = 0; i < filled && sum < 1000.0; i++) {
            double v = dt[(head - 1 - i + N) % N];
            sum += v; cnt++; win.push_back(v);
        }
        if (cnt > 0 && sum > 0) {
            s.fps = cnt * 1000.0 / sum;
            s.ms = sum / cnt;
            std::sort(win.begin(), win.end());
            double p99 = win[std::min<size_t>(win.size() - 1, (size_t) (win.size() * 0.99))];
            s.low = p99 > 0 ? 1000.0 / p99 : 0;
        }
        int n = std::min(90, filled);
        for (int k = 0; k < n; k++) s.graph[k] = dt[(head - n + k + N) % N];
        s.gn = n;
        ULONGLONG wall = GetTickCount64();
        double cpu = procCpuMs();
        if (!lastWall) { lastWall = wall; lastCpu = cpu; }
        else if (wall - lastWall >= 500) {
            cpuPct = (cpu - lastCpu) * 100.0 / (double) (wall - lastWall) / cores;
            lastWall = wall; lastCpu = cpu;
        }
        s.cpu = cpuPct;
        return s;
    }
    void beginBench() { benching = true; benchFrames = 0; benchStart = GetTickCount64(); benchCpu0 = procCpuMs(); }
    void endBench(double& fps, double& cpu) {
        benching = false;
        double wall = (double) std::max<ULONGLONG>(1, GetTickCount64() - benchStart);
        fps = benchFrames * 1000.0 / wall;
        cpu = (procCpuMs() - benchCpu0) * 100.0 / wall / cores;
    }
};

// ---------------------------------------------------------------- estado global
static const int SIDE = 340;
static HINSTANCE hInst;
static HWND hMain, hStage, hBtn[NE], hCount, hCompare;
static HFONT fUi, fMono;
static Meter meter;
static Scene scene;
static std::unique_ptr<Renderer> renderer;
static int engine = 1, countIdx = 0;
static std::wstring stageMsg, gpuName;
static bool dragging = false, benching = false;
static int lastX, lastY;
static int drawnCount = 1;
static std::vector<std::wstring> rankLines;

struct Res { int idx; bool ok; double fps, cpu; };
static std::vector<Res> results;
static int benchIdx = 0, benchPhase = 0, savedCount = 1;

static void stageSize(int& w, int& h) {
    RECT r; GetClientRect(hMain, &r);
    w = std::max<int>(1, (int) r.right - SIDE);
    h = std::max<int>(1, (int) r.bottom);
}

static LRESULT CALLBACK StageProc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        if (!renderer) {
            RECT r; GetClientRect(h, &r);
            HBRUSH b = CreateSolidBrush(RGB(0x1F, 0x1E, 0x1D));
            FillRect(dc, &r, b); DeleteObject(b);
            SetBkMode(dc, TRANSPARENT); SetTextColor(dc, RGB(0xF0, 0xB4, 0x9D));
            SelectObject(dc, fUi);
            r.left += 24; r.right -= 24; r.top += 24;
            DrawTextW(dc, stageMsg.c_str(), -1, &r, DT_WORDBREAK);
        }
        EndPaint(h, &ps);
        return 0;
    }
    case WM_LBUTTONDOWN:
        dragging = true; lastX = (short) LOWORD(lp); lastY = (short) HIWORD(lp);
        SetCapture(h);
        return 0;
    case WM_MOUSEMOVE:
        if (dragging) {
            int x = (short) LOWORD(lp), y = (short) HIWORD(lp);
            scene.ry += (x - lastX) * 0.5f;
            scene.rx = std::max(-85.f, std::min(85.f, scene.rx - (y - lastY) * 0.4f));
            lastX = x; lastY = y;
        }
        return 0;
    case WM_LBUTTONUP:
    case WM_CAPTURECHANGED:
        dragging = false;
        if (GetCapture() == h) ReleaseCapture();
        return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}

static void checkButtons() {
    for (int i = 0; i < NE; i++) SendMessageW(hBtn[i], BM_SETCHECK, i == engine ? BST_CHECKED : BST_UNCHECKED, 0);
}

static void setEngine(int e) {
    engine = e;
    renderer.reset();
    if (hStage) DestroyWindow(hStage);
    int w, h; stageSize(w, h);
    hStage = CreateWindowExW(0, L"ClawdStage", L"", WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS, 0, 0, w, h, hMain, nullptr, hInst, nullptr);
    std::unique_ptr<Renderer> r = ENGINES[e].make();
    std::wstring err;
    stageMsg.clear(); gpuName.clear();
    if (r->init(hStage, w, h, err)) {
        gpuName = r->gpu;
        renderer = std::move(r);
    } else {
        r.reset();
        stageMsg = std::wstring(ENGINES[e].name) + L" no esta disponible:\n\n" + err;
        InvalidateRect(hStage, nullptr, TRUE);
    }
    meter.reset();
    checkButtons();
}

static void layout() {
    RECT r; GetClientRect(hMain, &r);
    int w, h; stageSize(w, h);
    if (hStage) MoveWindow(hStage, 0, 0, w, h, TRUE);
    if (renderer) renderer->resize(w, h);
    int x0 = r.right - SIDE + 12, bw = (SIDE - 12 * 2 - 8) / 2, y0 = 258;
    for (int i = 0; i < NE; i++)
        MoveWindow(hBtn[i], x0 + (i % 2) * (bw + 8), y0 + (i / 2) * 34, bw, 30, TRUE);
    int yy = y0 + ((NE + 1) / 2) * 34 + 6;
    MoveWindow(hCount, x0, yy, bw, 32, TRUE);
    MoveWindow(hCompare, x0 + bw + 8, yy, bw, 32, TRUE);
    InvalidateRect(hMain, nullptr, FALSE);
}

// ---------------------------------------------------------------- comparador
static void startBench();
static void benchNext();

static void finishBench() {
    std::vector<Res> v = results;
    std::sort(v.begin(), v.end(), [](const Res& a, const Res& b) {
        if (a.ok != b.ok) return a.ok;
        if (std::lround(a.fps * 10) != std::lround(b.fps * 10)) return a.fps > b.fps;
        return a.cpu < b.cpu;
    });
    rankLines.clear();
    wchar_t buf[200];
    swprintf(buf, 200, L"Mejor motor: %ls", v[0].ok ? ENGINES[v[0].idx].name : L"ninguno");
    rankLines.push_back(buf);
    rankLines.push_back(L"(100 Clawds, 4 s por motor)");
    for (auto& r : v) {
        if (r.ok) swprintf(buf, 200, L"%-22ls %7.0f FPS  CPU %2.0f%%", ENGINES[r.idx].name, r.fps, r.cpu);
        else swprintf(buf, 200, L"%-22ls no disponible", ENGINES[r.idx].name);
        rankLines.push_back(buf);
    }
    scene.count = savedCount;
    benching = false;
    EnableWindow(hCompare, TRUE);
    int best = (v[0].ok) ? v[0].idx : 1;
    setEngine(best);
    InvalidateRect(hMain, nullptr, FALSE);
}

static void benchNext() {
    if (benchIdx >= NE) { finishBench(); return; }
    setEngine(benchIdx);
    if (!renderer) {
        results.push_back({benchIdx, false, 0, 0});
        benchIdx++;
        SetTimer(hMain, 2, 10, nullptr);
        benchPhase = 2;
        return;
    }
    rankLines.clear();
    rankLines.push_back(std::wstring(L"Probando ") + ENGINES[benchIdx].name + L"...");
    wchar_t b[64]; swprintf(b, 64, L"(%d de %d)", benchIdx + 1, NE);
    rankLines.push_back(b);
    benchPhase = 0;
    SetTimer(hMain, 2, 1500, nullptr);     // calentamiento
    InvalidateRect(hMain, nullptr, FALSE);
}

static void benchTimer() {
    KillTimer(hMain, 2);
    if (benchPhase == 2) { benchNext(); return; }
    if (benchPhase == 0) {
        meter.beginBench();
        benchPhase = 1;
        SetTimer(hMain, 2, 4000, nullptr);     // medicion
    } else if (benchPhase == 1) {
        double fps, cpu;
        meter.endBench(fps, cpu);
        results.push_back({benchIdx, true, fps, cpu});
        benchIdx++;
        benchNext();
    }
}

static void startBench() {
    if (benching) return;
    benching = true;
    savedCount = scene.count;
    scene.count = 100;
    results.clear();
    benchIdx = 0;
    EnableWindow(hCompare, FALSE);
    benchNext();
}

// ---------------------------------------------------------------- dibujo de la barra lateral
static void paintSide(HDC dc, int W, int H) {
    int x0 = W - SIDE;
    RECT side = {x0, 0, W, H};
    HBRUSH bg = CreateSolidBrush(RGB(0x14, 0x13, 0x12));
    FillRect(dc, &side, bg);
    DeleteObject(bg);
    SetBkMode(dc, TRANSPARENT);

    // medidor
    Snap s = meter.snapshot();
    RECT box = {x0 + 12, 12, W - 12, 212};
    HBRUSH bb = CreateSolidBrush(RGB(0x26, 0x25, 0x23));
    FillRect(dc, &box, bb);
    DeleteObject(bb);
    SelectObject(dc, fMono);
    wchar_t t[128];
    int x = box.left + 10, xr = box.right - 10, y = box.top + 6;
    auto row = [&](const wchar_t* name, const wchar_t* val, COLORREF c) {
        SetTextColor(dc, RGB(0xFF, 0xD2, 0x3F));
        TextOutW(dc, x, y, name, (int) wcslen(name));
        SetTextColor(dc, c);
        SIZE sz; GetTextExtentPoint32W(dc, val, (int) wcslen(val), &sz);
        TextOutW(dc, xr - sz.cx, y, val, (int) wcslen(val));
        y += 19;
    };
    SetTextColor(dc, RGB(0xFF, 0xD2, 0x3F));
    TextOutW(dc, x, y, ENGINES[engine].name, (int) wcslen(ENGINES[engine].name));
    y += 19;
    swprintf(t, 128, L"%.0f", s.fps);
    row(L"FPS", t, s.fps >= 60 ? RGB(0x7C, 0xFC, 0x8A) : (s.fps >= 30 ? RGB(0xFF, 0xD2, 0x3F) : RGB(0xFF, 0x6B, 0x5E)));
    swprintf(t, 128, L"%.2f ms", s.ms); row(L"Frametime", t, RGB(0xF2, 0xF2, 0xF2));
    swprintf(t, 128, L"%.0f", s.low); row(L"1% low", t, RGB(0xF2, 0xF2, 0xF2));
    swprintf(t, 128, L"%.0f%%", s.cpu); row(L"CPU", t, RGB(0xF2, 0xF2, 0xF2));
    if (drawnCount < scene.count) swprintf(t, 128, L"%d (dibujo %d)", scene.count, drawnCount);
    else swprintf(t, 128, L"%d", scene.count);
    row(L"Clawds", t, drawnCount < scene.count ? RGB(0xFF, 0xD2, 0x3F) : RGB(0xF2, 0xF2, 0xF2));
    // grafica
    int gy = y + 4, gh = 40;
    RECT gr = {box.left + 10, gy, box.right - 10, gy + gh};
    HBRUSH gb = CreateSolidBrush(RGB(0x0E, 0x0D, 0x0C));
    FillRect(dc, &gr, gb);
    DeleteObject(gb);
    if (s.gn > 1) {
        HPEN pen = CreatePen(PS_SOLID, 1, RGB(0x7C, 0xFC, 0x8A));
        HGDIOBJ old = SelectObject(dc, pen);
        int gw = gr.right - gr.left;
        for (int i = 0; i < s.gn; i++) {
            int px = gr.left + gw * i / (s.gn - 1);
            int py = gr.bottom - (int) (std::min(1.0, s.graph[i] / 34.0) * (gh - 2)) - 1;
            if (i == 0) MoveToEx(dc, px, py, nullptr); else LineTo(dc, px, py);
        }
        SelectObject(dc, old);
        DeleteObject(pen);
    }
    // GPU
    SetTextColor(dc, RGB(0xB9, 0xB6, 0xAA));
    SelectObject(dc, fUi);
    RECT gp = {box.left + 10, gr.bottom + 2, box.right - 10, box.bottom};
    DrawTextW(dc, gpuName.empty() ? L"(sin motor activo)" : gpuName.c_str(), -1, &gp, DT_SINGLELINE | DT_END_ELLIPSIS);

    SetTextColor(dc, RGB(0xE8, 0xE6, 0xDC));
    TextOutW(dc, x0 + 14, 222, L"Elige el motor de renderizado:", 30);

    // ranking
    int ry = 258 + ((NE + 1) / 2) * 34 + 6 + 40;
    SelectObject(dc, fMono);
    for (size_t i = 0; i < rankLines.size() && ry < H - 16; i++) {
        SetTextColor(dc, i == 0 ? RGB(0xF0, 0xB4, 0x9D) : RGB(0xE8, 0xE6, 0xDC));
        TextOutW(dc, x0 + 12, ry, rankLines[i].c_str(), (int) rankLines[i].size());
        ry += 17;
    }
}

static LRESULT CALLBACK MainProc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    switch (m) {
    case WM_SIZE:
        if (hCompare) layout();
        return 0;
    case WM_TIMER:
        if (wp == 1) {
            RECT r; GetClientRect(h, &r);
            RECT s = {r.right - SIDE, 0, r.right, r.bottom};
            InvalidateRect(h, &s, FALSE);
        } else if (wp == 2) benchTimer();
        return 0;
    case WM_COMMAND: {
        int id = LOWORD(wp);
        if (id >= 100 && id < 100 + NE && HIWORD(wp) == BN_CLICKED) { if (!benching) setEngine(id - 100); else checkButtons(); }
        else if (id == 200 && !benching) {
            countIdx = (countIdx + 1) % NC;
            scene.count = COUNTS[countIdx];
            wchar_t b[40]; swprintf(b, 40, L"Clawds: %d", scene.count);
            SetWindowTextW(hCount, b);
            meter.reset();
        } else if (id == 201) startBench();
        return 0;
    }
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT r; GetClientRect(h, &r);
        HDC mem = CreateCompatibleDC(dc);
        HBITMAP bm = CreateCompatibleBitmap(dc, r.right, r.bottom);
        HGDIOBJ old = SelectObject(mem, bm);
        paintSide(mem, r.right, r.bottom);
        BitBlt(dc, r.right - SIDE, 0, SIDE, r.bottom, mem, r.right - SIDE, 0, SRCCOPY);
        SelectObject(mem, old); DeleteObject(bm); DeleteDC(mem);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_DESTROY:
        renderer.reset();
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, m, wp, lp);
}

int WINAPI WinMain(HINSTANCE hi, HINSTANCE, LPSTR, int show) {
    hInst = hi;
    SetProcessDPIAware();
    WNDCLASSW wc{};
    wc.lpfnWndProc = MainProc; wc.hInstance = hi; wc.lpszClassName = L"ClawdMain";
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    wc.hIcon = LoadIconW(hi, MAKEINTRESOURCEW(1));
    RegisterClassW(&wc);
    WNDCLASSW sc{};
    sc.lpfnWndProc = StageProc; sc.hInstance = hi; sc.lpszClassName = L"ClawdStage";
    sc.style = CS_OWNDC | CS_HREDRAW | CS_VREDRAW; sc.hCursor = LoadCursorW(nullptr, IDC_SIZEALL);
    RegisterClassW(&sc);

    fUi = CreateFontW(-16, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    fMono = CreateFontW(-15, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, FIXED_PITCH, L"Consolas");

    hMain = CreateWindowExW(0, L"ClawdMain", L"Clawd 3D inútil — comparador de motores gráficos",
        WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN, CW_USEDEFAULT, CW_USEDEFAULT, 1280, 820, nullptr, nullptr, hi, nullptr);
    for (int i = 0; i < NE; i++) {
        hBtn[i] = CreateWindowExW(0, L"BUTTON", ENGINES[i].name,
            WS_CHILD | WS_VISIBLE | BS_AUTORADIOBUTTON | BS_PUSHLIKE | (i == 0 ? WS_GROUP : 0) | WS_TABSTOP,
            0, 0, 10, 10, hMain, (HMENU) (INT_PTR) (100 + i), hi, nullptr);
        SendMessageW(hBtn[i], WM_SETFONT, (WPARAM) fUi, TRUE);
    }
    hCount = CreateWindowExW(0, L"BUTTON", L"Clawds: 1", WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON, 0, 0, 10, 10, hMain, (HMENU) 200, hi, nullptr);
    hCompare = CreateWindowExW(0, L"BUTTON", L"Comparar todos", WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON, 0, 0, 10, 10, hMain, (HMENU) 201, hi, nullptr);
    SendMessageW(hCount, WM_SETFONT, (WPARAM) fUi, TRUE);
    SendMessageW(hCompare, WM_SETFONT, (WPARAM) fUi, TRUE);

    ShowWindow(hMain, show);
    UpdateWindow(hMain);
    setEngine(1);
    layout();
    SetTimer(hMain, 1, 250, nullptr);

    LARGE_INTEGER f, t0;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&t0);
    MSG msg;
    for (;;) {
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) return (int) msg.wParam;
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        LARGE_INTEGER t1;
        QueryPerformanceCounter(&t1);
        float dt = (float) ((double) (t1.QuadPart - t0.QuadPart) / (double) f.QuadPart);
        t0 = t1;
        if (!dragging && dt < 0.25f) scene.ry += dt * 25.f;
        if (renderer) {
            Scene sc = scene;
            sc.count = std::min(scene.count, renderer->limit());
            drawnCount = sc.count;
            if (renderer->frame(sc)) meter.frame();
            else {
                stageMsg = std::wstring(ENGINES[engine].name) + L" dejó de responder.";
                renderer.reset();
                if (hStage) InvalidateRect(hStage, nullptr, TRUE);
            }
        } else {
            Sleep(10);
        }
    }
}

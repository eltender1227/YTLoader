// Motor OpenGL (tuberia fija, opengl32.dll) con WGL.
#include "common.h"
#include <algorithm>
#include <GL/gl.h>

namespace {

typedef BOOL(WINAPI* PFNSWAPINT)(int);

struct GlR : Renderer {
    HWND wnd = nullptr;
    HDC dc = nullptr;
    HGLRC rc = nullptr;
    int w = 1, h = 1;
    std::vector<float> cube;

    bool init(HWND wd, int ww, int hh, std::wstring& err) override {
        wnd = wd; w = ww; h = hh;
        dc = GetDC(wnd);
        PIXELFORMATDESCRIPTOR pfd{};
        pfd.nSize = sizeof(pfd); pfd.nVersion = 1;
        pfd.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER;
        pfd.iPixelType = PFD_TYPE_RGBA; pfd.cColorBits = 32; pfd.cDepthBits = 24; pfd.iLayerType = PFD_MAIN_PLANE;
        int pf = ChoosePixelFormat(dc, &pfd);
        if (!pf || !SetPixelFormat(dc, pf, &pfd)) { err = L"No hay formato de pixel OpenGL"; return false; }
        rc = wglCreateContext(dc);
        if (!rc || !wglMakeCurrent(dc, rc)) { err = L"No se pudo crear el contexto OpenGL"; return false; }
        PFNSWAPINT swap = (PFNSWAPINT) wglGetProcAddress("wglSwapIntervalEXT");
        if (swap) swap(0);                       // sin VSync: se mide el rendimiento real
        gpu = widen((const char*) glGetString(GL_RENDERER));
        const char* ver = (const char*) glGetString(GL_VERSION);
        gpu += L" (OpenGL " + widen(ver ? ver : "?") + L")";
        cube = cubeVerts();
        glEnable(GL_DEPTH_TEST);
        glEnable(GL_LIGHTING);
        glEnable(GL_LIGHT0);
        glEnable(GL_NORMALIZE);
        glEnable(GL_COLOR_MATERIAL);
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE);
        const float amb[4] = {0.35f, 0.35f, 0.35f, 1.f}, none[4] = {0, 0, 0, 1}, dif[4] = {0.65f, 0.65f, 0.65f, 1.f};
        glLightModelfv(GL_LIGHT_MODEL_AMBIENT, amb);
        glLightfv(GL_LIGHT0, GL_AMBIENT, none);
        glLightfv(GL_LIGHT0, GL_DIFFUSE, dif);
        glEnableClientState(GL_VERTEX_ARRAY);
        glEnableClientState(GL_NORMAL_ARRAY);
        glVertexPointer(3, GL_FLOAT, 24, cube.data());
        glNormalPointer(GL_FLOAT, 24, cube.data() + 3);
        return true;
    }
    void resize(int ww, int hh) override { w = std::max(1, ww); h = std::max(1, hh); }
    ~GlR() override {
        if (rc) { wglMakeCurrent(nullptr, nullptr); wglDeleteContext(rc); }
        if (dc) ReleaseDC(wnd, dc);
    }
    bool frame(const Scene& s) override {
        wglMakeCurrent(dc, rc);
        glViewport(0, 0, w, h);
        glClearColor(0.122f, 0.118f, 0.114f, 1.f);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        float aspect = (float) w / (float) h;
        float zn, zf;
        clipPlanes(s, aspect, zn, zf);
        Mat P = perspective(PROJ_GL, 45.f, aspect, zn, zf);
        Mat V = viewMat(s, aspect);
        glMatrixMode(GL_PROJECTION);
        glLoadMatrixf(P.m);
        glMatrixMode(GL_MODELVIEW);
        glLoadIdentity();
        const float lpos[4] = {0.4f, 0.8f, 0.6f, 0.f};     // direccional, en espacio de camara
        glLightfv(GL_LIGHT0, GL_POSITION, lpos);
        forEachWorld(s, [&](const Mat& world, const std::array<float, 9>& b) {
            Mat mv = mul(V, world);
            glLoadMatrixf(mv.m);
            glColor3f(b[6], b[7], b[8]);
            glDrawArrays(GL_TRIANGLES, 0, 36);
        });
        SwapBuffers(dc);
        return true;
    }
};

}  // namespace

std::unique_ptr<Renderer> makeGL() { return std::unique_ptr<Renderer>(new GlR()); }

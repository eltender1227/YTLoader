package com.ytloader.clawd3d;

import android.content.Context;
import android.view.SurfaceHolder;
import android.view.SurfaceView;

/** Motor 1: Vulkan nativo (C++/NDK). Dibuja en la GPU con la API de bajo nivel. */
public final class VulkanStage extends SurfaceView implements SurfaceHolder.Callback {
    private static boolean loaded;
    private static String loadError = "";

    static {
        try {
            System.loadLibrary("clawdvk");
            loaded = true;
        } catch (Throwable t) {
            loadError = String.valueOf(t.getMessage());
        }
    }

    private static native String nInit(android.view.Surface s, float[] boxes);
    private static native boolean nFrame(float rx, float ry, int count);
    private static native void nDestroy();

    private final Shared sh;
    private final Meter meter;
    private final Runnable onFail;
    private Thread th;
    private volatile boolean run;
    public volatile boolean failed;
    public volatile String error = "";

    public VulkanStage(Context ctx, Shared sh, Meter meter, Runnable onFail) {
        super(ctx);
        this.sh = sh;
        this.meter = meter;
        this.onFail = onFail;
        meter.renderer = "Vulkan (iniciando…)";
        getHolder().addCallback(this);
    }

    private static float[] flatBoxes() {
        float[] f = new float[ClawdModel.BOXES.length * 9];
        for (int i = 0; i < ClawdModel.BOXES.length; i++) System.arraycopy(ClawdModel.BOXES[i], 0, f, i * 9, 9);
        return f;
    }

    private void fail(String msg) {
        error = msg;
        failed = true;
        meter.renderer = "Vulkan no disponible";
        post(onFail);
    }

    public synchronized void resume() {
        if (run || failed || !getHolder().getSurface().isValid()) return;
        run = true;
        final android.view.Surface surface = getHolder().getSurface();
        th = new Thread(() -> {
            if (!loaded) { fail("No se cargó la librería nativa: " + loadError); run = false; return; }
            String r;
            try { r = nInit(surface, flatBoxes()); } catch (Throwable t) { r = "ERR:" + t; }
            if (!r.startsWith("OK:")) { fail(r.startsWith("ERR:") ? r.substring(4) : r); run = false; return; }
            meter.renderer = r.substring(3);
            while (run) {
                sh.tick();
                if (!nFrame(sh.rx, sh.yaw(), sh.count)) { if (run) fail("Vulkan dejó de responder"); break; }
                meter.frame();
            }
            nDestroy();
        }, "clawd-vulkan");
        th.start();
    }

    public synchronized void pause() {
        run = false;
        if (th != null) {
            try { th.join(2000); } catch (InterruptedException ignored) {}
            th = null;
        }
    }

    @Override public void surfaceCreated(SurfaceHolder h) { resume(); }
    @Override public void surfaceChanged(SurfaceHolder h, int f, int w, int hh) {}
    @Override public void surfaceDestroyed(SurfaceHolder h) { pause(); }
}

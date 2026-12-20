package com.ytloader.clawd3d;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.view.Choreographer;
import android.view.SurfaceHolder;
import android.view.SurfaceView;

/** Motor 2: renderizador por software. Proyecta y rellena cada cara en el procesador (Canvas de CPU). */
public final class CpuStage extends SurfaceView implements SurfaceHolder.Callback, Choreographer.FrameCallback {
    private final Shared sh;
    private final Meter meter;
    private volatile boolean running;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final float[] pos = new float[2], r3 = new float[3], fc = new float[3], nl = new float[3], nw = new float[3];
    private static final int MAXF = 128;
    private final float[][] sx = new float[MAXF][8];
    private final float[] depth = new float[MAXF];
    private final int[] col = new int[MAXF];
    private final int[] order = new int[MAXF];
    private float sinX, cosX, sinY, cosY;
    private static final float[] SU = { -1, 1, 1, -1 }, SV = { -1, -1, 1, 1 };
    private static final float LX = 0.4f / 1.0770330f, LY = 0.8f / 1.0770330f, LZ = 0.6f / 1.0770330f;

    public CpuStage(Context ctx, Shared sh, Meter meter) {
        super(ctx);
        this.sh = sh;
        this.meter = meter;
        getHolder().addCallback(this);
        meter.renderer = "CPU (Canvas por software)";
    }

    public void pause() { running = false; }

    public void resume() {
        if (!running && getHolder().getSurface().isValid()) {
            running = true;
            Choreographer.getInstance().postFrameCallback(this);
        }
    }

    @Override public void surfaceCreated(SurfaceHolder h) { resume(); }
    @Override public void surfaceChanged(SurfaceHolder h, int f, int w, int hh) {}
    @Override public void surfaceDestroyed(SurfaceHolder h) { running = false; }

    @Override public void doFrame(long ns) {
        if (!running) return;
        Canvas c = getHolder().lockCanvas();
        if (c != null) {
            try { draw3d(c); } finally { getHolder().unlockCanvasAndPost(c); }
            meter.frame();
        }
        if (running) Choreographer.getInstance().postFrameCallback(this);
    }

    private void rot(float x, float y, float z) {
        float x1 = x * cosY + z * sinY, z1 = -x * sinY + z * cosY;
        r3[0] = x1;
        r3[1] = y * cosX - z1 * sinX;
        r3[2] = y * sinX + z1 * cosX;
    }

    private void draw3d(Canvas c) {
        int w = c.getWidth(), h = c.getHeight();
        c.drawColor(0xFF1F1E1D);
        sh.tick();
        int n = sh.count;
        float aspect = (float) w / h;
        float camZ = ClawdModel.camZ(n, aspect);
        float k = h * 0.5f * 2.4142136f, cx0 = w / 2f, cy0 = h / 2f;
        double rx = Math.toRadians(sh.rx), ry = Math.toRadians(sh.yaw());
        sinX = (float) Math.sin(rx); cosX = (float) Math.cos(rx);
        sinY = (float) Math.sin(ry); cosY = (float) Math.cos(ry);

        for (int i = 0; i < n; i++) {
            ClawdModel.gridPos(i, n, pos);
            int nf = 0;
            for (float[] bx : ClawdModel.BOXES) {
                float[] half = { bx[3] / 2f, bx[4] / 2f, bx[5] / 2f };
                for (int a = 0; a < 3; a++) {
                    for (int s = -1; s <= 1; s += 2) {
                        if (nf >= MAXF) break;
                        nl[0] = 0; nl[1] = 0; nl[2] = 0; nl[a] = s;
                        rot(nl[0], nl[1], nl[2]);
                        nw[0] = r3[0]; nw[1] = r3[1]; nw[2] = r3[2];
                        fc[0] = bx[0]; fc[1] = bx[1]; fc[2] = bx[2];
                        fc[a] += s * half[a];
                        rot(fc[0], fc[1], fc[2]);
                        float wx = r3[0] + pos[0], wy = r3[1] + pos[1], wz = r3[2];
                        if (nw[0] * -wx + nw[1] * -wy + nw[2] * (camZ - wz) <= 0f) continue;
                        int u = (a + 1) % 3, v = (a + 2) % 3;
                        for (int q = 0; q < 4; q++) {
                            float[] p = { fc[0], fc[1], fc[2] };
                            p[u] += SU[q] * half[u];
                            p[v] += SV[q] * half[v];
                            rot(p[0], p[1], p[2]);
                            float d = camZ - r3[2];
                            sx[nf][q * 2] = cx0 + (r3[0] + pos[0]) * k / d;
                            sx[nf][q * 2 + 1] = cy0 - (r3[1] + pos[1]) * k / d;
                        }
                        float f = 0.35f + 0.65f * Math.max(nw[0] * LX + nw[1] * LY + nw[2] * LZ, 0f);
                        col[nf] = 0xFF000000
                            | (int) (bx[6] * f * 255f) << 16
                            | (int) (bx[7] * f * 255f) << 8
                            | (int) (bx[8] * f * 255f);
                        depth[nf] = camZ - wz;
                        order[nf] = nf;
                        nf++;
                    }
                }
            }
            for (int a = 1; a < nf; a++) {                 // de lejos a cerca
                int o = order[a], b = a - 1;
                while (b >= 0 && depth[order[b]] < depth[o]) { order[b + 1] = order[b]; b--; }
                order[b + 1] = o;
            }
            for (int a = 0; a < nf; a++) {
                int f = order[a];
                float[] p = sx[f];
                path.rewind();
                path.moveTo(p[0], p[1]);
                path.lineTo(p[2], p[3]);
                path.lineTo(p[4], p[5]);
                path.lineTo(p[6], p[7]);
                path.close();
                paint.setColor(col[f]);
                c.drawPath(path, paint);
            }
        }
    }
}

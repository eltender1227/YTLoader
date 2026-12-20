package com.ytloader.clawd3d;

import android.content.Context;
import android.opengl.GLES20;
import android.opengl.GLSurfaceView;
import android.opengl.Matrix;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.opengles.GL10;

/** Motor 1: OpenGL ES 2.0, dibuja en la GPU. */
public final class GlStage extends GLSurfaceView {
    public GlStage(Context ctx, Shared sh, Meter meter) {
        super(ctx);
        setEGLContextClientVersion(2);
        setEGLConfigChooser(8, 8, 8, 8, 16, 0);
        setRenderer(new R(sh, meter));
        setRenderMode(RENDERMODE_CONTINUOUSLY);
    }

    private static final class R implements Renderer {
        private final Shared sh;
        private final Meter meter;
        private int prog, aPos, aNor, uMvp, uRot, uCol, width = 1, height = 1;
        private FloatBuffer vb;
        private final float[] proj = new float[16], view = new float[16], vp = new float[16];
        private final float[] w = new float[16], b = new float[16], t = new float[16], mvp = new float[16], rot = new float[16];
        private final float[] pos = new float[2];

        R(Shared sh, Meter meter) { this.sh = sh; this.meter = meter; }

        private static int shader(int type, String src) {
            int s = GLES20.glCreateShader(type);
            GLES20.glShaderSource(s, src);
            GLES20.glCompileShader(s);
            return s;
        }

        @Override public void onSurfaceCreated(GL10 gl, EGLConfig cfg) {
            GLES20.glClearColor(0.122f, 0.118f, 0.114f, 1f);
            GLES20.glEnable(GLES20.GL_DEPTH_TEST);
            int vs = shader(GLES20.GL_VERTEX_SHADER,
                "uniform mat4 uMvp; uniform mat4 uRot; attribute vec3 aPos; attribute vec3 aNor; varying float vL;"
                + "void main(){ vec3 n = normalize((uRot * vec4(aNor, 0.0)).xyz);"
                + " vL = 0.35 + 0.65 * max(dot(n, normalize(vec3(0.4, 0.8, 0.6))), 0.0);"
                + " gl_Position = uMvp * vec4(aPos, 1.0); }");
            int fs = shader(GLES20.GL_FRAGMENT_SHADER,
                "precision mediump float; uniform vec4 uCol; varying float vL;"
                + "void main(){ gl_FragColor = vec4(uCol.rgb * vL, 1.0); }");
            prog = GLES20.glCreateProgram();
            GLES20.glAttachShader(prog, vs);
            GLES20.glAttachShader(prog, fs);
            GLES20.glLinkProgram(prog);
            aPos = GLES20.glGetAttribLocation(prog, "aPos");
            aNor = GLES20.glGetAttribLocation(prog, "aNor");
            uMvp = GLES20.glGetUniformLocation(prog, "uMvp");
            uRot = GLES20.glGetUniformLocation(prog, "uRot");
            uCol = GLES20.glGetUniformLocation(prog, "uCol");

            float[] d = new float[36 * 6];
            int o = 0;
            float[][] sq = { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } };
            int[] tri = { 0, 1, 2, 0, 2, 3 };
            for (int a = 0; a < 3; a++) {
                for (int s = -1; s <= 1; s += 2) {
                    int u = (a + 1) % 3, v = (a + 2) % 3;
                    for (int q : tri) {
                        float[] p = new float[3];
                        p[a] = 0.5f * s;
                        p[u] = 0.5f * sq[q][0];
                        p[v] = 0.5f * sq[q][1];
                        float[] nrm = new float[3];
                        nrm[a] = s;
                        d[o++] = p[0]; d[o++] = p[1]; d[o++] = p[2];
                        d[o++] = nrm[0]; d[o++] = nrm[1]; d[o++] = nrm[2];
                    }
                }
            }
            vb = ByteBuffer.allocateDirect(d.length * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
            vb.put(d).position(0);
            String r = GLES20.glGetString(GLES20.GL_RENDERER);
            meter.renderer = r == null ? "GPU" : r;
        }

        @Override public void onSurfaceChanged(GL10 gl, int w, int h) {
            width = Math.max(1, w);
            height = Math.max(1, h);
            GLES20.glViewport(0, 0, width, height);
        }

        @Override public void onDrawFrame(GL10 gl) {
            sh.tick();
            GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT | GLES20.GL_DEPTH_BUFFER_BIT);
            int n = sh.count;
            float aspect = (float) width / height;
            Matrix.perspectiveM(proj, 0, 45f, aspect, 0.1f, 300f);
            Matrix.setIdentityM(view, 0);
            Matrix.translateM(view, 0, 0, 0, -ClawdModel.camZ(n, aspect));
            Matrix.multiplyMM(vp, 0, proj, 0, view, 0);

            GLES20.glUseProgram(prog);
            vb.position(0);
            GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, 24, vb);
            GLES20.glEnableVertexAttribArray(aPos);
            vb.position(3);
            GLES20.glVertexAttribPointer(aNor, 3, GLES20.GL_FLOAT, false, 24, vb);
            GLES20.glEnableVertexAttribArray(aNor);

            float rx = sh.rx, ry = sh.yaw();
            Matrix.setIdentityM(rot, 0);
            Matrix.rotateM(rot, 0, rx, 1, 0, 0);
            Matrix.rotateM(rot, 0, ry, 0, 1, 0);
            GLES20.glUniformMatrix4fv(uRot, 1, false, rot, 0);

            for (int i = 0; i < n; i++) {
                ClawdModel.gridPos(i, n, pos);
                Matrix.setIdentityM(w, 0);
                Matrix.translateM(w, 0, pos[0], pos[1], 0);
                Matrix.rotateM(w, 0, rx, 1, 0, 0);
                Matrix.rotateM(w, 0, ry, 0, 1, 0);
                for (float[] bx : ClawdModel.BOXES) {
                    Matrix.setIdentityM(b, 0);
                    Matrix.translateM(b, 0, bx[0], bx[1], bx[2]);
                    Matrix.scaleM(b, 0, bx[3], bx[4], bx[5]);
                    Matrix.multiplyMM(t, 0, w, 0, b, 0);
                    Matrix.multiplyMM(mvp, 0, vp, 0, t, 0);
                    GLES20.glUniformMatrix4fv(uMvp, 1, false, mvp, 0);
                    GLES20.glUniform4f(uCol, bx[6], bx[7], bx[8], 1f);
                    GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 36);
                }
            }
            meter.frame();
        }
    }
}

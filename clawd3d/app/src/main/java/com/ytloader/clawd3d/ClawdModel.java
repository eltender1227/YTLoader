package com.ytloader.clawd3d;

/** Geometría de Clawd: cajas {cx,cy,cz, w,h,d, r,g,b}, en unidades de mundo (y hacia arriba). */
public final class ClawdModel {
    private ClawdModel() {}

    public static final float SPACING = 2.6f;
    public static final float[][] BOXES = {
        box(0, 0, 0, 180, 112, 112, 0xD97757),      // cuerpo
        box(-38, -6, 57, 15, 34, 6, 0x2B1710),      // ojo izq
        box(38, -6, 57, 15, 34, 6, 0x2B1710),       // ojo der
        box(-104, 14, 0, 30, 46, 46, 0xD97757),     // brazo izq
        box(104, 14, 0, 30, 46, 46, 0xD97757),      // brazo der
        box(-66, 74, 0, 24, 38, 30, 0xD97757),      // patas
        box(-22, 74, 0, 24, 38, 30, 0xD97757),
        box(22, 74, 0, 24, 38, 30, 0xD97757),
        box(66, 74, 0, 24, 38, 30, 0xD97757),
    };

    private static float[] box(float x, float y, float z, float w, float h, float d, int rgb) {
        return new float[] {
            x / 100f, -(y - 18.5f) / 100f, z / 100f, w / 100f, h / 100f, d / 100f,
            ((rgb >> 16) & 255) / 255f, ((rgb >> 8) & 255) / 255f, (rgb & 255) / 255f
        };
    }

    public static int cols(int n) { return (int) Math.ceil(Math.sqrt(n)); }

    public static int rows(int n) { return (n + cols(n) - 1) / cols(n); }

    /** Posición (x,y) de la copia i dentro de la cuadrícula de n copias. */
    public static void gridPos(int i, int n, float[] out) {
        int c = cols(n), r = rows(n);
        out[0] = ((i % c) - (c - 1) / 2f) * SPACING;
        out[1] = ((r - 1) / 2f - (i / c)) * SPACING;
    }

    /** Distancia de cámara para que quepan todas las copias (fov vertical 45 grados). */
    public static float camZ(int n, float aspect) {
        float t = (float) Math.tan(Math.toRadians(22.5));
        float byH = rows(n) * SPACING / (2f * t);
        float byW = cols(n) * SPACING / (2f * t * aspect);
        return Math.max(byH, byW) * 1.1f + 2f;
    }
}

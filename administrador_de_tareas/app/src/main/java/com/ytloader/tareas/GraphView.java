package com.ytloader.tareas;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.view.View;

/** Gráfica de líneas 0-100 % con las últimas muestras, como en el Administrador de Windows. */
public class GraphView extends View {
    public static final int MAX = 60;
    private final float[] vals = new float[MAX];
    private int n = 0;
    private final Paint grid = new Paint(), line = new Paint(), fill = new Paint();
    private final int color;

    public GraphView(Context c, int color) {
        super(c);
        this.color = color;
        grid.setColor(0xFFD9EAF7); grid.setStrokeWidth(2);
        line.setColor(color); line.setStyle(Paint.Style.STROKE); line.setStrokeWidth(5); line.setAntiAlias(true);
        fill.setColor((color & 0x00FFFFFF) | 0x33000000);
    }

    public void add(float pct) {
        if (n == MAX) { System.arraycopy(vals, 1, vals, 0, MAX - 1); n--; }
        vals[n++] = pct;
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        int w = getWidth(), h = getHeight();
        c.drawColor(0xFFF3F9FD);
        for (int i = 1; i < 4; i++) c.drawLine(0, h * i / 4f, w, h * i / 4f, grid);
        for (int i = 1; i < 6; i++) c.drawLine(w * i / 6f, 0, w * i / 6f, h, grid);
        if (n < 2) return;
        Path p = new Path(), f = new Path();
        float step = w / (float) (MAX - 1);
        float x0 = w - (n - 1) * step;
        f.moveTo(x0, h);
        for (int i = 0; i < n; i++) {
            float x = x0 + i * step, y = h - vals[i] / 100f * h;
            if (i == 0) p.moveTo(x, y); else p.lineTo(x, y);
            f.lineTo(x, y);
        }
        f.lineTo(w, h); f.close();
        c.drawPath(f, fill);
        c.drawPath(p, line);
        Paint b = new Paint(); b.setColor(color); b.setStyle(Paint.Style.STROKE); b.setStrokeWidth(3);
        c.drawRect(1, 1, w - 1, h - 1, b);
    }
}

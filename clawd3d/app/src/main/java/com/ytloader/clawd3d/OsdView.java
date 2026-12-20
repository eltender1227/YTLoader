package com.ytloader.clawd3d;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Typeface;
import android.view.View;
import java.util.Locale;

/** Medidor de FPS al estilo RivaTuner, con datos reales. */
public final class OsdView extends View {
    private final Meter meter;
    private final Shared sh;
    private final Paint bg = new Paint(Paint.ANTI_ALIAS_FLAG), label = new Paint(Paint.ANTI_ALIAS_FLAG),
        val = new Paint(Paint.ANTI_ALIAS_FLAG), line = new Paint(Paint.ANTI_ALIAS_FLAG), small = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final float d;

    public OsdView(Context ctx, Meter meter, Shared sh) {
        super(ctx);
        this.meter = meter;
        this.sh = sh;
        d = ctx.getResources().getDisplayMetrics().density;
        bg.setColor(0x73000000);
        Typeface mono = Typeface.create(Typeface.MONOSPACE, Typeface.NORMAL);
        label.setTypeface(mono); label.setTextSize(12 * d); label.setColor(0xFFFFD23F); label.setShadowLayer(1, 0, 1, 0xFF000000);
        val.setTypeface(Typeface.create(Typeface.MONOSPACE, Typeface.BOLD)); val.setTextSize(12 * d); val.setColor(0xFFF2F2F2);
        val.setTextAlign(Paint.Align.RIGHT); val.setShadowLayer(1, 0, 1, 0xFF000000);
        small.setTypeface(mono); small.setTextSize(9.5f * d); small.setColor(0xFFB9B6AA);
        line.setStyle(Paint.Style.STROKE); line.setStrokeWidth(1.5f * d); line.setColor(0xFF7CFC8A);
    }

    @Override protected void onMeasure(int w, int h) { setMeasuredDimension((int) (176 * d), (int) (176 * d)); }

    @Override protected void onDraw(Canvas c) {
        Meter.Snap s = meter.snapshot();
        float pad = 10 * d, lh = 17 * d, y = pad + 10 * d, right = getWidth() - pad;
        c.drawRoundRect(0, 0, getWidth(), getHeight(), 6 * d, 6 * d, bg);
        c.drawText(meter.engine, pad, y, label);
        y += lh;
        row(c, "FPS", String.format(Locale.US, "%.0f", s.fps), y, right, s.fps >= 55 ? 0xFF7CFC8A : (s.fps >= 30 ? 0xFFFFD23F : 0xFFFF6B5E));
        y += lh;
        row(c, "Frametime", String.format(Locale.US, "%.1f ms", s.ms), y, right, 0xFFF2F2F2);
        y += lh;
        row(c, "1% low", String.format(Locale.US, "%.0f", s.low), y, right, 0xFFF2F2F2);
        y += lh;
        row(c, "CPU", String.format(Locale.US, "%.0f%%", s.cpu), y, right, 0xFFF2F2F2);
        y += lh;
        row(c, "Clawds", String.valueOf(sh.count), y, right, 0xFFF2F2F2);
        float gy = y + 6 * d, gh = 28 * d, gw = right - pad;
        c.drawRect(pad, gy, right, gy + gh, bg);
        if (s.graphN > 1) {
            path.rewind();
            for (int i = 0; i < s.graphN; i++) {
                float px = pad + gw * i / (s.graphN - 1);
                float py = gy + gh - Math.min(1f, s.graph[i] / 34f) * gh;
                if (i == 0) path.moveTo(px, py); else path.lineTo(px, py);
            }
            c.drawPath(path, line);
        }
        String r = meter.renderer;
        if (r.length() > 28) r = r.substring(0, 28);
        c.drawText(r, pad, gy + gh + 13 * d, small);
    }

    private void row(Canvas c, String name, String v, float y, float right, int color) {
        c.drawText(name, 10 * d, y, label);
        val.setColor(color);
        c.drawText(v, right, y, val);
    }
}

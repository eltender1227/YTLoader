package com.ytloader.clawd3d;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Locale;

/** Clawd 3D inútil: mismo modelo dibujado con la GPU (OpenGL ES) y con el procesador (software). */
public class MainActivity extends Activity {
    private static final String[] NAMES = { "Vulkan (GPU)", "OpenGL ES (GPU)", "Software (CPU)" };
    private static final int E = 3;
    private static final int[] COUNTS = { 1, 10, 30, 60 };

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Shared shared = new Shared();
    private final Meter meter = new Meter();
    private FrameLayout stage;
    private View current;
    private OsdView osd;
    private TextView result;
    private Button[] engineBtn = new Button[E];
    private Button countBtn, compareBtn;
    private int engine = 0, countIdx = 0;
    private boolean benching = false;
    private int savedCount;
    private float d;
    private float lastX, lastY;

    private static final class Res { String name; float fps, cpu; boolean ok = true; }
    private final ArrayList<Res> results = new ArrayList<>();

    private final Runnable tick = new Runnable() {
        @Override public void run() {
            osd.invalidate();
            handler.postDelayed(this, 250);
        }
    };

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        d = getResources().getDisplayMetrics().density;

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xFF1F1E1D);
        stage = new FrameLayout(this);
        root.addView(stage, new FrameLayout.LayoutParams(-1, -1));

        osd = new OsdView(this, meter, shared);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.START);
        lp.setMargins((int) (12 * d), (int) (36 * d), 0, 0);
        root.addView(osd, lp);

        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding((int) (16 * d), 0, (int) (16 * d), (int) (24 * d));

        result = new TextView(this);
        result.setTypeface(Typeface.MONOSPACE);
        result.setTextSize(12.5f);
        result.setTextColor(0xFFE8E6DC);
        result.setPadding((int) (12 * d), (int) (10 * d), (int) (12 * d), (int) (10 * d));
        result.setBackground(round(0xFF2B2A28, 16));
        result.setVisibility(View.GONE);
        panel.addView(result, new LinearLayout.LayoutParams(-1, -2));

        LinearLayout row1 = new LinearLayout(this);
        for (int i = 0; i < E; i++) {
            final int e = i;
            engineBtn[i] = button(NAMES[i]);
            engineBtn[i].setOnClickListener(v -> { if (!benching) setEngine(e); });
            row1.addView(engineBtn[i], rowLp());
        }
        LinearLayout row2 = new LinearLayout(this);
        countBtn = button("Clawds: 1");
        countBtn.setOnClickListener(v -> {
            if (benching) return;
            countIdx = (countIdx + 1) % COUNTS.length;
            shared.count = COUNTS[countIdx];
            meter.reset();
            countBtn.setText("Clawds: " + shared.count);
        });
        compareBtn = button("Comparar motores");
        style(compareBtn, 0xFFFAF9F5, 0xFF141413, 0xFFFAF9F5);
        compareBtn.setOnClickListener(v -> startBench());
        row2.addView(countBtn, rowLp());
        row2.addView(compareBtn, rowLp());
        panel.addView(row1, new LinearLayout.LayoutParams(-1, -2));
        panel.addView(row2, new LinearLayout.LayoutParams(-1, -2));
        root.addView(panel, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM));

        root.setOnTouchListener((v, ev) -> {
            switch (ev.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    lastX = ev.getX(); lastY = ev.getY(); shared.dragging = true; return true;
                case MotionEvent.ACTION_MOVE:
                    shared.ry += (ev.getX() - lastX) * 0.5f;
                    shared.rx = Math.max(-60f, Math.min(60f, shared.rx - (ev.getY() - lastY) * 0.4f));
                    lastX = ev.getX(); lastY = ev.getY(); return true;
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL:
                    shared.dragging = false; return true;
            }
            return true;
        });
        setContentView(root);
        hideSystemUi();
        setEngine(1);
    }

    private LinearLayout.LayoutParams rowLp() {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, (int) (50 * d), 1f);
        p.setMargins((int) (3 * d), (int) (4 * d), (int) (3 * d), (int) (4 * d));
        return p;
    }

    private GradientDrawable round(int color, int dp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp * d);
        return g;
    }

    private Button button(String text) {
        Button bt = new Button(this);
        bt.setAllCaps(false);
        bt.setText(text);
        bt.setTextSize(12.5f);
        bt.setTypeface(Typeface.DEFAULT_BOLD);
        style(bt, 0xFF2B2A28, 0xFFFAF9F5, 0xFF4A4844);
        return bt;
    }

    private void style(Button bt, int bg, int fg, int stroke) {
        GradientDrawable g = round(bg, 25);
        g.setStroke((int) d, stroke);
        bt.setBackground(g);
        bt.setTextColor(fg);
    }

    private void stopCurrent() {
        if (current == null) return;
        if (current instanceof GlStage) ((GlStage) current).onPause();
        if (current instanceof CpuStage) ((CpuStage) current).pause();
        if (current instanceof VulkanStage) ((VulkanStage) current).pause();
        stage.removeView(current);
        current = null;
    }

    private void setEngine(int e) {
        engine = e;
        stopCurrent();
        meter.reset();
        meter.engine = NAMES[e];
        if (e == 0) {
            current = new VulkanStage(this, shared, meter, () -> {
                if (!benching && engine == 0) {
                    String m = current instanceof VulkanStage ? ((VulkanStage) current).error : "";
                    Toast.makeText(this, "Vulkan no está disponible: " + m, Toast.LENGTH_LONG).show();
                    setEngine(1);
                }
            });
        } else if (e == 1) current = new GlStage(this, shared, meter);
        else current = new CpuStage(this, shared, meter);
        stage.addView(current, new FrameLayout.LayoutParams(-1, -1));
        for (int i = 0; i < E; i++) {
            if (i == e) style(engineBtn[i], 0xFFD97757, 0xFF141413, 0xFFD97757);
            else style(engineBtn[i], 0xFF2B2A28, 0xFFFAF9F5, 0xFF4A4844);
        }
    }

    private void startBench() {
        if (benching) return;
        benching = true;
        savedCount = shared.count;
        shared.count = 30;
        results.clear();
        compareBtn.setEnabled(false);
        result.setVisibility(View.VISIBLE);
        step(0);
    }

    private void step(final int i) {
        if (i >= E) { finishBench(); return; }
        setEngine(i);
        result.setText("Probando " + NAMES[i] + " con 30 Clawds…\n(" + (i + 1) + " de " + E + ")");
        handler.postDelayed(() -> {
            if (current instanceof VulkanStage && ((VulkanStage) current).failed) {
                Res x = new Res();
                x.name = NAMES[i]; x.ok = false; x.fps = -1;
                results.add(x);
                step(i + 1);
                return;
            }
            meter.beginBench();
            handler.postDelayed(() -> {
                float[] r = meter.endBench();
                Res x = new Res();
                x.name = NAMES[i]; x.fps = r[0]; x.cpu = r[1];
                results.add(x);
                step(i + 1);
            }, 4000);
        }, 1500);
    }

    private void finishBench() {
        Collections.sort(results, new Comparator<Res>() {
            @Override public int compare(Res a, Res b) {
                if (a.ok != b.ok) return a.ok ? -1 : 1;
                int c = Float.compare(Math.round(b.fps * 10), Math.round(a.fps * 10));
                return c != 0 ? c : Float.compare(a.cpu, b.cpu);
            }
        });
        StringBuilder sb = new StringBuilder("Mejor motor para Clawd: " + results.get(0).name + "\n(30 Clawds, 4 s por motor)\n");
        for (Res r : results) {
            if (r.ok) sb.append(String.format(Locale.US, "\n%-16s %5.1f FPS  CPU %2.0f%%", r.name, r.fps, r.cpu));
            else sb.append(String.format(Locale.US, "\n%-16s no disponible", r.name));
        }
        result.setText(sb.toString());
        shared.count = savedCount;
        benching = false;
        compareBtn.setEnabled(true);
        int best = 1;
        for (int i = 0; i < E; i++) if (NAMES[i].equals(results.get(0).name)) best = i;
        setEngine(best);
    }

    private void hideSystemUi() {
        getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemUi();
    }

    @Override protected void onResume() {
        super.onResume();
        if (current instanceof GlStage) ((GlStage) current).onResume();
        if (current instanceof CpuStage) ((CpuStage) current).resume();
        if (current instanceof VulkanStage) ((VulkanStage) current).resume();
        handler.post(tick);
    }

    @Override protected void onPause() {
        handler.removeCallbacks(tick);
        if (current instanceof GlStage) ((GlStage) current).onPause();
        if (current instanceof CpuStage) ((CpuStage) current).pause();
        if (current instanceof VulkanStage) ((VulkanStage) current).pause();
        super.onPause();
    }
}

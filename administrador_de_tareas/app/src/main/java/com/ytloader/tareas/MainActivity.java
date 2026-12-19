package com.ytloader.tareas;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.BatteryManager;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.StatFs;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final int BLUE = Color.parseColor("#0067C0");
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService bg = Executors.newSingleThreadExecutor();
    private final List<Procs.Item> items = new ArrayList<>();
    private boolean rootMode;
    private long maxRss = 1;

    private LinearLayout procPage, perfPage;
    private Button tabProc, tabPerf;
    private TextView summary, modeInfo, perfTitle, perfDetail, perfOther;
    private Button accessBtn;
    private GraphView graph;
    private BaseAdapter adapter;
    private boolean running;

    private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density + 0.5f); }

    static String mem(long kb) {
        if (kb >= 1024 * 1024) return String.format(Locale.US, "%.1f GB", kb / 1048576.0);
        return String.format(Locale.US, "%d MB", kb / 1024);
    }

    private static String ago(long t) {
        long m = (System.currentTimeMillis() - t) / 60000;
        if (m < 1) return "ahora";
        if (m < 60) return "hace " + m + " min";
        return "hace " + (m / 60) + " h";
    }

    private TextView text(String s, int size, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s); t.setTextSize(size); t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.WHITE);

        TextView title = text("Administrador de tareas", 20, Color.WHITE, true);
        title.setBackgroundColor(BLUE);
        title.setPadding(dp(16), dp(34), dp(16), dp(14));
        root.addView(title);

        LinearLayout tabs = new LinearLayout(this);
        tabProc = tab("Procesos", true);
        tabPerf = tab("Rendimiento", false);
        tabs.addView(tabProc, new LinearLayout.LayoutParams(0, dp(44), 1f));
        tabs.addView(tabPerf, new LinearLayout.LayoutParams(0, dp(44), 1f));
        root.addView(tabs);

        // ----- Procesos -----
        procPage = new LinearLayout(this);
        procPage.setOrientation(LinearLayout.VERTICAL);
        summary = text("", 13, Color.parseColor("#1F2937"), true);
        summary.setBackgroundColor(Color.parseColor("#EAF3FB"));
        summary.setPadding(dp(16), dp(8), dp(16), dp(8));
        procPage.addView(summary);
        modeInfo = text("", 12, Color.parseColor("#6B7280"), false);
        modeInfo.setPadding(dp(16), dp(6), dp(16), dp(6));
        procPage.addView(modeInfo);
        accessBtn = new Button(this);
        accessBtn.setText("Dar acceso de uso de apps");
        accessBtn.setAllCaps(false);
        accessBtn.setOnClickListener(v -> startActivity(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)));
        accessBtn.setVisibility(View.GONE);
        procPage.addView(accessBtn);
        ListView list = new ListView(this);
        adapter = new BaseAdapter() {
            public int getCount() { return items.size(); }
            public Object getItem(int i) { return items.get(i); }
            public long getItemId(int i) { return i; }
            public View getView(int i, View v, ViewGroup p) { return row(items.get(i)); }
        };
        list.setAdapter(adapter);
        list.setOnItemClickListener((p, v, i, id) -> confirmEnd(items.get(i)));
        procPage.addView(list, new LinearLayout.LayoutParams(-1, 0, 1f));
        root.addView(procPage, new LinearLayout.LayoutParams(-1, 0, 1f));

        // ----- Rendimiento -----
        perfPage = new LinearLayout(this);
        perfPage.setOrientation(LinearLayout.VERTICAL);
        perfPage.setPadding(dp(16), dp(12), dp(16), dp(12));
        perfTitle = text("Memoria", 22, Color.parseColor("#111827"), false);
        perfPage.addView(perfTitle);
        perfPage.addView(text("Uso de memoria (últimos 60 s)", 12, Color.parseColor("#6B7280"), false));
        graph = new GraphView(this, BLUE);
        perfPage.addView(graph, new LinearLayout.LayoutParams(-1, dp(150)));
        perfDetail = text("", 14, Color.parseColor("#111827"), false);
        perfDetail.setPadding(0, dp(12), 0, dp(12));
        perfPage.addView(perfDetail);
        perfOther = text("", 14, Color.parseColor("#111827"), false);
        perfPage.addView(perfOther);
        perfPage.setVisibility(View.GONE);
        root.addView(perfPage, new LinearLayout.LayoutParams(-1, 0, 1f));

        tabProc.setOnClickListener(v -> showTab(true));
        tabPerf.setOnClickListener(v -> showTab(false));
        setContentView(root);
    }

    private Button tab(String s, boolean on) {
        Button t = new Button(this);
        t.setText(s); t.setAllCaps(false); t.setTextSize(14);
        t.setStateListAnimator(null);
        styleTab(t, on);
        return t;
    }

    private void styleTab(Button t, boolean on) {
        t.setBackgroundColor(on ? Color.WHITE : Color.parseColor("#F3F4F6"));
        t.setTextColor(on ? BLUE : Color.parseColor("#6B7280"));
    }

    private void showTab(boolean proc) {
        procPage.setVisibility(proc ? View.VISIBLE : View.GONE);
        perfPage.setVisibility(proc ? View.GONE : View.VISIBLE);
        styleTab(tabProc, proc); styleTab(tabPerf, !proc);
    }

    /** Fila tipo Windows: nombre a la izquierda y memoria con color de "mapa de calor". */
    private View row(Procs.Item it) {
        LinearLayout r = new LinearLayout(this);
        r.setGravity(Gravity.CENTER_VERTICAL);
        r.setPadding(dp(16), dp(10), dp(0), dp(10));
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        TextView n = text(it.name, 15, Color.parseColor("#111827"), false);
        n.setSingleLine(true);
        col.addView(n);
        String sub = it.pid > 0 ? "PID " + it.pid + " · " + it.pkg : it.pkg;
        TextView s = text(sub, 11, Color.parseColor("#6B7280"), false);
        s.setSingleLine(true);
        col.addView(s);
        r.addView(col, new LinearLayout.LayoutParams(0, -2, 1f));

        TextView m = text(it.rssKb > 0 ? mem(it.rssKb) : ago(it.lastUsed), 13, Color.parseColor("#111827"), false);
        m.setGravity(Gravity.CENTER);
        float heat = it.rssKb > 0 ? Math.min(1f, it.rssKb / (float) maxRss) : 0f;
        m.setBackgroundColor(it.rssKb > 0 ? Color.argb((int) (30 + 140 * heat), 255, 170, 40) : Color.TRANSPARENT);
        r.addView(m, new LinearLayout.LayoutParams(dp(90), dp(48)));
        return r;
    }

    private void confirmEnd(final Procs.Item it) {
        new AlertDialog.Builder(this)
                .setTitle("Finalizar tarea")
                .setMessage("¿Finalizar \"" + it.name + "\"?")
                .setPositiveButton("Finalizar", (d, w) -> bg.execute(() -> {
                    Procs.end(this, it, rootMode);
                    ui.postDelayed(this::scan, 800);
                }))
                .setNegativeButton("Cancelar", null).show();
    }

    private void scan() {
        bg.execute(() -> {
            final Procs.Result res = Procs.scan(this);
            ui.post(() -> {
                items.clear(); items.addAll(res.items);
                rootMode = res.root;
                maxRss = 1;
                for (Procs.Item i : items) maxRss = Math.max(maxRss, i.rssKb);
                modeInfo.setText(res.root
                        ? "Modo root: se muestran todos los procesos."
                        : "Sin root, Android no permite ver los procesos de otras apps. Se muestran las apps usadas en las últimas 24 h.");
                accessBtn.setVisibility(res.needsUsageAccess ? View.VISIBLE : View.GONE);
                adapter.notifyDataSetChanged();
            });
        });
    }

    private void updatePerf() {
        ActivityManager am = (ActivityManager) getSystemService(ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        am.getMemoryInfo(mi);
        long total = mi.totalMem, used = total - mi.availMem;
        float pct = used * 100f / total;
        graph.add(pct);
        summary.setText(String.format(Locale.US, "Memoria  %d %%   ·   %s de %s   ·   %d procesos listados",
                Math.round(pct), mem(used / 1024), mem(total / 1024), items.size()));
        perfTitle.setText(String.format(Locale.US, "Memoria   %d %%", Math.round(pct)));
        perfDetail.setText("En uso: " + mem(used / 1024) + "\nDisponible: " + mem(mi.availMem / 1024)
                + "\nTotal: " + mem(total / 1024) + "\nMemoria baja: " + (mi.lowMemory ? "sí" : "no"));
        StatFs sf = new StatFs(Environment.getDataDirectory().getPath());
        long st = sf.getTotalBytes() / 1024, sfree = sf.getAvailableBytes() / 1024;
        BatteryManager bm = (BatteryManager) getSystemService(BATTERY_SERVICE);
        perfOther.setText("Almacenamiento: " + mem(st - sfree) + " usados de " + mem(st)
                + "\nBatería: " + bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY) + " %"
                + "\nNúcleos de CPU: " + Runtime.getRuntime().availableProcessors());
    }

    private final Runnable tick = new Runnable() {
        int n = 0;
        @Override public void run() {
            if (!running) return;
            updatePerf();
            if (n++ % 3 == 0) scan();
            ui.postDelayed(this, 1000);
        }
    };

    @Override protected void onResume() { super.onResume(); running = true; ui.post(tick); }
    @Override protected void onPause() { super.onPause(); running = false; ui.removeCallbacks(tick); }
}

package com.ytloader.tareas;

import android.app.ActivityManager;
import android.app.AppOpsManager;
import android.app.usage.UsageStats;
import android.app.usage.UsageStatsManager;
import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Debug;
import android.os.Process;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.TimeUnit;

/** Obtiene la lista de procesos. Root: todos. Sin root: apps usadas en las últimas 24 h. */
public class Procs {
    public static class Item {
        public String name, pkg;
        public int pid;
        public long rssKb;     // 0 = desconocido
        public long lastUsed;  // ms epoch (modo sin root)
    }

    public static class Result {
        public List<Item> items = new ArrayList<>();
        public boolean root, needsUsageAccess;
    }

    private static List<String> run(String... cmd) {
        List<String> out = new ArrayList<>();
        try {
            java.lang.Process p = new ProcessBuilder(cmd).redirectErrorStream(true).start();
            BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()));
            String l;
            while ((l = r.readLine()) != null) out.add(l);
            if (!p.waitFor(3, TimeUnit.SECONDS)) p.destroy();
        } catch (Exception ignored) { }
        return out;
    }

    private static List<Item> parsePs(List<String> lines) {
        List<Item> res = new ArrayList<>();
        for (String l : lines) {
            String[] f = l.trim().split("\\s+", 3);
            if (f.length < 3 || !f[0].matches("\\d+") || !f[1].matches("\\d+")) continue;
            Item it = new Item();
            it.pid = Integer.parseInt(f[0]);
            it.rssKb = Long.parseLong(f[1]);
            it.name = f[2];
            it.pkg = f[2].split(":")[0];
            res.add(it);
        }
        return res;
    }

    public static boolean hasUsageAccess(Context c) {
        AppOpsManager ops = (AppOpsManager) c.getSystemService(Context.APP_OPS_SERVICE);
        return ops.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), c.getPackageName())
                == AppOpsManager.MODE_ALLOWED;
    }

    public static String label(Context c, String pkg) {
        try {
            PackageManager pm = c.getPackageManager();
            return pm.getApplicationLabel(pm.getApplicationInfo(pkg, 0)).toString();
        } catch (Exception e) { return null; }
    }

    public static Result scan(Context c) {
        Result r = new Result();
        List<Item> all = parsePs(run("su", "-c", "ps -A -o PID,RSS,NAME"));
        if (all.size() > 10) {
            r.root = true;
            for (Item it : all) {
                String lb = label(c, it.pkg);
                if (lb != null) it.name = lb;
            }
            Collections.sort(all, (a, b) -> Long.compare(b.rssKb, a.rssKb));
            r.items = all;
            return r;
        }
        // Sin root: la propia app + apps usadas recientemente
        Item me = new Item();
        me.pid = Process.myPid();
        me.pkg = c.getPackageName();
        me.name = "Administrador de tareas (esta app)";
        Debug.MemoryInfo mi = new Debug.MemoryInfo();
        Debug.getMemoryInfo(mi);
        me.rssKb = mi.getTotalPss();
        me.lastUsed = System.currentTimeMillis();
        r.items.add(me);
        if (!hasUsageAccess(c)) { r.needsUsageAccess = true; return r; }
        UsageStatsManager um = (UsageStatsManager) c.getSystemService(Context.USAGE_STATS_SERVICE);
        long now = System.currentTimeMillis();
        List<UsageStats> st = um.queryUsageStats(UsageStatsManager.INTERVAL_DAILY, now - 24L * 3600_000, now);
        if (st == null) return r;
        for (UsageStats u : st) {
            if (u.getPackageName().equals(c.getPackageName())) continue;
            if (u.getLastTimeUsed() < now - 24L * 3600_000 || u.getTotalTimeInForeground() == 0) continue;
            String lb = label(c, u.getPackageName());
            if (lb == null) continue;
            Item it = new Item();
            it.name = lb; it.pkg = u.getPackageName(); it.lastUsed = u.getLastTimeUsed();
            r.items.add(it);
        }
        Collections.sort(r.items.subList(1, r.items.size()), (a, b) -> Long.compare(b.lastUsed, a.lastUsed));
        return r;
    }

    /** Finaliza la tarea: kill -9 con root; si no, killBackgroundProcesses. */
    public static void end(Context c, Item it, boolean root) {
        if (root && it.pid > 0) run("su", "-c", "kill -9 " + it.pid);
        else ((ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE)).killBackgroundProcesses(it.pkg);
    }
}

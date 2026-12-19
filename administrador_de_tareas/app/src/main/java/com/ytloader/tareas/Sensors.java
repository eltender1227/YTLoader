package com.ytloader.tareas;

import android.os.Build;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Lee CPU, GPU, NPU y disco desde /proc y /sys. Android no ofrece API para esto,
 * y según el móvil/versión algunos archivos están bloqueados: en ese caso el valor es -1.
 */
public class Sensors {
    public float cpu = -1, gpu = -1, npu = -1, disk = -1;   // 0-100, -1 = no disponible
    public float readMBs, writeMBs;
    public String cpuNote = "", gpuNote = "", npuNote = "", diskNote = "";
    public StringBuilder cores = new StringBuilder();

    private long[] lastCpu;
    private long lastDiskTicks, lastRead, lastWrite, lastT;

    private static String first(String path) {
        try (BufferedReader r = new BufferedReader(new FileReader(path))) { return r.readLine(); }
        catch (Exception e) { return null; }
    }

    private static long num(String path) {
        String s = first(path);
        if (s == null) return -1;
        Matcher m = Pattern.compile("\\d+").matcher(s);
        return m.find() ? Long.parseLong(m.group()) : -1;
    }

    public static String chip() {
        String s = Build.HARDWARE;
        if (Build.VERSION.SDK_INT >= 31 && !Build.SOC_MODEL.equals(Build.UNKNOWN))
            s = Build.SOC_MANUFACTURER + " " + Build.SOC_MODEL;
        return s;
    }

    private float cpuFromProcStat() {
        String s = first("/proc/stat");
        if (s == null || !s.startsWith("cpu")) return -1;
        String[] f = s.trim().split("\\s+");
        if (f.length < 8) return -1;
        long[] v = new long[8];
        for (int i = 0; i < 8; i++) v[i] = Long.parseLong(f[i + 1]);
        float res = -1;
        if (lastCpu != null) {
            long idle = (v[3] + v[4]) - (lastCpu[3] + lastCpu[4]), tot = 0;
            for (int i = 0; i < 8; i++) tot += v[i] - lastCpu[i];
            if (tot > 0) res = 100f * (tot - idle) / tot;
        }
        lastCpu = v;
        return res;
    }

    private void readCpu() {
        cores.setLength(0);
        float sum = 0; int n = 0;
        for (int i = 0; i < 16; i++) {
            String d = "/sys/devices/system/cpu/cpu" + i + "/cpufreq/";
            long cur = num(d + "scaling_cur_freq"), max = num(d + "cpuinfo_max_freq");
            if (cur < 0 || max <= 0) {
                if (new File("/sys/devices/system/cpu/cpu" + i).exists()) cores.append("Núcleo ").append(i).append(": --\n");
                continue;
            }
            cores.append("Núcleo ").append(i).append(": ").append(cur / 1000).append(" MHz\n");
            sum += 100f * cur / max; n++;
        }
        float st = -1;
        try { st = cpuFromProcStat(); } catch (Exception ignored) { }
        if (st >= 0) { cpu = st; cpuNote = "Uso real (/proc/stat)"; }
        else if (n > 0) { cpu = sum / n; cpuNote = "Estimado por la frecuencia de los núcleos (Android bloquea /proc/stat)"; }
        else { cpu = -1; cpuNote = "No disponible en este móvil"; }
    }

    /** Frecuencia actual / máxima de un dispositivo devfreq cuyo nombre coincide con el patrón. */
    private float devfreq(Pattern name) {
        File[] ds = new File("/sys/class/devfreq").listFiles();
        if (ds == null) return -1;
        for (File d : ds) {
            if (!name.matcher(d.getName().toLowerCase()).find()) continue;
            long cur = num(d.getPath() + "/cur_freq"), max = num(d.getPath() + "/max_freq");
            if (cur >= 0 && max > 0) return Math.min(100f, 100f * cur / max);
        }
        return -1;
    }

    private void readGpu() {
        String[] busy = {"/sys/class/kgsl/kgsl-3d0/gpu_busy_percentage", "/sys/kernel/gpu/gpu_busy"};
        for (String p : busy) {
            long v = num(p);
            if (v >= 0) { gpu = Math.min(100, v); gpuNote = "Uso real del GPU"; return; }
        }
        float f = devfreq(Pattern.compile("gpu|mali|kgsl|adreno"));
        if (f >= 0) { gpu = f; gpuNote = "Estimado por la frecuencia del GPU"; return; }
        long cur = num("/sys/class/kgsl/kgsl-3d0/gpuclk"), max = num("/sys/class/kgsl/kgsl-3d0/max_gpuclk");
        if (cur >= 0 && max > 0) { gpu = 100f * cur / max; gpuNote = "Estimado por la frecuencia del GPU"; return; }
        gpu = -1; gpuNote = "No disponible: el sistema no deja leer el GPU";
    }

    private void readNpu() {
        float f = devfreq(Pattern.compile("npu|apu|nne|tpu|dsp|vpu"));
        if (f >= 0) { npu = f; npuNote = "Estimado por la frecuencia del NPU"; }
        else { npu = -1; npuNote = "No disponible: Android no expone el uso del NPU (solo algunos chips lo publican)"; }
    }

    private void readDisk() {
        long ticks = 0, rd = 0, wr = 0;
        boolean ok = false;
        try (BufferedReader r = new BufferedReader(new FileReader("/proc/diskstats"))) {
            String l;
            while ((l = r.readLine()) != null) {
                String[] f = l.trim().split("\\s+");
                if (f.length < 13 || !f[2].matches("sd[a-z]|mmcblk\\d+|nvme\\d+n\\d+")) continue;
                rd += Long.parseLong(f[5]); wr += Long.parseLong(f[9]); ticks += Long.parseLong(f[12]);
                ok = true;
            }
        } catch (Exception ignored) { }
        long now = System.currentTimeMillis();
        if (!ok) { disk = -1; diskNote = "No disponible: Android bloquea /proc/diskstats en esta versión"; lastT = 0; return; }
        if (lastT != 0 && now > lastT) {
            long dt = now - lastT;
            disk = Math.min(100f, 100f * (ticks - lastDiskTicks) / dt);
            readMBs = (rd - lastRead) * 512f / 1e6f * 1000f / dt;
            writeMBs = (wr - lastWrite) * 512f / 1e6f * 1000f / dt;
            diskNote = "Tiempo activo del disco";
        }
        lastDiskTicks = ticks; lastRead = rd; lastWrite = wr; lastT = now;
    }

    public void sample() { readCpu(); readGpu(); readNpu(); readDisk(); }
}

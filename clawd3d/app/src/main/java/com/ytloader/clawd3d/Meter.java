package com.ytloader.clawd3d;

import android.os.Process;
import android.os.SystemClock;
import java.util.Arrays;

/** Mide FPS, frametime y uso de CPU del proceso, con datos reales. */
public final class Meter {
    private static final int N = 480;
    private final long[] dt = new long[N];
    private int head, filled;
    private long last;
    private boolean benching;
    private long benchFrames, benchStart, benchCpuStart;
    private long lastCpu, lastWall;
    private float cpuPct;
    private final int cores = Math.max(1, Runtime.getRuntime().availableProcessors());

    public volatile String engine = "";
    public volatile String renderer = "";

    public static final class Snap {
        public float fps, ms, low, cpu;
        public final float[] graph = new float[90];
        public int graphN;
    }

    public synchronized void reset() { head = 0; filled = 0; last = 0; }

    public synchronized void frame() {
        long now = System.nanoTime();
        if (last != 0) {
            dt[head] = now - last;
            head = (head + 1) % N;
            if (filled < N) filled++;
            if (benching) benchFrames++;
        }
        last = now;
    }

    public synchronized Snap snapshot() {
        Snap s = new Snap();
        long sum = 0;
        int cnt = 0;
        for (int i = 0; i < filled && sum < 1_000_000_000L; i++) {
            sum += dt[(head - 1 - i + N) % N];
            cnt++;
        }
        if (cnt > 0 && sum > 0) {
            s.fps = cnt * 1e9f / sum;
            s.ms = sum / 1e6f / cnt;
            long[] tmp = new long[cnt];
            for (int i = 0; i < cnt; i++) tmp[i] = dt[(head - 1 - i + N) % N];
            Arrays.sort(tmp);
            long p99 = tmp[Math.min(cnt - 1, (int) (cnt * 0.99))];
            s.low = p99 > 0 ? 1e9f / p99 : 0f;
        }
        int n = Math.min(90, filled);
        for (int k = 0; k < n; k++) s.graph[k] = dt[(head - n + k + N) % N] / 1e6f;
        s.graphN = n;
        long cpu = Process.getElapsedCpuTime(), wall = SystemClock.elapsedRealtime();
        if (lastWall == 0) { lastCpu = cpu; lastWall = wall; }
        else if (wall - lastWall >= 500) {
            cpuPct = (cpu - lastCpu) * 100f / (wall - lastWall) / cores;
            lastCpu = cpu;
            lastWall = wall;
        }
        s.cpu = cpuPct;
        return s;
    }

    public synchronized void beginBench() {
        benching = true;
        benchFrames = 0;
        benchStart = SystemClock.elapsedRealtime();
        benchCpuStart = Process.getElapsedCpuTime();
    }

    /** Devuelve {fps medios, cpu % medio del proceso}. */
    public synchronized float[] endBench() {
        benching = false;
        long wall = Math.max(1, SystemClock.elapsedRealtime() - benchStart);
        float fps = benchFrames * 1000f / wall;
        float cpu = (Process.getElapsedCpuTime() - benchCpuStart) * 100f / wall / cores;
        return new float[] { fps, cpu };
    }
}

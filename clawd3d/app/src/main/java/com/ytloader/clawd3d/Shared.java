package com.ytloader.clawd3d;

/** Estado compartido entre los dos motores (giro, arrastre, cantidad de Clawds). */
public final class Shared {
    public volatile float rx = -12f, ry = 28f;
    public volatile boolean spin = true, dragging = false;
    public volatile int count = 1;
    private float auto = 0f;
    private long lastT = 0;

    public synchronized void tick() {
        long now = System.nanoTime();
        if (lastT != 0) {
            float dt = (now - lastT) / 1e9f;
            if (dt > 0.25f) dt = 0f;
            if (spin && !dragging) auto += dt * 25f;
        }
        lastT = now;
    }

    public synchronized float yaw() { return ry + auto; }
}

package com.ytloader.tareas;

public class Task {
    public long id;
    public String title;
    public boolean done;
    public int priority; // 0 alta, 1 media, 2 baja
    public long due;     // 0 = sin fecha

    public Task(long id, String title, int priority, long due) {
        this.id = id; this.title = title; this.priority = priority; this.due = due;
    }
}

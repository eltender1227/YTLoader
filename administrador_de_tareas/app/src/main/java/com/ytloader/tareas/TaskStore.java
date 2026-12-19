package com.ytloader.tareas;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.List;

/** Guarda las tareas como JSON en SharedPreferences. */
public class TaskStore {
    private final SharedPreferences prefs;
    public final List<Task> tasks = new ArrayList<>();

    public TaskStore(Context c) {
        prefs = c.getSharedPreferences("tareas", Context.MODE_PRIVATE);
        try {
            JSONArray a = new JSONArray(prefs.getString("lista", "[]"));
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.getJSONObject(i);
                Task t = new Task(o.getLong("id"), o.getString("title"), o.getInt("p"), o.getLong("due"));
                t.done = o.getBoolean("done");
                tasks.add(t);
            }
        } catch (Exception ignored) { }
    }

    public void save() {
        try {
            JSONArray a = new JSONArray();
            for (Task t : tasks) {
                JSONObject o = new JSONObject();
                o.put("id", t.id); o.put("title", t.title); o.put("done", t.done);
                o.put("p", t.priority); o.put("due", t.due);
                a.put(o);
            }
            prefs.edit().putString("lista", a.toString()).apply();
        } catch (Exception ignored) { }
    }
}

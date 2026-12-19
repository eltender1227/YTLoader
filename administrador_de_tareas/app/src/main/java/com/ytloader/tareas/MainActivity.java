package com.ytloader.tareas;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.TextView;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Collections;
import java.util.Date;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final int ACCENT = Color.parseColor("#4F46E5");
    private static final int[] PRIO_COLOR = {Color.parseColor("#DC2626"), Color.parseColor("#D97706"), Color.parseColor("#059669")};
    private static final String[] PRIO_NAME = {"Alta", "Media", "Baja"};

    private TaskStore store;
    private final List<Task> visible = new ArrayList<>();
    private int filter = 0; // 0 todas, 1 pendientes, 2 hechas
    private TextView subtitle, empty;
    private final Button[] filterBtns = new Button[3];
    private BaseAdapter adapter;
    private final SimpleDateFormat fmt = new SimpleDateFormat("d MMM yyyy", new Locale("es"));

    private int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density + 0.5f); }

    private GradientDrawable pill(int color, int radiusDp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(radiusDp));
        return g;
    }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        store = new TaskStore(this);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.parseColor("#F5F6FA"));

        // Cabecera
        LinearLayout head = new LinearLayout(this);
        head.setOrientation(LinearLayout.VERTICAL);
        head.setBackgroundColor(ACCENT);
        head.setPadding(dp(20), dp(36), dp(20), dp(16));
        TextView title = new TextView(this);
        title.setText("Mis tareas");
        title.setTextColor(Color.WHITE);
        title.setTextSize(26);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        subtitle = new TextView(this);
        subtitle.setTextColor(Color.parseColor("#C7D2FE"));
        subtitle.setTextSize(14);
        head.addView(title);
        head.addView(subtitle);
        root.addView(head);

        // Filtros
        LinearLayout filters = new LinearLayout(this);
        filters.setPadding(dp(12), dp(10), dp(12), dp(4));
        String[] names = {"Todas", "Pendientes", "Hechas"};
        for (int i = 0; i < 3; i++) {
            final int idx = i;
            Button f = new Button(this);
            f.setText(names[i]);
            f.setAllCaps(false);
            f.setTextSize(13);
            f.setStateListAnimator(null);
            f.setMinHeight(0); f.setMinimumHeight(0);
            f.setPadding(dp(14), dp(6), dp(14), dp(6));
            f.setOnClickListener(v -> { filter = idx; refresh(); });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, dp(36), 1f);
            lp.setMargins(dp(4), 0, dp(4), 0);
            filters.addView(f, lp);
            filterBtns[i] = f;
        }
        root.addView(filters);

        // Lista
        FrameHolder frame = new FrameHolder();
        ListView list = new ListView(this);
        list.setDivider(null);
        list.setPadding(dp(12), dp(4), dp(12), dp(88));
        list.setClipToPadding(false);
        adapter = new BaseAdapter() {
            public int getCount() { return visible.size(); }
            public Object getItem(int i) { return visible.get(i); }
            public long getItemId(int i) { return visible.get(i).id; }
            public View getView(int i, View v, ViewGroup p) { return rowFor(visible.get(i)); }
        };
        list.setAdapter(adapter);
        list.setOnItemClickListener((p, v, i, id) -> editDialog(visible.get(i)));
        list.setOnItemLongClickListener((p, v, i, id) -> { confirmDelete(visible.get(i)); return true; });

        empty = new TextView(this);
        empty.setText("No hay tareas aquí.\nToca + para añadir una.");
        empty.setGravity(Gravity.CENTER);
        empty.setTextColor(Color.parseColor("#9CA3AF"));
        empty.setTextSize(16);
        frame.add(list);
        frame.add(empty);

        // Botón flotante
        Button fab = new Button(this);
        fab.setText("+");
        fab.setTextColor(Color.WHITE);
        fab.setTextSize(28);
        fab.setBackground(pill(ACCENT, 28));
        fab.setPadding(0, 0, 0, dp(2));
        fab.setOnClickListener(v -> editDialog(null));
        android.widget.FrameLayout.LayoutParams fl = new android.widget.FrameLayout.LayoutParams(dp(56), dp(56),
                Gravity.BOTTOM | Gravity.END);
        fl.setMargins(0, 0, dp(20), dp(24));
        frame.layout.addView(fab, fl);
        root.addView(frame.layout, new LinearLayout.LayoutParams(-1, 0, 1f));

        setContentView(root);
        refresh();
    }

    /** Contenedor FrameLayout con lista y mensaje vacío superpuestos. */
    private class FrameHolder {
        final android.widget.FrameLayout layout = new android.widget.FrameLayout(MainActivity.this);
        void add(View v) { layout.addView(v, new android.widget.FrameLayout.LayoutParams(-1, -1)); }
    }

    private View rowFor(final Task t) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setBackground(pill(Color.WHITE, 12));
        row.setPadding(dp(8), dp(10), dp(14), dp(10));
        AbsListViewLP.apply(row, dp(6));

        CheckBox cb = new CheckBox(this);
        cb.setChecked(t.done);
        cb.setButtonTintList(android.content.res.ColorStateList.valueOf(ACCENT));
        cb.setOnClickListener(v -> { t.done = cb.isChecked(); store.save(); refresh(); });
        cb.setFocusable(false);
        row.addView(cb);

        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        TextView name = new TextView(this);
        name.setText(t.title);
        name.setTextSize(16);
        name.setTextColor(t.done ? Color.parseColor("#9CA3AF") : Color.parseColor("#111827"));
        if (t.done) name.setPaintFlags(name.getPaintFlags() | Paint.STRIKE_THRU_TEXT_FLAG);
        col.addView(name);

        TextView meta = new TextView(this);
        String when = t.due == 0 ? "Sin fecha" : fmt.format(new Date(t.due));
        boolean late = t.due != 0 && !t.done && t.due < startOfToday();
        meta.setText(when + (late ? "  · vencida" : ""));
        meta.setTextSize(12);
        meta.setTextColor(late ? PRIO_COLOR[0] : Color.parseColor("#6B7280"));
        col.addView(meta);
        row.addView(col, new LinearLayout.LayoutParams(0, -2, 1f));

        TextView chip = new TextView(this);
        chip.setText(PRIO_NAME[t.priority]);
        chip.setTextSize(11);
        chip.setTextColor(Color.WHITE);
        chip.setPadding(dp(10), dp(3), dp(10), dp(3));
        chip.setBackground(pill(PRIO_COLOR[t.priority], 10));
        row.addView(chip);
        return row;
    }

    /** Margen entre filas dentro de un ListView. */
    private static class AbsListViewLP {
        static void apply(View v, int margin) {
            v.setLayoutParams(new android.widget.AbsListView.LayoutParams(-1, -2));
        }
    }

    private long startOfToday() {
        Calendar c = Calendar.getInstance();
        c.set(Calendar.HOUR_OF_DAY, 0); c.set(Calendar.MINUTE, 0); c.set(Calendar.SECOND, 0); c.set(Calendar.MILLISECOND, 0);
        return c.getTimeInMillis();
    }

    private void refresh() {
        visible.clear();
        int pending = 0;
        for (Task t : store.tasks) {
            if (!t.done) pending++;
            if (filter == 0 || (filter == 1 && !t.done) || (filter == 2 && t.done)) visible.add(t);
        }
        // Pendientes primero, luego por prioridad y fecha
        Collections.sort(visible, (a, c) -> {
            if (a.done != c.done) return a.done ? 1 : -1;
            if (a.priority != c.priority) return a.priority - c.priority;
            long da = a.due == 0 ? Long.MAX_VALUE : a.due, dc = c.due == 0 ? Long.MAX_VALUE : c.due;
            return Long.compare(da, dc);
        });
        subtitle.setText(pending == 0 ? "Todo al día" : pending + (pending == 1 ? " pendiente" : " pendientes"));
        for (int i = 0; i < 3; i++) {
            boolean on = i == filter;
            filterBtns[i].setBackground(pill(on ? ACCENT : Color.parseColor("#E5E7EB"), 18));
            filterBtns[i].setTextColor(on ? Color.WHITE : Color.parseColor("#374151"));
        }
        empty.setVisibility(visible.isEmpty() ? View.VISIBLE : View.GONE);
        adapter.notifyDataSetChanged();
    }

    private void confirmDelete(final Task t) {
        new AlertDialog.Builder(this)
                .setMessage("¿Eliminar \"" + t.title + "\"?")
                .setPositiveButton("Eliminar", (d, w) -> { store.tasks.remove(t); store.save(); refresh(); })
                .setNegativeButton("Cancelar", null)
                .show();
    }

    /** Diálogo para crear (t == null) o editar una tarea. */
    private void editDialog(final Task t) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(22), dp(12), dp(22), 0);

        final EditText input = new EditText(this);
        input.setHint("¿Qué hay que hacer?");
        input.setSingleLine(true);
        if (t != null) { input.setText(t.title); input.setSelection(t.title.length()); }
        box.addView(input);

        final RadioGroup rg = new RadioGroup(this);
        rg.setOrientation(RadioGroup.HORIZONTAL);
        int cur = t == null ? 1 : t.priority;
        for (int i = 0; i < 3; i++) {
            RadioButton r = new RadioButton(this);
            r.setId(100 + i);
            r.setText(PRIO_NAME[i]);
            rg.addView(r);
            if (i == cur) r.setChecked(true);
        }
        box.addView(rg);

        final long[] due = {t == null ? 0 : t.due};
        final Button dateBtn = new Button(this);
        dateBtn.setAllCaps(false);
        dateBtn.setText(due[0] == 0 ? "Sin fecha límite" : fmt.format(new Date(due[0])));
        dateBtn.setOnClickListener(v -> {
            Calendar c = Calendar.getInstance();
            if (due[0] != 0) c.setTimeInMillis(due[0]);
            new DatePickerDialog(this, (dp, y, m, d) -> {
                Calendar n = Calendar.getInstance();
                n.set(y, m, d, 0, 0, 0); n.set(Calendar.MILLISECOND, 0);
                due[0] = n.getTimeInMillis();
                dateBtn.setText(fmt.format(new Date(due[0])));
            }, c.get(Calendar.YEAR), c.get(Calendar.MONTH), c.get(Calendar.DAY_OF_MONTH)).show();
        });
        box.addView(dateBtn);

        AlertDialog.Builder ab = new AlertDialog.Builder(this)
                .setTitle(t == null ? "Nueva tarea" : "Editar tarea")
                .setView(box)
                .setNegativeButton("Cancelar", null)
                .setPositiveButton("Guardar", (d, w) -> {
                    String s = input.getText().toString().trim();
                    if (s.isEmpty()) return;
                    int prio = rg.getCheckedRadioButtonId() - 100;
                    if (t == null) store.tasks.add(new Task(System.currentTimeMillis(), s, prio, due[0]));
                    else { t.title = s; t.priority = prio; t.due = due[0]; }
                    store.save();
                    refresh();
                });
        if (t != null && due[0] != 0) ab.setNeutralButton("Quitar fecha", (d, w) -> { t.due = 0; store.save(); refresh(); });
        ab.show();
    }

    // Limpia las tareas hechas desde el menú de filtros (pulsación larga en "Hechas").
    @Override protected void onStart() {
        super.onStart();
        filterBtns[2].setOnLongClickListener(v -> {
            new AlertDialog.Builder(this)
                    .setMessage("¿Borrar todas las tareas hechas?")
                    .setPositiveButton("Borrar", (d, w) -> {
                        Iterator<Task> it = store.tasks.iterator();
                        while (it.hasNext()) if (it.next().done) it.remove();
                        store.save(); refresh();
                    })
                    .setNegativeButton("Cancelar", null).show();
            return true;
        });
    }
}

package org.ytloader;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

/**
 * Notificación con el avance de la descarga. Es un servicio en primer plano porque, sin él, Android congela la app al
 * salir de ella y la descarga se detiene. No descarga nada: eso lo sigue haciendo Python, que llama a mostrar() y quitar().
 */
public class Descargando extends Service {
    private static final int ID = 2;
    private static final String CANAL = "avance";
    private static Descargando servicio;
    private static boolean pedido;      // ya se pidió arrancar
    private static boolean sobra;       // se pidió quitar antes de que arrancara
    private static String titulo = "", texto = "";
    private static int porcentaje = -1; // -1 = no se sabe
    private static String boton = "";
    private PowerManager.WakeLock despierto;

    public static synchronized void mostrar(Context app, String nuevoTitulo, String nuevoTexto, int nuevoPorcentaje) {
        titulo = nuevoTitulo;
        texto = nuevoTexto;
        porcentaje = nuevoPorcentaje;
        sobra = false;
        if (servicio != null) {
            manager(servicio).notify(ID, servicio.crear());
        } else if (!pedido) {
            boton = "";
            Intent i = new Intent(app, Descargando.class);
            if (Build.VERSION.SDK_INT >= 26) app.startForegroundService(i); else app.startService(i);
            pedido = true;
        }
    }

    public static synchronized void quitar() {
        sobra = true;
        if (servicio != null) servicio.terminar();
    }

    /** Botón que se tocó en la notificación («pausar», «cancelar» o nada). Se entrega una sola vez. */
    public static synchronized String tocado() {
        String b = boton;
        boton = "";
        return b;
    }

    private static NotificationManager manager(Context c) {
        return (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
    }

    private PendingIntent accion(String cual, int codigo) {
        return PendingIntent.getService(this, codigo, new Intent(this, Descargando.class).setAction(cual),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private Notification crear() {
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            // importancia baja: se ve, pero no suena con cada cambio
            manager(this).createNotificationChannel(
                    new NotificationChannel(CANAL, "Avance de las descargas", NotificationManager.IMPORTANCE_LOW));
            b = new Notification.Builder(this, CANAL);
        } else {
            b = new Notification.Builder(this);
        }
        if (Build.VERSION.SDK_INT >= 31) b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        Intent abrir = new Intent(Intent.ACTION_MAIN).setClassName(getPackageName(), "org.kivy.android.PythonActivity");
        b.setSmallIcon(android.R.drawable.stat_sys_download)
                .setContentTitle(titulo)
                .setContentText(texto)
                .setProgress(100, Math.max(porcentaje, 0), porcentaje < 0)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setShowWhen(false)
                .setCategory(Notification.CATEGORY_PROGRESS)
                .setContentIntent(PendingIntent.getActivity(this, 0, abrir,
                        PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE))
                .addAction(new Notification.Action.Builder(null, "Pausar", accion("pausar", 1)).build())
                .addAction(new Notification.Action.Builder(null, "Cancelar", accion("cancelar", 2)).build());
        return b.build();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        synchronized (Descargando.class) {
            String cual = intent == null ? null : intent.getAction();
            if (cual != null) {
                boton = cual;
                if (servicio == null) stopSelf();  // un botón de una notificación vieja
                return START_NOT_STICKY;
            }
            servicio = this;
            // Android obliga a mostrarla aunque ya no haga falta
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(ID, crear(), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
            } else {
                startForeground(ID, crear());
            }
            if (sobra) {
                terminar();
            } else if (despierto == null) {
                despierto = ((PowerManager) getSystemService(POWER_SERVICE))
                        .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "ytloader:descarga");
                despierto.acquire(6 * 60 * 60 * 1000L);
            }
        }
        return START_NOT_STICKY;
    }

    private void terminar() {
        servicio = null;
        pedido = false;
        stopForeground(true);
        stopSelf();
    }

    @Override
    public void onTaskRemoved(Intent intent) {  // se cerró la app deslizándola: Python ya no está
        synchronized (Descargando.class) {
            terminar();
        }
    }

    @Override
    public void onDestroy() {
        if (despierto != null && despierto.isHeld()) despierto.release();
        synchronized (Descargando.class) {
            if (servicio == this) {
                servicio = null;
                pedido = false;
            }
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}

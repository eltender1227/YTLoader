package com.ytloader.chistes;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import java.util.Locale;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.webkit.WebViewAssetLoader;

/** App de chistes: la interfaz y los 1000+ chistes van dentro del APK (assets), sin internet. */
public class MainActivity extends Activity {
    private WebView web;
    private static final String MOTOR_GOOGLE = "com.google.android.tts";
    private TextToSpeech tts;
    private boolean ttsListo = false;
    private String pendiente = null;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        setContentView(web);

        final WebViewAssetLoader loader = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        web.addJavascriptInterface(new Puente(), "Android");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                return loader.shouldInterceptRequest(r.getUrl());
            }
        });
        iniciarTts(MOTOR_GOOGLE);
        web.loadUrl("https://appassets.androidplatform.net/assets/index.html");
    }

    /** Arranca la voz de Google; si ese motor no está en el móvil, usa la voz predeterminada. */
    private void iniciarTts(final String motor) {
        tts = new TextToSpeech(this, status -> {
            if (status != TextToSpeech.SUCCESS) {
                if (motor != null) { iniciarTts(null); return; }
                avisar("finHabla(false)");
                return;
            }
            Locale es = new Locale("es", "MX");
            int r = tts.setLanguage(es);
            if (r == TextToSpeech.LANG_MISSING_DATA || r == TextToSpeech.LANG_NOT_SUPPORTED) {
                es = new Locale("es");
                tts.setLanguage(es);
            }
            elegirVoz();
            tts.setPitch(1.0f);
            tts.setSpeechRate(0.95f);
            tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                @Override public void onStart(String id) { }
                @Override public void onDone(String id) { if ("fin".equals(id)) avisar("finHabla(true)"); }
                @Override public void onError(String id) { avisar("finHabla(false)"); }
            });
            ttsListo = true;
            if (pendiente != null) { String t = pendiente; pendiente = null; hablarYa(t); }
        }, motor);
    }

    /** Entre las voces en español del motor, elige la de mayor calidad que funcione sin internet. */
    private static boolean esLatino(String pais) {
        return pais != null && !pais.isEmpty() && !"ES".equals(pais);
    }

    private void elegirVoz() {
        try {
            Voice mejor = null;
            for (Voice v : tts.getVoices()) {
                if (!"es".equals(v.getLocale().getLanguage()) || v.getFeatures().contains("notInstalled")) continue;
                if (v.isNetworkConnectionRequired()) continue;
                boolean espana = esLatino(v.getLocale().getCountry());
                if (mejor == null || (espana && !esLatino(mejor.getLocale().getCountry()))
                        || (espana == esLatino(mejor.getLocale().getCountry()) && v.getQuality() > mejor.getQuality())) mejor = v;
            }
            if (mejor != null) tts.setVoice(mejor);
        } catch (Exception ignorada) { }
    }

    private void avisar(final String js) {
        runOnUiThread(() -> web.evaluateJavascript("try{" + js + "}catch(e){}", null));
    }

    /** Dice las partes del chiste (separadas por salto de línea) con una pausa antes de la respuesta. */
    private void hablarYa(String texto) {
        String[] partes = texto.split("\n");
        tts.stop();
        for (int i = 0; i < partes.length; i++) {
            if (i > 0) tts.playSilentUtterance(i == partes.length - 1 ? 700 : 450, TextToSpeech.QUEUE_ADD, "p" + i);
            boolean ultima = i == partes.length - 1;
            tts.speak(partes[i], TextToSpeech.QUEUE_ADD, null, ultima ? "fin" : "t" + i);
        }
    }

    @Override
    protected void onDestroy() {
        if (tts != null) { tts.stop(); tts.shutdown(); }
        super.onDestroy();
    }

    @Override
    protected void onPause() {
        if (tts != null) tts.stop();
        super.onPause();
    }

    /** Lo que la página puede pedirle al sistema: compartir y narrar un chiste. */
    private class Puente {
        @JavascriptInterface
        public void hablar(final String texto) {
            runOnUiThread(() -> {
                if (!ttsListo) { pendiente = texto; return; }
                hablarYa(texto);
            });
        }

        @JavascriptInterface
        public void parar() {
            runOnUiThread(() -> { pendiente = null; if (tts != null) tts.stop(); });
        }

        @JavascriptInterface
        public void compartir(String texto) {
            Intent i = new Intent(Intent.ACTION_SEND);
            i.setType("text/plain");
            i.putExtra(Intent.EXTRA_TEXT, texto);
            startActivity(Intent.createChooser(i, "Compartir chiste"));
        }
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack(); else finish();
    }
}

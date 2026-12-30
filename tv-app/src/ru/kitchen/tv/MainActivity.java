package ru.kitchen.tv;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import org.json.JSONObject;

/** Кухонный экран на телевизоре: сайт дашборда во весь экран плюс tv.js — управление пультом. */
public class MainActivity extends Activity {
    static final String HOST = "rinanight11666-cmd.github.io", PATH = "/kitchen/";
    static final int CSS_WIDTH = 1280;              // ширина страницы в её собственных точках
    static final long RELOAD_AFTER = 3 * 3600000L;  // после долгого перерыва берём свежую версию сайта

    private WebView web;
    private TextView message;
    private final Handler handler = new Handler();
    private boolean failed, useCache;
    private long loadedAt;
    private final Runnable retry = new Runnable() { @Override public void run() { load(); } };

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.rgb(7, 6, 15));
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(7, 6, 15));
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        message = new TextView(this);
        message.setTextColor(Color.rgb(95, 243, 255));
        message.setTextSize(24);
        message.setGravity(Gravity.CENTER);
        message.setBackgroundColor(Color.rgb(7, 6, 15));
        root.addView(message, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setTextZoom(100);
        s.setUseWideViewPort(false);
        web.setInitialScale(Math.round(getResources().getDisplayMetrics().widthPixels * 100f / CSS_WIDTH));
        web.setVerticalScrollBarEnabled(false);
        web.setHorizontalScrollBarEnabled(false);
        web.addJavascriptInterface(new Bridge(), "KitchenTV");
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            // без @Override: метод появился в API 24, а собираем по заголовкам API 23
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                return !("https".equals(u.getScheme()) && HOST.equals(u.getHost())
                        && u.getPath() != null && u.getPath().startsWith(PATH)); // чужие страницы не открываем
            }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) { fail(String.valueOf(e.getDescription())); }
            }
            @Override public void onPageFinished(WebView v, String url) {
                if (failed) { return; }
                loadedAt = System.currentTimeMillis();
                v.evaluateJavascript(asset("tv.js"), new ValueCallback<String>() {
                    @Override public void onReceiveValue(String r) {
                        message.setVisibility(View.GONE);
                        web.requestFocus();
                        applyPending();
                    }
                });
            }
        });
        load();
    }

    private void load() {
        handler.removeCallbacks(retry);
        failed = false;
        if (message.getVisibility() == View.VISIBLE && message.length() == 0) { message.setText("Включаю кухонный экран…"); }
        web.getSettings().setCacheMode(useCache ? WebSettings.LOAD_CACHE_ELSE_NETWORK : WebSettings.LOAD_DEFAULT);
        web.loadUrl("https://" + HOST + PATH);
    }

    private void fail(String why) {
        failed = true;
        useCache = !useCache;   // через раз пробуем сохранённую копию, чтобы панель открылась и без интернета
        message.setText("Нет связи с кухонным экраном.\nПробую ещё раз…\n\n" + why);
        message.setVisibility(View.VISIBLE);
        handler.removeCallbacks(retry);
        handler.postDelayed(retry, useCache ? 500 : 10000);
    }

    private String asset(String name) {
        try (InputStream in = getAssets().open(name)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] b = new byte[8192];
            int n;
            while ((n = in.read(b)) > 0) { out.write(b, 0, n); }
            return out.toString("UTF-8");
        } catch (Exception e) { return ""; }
    }

    /** Ключи, присланные с компьютера, кладём в память страницы и стираем у себя. */
    private void applyPending() {
        final SharedPreferences p = getSharedPreferences(SetupReceiver.PREFS, 0);
        if (p.getAll().isEmpty()) { return; }
        web.evaluateJavascript("window.ktSetup ? ktSetup(" + new JSONObject(p.getAll()) + ") : false", new ValueCallback<String>() {
            @Override public void onReceiveValue(String r) {
                if ("true".equals(r)) { p.edit().clear().commit(); load(); }
            }
        });
    }

    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int k = e.getKeyCode();
        if (k == KeyEvent.KEYCODE_DPAD_CENTER || k == KeyEvent.KEYCODE_NUMPAD_ENTER) {
            return super.dispatchKeyEvent(new KeyEvent(e.getDownTime(), e.getEventTime(), e.getAction(),
                    KeyEvent.KEYCODE_ENTER, e.getRepeatCount()));
        }
        if (k == KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE || k == KeyEvent.KEYCODE_MEDIA_PLAY || k == KeyEvent.KEYCODE_MEDIA_PAUSE) {
            if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) {
                web.evaluateJavascript("window.plToggle && plToggle()", null);
            }
            return true;
        }
        return super.dispatchKeyEvent(e);
    }

    @Override public void onBackPressed() {
        web.evaluateJavascript("window.ktBack ? ktBack() : false", new ValueCallback<String>() {
            @Override public void onReceiveValue(String r) { if (!"true".equals(r)) { finish(); } }
        });
    }

    @Override protected void onResume() {
        super.onResume();
        web.onResume();
        web.resumeTimers();
        if (loadedAt > 0) {
            web.evaluateJavascript("window.ktResume && ktResume()", null);
            if (System.currentTimeMillis() - loadedAt > RELOAD_AFTER) { load(); } else { applyPending(); }
        }
    }

    @Override protected void onPause() {
        web.evaluateJavascript("window.ktPause && ktPause()", null);
        web.onPause();
        web.pauseTimers();
        super.onPause();
    }

    @Override protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        web.resumeTimers();
        web.destroy();
        super.onDestroy();
    }

    private class Bridge {
        /** Касание точки страницы (доли ширины и высоты): поле получает фокус и открывается клавиатура. */
        @JavascriptInterface public void tap(final float fx, final float fy) {
            handler.post(new Runnable() { @Override public void run() {
                web.requestFocus();
                float x = fx * web.getWidth(), y = fy * web.getHeight();
                final long t = SystemClock.uptimeMillis();
                touch(MotionEvent.ACTION_DOWN, t, t, x, y);
                touch(MotionEvent.ACTION_UP, t, t + 50, x, y);
            } });
            // запасной путь: к этому времени поле уже точно в фокусе
            handler.postDelayed(new Runnable() { @Override public void run() {
                ((InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE)).showSoftInput(web, 0);
            } }, 500);
        }

        private void touch(int action, long down, long at, float x, float y) {
            MotionEvent e = MotionEvent.obtain(down, at, action, x, y, 0);
            e.setSource(InputDevice.SOURCE_TOUCHSCREEN);
            web.dispatchTouchEvent(e);
            e.recycle();
        }
    }
}

package com.vassay.deskpanel;

import android.app.Activity;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.net.URLEncoder;

/**
 * Desk Panel: a full-screen button grid for your PC.
 * The buttons themselves come from the Desk Panel program running on the PC,
 * so you change buttons on the PC without rebuilding this app.
 */
public class MainActivity extends Activity {

    private static final int PORT = 8790;
    private static final int BG = Color.parseColor("#0E0F12");
    private static final int FG = Color.parseColor("#E8EAED");
    private static final int ACCENT = Color.parseColor("#3DDC84");

    private SharedPreferences prefs;
    private WebView web;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private Runnable retryTask;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        prefs = getSharedPreferences("deskpanel", MODE_PRIVATE);

        if (prefs.getString("host", "").isEmpty()) {
            showSetup();
        } else {
            showPanel();
        }
    }

    // ---------- Panel (the button grid) ----------

    private void showPanel() {
        cancelRetry();
        if (web == null) {
            web = new WebView(this);
            web.setBackgroundColor(BG);
            WebSettings s = web.getSettings();
            s.setJavaScriptEnabled(true);
            s.setDomStorageEnabled(true);
            s.setCacheMode(WebSettings.LOAD_NO_CACHE);
            web.addJavascriptInterface(new Bridge(), "DeskPanelApp");
            web.setWebViewClient(new WebViewClient() {
                @Override
                public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                    if (request.isForMainFrame()) {
                        showError();
                    }
                }

                @SuppressWarnings("deprecation")
                @Override
                public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
                    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.M) {
                        showError();
                    }
                }
            });
        }
        if (web.getParent() != null) {
            ((ViewGroup) web.getParent()).removeView(web);
        }
        setContentView(web);
        hideSystemBars();
        web.loadUrl(panelUrl());
    }

    private String panelUrl() {
        String host = prefs.getString("host", "").trim();
        String pin = prefs.getString("pin", "");
        try {
            pin = URLEncoder.encode(pin, "UTF-8");
        } catch (Exception ignored) {
        }
        return "http://" + host + ":" + PORT + "/?pin=" + pin + "&app=1";
    }

    /** Lets the web page's gear button open the settings screen. */
    private class Bridge {
        @JavascriptInterface
        public void openSettings() {
            runOnUiThread(MainActivity.this::showSetup);
        }
    }

    // ---------- Can't reach the PC ----------

    private void showError() {
        runOnUiThread(() -> {
            LinearLayout box = column();
            box.addView(text("Can't reach your PC", 26, true));
            box.addView(text("Make sure the Desk Panel program is running on the PC and both are on the same Wi-Fi.\n\nTrying again every 5 seconds...", 16, false));
            box.addView(button("Try again now", v -> showPanel()));
            box.addView(button("Settings", v -> showSetup()));
            setContentView(box);
            hideSystemBars();
            scheduleRetry();
        });
    }

    private void scheduleRetry() {
        cancelRetry();
        retryTask = this::showPanel;
        handler.postDelayed(retryTask, 5000);
    }

    private void cancelRetry() {
        if (retryTask != null) {
            handler.removeCallbacks(retryTask);
            retryTask = null;
        }
    }

    // ---------- Setup (PC address + PIN) ----------

    private void showSetup() {
        cancelRetry();
        LinearLayout box = column();
        box.addView(text("Desk Panel setup", 26, true));
        box.addView(text("Type the address and PIN shown in the Desk Panel window on your PC.", 16, false));

        EditText host = input("PC address, e.g. 192.168.1.20", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        host.setText(prefs.getString("host", ""));
        box.addView(host);

        EditText pin = input("PIN", InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_VARIATION_PASSWORD);
        pin.setText(prefs.getString("pin", ""));
        box.addView(pin);

        box.addView(button("Save and connect", v -> {
            String h = host.getText().toString().trim();
            if (h.startsWith("http://")) h = h.substring(7);
            int colon = h.indexOf(':');
            if (colon >= 0) h = h.substring(0, colon);
            if (h.endsWith("/")) h = h.substring(0, h.length() - 1);
            if (h.isEmpty()) {
                host.setError("Enter the PC address");
                return;
            }
            prefs.edit().putString("host", h).putString("pin", pin.getText().toString().trim()).apply();
            showPanel();
        }));
        setContentView(box);
    }

    // ---------- Small UI helpers ----------

    private LinearLayout column() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER_HORIZONTAL);
        box.setBackgroundColor(BG);
        int p = dp(28);
        box.setPadding(p, dp(48), p, p);
        return box;
    }

    private TextView text(String s, int sp, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(FG);
        t.setTextSize(sp);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setPadding(0, 0, 0, dp(16));
        return t;
    }

    private EditText input(String hint, int type) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setHintTextColor(Color.GRAY);
        e.setTextColor(FG);
        e.setInputType(type);
        e.setSingleLine(true);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = dp(12);
        e.setLayoutParams(lp);
        return e;
    }

    private Button button(String label, View.OnClickListener onClick) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextColor(BG);
        b.setBackgroundColor(ACCENT);
        b.setOnClickListener(onClick);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(52));
        lp.topMargin = dp(12);
        b.setLayoutParams(lp);
        return b;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    // ---------- Full screen ----------

    @SuppressWarnings("deprecation")
    private void hideSystemBars() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemBars();
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        // Back opens settings instead of closing the panel by accident.
        showSetup();
    }

    @Override
    protected void onDestroy() {
        cancelRetry();
        super.onDestroy();
    }
}

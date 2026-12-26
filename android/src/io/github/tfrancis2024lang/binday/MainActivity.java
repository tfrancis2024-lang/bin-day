package io.github.tfrancis2024lang.binday;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.Locale;
import org.json.JSONObject;

/** Shows the bin page for this phone's home, and helps add the widget. */
public class MainActivity extends Activity {
    private WebView web;
    private Button addWidget;
    private boolean connecting;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (Store.home(this) == null) showSetup("", ""); else showBins();
        open(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        open(intent);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (Store.home(this) != null) {
            BinWidget.showAll(this);
            if (BinWidget.ids(this).length > 0) RefreshJob.keepGoing(this);
        }
        updateButton();
    }

    @Override
    protected void onDestroy() {
        if (web != null) web.destroy();
        super.onDestroy();
    }

    /** Handles binday://home/NAME, used by the Connect button on the setup page. */
    private void open(Intent intent) {
        Uri link = intent == null ? null : intent.getData();
        if (link == null || !"binday".equals(link.getScheme())) return;
        intent.setData(null);
        String name = link.getLastPathSegment();
        if (!Store.validName(name) || name.equals(Store.home(this))) return;
        // Ask first when this phone already has a home, as any web page can open such a link.
        if (Store.home(this) == null) {
            connect(name);
        } else {
            new android.app.AlertDialog.Builder(this).setTitle("Change home?")
                    .setMessage("Show bins for \"" + name + "\" on this phone instead?")
                    .setPositiveButton("Change", (d, w) -> connect(name)).setNegativeButton("Cancel", null).show();
        }
    }

    private void connect(String name) {
        if (connecting) return;
        connecting = true;
        showSetup(name, "Finding your bins…");
        new Thread(() -> {
            JSONObject data = null;
            String problem = "Can’t connect. Check your internet and try again.";
            try {
                data = Store.download(name);
            } catch (java.io.FileNotFoundException e) {
                problem = "That name wasn’t found. Check it and try again.";
            } catch (Exception ignored) {
                // Keep the internet message.
            }
            final JSONObject found = data;
            final String message = problem;
            runOnUiThread(() -> {
                connecting = false;
                if (isDestroyed()) return;
                if (found == null) {
                    showSetup(name, message);
                    return;
                }
                Store.save(this, name, found);
                BinWidget.showAll(this);
                showBins();
            });
        }).start();
    }

    private int dp(int n) {
        return Math.round(n * getResources().getDisplayMetrics().density);
    }

    private TextView text(String words, int size, boolean bold) {
        TextView view = new TextView(this);
        view.setText(words);
        view.setTextSize(size);
        view.setTextColor(0xff14233f);
        if (bold) view.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
        return view;
    }

    private Button button(String words) {
        Button view = new Button(this);
        view.setText(words);
        view.setAllCaps(false);
        view.setTextSize(20);
        view.setTextColor(0xffffffff);
        view.setBackgroundResource(R.drawable.button);
        view.setMinHeight(dp(60));
        return view;
    }

    private LinearLayout.LayoutParams row(int top) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.topMargin = dp(top);
        return p;
    }

    private void showSetup(String name, String message) {
        dropWeb();
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(28), dp(36), dp(28), dp(28));
        page.addView(text("Set up Bin Day", 32, true));
        page.addView(text("Type the short name for your home. It’s the last part of the link you were sent.", 20, false), row(12));
        EditText box = new EditText(this);
        box.setTextSize(24);
        box.setText(name);
        box.setHint("Short name");
        box.setSingleLine(true);
        box.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        box.setImeOptions(EditorInfo.IME_ACTION_GO);
        page.addView(box, row(20));
        TextView note = text(message, 18, false);
        note.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        page.addView(note, row(8));
        Button go = button("Show my bins");
        page.addView(go, row(16));
        Runnable start = () -> {
            String typed = box.getText().toString().trim().toLowerCase(Locale.ENGLISH);
            if (Store.validName(typed)) connect(typed);
            else note.setText("Use only letters, numbers and dashes.");
        };
        go.setOnClickListener(v -> start.run());
        box.setOnEditorActionListener((v, action, event) -> { start.run(); return true; });
        ScrollView scroll = new ScrollView(this);
        scroll.addView(page);
        setContentView(scroll);
    }

    private void dropWeb() {
        if (web != null) web.destroy();
        web = null;
        addWidget = null;
    }

    private void showBins() {
        dropWeb();
        String url = Store.url(Store.home(this));
        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setUserAgentString(settings.getUserAgentString() + " BinDayApp");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri to = request.getUrl();
                if (to.toString().startsWith(url)) return false;
                if ("https".equals(to.getScheme())) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, to));
                    } catch (Exception ignored) {
                        // No browser on this phone.
                    }
                }
                return true;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) {
                    view.loadDataWithBaseURL(null, "<meta name=viewport content='width=device-width'><body style='font:22px/30px sans-serif;padding:28px;color:#14233f'>"
                            + "<h1>No internet</h1><p>Close Bin Day and open it again when you’re connected. The widget still shows your saved dates.</p>",
                            "text/html", "utf-8", null);
                }
            }
        });
        web.loadUrl(url);
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setGravity(Gravity.CENTER_HORIZONTAL);
        page.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));
        addWidget = button("Add to my Home Screen");
        LinearLayout.LayoutParams p = row(12);
        p.setMargins(dp(20), dp(12), dp(20), dp(16));
        page.addView(addWidget, p);
        addWidget.setOnClickListener(v -> AppWidgetManager.getInstance(this)
                .requestPinAppWidget(new ComponentName(this, BinWidget.class), null, null));
        setContentView(page);
        updateButton();
    }

    /** Offer the widget only while there isn't one, and only if this phone can add it for them. */
    private void updateButton() {
        if (addWidget == null) return;
        boolean offer = BinWidget.ids(this).length == 0 && AppWidgetManager.getInstance(this).isRequestPinAppWidgetSupported();
        addWidget.setVisibility(offer ? View.VISIBLE : View.GONE);
    }

    @Override
    public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) updateButton();
    }
}

package com.piyak.memo;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.content.pm.PackageManager;
import android.provider.Settings;
import android.view.View;
import android.view.Window;
import android.view.inputmethod.InputMethodManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/** 쪽지 앱 — 웹앱(assets/web)을 그대로 띄우고, 위젯과는 PiyakAndroid 다리로 쪽지를 주고받는다. */
public class MainActivity extends Activity {
    static final int REQ_FILE = 1, REQ_SAVE = 2;
    static final String ACTION_SETTINGS = "com.piyak.memo.SETTINGS";   // 설정 창을 바로 열기
    WebView web;
    ValueCallback<Uri[]> fileCb;
    String pendingSaveText;
    boolean loaded;
    Intent pendingIntent;
    static volatile MainActivity self;                          // InstallReceiver 가 설치 화면을 띄울 때
    volatile Updater.Apk newApk;                                // 올라가 있는 새 판(앱 안에서 받아 설치)
    volatile boolean checking, installing;
    volatile long lastCheck, installAt;
    static final long CHECK_EVERY = 10 * 60 * 1000L;            // 앱을 열 때 확인하되 10분에 한 번까지

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        self = this;
        Window w = getWindow();
        int bg = Color.parseColor("#fff8e7");
        w.setStatusBarColor(bg);
        w.setNavigationBarColor(bg);
        w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);

        web = new WebView(this);
        web.setBackgroundColor(bg);
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setTextZoom(100);
        web.addJavascriptInterface(new Bridge(), "PiyakAndroid");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView v, String url) {
                loaded = true;
                handle(pendingIntent);
                pendingIntent = null;
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return !"file".equals(r.getUrl().getScheme());       // 앱 밖 주소로는 가지 않음
            }
        });
        web.setWebChromeClient(new WebChromeClient() {           // alert·confirm 창, .txt·백업 파일 고르기
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (fileCb != null) fileCb.onReceiveValue(null);
                fileCb = cb;
                Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("*/*");
                try {
                    startActivityForResult(i, REQ_FILE);
                } catch (Exception e) {
                    fileCb = null;
                    return false;
                }
                return true;
            }
        });
        pendingIntent = getIntent();
        Reminders.sync(this);
        web.loadUrl("file:///android_asset/web/index.html");
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        setIntent(i);
        if (loaded) handle(i); else pendingIntent = i;
    }

    /** 위젯에서 왔으면: 그 쪽지 열기 · 새 쪽지 */
    void handle(Intent i) {
        if (i == null || i.getAction() == null) return;
        String act = i.getAction();
        if (Widget.ACTION_OPEN.equals(act)) {
            js("window.__piyak && __piyak.openById(" + JSONObject.quote(String.valueOf(i.getStringExtra("noteId"))) + ")");
        } else if (ShareActivity.ACTION_SHARE.equals(act)) {          // 다른 앱에서 공유(병아리가 꺼져 있을 때)
            js("window.__piyak && __piyak.newFromShare && __piyak.newFromShare()");
        } else if (ACTION_SETTINGS.equals(act)) {                     // 병아리 빠른 메뉴의 「설정 전체 보기」
            js("window.__piyak && __piyak.openSettings && __piyak.openSettings()");
        } else if (Widget.ACTION_NEW.equals(act)) {
            js("window.__piyak && __piyak.newFromWidget(" + i.getIntExtra("widgetId", 0) + ")");
            web.postDelayed(() -> {                                   // 키보드 바로 올리기
                web.requestFocus();
                InputMethodManager imm = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
                if (imm != null) imm.showSoftInput(web, InputMethodManager.SHOW_IMPLICIT);
            }, 450);
        }
        i.setAction(null);                                            // 화면을 돌려도 다시 하지 않게
    }

    void js(String code) {
        web.evaluateJavascript(code, null);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack(); else super.onBackPressed();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (BirdService.self != null) BirdService.self.closeFloat();   // 앱 화면과 떠 있는 메모장을 동시에 고치지 않게
        if (loaded) js("window.__piyak && __piyak.refreshHome && __piyak.refreshHome()");   // 허용 화면에서 돌아오면 설정 글귀도 새로
        continueHomeBird();                                          // 허용 화면에서 돌아오면 이어서
        checkUpdate(false);
    }

    @Override
    protected void onDestroy() {
        if (self == this) self = null;
        super.onDestroy();
    }

    /* ── 앱 안 「업데이트」(2.5~): GitHub 공개 저장소 piyak-memo-release 의 새 apk 를 받아 설치 ── */

    int versionCode() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionCode;
        } catch (Exception e) {
            return 0;
        }
    }

    /** 알림 줄에 쓸 정보 {name, size, required, msg} */
    String updateInfo(String msg) {
        JSONObject j = new JSONObject();
        try {
            Updater.Apk a = newApk;
            if (a != null) {
                j.put("name", a.name);
                j.put("size", a.size);
                j.put("required", a.min > versionCode());
            }
            if (msg != null) j.put("msg", msg);
        } catch (Exception ignored) {
        }
        return j.toString();
    }

    void tellUpdate(String state, String msg) {
        String code = "window.__piyak && __piyak.update && __piyak.update(" + JSONObject.quote(state) + "," + updateInfo(msg) + ")";
        runOnUiThread(() -> { if (loaded) js(code); });
    }

    /** 새 판이 있는지 확인 → 있으면 화면에 「새 버전이 나왔어요 [업데이트]」. asked = 설정의 「업데이트 확인」(결과를 늘 알려 줌) */
    void checkUpdate(boolean asked) {
        long now = System.currentTimeMillis();
        if (checking || (!asked && now - lastCheck < CHECK_EVERY)) return;
        checking = true;
        lastCheck = now;
        final int mine = versionCode();
        Thread t = new Thread(() -> {
            String state;
            try {
                newApk = Updater.latest(mine);
                state = newApk != null ? "install" : "none";
            } catch (Exception e) {
                state = newApk != null ? "install" : "fail";
            } finally {
                checking = false;
            }
            if (installing && state.equals("install")) return;             // 설치 중엔 알림 줄을 그대로
            if (asked || state.equals("install")) tellUpdate(state, null);
        }, "piyak-update");
        t.setDaemon(true);
        t.start();
    }

    /** InstallReceiver → 화면 알림 줄 */
    void installResult(String state, String why) {
        installing = false;
        tellUpdate(state, why);
    }

    /** 「업데이트」: 받기 → 크기·지문 확인 → 안드로이드 설치(PackageInstaller) → 확인 화면은 InstallReceiver 가 띄움 */
    void installApk() {
        Updater.Apk a = newApk;
        if (a == null || (installing && System.currentTimeMillis() - installAt < 60 * 1000L)) return;   // 결과가 안 오면 1분 뒤 다시
        installAt = System.currentTimeMillis();
        if (!getPackageManager().canRequestPackageInstalls()) {
            tellUpdate("perm", null);
            try {
                startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName())));
            } catch (Exception ignored) {
            }
            return;
        }
        installing = true;
        tellUpdate("downloading", null);
        Thread t = new Thread(() -> {
            PackageInstaller.Session s = null;
            try {
                byte[] apk = Updater.download(a);
                js2("window.__piyak && __piyak.persist && __piyak.persist()");   // 바뀌기 전에 쓰던 쪽지 저장
                PackageInstaller pi = getPackageManager().getPackageInstaller();
                PackageInstaller.SessionParams sp = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                sp.setAppPackageName(getPackageName());
                sp.setSize(apk.length);
                if (Build.VERSION.SDK_INT >= 31) sp.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
                int id = pi.createSession(sp);
                s = pi.openSession(id);
                OutputStream o = s.openWrite("base.apk", 0, apk.length);
                o.write(apk);
                s.fsync(o);
                o.close();
                Intent done = new Intent(this, InstallReceiver.class);
                PendingIntent pend = PendingIntent.getBroadcast(this, id, done,
                        PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0));
                s.commit(pend.getIntentSender());
                s.close();
                tellUpdate("installing", null);
            } catch (Exception e) {
                if (s != null) s.abandon();
                installResult("installFail", e.getMessage() == null ? e.toString() : e.getMessage());
            }
        }, "piyak-apk");
        t.setDaemon(true);
        t.start();
    }

    void js2(String code) {
        runOnUiThread(() -> { if (loaded) js(code); });
    }

    /** 홈 화면 병아리: ① 다른 앱 위에 표시 → ② 사용 정보 접근(한 번만 물음) → ③ 알림 → 띄우기 */
    void continueHomeBird() {
        if (!Store.prefs(this).getBoolean("homeBird", false)) return;
        if (!BirdService.canOverlay(this)) return;
        if (!BirdService.canUsage(this) && !Store.prefs(this).getBoolean("askedUsage", false)) {
            Store.prefs(this).edit().putBoolean("askedUsage", true).apply();
            try {
                startActivity(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS, Uri.parse("package:" + getPackageName())));
            } catch (Exception e) {
                try {
                    startActivity(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS));
                } catch (Exception ignored) {
                }
            }
            return;
        }
        if (Build.VERSION.SDK_INT >= 33 && !Store.prefs(this).getBoolean("askedNoti", false)
                && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
            Store.prefs(this).edit().putBoolean("askedNoti", true).apply();
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 9);
        }
        if (!BirdService.running) BirdService.start(this);
        if (loaded) js("window.__piyak && __piyak.refreshHome && __piyak.refreshHome()");
    }

    @Override
    protected void onPause() {
        super.onPause();
        js("window.__piyak && __piyak.persist()");                    // 나갈 때 저장 + 위젯 새로 그림
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (req == REQ_FILE) {
            if (fileCb != null) {
                Uri u = (res == RESULT_OK && data != null) ? data.getData() : null;
                fileCb.onReceiveValue(u != null ? new Uri[]{u} : null);
                fileCb = null;
            }
        } else if (req == REQ_SAVE) {
            if (res == RESULT_OK && data != null && data.getData() != null && pendingSaveText != null) {
                try (OutputStream o = getContentResolver().openOutputStream(data.getData())) {
                    o.write(pendingSaveText.getBytes(StandardCharsets.UTF_8));
                    js("window.__piyak && __piyak.toast('파일로 저장했어요')");
                } catch (Exception e) {
                    js("window.__piyak && __piyak.toast('파일을 저장하지 못했어요')");
                }
            }
            pendingSaveText = null;
        }
    }

    /** 웹앱 → 앱 다리 */
    class Bridge {
        @JavascriptInterface
        public void saveDb(String json) {
            Store.saveDb(MainActivity.this, json);
            Widget.updateAll(MainActivity.this);
            Reminders.sync(MainActivity.this);
        }

        @JavascriptInterface
        public void saveFile(String name, String text, String mime) {
            runOnUiThread(() -> {
                pendingSaveText = text;
                Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType(mime == null || mime.isEmpty() ? "text/plain" : mime);
                i.putExtra(Intent.EXTRA_TITLE, name);
                try {
                    startActivityForResult(i, REQ_SAVE);
                } catch (Exception e) {
                    js("window.__piyak && __piyak.toast('파일을 저장할 수 없어요')");
                }
            });
        }

        @JavascriptInterface
        public String appVersion() {
            try {
                return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            } catch (Exception e) {
                return "";
            }
        }

        /** 위치 고정: 앱 쪽 저장소가 기준(병아리를 꾹 눌러 뜨는 빠른 메뉴와 같은 값) */
        @JavascriptInterface
        public boolean stillOn() {
            return BirdService.stillPref(MainActivity.this);
        }

        @JavascriptInterface
        public void setStill(boolean on) {
            Store.prefs(MainActivity.this).edit().putBoolean("still", on).apply();
        }

        /** 「다른 앱 위에서도 보이기」를 끄면 지금 화면이 홈 화면인지 알아야 함 → 사용 정보 접근 허용이 필요 */
        @JavascriptInterface
        public boolean canUsage() {
            return BirdService.canUsage(MainActivity.this);
        }

        @JavascriptInterface
        public void askUsage() {
            runOnUiThread(() -> {
                try {
                    startActivity(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS, Uri.parse("package:" + getPackageName())));
                } catch (Exception e) {
                    try {
                        startActivity(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS));
                    } catch (Exception ignored) {
                        js("window.__piyak && __piyak.toast('설정 화면을 열 수 없어요')");
                    }
                }
            });
        }

        @JavascriptInterface
        public boolean homeBirdOn() {
            return Store.prefs(MainActivity.this).getBoolean("homeBird", false) && BirdService.canOverlay(MainActivity.this);
        }

        @JavascriptInterface
        public void setHomeBird(boolean on) {
            runOnUiThread(() -> {
                Store.prefs(MainActivity.this).edit().putBoolean("homeBird", on).apply();
                if (!on) {
                    BirdService.stop(MainActivity.this);
                    return;
                }
                if (!BirdService.canOverlay(MainActivity.this)) {
                    try {
                        startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                                Uri.parse("package:" + getPackageName())));
                    } catch (Exception e) {
                        js("window.__piyak && __piyak.toast('설정 화면을 열 수 없어요')");
                    }
                    return;
                }
                continueHomeBird();
            });
        }

        /** 화면이 뜰 때 물어봄: install(새 판이 있음) · installing · "" */
        @JavascriptInterface
        public String updateState() {
            return newApk == null ? "" : installing ? "installing" : "install";
        }

        @JavascriptInterface
        public String updateInfo() {
            return MainActivity.this.updateInfo(null);
        }

        /** 「업데이트」 → 받아서 설치 */
        @JavascriptInterface
        public void installApk() {
            runOnUiThread(MainActivity.this::installApk);
        }

        /** 설정의 「업데이트 확인」 → 결과는 __piyak.update(상태) 로 */
        @JavascriptInterface
        public void checkUpdate() {
            runOnUiThread(() -> MainActivity.this.checkUpdate(true));
        }

        @JavascriptInterface
        public String takeShare() {
            return ShareActivity.take(MainActivity.this);
        }

        /** ⏰ 알림을 맞출 때: 알림 허용이 없으면 물어봄 */
        @JavascriptInterface
        public void askNoti() {
            runOnUiThread(() -> {
                if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS")
                        != PackageManager.PERMISSION_GRANTED)
                    requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 10);
            });
        }

        @JavascriptInterface
        public void bindWidget(int widgetId, String noteId) {
            Store.bind(MainActivity.this, widgetId, noteId);
            Widget.updateAll(MainActivity.this);
        }
    }
}

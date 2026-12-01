package com.piyak.memo;

import android.app.AppOpsManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.app.usage.UsageEvents;
import android.app.usage.UsageStatsManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ResolveInfo;
import android.content.pm.ServiceInfo;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Process;
import android.provider.Settings;
import android.util.DisplayMetrics;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;
import android.view.KeyEvent;
import android.view.ViewConfiguration;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.app.AlertDialog;
import android.graphics.Color;
import android.net.Uri;
import android.webkit.JavascriptInterface;
import android.webkit.JsResult;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.util.TypedValue;
import android.view.ContextThemeWrapper;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.Calendar;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.Random;

/**
 * 홈 화면 병아리 — 다른 앱 위에 뜨는 작은 창으로 걷고·날고·휘파람 분다.
 * 「다른 앱 위에서도」를 끄면 홈 화면(런처)이 맨 앞일 때만 보인다(사용 정보 접근 허용이 있을 때).
 * 누르면 떠 있는 메모장(다른 앱 위의 작은 창, 병아리가 그 위에 앉음) · 두 번 누르면 새 쪽지로 · 끌면 옮기기.
 */
public class BirdService extends Service {
    static final String CHANNEL = "bird";
    static final int NOTI_ID = 7;
    static final int TICK = 50;
    static volatile boolean running;
    static BirdService self;

    // 떠 있는 메모장
    FloatBox floatBox;
    WebView floatWeb;
    WindowManager.LayoutParams fp;
    boolean floatOpen;
    boolean everywhere = true;
    boolean still;                     // 설정 「위치 고정」(옛 이름 가만히 있기): 아무 모션 없이 그 자리에 있음(끌어서 옮기기는 됨)
    float homeX, homeY;                // 위치 고정이 아닐 때: 메모장을 열기 전 자리(닫으면 거기로 돌아감)
    boolean hasHome;
    float floor = -1;                  // 위치 고정이 아닐 때 서서 노는 높이(바닥까지 내려가지 않고, 날다가 내려앉은 높이에서 걷고 놂)
    float restX, restY;                // 가만히 있기: 사용자가 놓아 둔 자리(저장해 두고, 서비스가 다시 시작돼도 여기로 옴)
    boolean hasRest;
    int hearts;                        // 날 때 뿌리는 하트 잔상(창) 개수
    int flyLevel = 1;                  // 설정 「날아다니는 정도」 0 적게 · 1 보통 · 2 많게
    long hideUntil;                    // 빠른 메뉴의 「잠시 숨기기」: 이 시각까지 숨김(저장해 둠 — 껐다 켜도 이어짐)
    boolean sleeping;                  // 빠른 메뉴의 「재우기」: 톡 할 때까지 그 자리에서 잠
    View quickMenu;                    // 꾹 눌러 뜨는 빠른 메뉴 창
    final java.util.Set<View> fxViews = new java.util.HashSet<>();   // 떠 있는 하트 창(서비스가 꺼질 때 같이 치움)
    boolean floatPosKnown;             // 메모장 창의 실제 화면 위치를 읽었는가(floatRealX/Y)
    int floatRealX, floatRealY;
    boolean toPerch;                   // 메모장 위로 날아가는 중(창 위치가 읽히면 도착점을 고쳐 잡음)
    float density;
    long calledUntil;
    String remindNote;                 // ⏰ 알림: 물고 온 쪽지(톡 하면 그 쪽지를 엶)
    String openAfterLoad;              // 메모장 창이 뜨면 열 쪽지

    final Handler h = new Handler(Looper.getMainLooper());
    final Random rnd = new Random();
    WindowManager wm;
    BirdView view;
    WindowManager.LayoutParams lp;
    BroadcastReceiver screenRx;

    JSONObject S, frames, pal;
    String charKey = "";
    float birdSize = -1;
    int cell, bw, bh, sw, sh, top, bottom;
    final Map<String, Bitmap> cache = new HashMap<>();
    String frameName = "stand";
    int frameIdx;

    float x, y, hoverY;
    int facing = 1, timer = 60, fi;
    String state = "walk";
    float[] flight;                    // x0, y0, x1, y1, n, i, lift
    Runnable then;
    boolean visible = true, screenOn = true;
    final Set<String> homes = new HashSet<>();   // 홈 화면 앱(런처) 패키지들 — 하나만 보면 런처가 여럿·바뀔 때 놓침
    String lastFg;
    long lastQuery, lastLoad;

    // ------------------------------------------------------------ 켜기·끄기·허용
    static void start(Context c) {
        Intent i = new Intent(c, BirdService.class);
        if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i); else c.startService(i);
    }

    static void stop(Context c) {
        c.stopService(new Intent(c, BirdService.class));
    }

    static boolean canOverlay(Context c) {
        return Settings.canDrawOverlays(c);
    }

    @SuppressWarnings("deprecation")
    static boolean canUsage(Context c) {
        AppOpsManager ops = (AppOpsManager) c.getSystemService(APP_OPS_SERVICE);
        return ops != null && ops.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), c.getPackageName())
                == AppOpsManager.MODE_ALLOWED;
    }

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        running = true;
        self = this;
        startForegroundNotice();
        if (!canOverlay(this)) {
            stopSelf();
            return;
        }
        density = getResources().getDisplayMetrics().density;
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
        S = Render.sprites(this);
        pal = S.optJSONObject("pal");
        measureScreen();
        loadSettings(true);
        view = new BirdView(this);
        lp = new WindowManager.LayoutParams(bw, bh, WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
                        | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
                PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.TOP | Gravity.LEFT;
        android.content.SharedPreferences pr = Store.prefs(this);
        hideUntil = pr.getLong("hideUntil", 0);                  // 잠시 숨기기 중에 서비스가 다시 시작돼도 이어서 숨김
        if (still && pr.contains("restX")) {                     // 가만히 있기: 서비스가 다시 시작돼도 놓아 둔 자리에서 시작
            restX = pr.getInt("restX", 0);
            restY = pr.getInt("restY", 0);
            hasRest = true;
        }
        if (still && hasRest) {
            x = clampX(restX);
            y = clampY(restY);
        } else {
            x = rnd.nextInt(Math.max(1, sw - bw));
            y = randomFloor();
            floor = y;
            if (still) setRest();
        }
        state = still ? "stand" : state;
        place();
        wm.addView(view, lp);
        refreshHomes();
        screenRx = new BroadcastReceiver() {
            @Override
            public void onReceive(Context c, Intent i) {
                screenOn = Intent.ACTION_SCREEN_ON.equals(i.getAction());
            }
        };
        IntentFilter f = new IntentFilter(Intent.ACTION_SCREEN_ON);
        f.addAction(Intent.ACTION_SCREEN_OFF);
        registerReceiver(screenRx, f);
        h.post(tick);
    }

    @Override
    public int onStartCommand(Intent i, int flags, int id) {
        String act = i != null ? i.getAction() : null;
        if ("stop".equals(act)) {                                // 알림의 「숨기기」
            Store.prefs(this).edit().putBoolean("homeBird", false).apply();
            stopSelf();
            return START_NOT_STICKY;
        }
        if (view != null && act != null) {
            if (ACT_FLOAT.equals(act)) openFloat(false);
            else if (ACT_NEW.equals(act)) openFloat(true);
            else if (ACT_CALL.equals(act)) summon();
            else if (ACT_SHARE.equals(act)) openFloat(true, true);
        }
        return START_STICKY;
    }

    static final String ACT_FLOAT = "com.piyak.memo.FLOAT", ACT_NEW = "com.piyak.memo.FLOAT_NEW",
            ACT_CALL = "com.piyak.memo.CALL", ACT_SHARE = "com.piyak.memo.FLOAT_SHARE";

    @Override
    public void onDestroy() {
        running = false;
        if (self == this) self = null;
        h.removeCallbacksAndMessages(null);
        for (View v : new java.util.ArrayList<>(fxViews)) {      // 날고 있던 하트 창이 화면에 남지 않게
            try {
                wm.removeView(v);
            } catch (Exception ignored) {
            }
        }
        fxViews.clear();
        closeQuickMenu();
        if (floatOpen) {
            floatOpen = false;
            removeFloat(floatBox, floatWeb);
        }
        try {
            if (view != null) wm.removeView(view);
        } catch (Exception ignored) {
        }
        try {
            if (screenRx != null) unregisterReceiver(screenRx);
        } catch (Exception ignored) {
        }
        super.onDestroy();
    }

    @Override
    public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        measureScreen();
        floatPosKnown = false;                                   // 화면을 돌리면 창 위치가 바뀜 → 다시 읽음
        x = Math.min(Math.max(0, x), sw - bw);
        if (flight == null && !"perch".equals(state)) {
            y = clampY(y);
            if (!still) floor = y;
        }
        if (floatOpen) moveFloat();
    }

    void startForegroundNotice() {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        NotificationChannel ch = new NotificationChannel(CHANNEL, "바탕화면 병아리", NotificationManager.IMPORTANCE_MIN);
        ch.setShowBadge(false);
        nm.createNotificationChannel(ch);
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent hide = PendingIntent.getService(this, 1, new Intent(this, BirdService.class).setAction("stop"),
                PendingIntent.FLAG_IMMUTABLE);
        PendingIntent call = Trampoline.pending(this, ACT_CALL, 2);    // 액티비티로 거쳐 가야 알림 줄이 닫힘
        PendingIntent memo = Trampoline.pending(this, ACT_FLOAT, 3);
        Notification n = new Notification.Builder(this, CHANNEL)
                .setSmallIcon(R.drawable.ic_stat)
                .setContentTitle("삐약이가 놀고 있어요")
                .setContentText("「부르기」를 누르면 화면 가운데로 와요")
                .setContentIntent(open)
                .addAction(new Notification.Action.Builder(null, "부르기", call).build())
                .addAction(new Notification.Action.Builder(null, "메모장", memo).build())
                .addAction(new Notification.Action.Builder(null, "숨기기", hide).build())
                .setOngoing(true)
                .build();
        if (Build.VERSION.SDK_INT >= 34) startForeground(NOTI_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(NOTI_ID, n);
    }

    // ------------------------------------------------------------ 화면 · 설정
    void measureScreen() {
        DisplayMetrics dm = new DisplayMetrics();
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
        if (Build.VERSION.SDK_INT >= 30) {
            android.graphics.Rect b = wm.getMaximumWindowMetrics().getBounds();
            sw = b.width();
            sh = b.height();
        } else {
            wm.getDefaultDisplay().getRealMetrics(dm);
            sw = dm.widthPixels;
            sh = dm.heightPixels;
        }
        top = dimen("status_bar_height");
        bottom = sh - dimen("navigation_bar_height");
    }

    int dimen(String name) {
        int id = getResources().getIdentifier(name, "dimen", "android");
        return id > 0 ? getResources().getDimensionPixelSize(id) : 0;
    }

    /** 위치 고정: 앱 쪽 저장소(prefs "still")가 기준 — 설정 화면과 빠른 메뉴가 같은 값을 씀. 없으면 옛 웹 설정. */
    static boolean stillPref(Context c) {
        android.content.SharedPreferences p = Store.prefs(c);
        if (p.contains("still")) return p.getBoolean("still", false);
        JSONObject st = Store.db(c).optJSONObject("settings");
        return st != null && st.optBoolean("still", false);
    }

    /** 캐릭터·크기가 바뀌었으면 그림을 다시 만든다. */
    void loadSettings(boolean first) {
        JSONObject st = Store.db(this).optJSONObject("settings");
        String ck = st != null ? st.optString("char", "chick") : "chick";
        float size = st != null ? (float) st.optDouble("bird", 2) : 2;
        everywhere = st == null || st.optBoolean("everywhere", true);
        flyLevel = st != null ? Math.max(0, Math.min(2, st.optInt("fly", 1))) : 1;
        boolean wasStill = still;
        still = stillPref(this);
        if (!first && !wasStill && still && !floatOpen) {        // 위치 고정을 켠 순간: 날던 중이어도 그 자리에서 멈추고 거기를 놓은 자리로 함
            flight = null;
            then = null;
            toPerch = false;
            state = "stand";
            setRest();
        }
        if (!first && wasStill && !still && flight == null) floor = clampY(y);   // 위치 고정을 끈 순간: 그 높이에서 다시 놀기 시작
        if (!first && ck.equals(charKey) && size == birdSize) return;
        charKey = ck;
        birdSize = size;
        JSONObject chars = S.optJSONObject("chars");
        frames = chars != null ? chars.optJSONObject(ck) : null;
        if (frames == null) frames = S.optJSONObject("frames");
        float density = getResources().getDisplayMetrics().density;
        cell = Math.max(2, Math.round(size * density * 0.8f));
        bw = bh = 30 * cell;
        cache.clear();
        if (lp != null) {
            lp.width = bw;
            lp.height = bh;
            y = Math.min(y, ground());
            place();
            try {
                wm.updateViewLayout(view, lp);
            } catch (Exception ignored) {
            }
        }
    }

    float ground() {
        return bottom - bh + cell;                               // 화면 맨 아래(움직일 수 있는 가장 낮은 곳)
    }

    /** 위치 고정이 아닐 때 서서 노는 높이 — 날다가 내려앉은 곳(바닥까지는 내려가지 않음) */
    float floorY() {
        if (floor < 0) floor = randomFloor();
        return clampY(floor);
    }

    /** 화면 위쪽 1/5 ~ 아래쪽 1/5 사이 아무 높이(바닥에는 붙지 않게) */
    float randomFloor() {
        float lo = top + (ground() - top) * 0.2f, hi = top + (ground() - top) * 0.8f;
        return lo + rnd.nextFloat() * Math.max(1, hi - lo);
    }

    Bitmap frame(String name, int i) {
        JSONArray list = frames != null ? frames.optJSONArray(name) : null;
        if (list == null || list.length() == 0) list = frames.optJSONArray("stand");
        int idx = Math.floorMod(i, list.length());
        String key = name + idx + (facing < 0 ? "f" : "");
        Bitmap b = cache.get(key);
        if (b == null) {
            JSONArray rows = list.optJSONArray(idx);
            b = Bitmap.createBitmap(30 * cell, 30 * cell, Bitmap.Config.ARGB_8888);
            Canvas cv = new Canvas(b);
            Paint p = new Paint();
            for (int yy = 0; yy < rows.length(); yy++) {
                String r = rows.optString(yy);
                for (int xx = 0; xx < r.length(); xx++) {
                    char ch = r.charAt(facing < 0 ? r.length() - 1 - xx : xx);
                    if (ch == '.') continue;
                    String hex = pal.optString(String.valueOf(ch), null);
                    if (hex == null) continue;
                    p.setColor(Render.color(hex));
                    cv.drawRect(xx * cell, yy * cell, (xx + 1) * cell, (yy + 1) * cell, p);
                }
            }
            cache.put(key, b);
        }
        return b;
    }

    void show(String name, int i) {
        frameName = name;
        frameIdx = i;
        view.invalidate();
    }

    void place() {
        lp.x = Math.round(x);
        lp.y = Math.round(y);
    }

    // ------------------------------------------------------------ 홈 화면에서만
    // 홈 화면 앱 목록. 기본 런처(MATCH_DEFAULT_ONLY) + 홈 화면 앱 전부. "android" 는 「어느 앱으로 열까요」 창이라 뺌.
    void refreshHomes() {
        homes.clear();
        try {
            Intent hi = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME);
            ResolveInfo ri = getPackageManager().resolveActivity(hi, android.content.pm.PackageManager.MATCH_DEFAULT_ONLY);
            if (ri != null && ri.activityInfo != null) homes.add(ri.activityInfo.packageName);
            for (ResolveInfo r : getPackageManager().queryIntentActivities(hi, 0))
                if (r.activityInfo != null) homes.add(r.activityInfo.packageName);
        } catch (Exception ignored) {
        }
        homes.remove("android");
    }

    void checkVisible() {
        long now = System.currentTimeMillis();
        if (now - lastLoad >= 1000) {                            // 설정은 1초에 한 번만 다시 읽음(판별은 더 자주)
            lastLoad = now;
            loadSettings(false);
        }
        boolean v = screenOn;
        boolean always = everywhere || floatOpen || now < calledUntil;   // 메모장 위 · 불려 옴 = 어디서나
        if (v && !always && canUsage(this)) {
            try {
                UsageStatsManager um = (UsageStatsManager) getSystemService(USAGE_STATS_SERVICE);
                // 처음(서비스가 막 켜짐)엔 6시간을 거슬러 봄 — 전엔 1분만 봐서, 앱을 1분 넘게 쓰던 중에 서비스가
                // 다시 켜지면(업데이트·재부팅·휴대폰이 서비스를 껐다 켬) 지금 앱을 몰라 그 앱 위에 병아리가 나왔음
                UsageEvents ev = um.queryEvents(lastQuery == 0 ? now - 6 * 3600000L : lastQuery - 2000, now);
                UsageEvents.Event e = new UsageEvents.Event();
                String fg = lastFg;
                while (ev.hasNextEvent()) {
                    ev.getNextEvent(e);
                    if (e.getEventType() == UsageEvents.Event.MOVE_TO_FOREGROUND) fg = e.getPackageName();
                }
                lastQuery = now;
                if (fg != null && !fg.equals(lastFg) && !homes.contains(fg)) refreshHomes();   // 런처를 바꿨을 수도
                lastFg = fg;
                v = lastFg == null || homes.isEmpty() || homes.contains(lastFg);
            } catch (Exception ignored) {
            }
        }
        if (System.currentTimeMillis() < hideUntil) v = false;   // 잠시 숨기기 중(시간이 지나면 저절로 다시 나옴)
        if (v != visible) {
            visible = v;
            view.setVisibility(v ? View.VISIBLE : View.GONE);
        }
    }

    // ------------------------------------------------------------ 움직임(웹앱·PC판과 같은 규칙)
    final Runnable tick = new Runnable() {
        @Override
        public void run() {
            fi++;
            if (!visible) {                                      // 숨어 있을 땐 0.3초마다 다시 나와도 되는지만 봄
                checkVisible();                                  // (전엔 fi 를 6씩 올려서 홀수면 fi%20==0 이 안 와 영영 숨어 있었음)
                if (!visible) {
                    h.postDelayed(this, 300);
                    return;
                }
            } else if (fi % 5 == 0) checkVisible();             // 0.25초마다(전엔 1초 — 앱을 켜도 잠깐 병아리가 남았음)
            if (!visible) {
                h.postDelayed(this, 300);
                return;
            }
            step();
            place();
            try {
                wm.updateViewLayout(view, lp);
            } catch (Exception ignored) {
            }
            h.postDelayed(this, TICK);
        }
    };

    static float ease(float t) {
        return t * t * (3 - 2 * t);
    }

    void flyTo(float tx, float ty, Runnable after) {
        flyTo(tx, ty, after, false);
    }

    /** slow = 놀러 다니는 비행(천천히). 아니면 목적지가 있는 비행(메모장 위로·제자리로·바닥으로 — 보통 속도) */
    void flyTo(float tx, float ty, Runnable after, boolean slow) {
        toPerch = false;
        float dist = (float) Math.hypot(tx - x, ty - y);
        float density = getResources().getDisplayMetrics().density;
        float roam = flyLevel == 0 ? 2.2f : flyLevel == 2 ? 3.6f : 2.6f;   // 놀러 다닐 때 속도: 적게 · 보통 · 많게
        float n = slow ? Math.min(160, Math.max(28, dist / (roam * density))) : Math.min(90, Math.max(16, dist / (5 * density)));
        facing = tx >= x ? 1 : -1;
        flight = new float[]{x, y, tx, ty, Math.round(n), 0, Math.min(120 * density, dist * 0.3f)};
        then = after;
        state = "fly";
    }

    /** 날다가 지금 높이에 그대로 내려앉음(이 높이에서 걷고 놂) */
    void landHere() {
        x = clampX(x);
        y = clampY(y);
        floor = y;
        state = "stand";
        timer = 30 + rnd.nextInt(50);
    }

    void takeOff() {
        int hops = 1 + rnd.nextInt(flyLevel + 1);                // 한 번 날면 적게 1곳 · 보통 1~2곳 · 많게 1~3곳
        wander(hops);
    }

    void wander(int hops) {
        if (hops <= 0) {                                         // 다 날았으면 마지막 곳에 그대로 내려앉음(바닥으로 내려가지 않음)
            landHere();
            return;
        }
        float tx = rnd.nextInt(Math.max(1, sw - bw));
        float ty = randomFloor();
        flyTo(tx, ty, () -> wander(hops - 1), true);
    }

    /** 날 때 가끔 뒤에 남는 작은 픽셀 하트 잔상 — 손가락이 닿지 않는 작은 창이 제자리에서 조금 떠오르며 사라진다. */
    void heart() {
        if (hearts >= 3 || !visible) return;
        final String[] rows = {".H.H.", "HHHHH", "HHHHH", ".HHH.", "..H.."};
        String[] colors = {"#ff8fb1", "#ff6f9c", "#ffb3c9"};
        final int u = Math.max(2, Math.round(cell * 0.7f));
        final int sz = 5 * u;
        Bitmap b = Bitmap.createBitmap(sz, sz, Bitmap.Config.ARGB_8888);
        Canvas cv = new Canvas(b);
        Paint p = new Paint();
        p.setColor(Render.color(colors[rnd.nextInt(colors.length)]));
        for (int yy = 0; yy < 5; yy++) {
            for (int xx = 0; xx < 5; xx++) {
                if (rows[yy].charAt(xx) == 'H') cv.drawRect(xx * u, yy * u, (xx + 1) * u, (yy + 1) * u, p);
            }
        }
        final ImageView iv = new ImageView(this);
        iv.setImageBitmap(b);
        final WindowManager.LayoutParams hp = new WindowManager.LayoutParams(sz, sz,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                        | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
                PixelFormat.TRANSLUCENT);
        hp.gravity = Gravity.TOP | Gravity.LEFT;
        final float x0 = x + (facing > 0 ? 7 : 20) * cell - sz / 2f, y0 = y + 15 * cell;     // 날아가는 방향의 반대쪽(뒤) 몸 가운데쯤
        hp.x = Math.round(x0);
        hp.y = Math.round(y0);
        try {
            wm.addView(iv, hp);
        } catch (Exception e) {
            return;
        }
        hearts++;
        fxViews.add(iv);
        final int[] k = {0};
        h.post(new Runnable() {
            @Override
            public void run() {
                k[0]++;
                hp.y = Math.round(y0 - k[0] * cell * 0.18f);
                iv.setAlpha(1f - k[0] / 16f);
                try {
                    if (k[0] < 16 && visible) {
                        wm.updateViewLayout(iv, hp);
                        h.postDelayed(this, TICK);
                    } else {
                        fxViews.remove(iv);
                        wm.removeView(iv);
                        hearts--;
                    }
                } catch (Exception ignored) {
                    fxViews.remove(iv);
                    hearts = Math.max(0, hearts - 1);
                }
            }
        });
    }

    float clampX(float v) {
        return Math.min(Math.max(0, v), sw - bw);
    }

    float clampY(float v) {
        return Math.min(Math.max(top, v), ground());
    }

    /** 가만히 있기: 지금 자리를 「놓아 둔 자리」로 기억(앱을 껐다 켜도 남게 저장). */
    void setRest() {
        restX = x;
        restY = y;
        hasRest = true;
        Store.prefs(this).edit().putInt("restX", Math.round(x)).putInt("restY", Math.round(y)).apply();
    }

    /** 알림의 「부르기」: 화면 가운데 조금 아래(손가락 닿기 쉬운 곳)로 와서 20초 기다린다. 잠시 숨기기·재우기도 풀림. */
    void summon() {
        if (floatOpen) return;                                   // 이미 메모장 위에 있음
        unhide();
        sleeping = false;
        calledUntil = System.currentTimeMillis() + 25000;        // 날아오는 동안·기다리는 동안은 어느 앱 위에서나 보이게
        if (!visible) {
            visible = true;
            view.setVisibility(View.VISIBLE);
        }
        flyTo((sw - bw) / 2f, top + (ground() - top) * 0.62f, () -> {
            floor = y;
            state = "wait";
            timer = 20000 / TICK;
            if (still) setRest();                                // 가만히 있기: 불러서 온 자리를 놓아 둔 자리로
            music();
        });
    }

    /** ⏰ 알림 시간: 쪽지를 물고 화면 가운데로 날아와서 그 쪽지를 메모장 창으로 펼친다. */
    void deliver(String noteId) {
        if (floatOpen) {                                         // 메모장이 떠 있으면 그 쪽지를 바로 엶
            floatJs("__piyak.openById(" + JSONObject.quote(noteId) + ")");
            return;
        }
        unhide();
        sleeping = false;
        remindNote = noteId;
        calledUntil = System.currentTimeMillis() + 65000;        // 어느 앱 위에서나 보이게
        if (!visible) {
            visible = true;
            view.setVisibility(View.VISIBLE);
        }
        flyTo((sw - bw) / 2f, top + (ground() - top) * 0.5f, () -> {
            floor = y;
            state = "wait";                                      // 쪽지를 문 채로 잠깐 멈췄다가
            timer = 60000 / TICK;
            if (still) setRest();
            music();
            h.postDelayed(() -> {                                // 그 쪽지를 메모장 창으로 펼침(2.6.2, 사용자 요청)
                if (remindNote == null || !remindNote.equals(noteId)) return;   // 그사이 톡 해서 이미 엶
                remindNote = null;
                if (floatOpen) {
                    floatJs("__piyak.openById(" + JSONObject.quote(noteId) + ")");
                    return;
                }
                openAfterLoad = noteId;
                openFloat(false);
            }, 600);
        });
    }

    void whistle() {
        if (!"walk".equals(state) && !"stand".equals(state)) return;
        state = "whistle";
        timer = 70;
    }

    void step() {
        if ("drag".equals(state)) return;
        if (flight != null) {
            if (toPerch && floatOpen) {                          // 메모장 위로 가는 중: 창 위치가 재어지면 도착점을 맞춤
                measureFloat();
                flight[2] = perchX();
                flight[3] = perchY();
            }
            if (fi % 6 == 0 && rnd.nextFloat() < 0.3f) heart();   // 날 때 가끔 작은 하트 잔상
            flight[5]++;
            float t = ease(flight[5] / flight[4]);
            x = flight[0] + (flight[2] - flight[0]) * t;
            y = flight[1] + (flight[3] - flight[1]) * t - (float) Math.sin(Math.PI * t) * flight[6];
            show(remindNote != null ? "carry" : "fly", (int) (flight[5] / 3));   // ⏰ 쪽지를 물고 날아옴
            if (flight[5] >= flight[4]) {
                flight = null;
                Runnable r = then;
                then = null;
                if (r != null) r.run();
            }
            return;
        }
        timer--;
        if ("perch".equals(state)) {                             // 떠 있는 메모장 위에 앉아 있기(창을 옮기면 따라감)
            if (!floatOpen) {
                leavePerch();
                return;
            }
            measureFloat();                                      // 글쇠판이 뜨면 창이 밀려 올라가므로 매 틱 실제 위치를 따라감
            x = perchX();
            y = perchY();
            show("perch", fi % 70 < 4 ? 1 : 0);
            return;
        }
        if ("wait".equals(state)) {                              // 불려 와서 기다리기(움직이지 않음)
            if (remindNote != null) show("carry", 0);            // ⏰ 쪽지를 물고 기다림
            else show("stand", fi % 80 < 4 ? 1 : 0);
            if (timer <= 0) {
                remindNote = null;
                state = "stand";
                timer = 40 + rnd.nextInt(60);
            }
            return;
        }
        if (sleeping) {                                          // 빠른 메뉴의 「재우기」: 그 자리에서 쿨쿨(톡 하면 깸)
            show("doze", fi / 20);
            if (fi % 40 == 0) music(true);
            return;
        }
        if (still) {                                             // 가만히 있기: 아무 모션 없이 서 있음(놓은 자리 그대로)
            state = "stand";
            show("stand", 0);
            return;
        }
        if ("doze".equals(state) || "flap".equals(state) || "peck".equals(state)) {   // 쉬는 몸짓
            y = floorY();
            if ("doze".equals(state)) {
                show("doze", fi / 20);
                if (fi % 40 == 0) music(true);
                if (timer <= 0) wake();
            } else if ("flap".equals(state)) {
                show("flap", fi / 4);
                if (timer <= 0) {
                    state = "stand";
                    timer = 40 + rnd.nextInt(80);
                }
            } else {
                show("peck", fi / 6);
                if (timer <= 0) {
                    state = "stand";
                    timer = 30 + rnd.nextInt(50);
                }
            }
            return;
        }
        if ("whistle".equals(state)) {
            show("whistle", fi / 6);
            if (timer % 14 == 0) music();
            if (timer <= 0) {
                state = "stand";
                timer = 60 + rnd.nextInt(100);
            }
            return;
        }
        if ("walk".equals(state)) {
            x += facing * Math.max(1, cell * 0.7f);
            if (x < 0 || x > sw - bw) {
                facing = -facing;
                x = clampX(x);
            }
            show("walk", fi / 4);
        } else {
            show("stand", fi % 80 < 4 ? 1 : 0);
        }
        y = floorY();
        if (timer <= 0) {
            float take = flyLevel == 0 ? 0.04f : flyLevel == 2 ? 0.22f : 0.10f;   // 날아오를 확률: 적게 4% · 보통 10% · 많게 22%
            if (rnd.nextFloat() < take) {
                takeOff();
                return;
            }
            float r = rnd.nextFloat() * 0.90f;                   // 나머지는 바닥에서: 걷기 · 서 있기 · 모이 · 날갯짓 · 졸기 · 휘파람
            if (r < 0.36f) {
                state = "walk";
                timer = 50 + rnd.nextInt(110);
                facing = rnd.nextBoolean() ? 1 : -1;
            } else if (r < 0.52f) {
                state = "stand";
                timer = 60 + rnd.nextInt(80);
            } else if (r < 0.66f) {
                state = "peck";
                timer = 36 + rnd.nextInt(36);
            } else if (r < 0.72f) {
                state = "flap";
                timer = 32;
            } else if (r < 0.78f) {
                state = "doze";
                timer = 250 + rnd.nextInt(250);
            } else {
                whistle();
            }
        }
    }

    /** 졸다 깨면 기지개(날갯짓) */
    void wake() {
        state = "flap";
        timer = 32;
    }

    void music() {
        music(false);
    }

    /** 휘파람 음표 ♪(zzz 면 잠잘 때 Z) — 손가락이 닿지 않는 작은 창이 위로 떠오르다 사라진다. */
    void music(boolean zzz) {
        JSONArray rows = S.optJSONArray(zzz ? "zzz" : "music");
        if (rows == null || rows.length() == 0 || (zzz && !visible)) return;
        String[] colors = {"#ff8fb1", "#7cc4ff", "#7be0a6", "#c9a0ff", "#ffb35c"};
        int u = Math.max(2, cell);
        final int bwz = rows.optString(0).length() * u, bhz = rows.length() * u;
        Bitmap b = Bitmap.createBitmap(bwz, bhz, Bitmap.Config.ARGB_8888);
        Canvas cv = new Canvas(b);
        Paint p = new Paint();
        String q = zzz ? S.optString("zzzColor", "#8fb8ff") : colors[rnd.nextInt(colors.length)];
        for (int yy = 0; yy < rows.length(); yy++) {
            String r = rows.optString(yy);
            for (int xx = 0; xx < r.length(); xx++) {
                char ch = r.charAt(xx);
                if (ch == '.') continue;
                p.setColor(Render.color(ch == 'Q' ? q : pal.optString(String.valueOf(ch), "#7a3410")));
                cv.drawRect(xx * u, yy * u, (xx + 1) * u, (yy + 1) * u, p);
            }
        }
        ImageView iv = new ImageView(this);
        iv.setImageBitmap(b);
        WindowManager.LayoutParams mp = new WindowManager.LayoutParams(bwz, bhz,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                        | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
                PixelFormat.TRANSLUCENT);
        mp.gravity = Gravity.TOP | Gravity.LEFT;
        final float x0 = zzz ? x + (facing > 0 ? 14 : 6) * cell : x + (facing > 0 ? 19 : 5) * cell;
        final float y0 = y + (zzz ? 2 : 4) * cell;
        final float sx = zzz ? 0.25f : 0.5f, sy = zzz ? 0.4f : 0.7f;     // Z 는 더 천천히
        final int life = zzz ? 34 : 24;
        final int dir = facing;
        mp.x = Math.round(x0);
        mp.y = Math.round(y0);
        try {
            wm.addView(iv, mp);
        } catch (Exception e) {
            return;
        }
        final int[] k = {0};
        h.post(new Runnable() {
            @Override
            public void run() {
                k[0]++;
                mp.x = Math.round(x0 + dir * k[0] * cell * sx + (float) Math.sin(k[0] / 3f) * cell * 1.5f);
                mp.y = Math.round(y0 - k[0] * cell * sy);
                iv.setAlpha(1f - k[0] / (float) life);
                try {
                    if (k[0] < life && visible) {
                        wm.updateViewLayout(iv, mp);
                        h.postDelayed(this, TICK);
                    } else {
                        wm.removeView(iv);
                    }
                } catch (Exception ignored) {
                }
            }
        });
    }

    // ------------------------------------------------------------ 떠 있는 메모장
    int dp(float v) {
        return Math.round(v * density);
    }

    float perchX() {                                             // 메모장 창 왼쪽 위에 앉기
        return clampX((floatPosKnown ? floatRealX : fp.x) + dp(10) - bw * 0.15f);
    }

    float perchY() {                                             // 메모장 창 윗면 바로 위(병아리 발이 창 위에 닿게)
        return (floatPosKnown ? floatRealY : fp.y + top) - 28 * cell;
    }

    /** 메모장 창이 화면에서 지금 실제로 어디에 있는지 읽는다. 병아리 창과 좌표 기준이 달라서(상태 표시줄 높이쯤),
     *  또 글쇠판이 뜨면 휴대폰이 창을 위로 밀어 올려서(fp.y 는 그대로) fp 값만으로는 위치를 알 수 없다. */
    void measureFloat() {
        if (floatBox == null || !floatBox.isLaidOut() || floatBox.getWidth() <= 0) {
            floatPosKnown = false;
            return;
        }
        try {
            int[] l = new int[2];
            floatBox.getLocationOnScreen(l);
            floatRealX = l[0];
            floatRealY = l[1];
            floatPosKnown = true;
        } catch (Exception e) {
            floatPosKnown = false;
        }
    }

    /** 병아리를 한 번 톡: 메모장이 떠 있으면 닫고, 없으면 띄운다. */
    void toggleFloat() {
        if (!floatOpen && remindNote != null) {                  // ⏰ 물고 온 쪽지를 엶
            openAfterLoad = remindNote;
            remindNote = null;
            openFloat(false);
            return;
        }
        if (floatOpen) closeFloat(); else openFloat(false);
    }

    void openFloat(boolean newNote) {
        openFloat(newNote, false);
    }

    /** share = 다른 앱에서 공유한 글로 새 쪽지(ShareActivity) */
    void openFloat(boolean newNote, boolean share) {
        if (floatOpen) {
            if (share) {
                floatWeb.evaluateJavascript("window.__piyak && __piyak.newFromShare && __piyak.newFromShare()", null);
            } else if (newNote) {
                floatWeb.evaluateJavascript("window.__piyak && __piyak.floatNew()", null);
                showKeyboard(400);
            }
            return;
        }
        calledUntil = 0;
        unhide();                                                // 메모장을 열면 숨었던·자던 병아리도 나와서 메모장 위로
        sleeping = false;
        closeQuickMenu();
        floatPosKnown = false;                                   // 창이 놓이면 읽음
        android.content.SharedPreferences pr = Store.prefs(this);
        int w = clampI(pr.getInt("fw2", Math.min(Math.round(sw * 0.72f), dp(290))), dp(MIN_W), sw);   // 작게(1.3.1)
        int hgt = clampI(pr.getInt("fh2", Math.min(Math.round(sh * 0.34f), dp(280))), dp(MIN_H), bottom - top);
        fp = new WindowManager.LayoutParams(w, hgt, WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL | WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH,
                PixelFormat.TRANSLUCENT);
        fp.gravity = Gravity.TOP | Gravity.LEFT;
        fp.softInputMode = WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE;
        fp.x = pr.getInt("fx2", (sw - w) / 2);
        fp.y = pr.getInt("fy2", top + 26 * cell);
        clampFloat();

        floatBox = new FloatBox(this);
        floatWeb = new WebView(this);
        floatWeb.setBackgroundColor(Color.TRANSPARENT);
        WebSettings s = floatWeb.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setTextZoom(100);
        floatWeb.addJavascriptInterface(new FloatBridge(), "PiyakAndroid");
        floatWeb.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return !"file".equals(r.getUrl().getScheme());
            }

            @Override
            public void onPageFinished(WebView v, String url) {
                if (newNote && !share) showKeyboard(450);
                String id = openAfterLoad;
                openAfterLoad = null;
                if (id != null) floatJs("__piyak.openById(" + JSONObject.quote(id) + ")");
            }
        });
        floatWeb.setWebChromeClient(new WebChromeClient() {         // 서비스 창이라 알림·확인 창을 직접 띄움
            @Override
            public boolean onJsAlert(WebView v, String url, String msg, JsResult r) {
                return ask(msg, r, false);
            }

            @Override
            public boolean onJsConfirm(WebView v, String url, String msg, JsResult r) {
                return ask(msg, r, true);
            }

            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                cb.onReceiveValue(null);
                floatJs("__piyak.toast('앱에서 크게 열어 해 주세요')");
                return true;
            }
        });
        floatBox.addView(floatWeb, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT));
        floatBox.addView(new Grip(this), new FrameLayout.LayoutParams(dp(30), dp(30), Gravity.BOTTOM | Gravity.RIGHT));
        floatWeb.loadUrl("file:///android_asset/web/index.html?float=1" + (share ? "&share=1" : newNote ? "&new=1" : ""));
        try {
            wm.addView(floatBox, fp);
        } catch (Exception e) {
            floatWeb.destroy();
            floatBox = null;
            floatWeb = null;
            return;
        }
        floatOpen = true;
        try {                                                    // 병아리를 메모장 창보다 위에
            wm.removeView(view);
            wm.addView(view, lp);
        } catch (Exception ignored) {
        }
        if (!visible) {
            visible = true;
            view.setVisibility(View.VISIBLE);
        }
        if (still) {                                             // 가만히 있기: 놓아 둔 자리가 있으면 그대로(날아가는 도중의 허공 위치를 자리로 잘못 기억하지 않게)
            if (!hasRest) setRest();
        } else if (!hasHome) {                                   // 아니면 닫을 때 이 자리로 돌아옴(날던 중이면 그 높이)
            homeX = x;
            homeY = flight != null ? flight[3] : y;
            hasHome = true;
        }
        if (!"drag".equals(state)) {                             // 가만히 있기든 아니든 메모장 위에 올라가 가만히 앉음
            flyTo(perchX(), perchY(), () -> {
                toPerch = false;
                state = "perch";
            });
            toPerch = true;
        }
    }

    /** 메모장 위에서 내려온다. 위치 고정이면 놓아 둔 자리(restX/restY)로 가서 가만히, 아니면 열기 전 자리로(바닥으로 내려가지 않음). */
    void leavePerch() {
        final float hx = hasHome ? homeX : x;                    // 열기 전 자리를 모르면 지금 가로 위치 · 놀던 높이로
        final float hy = hasHome ? homeY : floorY();
        hasHome = false;
        if (still) {
            if (!hasRest) setRest();
            flyTo(clampX(restX), clampY(restY), () -> state = "stand");
            return;
        }
        flyTo(clampX(hx), clampY(hy), this::landHere);
    }

    void closeFloat() {
        if (!floatOpen) return;
        floatOpen = false;
        toPerch = false;
        floatPosKnown = false;
        final FloatBox box = floatBox;
        final WebView web = floatWeb;
        floatBox = null;
        floatWeb = null;
        Store.prefs(this).edit().putInt("fx2", fp.x).putInt("fy2", fp.y).putInt("fw2", fp.width).putInt("fh2", fp.height).apply();
        InputMethodManager imm = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
        if (imm != null) imm.hideSoftInputFromWindow(box.getWindowToken(), 0);
        box.setVisibility(View.GONE);
        web.evaluateJavascript("window.__piyak && __piyak.floatClose()",           // 쓰던 것 저장한 뒤 창 치우기
                r -> h.postDelayed(() -> removeFloat(box, web), 100));
        h.postDelayed(() -> removeFloat(box, web), 1500);                            // 답이 안 와도
        if ("perch".equals(state)) leavePerch();
        else if (!"fly".equals(state)) hasHome = false;          // 아직 날아가는 중이면 앉은 뒤에 step() 이 내려보냄(가만히 있기면 놓아 둔 자리로)
    }

    void removeFloat(FloatBox box, WebView web) {
        if (box == null || box.getTag() != null) return;
        box.setTag("gone");
        try {
            wm.removeView(box);
        } catch (Exception ignored) {
        }
        try {
            web.destroy();
        } catch (Exception ignored) {
        }
    }

    void floatJs(String code) {
        if (floatWeb != null) floatWeb.evaluateJavascript("window.__piyak && " + code, null);
    }

    void showKeyboard(long delay) {
        h.postDelayed(() -> {
            if (floatWeb == null) return;
            setFloatFocusable(true);
            floatWeb.requestFocus();
            InputMethodManager imm = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
            if (imm != null) imm.showSoftInput(floatWeb, InputMethodManager.SHOW_IMPLICIT);
        }, delay);
    }

    /** 창 밖을 누르면 뒤의 앱이 글쇠판을 쓰게, 창을 누르면 다시 이 창이. */
    void setFloatFocusable(boolean on) {
        if (floatBox == null) return;
        int f = fp.flags;
        if (on) fp.flags &= ~WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE;
        else fp.flags |= WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE;
        if (f == fp.flags) return;
        try {
            wm.updateViewLayout(floatBox, fp);
        } catch (Exception ignored) {
        }
    }

    static int clampI(int v, int lo, int hi) {
        return Math.max(lo, Math.min(v, Math.max(lo, hi)));
    }

    static final int MIN_W = 200, MIN_H = 170;

    void clampFloat() {
        fp.width = clampI(fp.width, dp(MIN_W), sw);
        fp.height = clampI(fp.height, dp(MIN_H), bottom - top);
        fp.x = clampI(fp.x, 0, sw - fp.width);
        fp.y = clampI(fp.y, top, bottom - fp.height);
    }

    void moveFloat() {
        clampFloat();
        try {
            wm.updateViewLayout(floatBox, fp);
        } catch (Exception ignored) {
        }
    }

    boolean ask(String msg, JsResult r, boolean confirm) {
        try {
            AlertDialog.Builder b = new AlertDialog.Builder(this, android.R.style.Theme_Material_Light_Dialog_Alert)
                    .setMessage(msg)
                    .setPositiveButton(confirm ? "예" : "확인", (d, w) -> r.confirm())
                    .setOnCancelListener(d -> r.cancel());
            if (confirm) b.setNegativeButton("아니요", (d, w) -> r.cancel());
            AlertDialog d = b.create();
            d.getWindow().setType(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY);
            d.show();
        } catch (Exception e) {
            r.cancel();
        }
        return true;
    }

    /** 메모장 창 틀: 윗부분을 끌면 옮기기 · 뒤로 가기 · 창 밖 누름 */
    class FloatBox extends FrameLayout {
        final int slop = ViewConfiguration.get(getContext()).getScaledTouchSlop();
        float downX, downY;
        int startX, startY;
        boolean maybeDrag, dragging;

        FloatBox(Context c) {
            super(c);
        }

        /** 글 쓰는 칸만 빼고 쪽지 테두리(위 단추 줄 · 아래 꽃 줄 · 양옆) 어디서나 끌면 창이 옮겨진다. 오른쪽 아래 모서리는 크기 바꾸기. */
        boolean inDragZone(float px, float py) {
            int w = getWidth(), hh = getHeight();
            if (px > w - dp(32) && py > hh - dp(32)) return false;
            return py < dp(52) || py > hh - dp(54) || px < dp(26) || px > w - dp(26);
        }

        @Override
        public boolean dispatchKeyEvent(KeyEvent e) {
            if (e.getKeyCode() == KeyEvent.KEYCODE_BACK) {
                if (e.getAction() == KeyEvent.ACTION_UP) {
                    if (floatWeb != null && floatWeb.canGoBack()) floatWeb.goBack(); else closeFloat();
                }
                return true;
            }
            return super.dispatchKeyEvent(e);
        }

        @Override
        public boolean dispatchTouchEvent(MotionEvent e) {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_OUTSIDE:
                    setFloatFocusable(false);
                    return true;
                case MotionEvent.ACTION_DOWN:
                    setFloatFocusable(true);
                    downX = e.getRawX();
                    downY = e.getRawY();
                    startX = fp.x;
                    startY = fp.y;
                    maybeDrag = inDragZone(e.getX(), e.getY());
                    dragging = false;
                    break;
                case MotionEvent.ACTION_MOVE:
                    if (maybeDrag && !dragging && Math.hypot(e.getRawX() - downX, e.getRawY() - downY) > slop) {
                        dragging = true;
                        MotionEvent c = MotionEvent.obtain(e);              // 단추 누름은 취소
                        c.setAction(MotionEvent.ACTION_CANCEL);
                        super.dispatchTouchEvent(c);
                        c.recycle();
                    }
                    if (dragging) {
                        fp.x = Math.round(startX + e.getRawX() - downX);
                        fp.y = Math.round(startY + e.getRawY() - downY);
                        moveFloat();
                        return true;
                    }
                    break;
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL:
                    if (dragging) {
                        dragging = false;
                        return true;
                    }
                    break;
                default:
                    break;
            }
            return super.dispatchTouchEvent(e);
        }
    }

    /** 오른쪽 아래 모서리: 끌면 창 크기 바꾸기(작은 픽셀 세모) */
    class Grip extends View {
        final Paint p = new Paint();
        float downX, downY;
        int startW, startH;

        Grip(Context c) {
            super(c);
            p.setColor(Render.color("#e0ad2a"));
        }

        @Override
        protected void onDraw(Canvas c) {
            int u = Math.max(2, dp(3));
            int n = 4, ox = getWidth() - u * (n + 1), oy = getHeight() - u * (n + 1);
            for (int i = 0; i < n; i++) {
                for (int j = n - 1 - i; j < n; j++) {
                    if ((i + j) % 2 == 1) continue;
                    c.drawRect(ox + j * u, oy + i * u, ox + (j + 1) * u, oy + (i + 1) * u, p);
                }
            }
        }

        @Override
        public boolean onTouchEvent(MotionEvent e) {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    downX = e.getRawX();
                    downY = e.getRawY();
                    startW = fp.width;
                    startH = fp.height;
                    return true;
                case MotionEvent.ACTION_MOVE:
                    fp.width = Math.round(startW + e.getRawX() - downX);
                    fp.height = Math.round(startH + e.getRawY() - downY);
                    moveFloat();
                    return true;
                default:
                    return true;
            }
        }
    }

    /** 메모장 창 → 서비스 다리(앱 화면의 다리와 이름이 같아 웹앱을 그대로 씀) */
    class FloatBridge {
        @JavascriptInterface
        public void saveDb(String json) {
            Reminders.sync(BirdService.this);
            Store.saveDb(BirdService.this, json);
            h.post(() -> Widget.updateAll(BirdService.this));
        }

        @JavascriptInterface
        public void saveFile(String name, String text, String mime) {
            h.post(() -> floatJs("__piyak.toast('앱에서 크게 열어 저장해 주세요')"));
        }

        @JavascriptInterface
        public String appVersion() {
            try {
                return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            } catch (Exception e) {
                return "";
            }
        }

        @JavascriptInterface
        public boolean homeBirdOn() {
            return true;
        }

        @JavascriptInterface
        public void setHomeBird(boolean on) {
        }

        @JavascriptInterface
        public void bindWidget(int widgetId, String noteId) {
            Store.bind(BirdService.this, widgetId, noteId);
            h.post(() -> Widget.updateAll(BirdService.this));
        }

        @JavascriptInterface
        public String takeShare() {
            return ShareActivity.take(BirdService.this);
        }

        /** 알림 허용이 없으면 알려 줌(서비스 창에서는 허용 창을 못 띄움) */
        @JavascriptInterface
        public void askNoti() {
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS")
                    != android.content.pm.PackageManager.PERMISSION_GRANTED)
                floatJs("__piyak.toast('앱에서 알림을 허용해야 알려 줄 수 있어요')");
        }

        @JavascriptInterface
        public void closeFloat() {
            h.post(BirdService.this::closeFloat);
        }

        @JavascriptInterface
        public void openApp(String noteId) {
            h.post(() -> {
                closeFloat();
                Intent i = new Intent(BirdService.this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                if (noteId != null && !noteId.isEmpty()) i.setAction(Widget.ACTION_OPEN).putExtra("noteId", noteId);
                h.postDelayed(() -> startActivity(i), 250);          // 메모장이 먼저 저장하게
            });
        }
    }

    /** 빠른 메뉴의 「병아리 끄기」: 알림의 「숨기기」처럼 홈 화면 병아리를 끈다(떠 있는 메모장은 저장하고 닫은 뒤). */
    void hideBird() {
        Toast.makeText(this, "병아리를 숨겼어요. 앱 설정의 「홈 화면 병아리」를 켜면 다시 나와요", Toast.LENGTH_LONG).show();
        Store.prefs(this).edit().putBoolean("homeBird", false).apply();
        boolean wasOpen = floatOpen;
        closeFloat();
        if (wasOpen) h.postDelayed(this::stopSelf, 600);         // 메모장이 저장되고 치워질 때까지 잠깐
        else stopSelf();
    }

    // ------------------------------------------------------------ 꾹 누르면 뜨는 빠른 메뉴
    static final String INK = "#5a4320", SOFT = "#a08a5c", LINE = "#f1e2b8";

    void showQuickMenu() {
        closeQuickMenu();
        Context c = new ContextThemeWrapper(this, android.R.style.Theme_Material_Light_NoActionBar);
        final int mw = dp(264);
        LinearLayout box = new LinearLayout(c);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(6), dp(4), dp(6), dp(6));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor("#fffaf0"));
        bg.setStroke(dp(2), Color.parseColor("#ffd65a"));
        bg.setCornerRadius(dp(14));
        box.setBackground(bg);
        box.setElevation(dp(6));

        LinearLayout head = row(c);                              // 병아리 ·························· ✕
        TextView name = text(c, "병아리", 16, INK);
        name.setTypeface(Typeface.DEFAULT_BOLD);
        head.addView(name, new LinearLayout.LayoutParams(0, -2, 1));
        TextView x1 = text(c, "✕", 16, SOFT);
        x1.setPadding(dp(12), dp(4), dp(6), dp(4));
        x1.setOnClickListener(v -> closeQuickMenu());
        head.addView(x1);
        box.addView(head);
        box.addView(line(c));

        LinearLayout rStill = row(c);                            // 위치 고정 [스위치]
        rStill.addView(text(c, "위치 고정", 15, INK), new LinearLayout.LayoutParams(0, -2, 1));
        Switch sw1 = new Switch(c);
        sw1.setChecked(still);
        int[][] st = {{android.R.attr.state_checked}, {}};
        sw1.setThumbTintList(new ColorStateList(st, new int[]{Color.parseColor("#ffc400"), Color.parseColor("#fffdf6")}));
        sw1.setTrackTintList(new ColorStateList(st, new int[]{Color.parseColor("#ffe48a"), Color.parseColor("#d9ccb0")}));
        sw1.setOnCheckedChangeListener((b, on) -> applyStill(on));
        rStill.addView(sw1);
        rStill.setOnClickListener(v -> sw1.toggle());
        box.addView(rStill);
        box.addView(line(c));

        TextView hideLbl = text(c, "잠시 숨기기", 13, SOFT);      // 잠시 숨기기 [5분][30분][3시간][자정까지]
        hideLbl.setPadding(dp(10), dp(8), dp(10), dp(2));
        box.addView(hideLbl);
        LinearLayout chips = new LinearLayout(c);
        chips.setPadding(dp(6), dp(4), dp(6), dp(8));
        String[] lbl = {"5분", "30분", "3시간", "자정까지"};
        long[] mins = {5, 30, 180, -1};
        for (int i = 0; i < lbl.length; i++) {
            TextView chip = text(c, lbl[i], 13, INK);
            chip.setGravity(Gravity.CENTER);
            chip.setPadding(0, dp(7), 0, dp(7));
            GradientDrawable cb = new GradientDrawable();
            cb.setColor(Color.parseColor("#fff1c2"));
            cb.setCornerRadius(dp(10));
            chip.setBackground(cb);
            final long m = mins[i];
            final String l = lbl[i];
            chip.setOnClickListener(v -> hideFor(m, l));
            LinearLayout.LayoutParams cp = new LinearLayout.LayoutParams(0, -2, i == 3 ? 1.4f : 1);
            cp.setMargins(dp(3), 0, dp(3), 0);
            chips.addView(chip, cp);
        }
        box.addView(chips);
        box.addView(line(c));

        if (!floatOpen) {                                        // 메모장 위에 앉아 있을 땐 재우지 않음
            box.addView(item(c, "zZ  재우기", "톡 하면 깨요", INK, v -> {
                closeQuickMenu();
                goSleep();
            }));
        }
        box.addView(item(c, "병아리 끄기", null, "#c0392b", v -> {
            closeQuickMenu();
            hideBird();
        }));
        box.addView(line(c));
        box.addView(item(c, "설정 전체 보기", "›", INK, v -> {
            closeQuickMenu();
            Intent i = new Intent(this, MainActivity.class).setAction(MainActivity.ACTION_SETTINGS)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            try {
                startActivity(i);
            } catch (Exception ignored) {
            }
        }));

        box.setOnTouchListener((v, e) -> {                       // 메뉴 바깥을 누르면 닫힘
            if (e.getActionMasked() == MotionEvent.ACTION_OUTSIDE) closeQuickMenu();
            return false;
        });
        box.measure(View.MeasureSpec.makeMeasureSpec(mw, View.MeasureSpec.EXACTLY), View.MeasureSpec.UNSPECIFIED);
        int mh = box.getMeasuredHeight();
        WindowManager.LayoutParams mp = new WindowManager.LayoutParams(mw, -2,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH
                        | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
                PixelFormat.TRANSLUCENT);
        mp.gravity = Gravity.TOP | Gravity.LEFT;
        mp.x = clampI(Math.round(x + bw / 2f - mw / 2f), dp(8), Math.max(dp(8), sw - mw - dp(8)));
        int above = Math.round(y + 6 * cell) - mh;               // 병아리 머리 위에(자리가 없으면 아래에)
        int below = Math.round(y + bh - 2 * cell);
        mp.y = above >= top + dp(4) ? above : clampI(below, top + dp(4), Math.max(top + dp(4), bottom - mh - dp(4)));
        try {
            wm.addView(box, mp);
            quickMenu = box;
        } catch (Exception ignored) {
        }
    }

    void closeQuickMenu() {
        if (quickMenu == null) return;
        try {
            wm.removeView(quickMenu);
        } catch (Exception ignored) {
        }
        quickMenu = null;
    }

    LinearLayout row(Context c) {
        LinearLayout r = new LinearLayout(c);
        r.setGravity(Gravity.CENTER_VERTICAL);
        r.setMinimumHeight(dp(46));
        r.setPadding(dp(10), 0, dp(4), 0);
        return r;
    }

    TextView text(Context c, String s, int sp, String color) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        t.setTextColor(Color.parseColor(color));
        return t;
    }

    View line(Context c) {
        View v = new View(c);
        v.setBackgroundColor(Color.parseColor(LINE));
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, Math.max(1, dp(1)));
        p.setMargins(dp(6), 0, dp(6), 0);
        v.setLayoutParams(p);
        return v;
    }

    LinearLayout item(Context c, String label, String tail, String color, View.OnClickListener on) {
        LinearLayout r = row(c);
        r.addView(text(c, label, 15, color), new LinearLayout.LayoutParams(0, -2, 1));
        if (tail != null) {
            TextView t = text(c, tail, 13, SOFT);
            t.setPadding(0, 0, dp(8), 0);
            r.addView(t);
        }
        TypedValue tv = new TypedValue();                        // 누를 때 살짝 물결
        if (c.getTheme().resolveAttribute(android.R.attr.selectableItemBackground, tv, true)) r.setForeground(c.getDrawable(tv.resourceId));
        r.setOnClickListener(on);
        return r;
    }

    /** 위치 고정 켜기·끄기(설정 화면과 같은 값) — 켜면 지금 자리에서 바로 멈춤 */
    void applyStill(boolean on) {
        Store.prefs(this).edit().putBoolean("still", on).apply();
        loadSettings(false);
        Toast.makeText(this, on ? "이 자리에 가만히 있을게요" : "다시 돌아다닐게요", Toast.LENGTH_SHORT).show();
    }

    /** 잠시 숨기기 — mins 분 뒤(-1 이면 오늘 자정)에 저절로 다시 나옴. 알림의 「부르기」나 메모장을 열면 바로 나옴. */
    void hideFor(long mins, String label) {
        closeQuickMenu();
        long until;
        if (mins < 0) {
            Calendar k = Calendar.getInstance();
            k.add(Calendar.DAY_OF_MONTH, 1);
            k.set(Calendar.HOUR_OF_DAY, 0);
            k.set(Calendar.MINUTE, 0);
            k.set(Calendar.SECOND, 0);
            k.set(Calendar.MILLISECOND, 0);
            until = k.getTimeInMillis();
        } else {
            until = System.currentTimeMillis() + mins * 60000;
        }
        hideUntil = until;
        Store.prefs(this).edit().putLong("hideUntil", until).apply();
        sleeping = false;
        closeFloat();
        checkVisible();
        Toast.makeText(this, (mins < 0 ? "자정까지" : label + " 동안") + " 숨어 있을게요. 알림의 「부르기」로 바로 부를 수 있어요",
                Toast.LENGTH_LONG).show();
    }

    void unhide() {
        if (hideUntil == 0) return;
        hideUntil = 0;
        Store.prefs(this).edit().remove("hideUntil").apply();
    }

    /** 재우기 — 그 자리에서 잠듦(톡 하면 깸) */
    void goSleep() {
        if (floatOpen) return;
        flight = null;
        then = null;
        toPerch = false;
        if (!still) {
            x = clampX(x);
            y = clampY(y);
            floor = y;
        }
        state = "stand";
        sleeping = true;
    }

    // ------------------------------------------------------------ 손가락

    class BirdView extends View {
        final int slop;
        float downX, downY, startX, startY;
        boolean moved, longDone;
        long lastTap;
        final Runnable single = BirdService.this::toggleFloat;
        final Runnable longPress = () -> {
            if (moved) return;
            longDone = true;
            h.removeCallbacks(single);
            performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
            showQuickMenu();
        };

        BirdView(Context c) {
            super(c);
            slop = ViewConfiguration.get(c).getScaledTouchSlop();
        }

        @Override
        protected void onDraw(Canvas c) {
            c.drawBitmap(frame(frameName, frameIdx), 0, 0, null);
        }

        @Override
        public boolean onTouchEvent(MotionEvent e) {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    downX = e.getRawX();
                    downY = e.getRawY();
                    startX = x;
                    startY = y;
                    moved = false;
                    longDone = false;
                    closeQuickMenu();
                    h.postDelayed(longPress, ViewConfiguration.getLongPressTimeout());
                    return true;
                case MotionEvent.ACTION_CANCEL:
                    h.removeCallbacks(longPress);
                    return true;
                case MotionEvent.ACTION_MOVE:
                    if (!moved && Math.hypot(e.getRawX() - downX, e.getRawY() - downY) < slop) return true;
                    moved = true;
                    h.removeCallbacks(longPress);
                    sleeping = false;                                // 자다가 끌려가면 깸
                    flight = null;
                    then = null;
                    state = "drag";
                    x = startX + e.getRawX() - downX;
                    y = startY + e.getRawY() - downY;
                    show("drag", 0);
                    place();
                    try {
                        wm.updateViewLayout(this, lp);
                    } catch (Exception ignored) {
                    }
                    return true;
                case MotionEvent.ACTION_UP:
                    h.removeCallbacks(longPress);
                    if (longDone) return true;                       // 꾹 눌러 숨긴 뒤 손을 뗌
                    if (moved) {
                        if (still) {                                 // 가만히 있기: 놓은 자리에 그대로 두고, 그 자리를 저장(껐다 켜도 · 메모장을 열고 닫아도 여기로 옴)
                            x = clampX(x);
                            y = clampY(y);
                            setRest();
                            state = "stand";
                            show("stand", 0);
                            place();
                            try {
                                wm.updateViewLayout(this, lp);
                            } catch (Exception ignored) {
                            }
                            return true;
                        }
                        landHere();                                  // 놓은 자리에 그대로 앉아서 거기서 놂(바닥으로 내려가지 않음)
                        return true;
                    }
                    if (sleeping) {                                  // 재우기 중이면 톡 = 깨우기만(메모장은 열지 않음)
                        sleeping = false;
                        if (!still) wake();
                        return true;
                    }
                    long now = System.currentTimeMillis();
                    calledUntil = 0;
                    if ("wait".equals(state)) state = "stand";
                    if ("doze".equals(state)) wake();                // 졸 때 누르면 깨기(메모장은 그대로 열림)
                    if (now - lastTap < 320) {                       // 두 번 톡톡 = 새 쪽지로 메모장
                        h.removeCallbacks(single);
                        lastTap = 0;
                        openFloat(true);
                    } else {                                        // 한 번 톡 = 메모장 띄우기/닫기
                        lastTap = now;
                        h.postDelayed(single, 320);
                    }
                    return true;
                default:
                    return true;
            }
        }
    }
}

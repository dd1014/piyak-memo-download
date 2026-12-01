package com.piyak.memo;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.widget.RemoteViews;

import org.json.JSONObject;

/** 홈 화면 쪽지 위젯 — 고른 쪽지 한 장을 줄노트 종이에 그려 보여 준다. 누르면 그 쪽지가 열린다. */
public class Widget extends AppWidgetProvider {
    static final String ACTION_OPEN = "com.piyak.memo.OPEN";
    static final String ACTION_NEW = "com.piyak.memo.NEW";
    static final String ACTION_MIDNIGHT = "com.piyak.memo.MIDNIGHT";

    @Override
    public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        for (int id : ids) update(c, m, id);
    }

    @Override
    public void onReceive(Context c, Intent i) {
        super.onReceive(c, i);
        if (i != null && ACTION_MIDNIGHT.equals(i.getAction())) updateAll(c);          // 날이 바뀌면 D-숫자를 다시 그림
    }

    /** 다음 날 0시 1분에 위젯을 다시 그리게 알람을 건다(정확한 시각이 아니어도 돼서 권한이 필요 없는 알람). */
    static void scheduleMidnight(Context c) {
        try {
            AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
            if (am == null) return;
            long t = java.time.LocalDate.now().plusDays(1).atStartOfDay(java.time.ZoneId.systemDefault())
                    .toInstant().toEpochMilli() + 60_000L;
            PendingIntent pi = PendingIntent.getBroadcast(c, 77, new Intent(c, Widget.class).setAction(ACTION_MIDNIGHT),
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            am.set(AlarmManager.RTC, t, pi);
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onAppWidgetOptionsChanged(Context c, AppWidgetManager m, int id, Bundle o) {
        update(c, m, id);                                            // 크기를 바꾸면 다시 그림
    }

    @Override
    public void onDeleted(Context c, int[] ids) {
        for (int id : ids) Store.unbind(c, id);
    }

    static void updateAll(Context c) {
        AppWidgetManager m = AppWidgetManager.getInstance(c);
        for (int id : m.getAppWidgetIds(new ComponentName(c, Widget.class))) update(c, m, id);
    }

    static void update(Context c, AppWidgetManager m, int id) {
        try {
            Bundle o = m.getAppWidgetOptions(id);
            float density = c.getResources().getDisplayMetrics().density;
            int wdp = o.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 0);
            int hdp = o.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 0);
            if (wdp <= 0) wdp = 170;
            if (hdp <= 0) hdp = 170;
            float scale = Math.min(density, 1000f / Math.max(wdp, hdp));   // 그림이 너무 크지 않게
            int w = Math.round(wdp * scale), h = Math.round(hdp * scale);

            String noteId = Store.bound(c, id);
            JSONObject note = Store.note(c, noteId);
            Bitmap bmp = Render.widget(c, w, h, scale, note, noteId, Store.db(c).optJSONObject("settings"));

            RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget);
            v.setImageViewBitmap(R.id.img, bmp);

            Intent open;
            if (note != null) {
                open = new Intent(c, MainActivity.class).setAction(ACTION_OPEN).putExtra("noteId", noteId);
            } else {                                                  // 쪽지가 없으면 다시 고르기
                open = new Intent(c, ConfigActivity.class).setAction(AppWidgetManager.ACTION_APPWIDGET_CONFIGURE)
                        .putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id);
            }
            open.setData(Uri.parse("piyak://widget/" + id + "/open"));
            open.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            v.setOnClickPendingIntent(R.id.img, PendingIntent.getActivity(c, id * 2, open,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));

            Intent add = new Intent(c, MainActivity.class).setAction(ACTION_NEW)
                    .setData(Uri.parse("piyak://widget/" + id + "/new")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            v.setOnClickPendingIntent(R.id.add, PendingIntent.getActivity(c, id * 2 + 1, add,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
            m.updateAppWidget(id, v);
            scheduleMidnight(c);
        } catch (Exception ignored) {
            // 위젯 하나가 실패해도 앱은 계속
        }
    }
}

package com.piyak.memo;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.HashSet;
import java.util.Set;

/**
 * ⏰ 쪽지 알림(2.6~). 쪽지의 remind(밀리초)마다 AlarmManager 알람을 맞추고(sync),
 * 시간이 되면(onReceive) 알림을 띄우고 홈 화면 병아리가 그 쪽지를 물고 화면 가운데로 온다.
 * sync 는 화면이 쪽지를 저장할 때마다 · 앱을 켤 때 · 휴대폰을 켜거나 앱이 업데이트될 때(BootReceiver) 부른다.
 */
public class Reminders extends BroadcastReceiver {
    static final String CHANNEL = "remind";
    static final String ACTION = "com.piyak.memo.REMIND";

    static PendingIntent pending(Context c, String id, long at, boolean create) {
        Intent i = new Intent(c, Reminders.class).setAction(ACTION)
                .setData(Uri.parse("piyak://remind/" + Uri.encode(id)))   // 쪽지마다 다른 알람
                .putExtra("id", id).putExtra("at", at);
        int flags = PendingIntent.FLAG_IMMUTABLE | (create ? PendingIntent.FLAG_UPDATE_CURRENT : PendingIntent.FLAG_NO_CREATE);
        return PendingIntent.getBroadcast(c, 0, i, flags);
    }

    /** 저장된 쪽지대로 알람을 맞추고, 없어진 알림은 취소 */
    static synchronized void sync(Context c) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        long now = System.currentTimeMillis();
        Set<String> want = new HashSet<>();
        JSONArray a = Store.notes(c);
        for (int k = 0; k < a.length(); k++) {
            JSONObject n = a.optJSONObject(k);
            if (n == null) continue;
            long at = n.optLong("remind", 0);
            String id = n.optString("id", "");
            if (at <= now || id.isEmpty()) continue;
            want.add(id + "@" + at);
        }
        Set<String> had = new HashSet<>(Store.prefs(c).getStringSet("reminds", new HashSet<>()));
        for (String key : had) {
            if (want.contains(key)) continue;
            int p = key.lastIndexOf('@');
            PendingIntent pi = pending(c, key.substring(0, p), 0, false);
            if (pi != null) {
                am.cancel(pi);
                pi.cancel();
            }
        }
        for (String key : want) {
            if (had.contains(key)) continue;                      // 이미 맞춰 둠
            int p = key.lastIndexOf('@');
            String id = key.substring(0, p);
            long at = Long.parseLong(key.substring(p + 1));
            PendingIntent pi = pending(c, id, at, true);
            try {
                if (Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms())
                    am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
                else
                    am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);   // 정확한 알람 허용이 없으면 조금 늦을 수 있음
            } catch (SecurityException e) {
                am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
            }
        }
        Store.prefs(c).edit().putStringSet("reminds", want).apply();
    }

    @Override
    public void onReceive(Context c, Intent i) {
        String act = i.getAction();
        if (!ACTION.equals(act)) return;
        String id = i.getStringExtra("id");
        long at = i.getLongExtra("at", 0);
        JSONObject n = Store.note(c, id);
        if (n == null) return;                                    // 지운 쪽지
        long now = n.optLong("remind", 0);
        if (now != 0 && now != at) return;                         // 시간을 바꿨음(새 알람이 따로 옴)
        notify(c, id, n.optString("text", ""));
        BirdService s = BirdService.self;
        if (s != null) s.deliver(id);                              // 홈 화면 병아리가 쪽지를 물고 옴
    }

    static void notify(Context c, String id, String text) {
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        NotificationChannel ch = new NotificationChannel(CHANNEL, "쪽지 알림", NotificationManager.IMPORTANCE_HIGH);
        ch.setDescription("⏰ 알림을 맞춘 쪽지");
        nm.createNotificationChannel(ch);
        String title = Store.title(text);
        StringBuilder body = new StringBuilder();
        boolean first = true;
        for (String l : text.split("\n")) {
            if (l.trim().isEmpty()) continue;
            if (first) {
                first = false;
                continue;
            }
            if (body.length() > 0) body.append("\n");
            body.append(l.trim());
        }
        Intent open = new Intent(c, MainActivity.class).setAction(Widget.ACTION_OPEN).putExtra("noteId", id)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        PendingIntent pi = PendingIntent.getActivity(c, id.hashCode(), open,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Notification no = new Notification.Builder(c, CHANNEL)
                .setSmallIcon(R.drawable.ic_stat)
                .setContentTitle("⏰ " + title)
                .setContentText(body.length() > 0 ? body.toString() : "삐약이가 쪽지를 물고 왔어요")
                .setStyle(new Notification.BigTextStyle().bigText(body.length() > 0 ? body.toString() : "삐약이가 쪽지를 물고 왔어요"))
                .setContentIntent(pi)
                .setAutoCancel(true)
                .setCategory(Notification.CATEGORY_REMINDER)
                .build();
        try {
            nm.notify("remind", id.hashCode(), no);
        } catch (SecurityException ignored) {                       // 알림 허용이 없음
        }
    }
}

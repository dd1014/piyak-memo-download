package com.piyak.memo;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** 휴대폰을 켜면 홈 화면 병아리를 다시 띄운다(켜 둔 경우만). 켤 때 · 앱 업데이트 때 ⏰ 알람도 다시 맞춘다. */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent i) {
        Store.prefs(c).edit().remove("reminds").apply();          // 켜거나 업데이트하면 알람이 지워짐 → ⏰ 다시 다 맞춤
        Reminders.sync(c);
        if (Intent.ACTION_MY_PACKAGE_REPLACED.equals(i.getAction()) && BirdService.running) return;
        if (Store.prefs(c).getBoolean("homeBird", false) && BirdService.canOverlay(c)) {
            try {
                BirdService.start(c);
            } catch (Exception ignored) {
            }
        }
    }
}

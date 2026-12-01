package com.piyak.memo;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;

/**
 * 보이지 않는 징검다리 화면 — 알림 단추·빠른 설정 타일에서 와서 병아리에게 일을 시키고 바로 닫힌다.
 * (액티비티로 거쳐야 알림 줄이 접히고, 앞 화면이라 서비스를 깨울 수 있음)
 */
public class Trampoline extends Activity {

    static PendingIntent pending(Context c, String action, int req) {
        Intent i = new Intent(c, Trampoline.class).setAction(action)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_NO_ANIMATION);
        return PendingIntent.getActivity(c, req, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        String act = getIntent() != null ? getIntent().getAction() : null;
        boolean on = Store.prefs(this).getBoolean("homeBird", false) && BirdService.canOverlay(this);
        if (!on) {                                               // 병아리가 꺼져 있으면 앱을 연다
            startActivity(new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } else {
            Intent i = new Intent(this, BirdService.class).setAction(act);
            if (BirdService.running) startService(i);
            else if (Build.VERSION.SDK_INT >= 26) startForegroundService(i);
            else startService(i);
        }
        finish();
        overridePendingTransition(0, 0);
    }
}

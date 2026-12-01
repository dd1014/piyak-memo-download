package com.piyak.memo;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;

/**
 * 다른 앱의 「공유 → 삐약메모」(2.6~). 받은 글을 맡겨 두고(prefs "share"),
 * 홈 화면 병아리가 켜져 있으면 떠 있는 메모장에 새 쪽지로, 아니면 앱을 열어 새 쪽지로 쓴다(화면이 takeShare 로 가져감).
 */
public class ShareActivity extends Activity {
    static final String ACTION_SHARE = "com.piyak.memo.SHARE";

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        Intent in = getIntent();
        String text = in != null ? in.getStringExtra(Intent.EXTRA_TEXT) : null;
        String subject = in != null ? in.getStringExtra(Intent.EXTRA_SUBJECT) : null;
        if (text == null) text = "";
        if (subject != null && !subject.trim().isEmpty() && !text.contains(subject.trim()))
            text = subject.trim() + "\n" + text;                    // 인터넷 공유: 제목 + 주소
        if (!text.trim().isEmpty()) {
            Store.prefs(this).edit().putString("share", text).apply();
            boolean bird = Store.prefs(this).getBoolean("homeBird", false) && BirdService.canOverlay(this);
            if (bird) {
                Intent i = new Intent(this, BirdService.class).setAction(BirdService.ACT_SHARE);
                if (BirdService.running) startService(i);
                else if (Build.VERSION.SDK_INT >= 26) startForegroundService(i);
                else startService(i);
            } else {
                startActivity(new Intent(this, MainActivity.class).setAction(ACTION_SHARE)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            }
        }
        finish();
        overridePendingTransition(0, 0);
    }

    /** 화면이 맡겨 둔 글을 가져감(한 번만) */
    static String take(android.content.Context c) {
        String t = Store.prefs(c).getString("share", "");
        Store.prefs(c).edit().remove("share").apply();
        return t;
    }
}

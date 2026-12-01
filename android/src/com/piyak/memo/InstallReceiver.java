package com.piyak.memo;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;

/**
 * 앱 안 「업데이트」로 시작한 apk 설치(PackageInstaller)의 결과.
 * 사용자 확인이 필요하면 안드로이드 설치 화면을 띄우고, 실패하면 이유를 화면의 알림 줄에 보여 준다.
 */
public class InstallReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context ctx, Intent i) {
        int st = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        String msg = i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE);
        MainActivity m = MainActivity.self;
        if (st == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent confirm = i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (confirm == null) return;
            if (m != null) m.runOnUiThread(() -> m.startActivity(confirm));
            else ctx.startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            return;
        }
        if (st == PackageInstaller.STATUS_SUCCESS) return;               // 보통은 새 앱으로 바뀌며 여기까지 안 옴
        boolean cancel = st == PackageInstaller.STATUS_FAILURE_ABORTED;
        String why = cancel ? "설치를 취소했어요" : (msg == null || msg.isEmpty() ? "알 수 없는 이유" : msg) + " (" + st + ")";
        if (m != null) m.installResult(cancel ? "installCancel" : "installFail", why);
    }
}

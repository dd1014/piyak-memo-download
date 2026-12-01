package com.piyak.memo;

import android.annotation.SuppressLint;
import android.content.Intent;
import android.os.Build;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;

/** 빠른 설정 타일 「삐약메모」 — 어느 앱에서든 알림 줄을 내려 한 번 누르면 떠 있는 메모장. */
public class PiyakTile extends TileService {

    @Override
    public void onStartListening() {
        Tile t = getQsTile();
        if (t == null) return;
        t.setState(Tile.STATE_ACTIVE);
        t.setLabel("삐약메모");
        t.updateTile();
    }

    @SuppressLint("StartActivityAndCollapseDeprecated")
    @SuppressWarnings("deprecation")
    @Override
    public void onClick() {
        if (Build.VERSION.SDK_INT >= 34) {
            startActivityAndCollapse(Trampoline.pending(this, BirdService.ACT_FLOAT, 4));
        } else {
            startActivityAndCollapse(new Intent(this, Trampoline.class).setAction(BirdService.ACT_FLOAT)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_NO_ANIMATION));
        }
    }
}

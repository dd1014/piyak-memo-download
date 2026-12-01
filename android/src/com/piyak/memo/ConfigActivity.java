package com.piyak.memo;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.util.TypedValue;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ArrayAdapter;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** 위젯을 놓을 때(또는 다시 고를 때): 붙일 쪽지를 고른다. 맨 위는 「새 쪽지 만들기」. */
public class ConfigActivity extends Activity {
    static final int INK = Color.parseColor("#6b4a2a");
    int widgetId = AppWidgetManager.INVALID_APPWIDGET_ID;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        setResult(RESULT_CANCELED);
        widgetId = getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID);
        if (widgetId == AppWidgetManager.INVALID_APPWIDGET_ID) {
            finish();
            return;
        }
        int bg = Color.parseColor("#fff8e7");
        getWindow().setStatusBarColor(bg);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR);

        // 쪽지 목록(최근 고친 것부터)
        JSONArray all = Store.notes(this);
        List<JSONObject> notes = new ArrayList<>();
        for (int i = 0; i < all.length(); i++) if (all.optJSONObject(i) != null) notes.add(all.optJSONObject(i));
        notes.sort((x, y) -> y.optString("updated").compareTo(x.optString("updated")));
        List<String> labels = new ArrayList<>();
        labels.add("＋  새 쪽지 만들기");
        for (JSONObject n : notes) labels.add(Store.title(n.optString("text")));

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bg);
        int pad = dp(20);
        root.setPadding(pad, pad, pad, pad);
        TextView title = new TextView(this);
        title.setText("위젯에 붙일 쪽지를 고르세요");
        title.setTextColor(INK);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setPadding(0, 0, 0, dp(12));
        root.addView(title);
        if (notes.isEmpty()) {
            TextView hint = new TextView(this);
            hint.setText("아직 쪽지가 없어요. 새 쪽지를 만들면 위젯에 바로 붙어요.");
            hint.setTextColor(INK);
            hint.setPadding(0, 0, 0, dp(8));
            root.addView(hint);
        }
        ListView list = new ListView(this);
        list.setDivider(new android.graphics.drawable.ColorDrawable(Color.parseColor("#f1d27e")));
        list.setDividerHeight(dp(1));
        list.setAdapter(new ArrayAdapter<String>(this, android.R.layout.simple_list_item_1, labels) {
            @Override
            public View getView(int pos, View cv, ViewGroup parent) {
                TextView t = (TextView) super.getView(pos, cv, parent);
                t.setTextColor(INK);
                t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
                t.setTypeface(pos == 0 ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
                t.setMinHeight(dp(56));
                return t;
            }
        });
        list.setOnItemClickListener((parent, view, pos, idL) -> {
            if (pos == 0) {                                          // 새 쪽지: 앱에서 만들고 이 위젯에 붙임
                Intent i = new Intent(this, MainActivity.class).setAction(Widget.ACTION_NEW)
                        .putExtra("widgetId", widgetId)
                        .setData(Uri.parse("piyak://widget/" + widgetId + "/config-new"))
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                Store.bind(this, widgetId, "");
                done();
                startActivity(i);
            } else {
                Store.bind(this, widgetId, notes.get(pos - 1).optString("id"));
                done();
            }
        });
        root.addView(list, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        setContentView(root);
    }

    void done() {
        Widget.update(this, AppWidgetManager.getInstance(this), widgetId);
        setResult(RESULT_OK, new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, widgetId));
        finish();
    }

    int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}

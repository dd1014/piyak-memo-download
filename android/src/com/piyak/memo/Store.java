package com.piyak.memo;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

/** 위젯이 읽는 쪽지 사본(웹앱이 저장할 때마다 넘겨 줌) + 위젯 번호 → 쪽지 번호 */
final class Store {
    private Store() {}

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("piyak", Context.MODE_PRIVATE);
    }

    static void saveDb(Context c, String json) {
        prefs(c).edit().putString("db", json).apply();
    }

    static JSONObject db(Context c) {
        try {
            return new JSONObject(prefs(c).getString("db", "{}"));
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    static JSONArray notes(Context c) {
        JSONArray a = db(c).optJSONArray("notes");
        return a != null ? a : new JSONArray();
    }

    static JSONObject note(Context c, String id) {
        if (id == null) return null;
        JSONArray a = notes(c);
        for (int i = 0; i < a.length(); i++) {
            JSONObject n = a.optJSONObject(i);
            if (n != null && id.equals(n.optString("id"))) return n;
        }
        return null;
    }

    static void bind(Context c, int widgetId, String noteId) {
        prefs(c).edit().putString("w" + widgetId, noteId).apply();
    }

    static String bound(Context c, int widgetId) {
        return prefs(c).getString("w" + widgetId, null);
    }

    static void unbind(Context c, int widgetId) {
        prefs(c).edit().remove("w" + widgetId).apply();
    }

    /** 쪽지 첫 줄(제목) */
    static String title(String text) {
        if (text != null) {
            for (String l : text.split("\n")) {
                if (!l.trim().isEmpty()) return l.trim();
            }
        }
        return "빈 쪽지";
    }
}

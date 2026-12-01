package com.piyak.memo;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.Typeface;
import android.text.Layout;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.StaticLayout;
import android.text.TextPaint;
import android.text.style.StyleSpan;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

/** 위젯 한 장 그리기 — 웹앱 drawPaper() 와 같은 종이 장식 + 줄노트 글 + 오른쪽 아래 병아리. */
final class Render {
    private Render() {}

    private static JSONObject sprites;

    /** assets/web/sprites.js(웹앱과 같은 그림 데이터)를 읽는다. */
    static synchronized JSONObject sprites(Context c) {
        if (sprites == null) {
            try (InputStream in = c.getAssets().open("web/sprites.js")) {
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                int n;
                while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                String t = new String(out.toByteArray(), StandardCharsets.UTF_8);
                sprites = new JSONObject(t.substring(t.indexOf('{'), t.lastIndexOf('}') + 1));
            } catch (Exception e) {
                sprites = new JSONObject();
            }
        }
        return sprites;
    }

    static int color(String hex) {
        try {
            return Color.parseColor(hex);
        } catch (Exception e) {
            return Color.MAGENTA;
        }
    }

    /** 칸 그림 한 장: rows 의 글자마다 pal 색으로 u×u 네모. maxRows 줄까지만. */
    static void pix(Canvas cv, JSONArray rows, JSONObject pal, float x0, float y0, float u, int maxRows, Paint p) {
        if (rows == null) return;
        for (int y = 0; y < Math.min(rows.length(), maxRows); y++) {
            String r = rows.optString(y);
            for (int x = 0; x < r.length(); x++) {
                char ch = r.charAt(x);
                if (ch == '.') continue;
                String hex = pal.optString(String.valueOf(ch), null);
                if (hex == null) continue;
                p.setColor(color(hex));
                cv.drawRect(x0 + x * u, y0 + y * u, x0 + (x + 1) * u, y0 + (y + 1) * u, p);
            }
        }
    }

    static Bitmap widget(Context c, int w, int h, float dens, JSONObject note, String noteId, JSONObject settings) {
        Bitmap b = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);   // 처음엔 투명
        Canvas cv = new Canvas(b);
        JSONObject S = sprites(c);
        JSONObject P = themed(S.optJSONObject("paper"), note);
        int paperColor = color(P.optString("paperColor", "#fdf5e6"));
        int ink = color(P.optString("ink", "#6b4a2a"));
        Paint p = new Paint();
        p.setAntiAlias(false);

        // 홈 화면은 위젯 모서리를 둥글게 깎는다 → 쪽지를 안쪽으로 들여 그려서 테두리 모서리가 잘리지 않게 한다
        int M = Math.round(8 * dens);
        cv.translate(M, M);
        w -= 2 * M;
        h -= 2 * M;

        int U = Math.max(2, Math.round(1.5f * dens));                 // 장식 픽셀 한 칸
        int wu = w / U, hu = h / U;
        p.setColor(paperColor);                                       // 종이: 테두리 안쪽만 칠하고 모서리 계단 바깥은 투명
        cv.drawRect(U, U, (wu - 1) * U, (hu - 1) * U, p);
        p.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.CLEAR));
        int[][] cut = {{1, 1}, {2, 1}, {3, 1}, {1, 2}, {1, 3}};
        for (int fx = 0; fx < 2; fx++) {
            for (int fy = 0; fy < 2; fy++) {
                for (int[] s : cut) {
                    int x = fx == 1 ? wu - 1 - s[0] : s[0], y = fy == 1 ? hu - 1 - s[1] : s[1];
                    cv.drawRect(x * U, y * U, (x + 1) * U, (y + 1) * U, p);
                }
            }
        }
        p.setXfermode(null);
        paper(cv, P, w, h, U, p);

        // 병아리(고른 캐릭터) — 오른쪽 아래 꽃밭 옆에 서 있기
        String ch = settings != null ? settings.optString("char", "chick") : "chick";
        JSONObject chars = S.optJSONObject("chars");
        JSONObject frames = chars != null ? chars.optJSONObject(ch) : null;
        if (frames == null) frames = S.optJSONObject("frames");
        float cu = Math.max(2, Math.round(U * 0.75f));
        if (frames != null && w > 60 * U && h > 50 * U) {
            JSONArray stand = frames.optJSONArray("stand");
            JSONArray rows = stand != null ? stand.optJSONArray(0) : null;
            float bx = w - 8 * U - 29 * cu, by = h - 6 * U - 29 * cu;
            pix(cv, rows, S.optJSONObject("pal"), bx, by, cu, 29, p);
        }

        // 디데이 표: 해(가운데 위) 왼쪽 빈 자리에 작은 알약. 자리가 좁으면 글자를 줄인다
        String[] dd = dday(note);
        if (dd != null) {
            float bl = 11 * U, bt = 6 * U, bh = 11 * U;
            float avail = (wu / 2f - 5) * U - bl - U;
            TextPaint bp = new TextPaint(Paint.ANTI_ALIAS_FLAG);
            bp.setTypeface(Typeface.DEFAULT_BOLD);
            float fsz = 7.5f * U, padX = 2 * U;
            bp.setTextSize(fsz);
            while (bp.measureText(dd[0]) + 2 * padX > avail && fsz > 4.5f * U) {
                fsz -= 0.5f * U;
                bp.setTextSize(fsz);
            }
            float bw = bp.measureText(dd[0]) + 2 * padX;
            Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
            fill.setColor(color(dd[1]));
            cv.drawRoundRect(bl, bt, bl + bw, bt + bh, 2 * U, 2 * U, fill);
            bp.setColor(color(dd[2]));
            Paint.FontMetrics bm = bp.getFontMetrics();
            cv.drawText(dd[0], bl + padX, bt + bh / 2f - (bm.ascent + bm.descent) / 2f, bp);
        }

        // 글(첫 줄 굵게) + 줄
        String text;
        if (note != null) {
            text = note.optString("text");
            if (text.trim().isEmpty()) text = "빈 쪽지";
        } else if (noteId == null) {
            text = "눌러서 붙일 쪽지를 고르세요";
        } else if (noteId.isEmpty()) {
            text = "새 쪽지를 쓰면\n여기에 보여요";
        } else {
            text = "이 쪽지는 지워졌어요\n눌러서 다른 쪽지를 고르세요";
        }
        int size = settings != null ? settings.optInt("size", 18) : 18;
        float fs = size * 0.78f * dens;
        TextPaint tp = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        tp.setColor(ink);
        tp.setTextSize(fs);
        String font = settings != null ? settings.optString("font", "gothic") : "gothic";
        tp.setTypeface("myeongjo".equals(font) ? Typeface.SERIF : "mono".equals(font) ? Typeface.MONOSPACE : Typeface.DEFAULT);

        float left = 11 * U, right = w - 11 * U, top = 18 * U, bottom = h - 25 * U;
        if (bottom - top < fs * 2) bottom = h - 8 * U;               // 아주 작은 위젯이면 아래 꽃밭까지 씀
        int width = Math.max(10, Math.round(right - left));
        Paint.FontMetricsInt fm = tp.getFontMetricsInt();
        int natural = fm.descent - fm.ascent;
        float lh = fs * 1.75f;
        float add = Math.max(0, lh - natural);

        SpannableStringBuilder sp = new SpannableStringBuilder(text);
        int start = 0;
        while (start < text.length() && text.charAt(start) == '\n') start++;
        int end = text.indexOf('\n', start);
        if (end < 0) end = text.length();
        if (end > start) sp.setSpan(new StyleSpan(Typeface.BOLD), start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        StaticLayout layout = StaticLayout.Builder.obtain(sp, 0, sp.length(), tp, width)
                .setAlignment(Layout.Alignment.ALIGN_NORMAL)
                .setLineSpacing(add, 1f)
                .setIncludePad(false)
                .build();

        Paint rule = new Paint();
        rule.setColor(color(P.optString("rule", "#f1d27e")));
        float rw = Math.max(1f, dens * 0.6f);
        for (float y = top + lh - rw; y < bottom; y += lh) cv.drawRect(left, y, right, y + rw, rule);

        cv.save();
        cv.clipRect(left, top, right, bottom);
        cv.translate(left, top + add * 0.55f);
        layout.draw(cv);
        cv.restore();
        return b;
    }

    /** note.dday("yyyy-MM-dd") → {표 글자, 바탕색, 글자색}. 날짜가 없거나 잘못됐으면 null.
     *  8일 이상 노랑 · 7일 이내 주황 · 당일 금색 · 지난 뒤 회색(웹앱 app.js 의 ddayInfo 와 같은 기준) */
    static String[] dday(JSONObject note) {
        if (note == null) return null;
        String s = note.optString("dday", "");
        if (s.isEmpty()) return null;
        try {
            long n = java.time.temporal.ChronoUnit.DAYS.between(java.time.LocalDate.now(), java.time.LocalDate.parse(s));
            if (n < 0) return new String[]{"D+" + (-n), "#d9d5cb", "#6a6558"};
            if (n == 0) return new String[]{"D-day", "#ffc400", "#5a3a00"};
            if (n <= 7) return new String[]{"D-" + n, "#ff8a5c", "#ffffff"};
            return new String[]{"D-" + n, "#ffe7a0", "#7a4a10"};
        } catch (Exception e) {
            return null;
        }
    }

    /** 쪽지 색(note.color → paper.colors) 을 종이·테두리·줄 색에 덮어쓴 사본. 모르는 색이면 크림(원래 값) */
    static JSONObject themed(JSONObject P, JSONObject note) {
        if (P == null) return new JSONObject();
        JSONObject colors = P.optJSONObject("colors");
        JSONObject th = colors != null && note != null ? colors.optJSONObject(note.optString("color", "cream")) : null;
        if (th == null) return P;
        try {
            JSONObject t = new JSONObject(P.toString());
            t.put("paperColor", th.optString("paper", P.optString("paperColor")));
            t.put("outer", th.optString("outer", P.optString("outer")));
            t.put("inner", th.optString("inner", P.optString("inner")));
            t.put("rule", th.optString("rule", P.optString("rule")));
            return t;
        } catch (org.json.JSONException e) {
            return P;
        }
    }

    /** 노란 이중 테두리 · 모서리 분홍 마름모 · 해 · 아래 꽃밭 (웹앱 drawPaper 와 같은 칸 위치) */
    static void paper(Canvas cv, JSONObject P, int w, int h, int U, Paint p) {
        int wu = w / U, hu = h / U;
        int outer = color(P.optString("outer", "#ffd65a")), inner = color(P.optString("inner", "#ffe28a"));
        JSONObject pal = P.optJSONObject("pal");
        if (pal == null) pal = new JSONObject();
        rect(cv, p, U, 4, 1, wu - 5, 2, outer);
        rect(cv, p, U, 4, hu - 3, wu - 5, hu - 2, outer);
        rect(cv, p, U, 1, 4, 2, hu - 5, outer);
        rect(cv, p, U, wu - 3, 4, wu - 2, hu - 5, outer);
        rect(cv, p, U, 9, 5, wu - 10, 5, inner);
        rect(cv, p, U, 9, hu - 6, wu - 10, hu - 6, inner);
        rect(cv, p, U, 5, 9, 5, hu - 10, inner);
        rect(cv, p, U, wu - 6, 9, wu - 6, hu - 10, inner);
        int[][] steps = {{2, 2}, {3, 2}, {2, 3}, {3, 3}};
        int[][] diag = {{8, 6}, {7, 7}, {6, 8}};
        for (int fx = 0; fx < 2; fx++) {
            for (int fy = 0; fy < 2; fy++) {
                for (int[] s : steps) {
                    int x = fx == 1 ? wu - 1 - s[0] : s[0], y = fy == 1 ? hu - 1 - s[1] : s[1];
                    rect(cv, p, U, x, y, x, y, outer);
                }
                for (int[] s : diag) {
                    int x = fx == 1 ? wu - 1 - s[0] : s[0], y = fy == 1 ? hu - 1 - s[1] : s[1];
                    rect(cv, p, U, x, y, x, y, inner);
                }
                int dx = fx == 1 ? Math.min(wu - 5, wu - 7) : 4, dy = fy == 1 ? Math.min(hu - 5, hu - 7) : 4;
                pix(cv, P.optJSONArray("diamond"), pal, dx * U, dy * U, U, 99, p);
            }
        }
        pix(cv, P.optJSONArray("sun"), pal, (wu / 2 - 5) * U, 6 * U, U, 99, p);
        if (hu > 60) {                                                   // 충분히 높을 때만 아래 꽃밭
            int by = hu - 25;
            pix(cv, P.optJSONArray("flower"), pal, 9 * U, (by + 9) * U, U, 99, p);
            pix(cv, P.optJSONArray("flowerS"), pal, 18 * U, (by + 13) * U, U, 99, p);
            pix(cv, P.optJSONArray("heart"), pal, 17 * U, (by + 3) * U, U, 99, p);
            pix(cv, P.optJSONArray("spark"), pal, 9 * U, (by + 4) * U, U, 99, p);
            pix(cv, P.optJSONArray("spark"), pal, 26 * U, (by + 9) * U, U, 99, p);
        }
    }

    static void rect(Canvas cv, Paint p, int U, int x0, int y0, int x1, int y1, int col) {
        p.setColor(col);
        cv.drawRect(x0 * U, y0 * U, (x1 + 1) * U, (y1 + 1) * U, p);
    }
}

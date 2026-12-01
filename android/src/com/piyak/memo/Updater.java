package com.piyak.memo;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/**
 * 앱 안 「업데이트」(2.5~, 우리 집 앱과 같은 방식).
 * 새 판 정보 apk.txt 와 apk 파일은 GitHub 공개 저장소 dd1014/piyak-memo-release 의 가장 새 릴리즈에 있다
 * (android/release_apk.py 가 올림). apk.txt = 「code」 「name」 「file」 「size」 「sha」 「min」 「url」 줄, 탭으로 나눔.
 */
class Updater {
    static final String INFO_URL = "https://github.com/dd1014/piyak-memo-release/releases/latest/download/apk.txt";

    static class Apk {
        int code, min;
        long size;
        String name = "", file = "", sha = "", url = "";
    }

    static Apk parse(byte[] data) throws IOException {
        Apk a = new Apk();
        for (String line : new String(data, StandardCharsets.UTF_8).split("\n")) {
            String[] t = line.trim().split("\t");
            if (t.length != 2) continue;
            if (t[0].equals("code")) a.code = Integer.parseInt(t[1]);
            else if (t[0].equals("min")) a.min = Integer.parseInt(t[1]);
            else if (t[0].equals("size")) a.size = Long.parseLong(t[1]);
            else if (t[0].equals("name")) a.name = t[1];
            else if (t[0].equals("file")) a.file = t[1];
            else if (t[0].equals("sha")) a.sha = t[1];
            else if (t[0].equals("url")) a.url = t[1];
        }
        if (a.code <= 0 || a.size <= 0 || a.size > 50L * 1024 * 1024 || !a.sha.matches("[0-9a-f]{64}")
                || !a.url.startsWith("https://github.com/dd1014/piyak-memo-release/"))
            throw new IOException("bad apk.txt");
        return a;
    }

    /** 이 앱(versionCode = mine)보다 새 판이 올라가 있으면 그 정보, 없으면 null */
    static Apk latest(int mine) throws Exception {
        byte[] d;
        try {
            d = get(INFO_URL + "?t=" + System.currentTimeMillis());
        } catch (IOException e) {
            if (String.valueOf(e.getMessage()).startsWith("HTTP 404")) return null;   // 아직 올린 판이 없음
            throw e;
        }
        Apk a = parse(d);
        return a.code > mine ? a : null;
    }

    /** 새 apk 받기 — 크기 · 지문(sha256)이 apk.txt 와 맞을 때만 */
    static byte[] download(Apk a) throws Exception {
        byte[] d = get(a.url);
        if (d.length != a.size || !sha256(d).equals(a.sha)) throw new IOException("받은 파일이 목록과 달라요");
        return d;
    }

    static byte[] get(String url) throws IOException {
        for (int hop = 0; hop < 5; hop++) {                  // GitHub 릴리즈 주소는 다른 https 주소로 넘겨줌
            HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(10000);
            c.setReadTimeout(30000);
            c.setUseCaches(false);
            c.setInstanceFollowRedirects(false);
            c.setRequestProperty("Cache-Control", "no-cache");
            try {
                int code = c.getResponseCode();
                if (code / 100 == 3) {
                    String next = c.getHeaderField("Location");
                    if (next == null) throw new IOException("HTTP " + code);
                    URL u = new URL(new URL(url), next);
                    if (!"https".equals(u.getProtocol())) throw new IOException("https 가 아닌 주소");
                    url = u.toString();
                    continue;
                }
                if (code != 200) throw new IOException("HTTP " + code);
                return readAll(c.getInputStream());
            } finally {
                c.disconnect();
            }
        }
        throw new IOException("주소를 너무 많이 넘겨받았어요");
    }

    static byte[] readAll(InputStream in) throws IOException {
        try {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[16384];
            for (int n; (n = in.read(b)) > 0; ) o.write(b, 0, n);
            return o.toByteArray();
        } finally {
            in.close();
        }
    }

    static String sha256(byte[] d) throws Exception {
        StringBuilder s = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(d)) s.append(String.format("%02x", b));
        return s.toString();
    }
}

/* 삐약메모 — 인터넷 없이도 열리게 앱 파일을 기기에 담아 둔다. 파일을 고치면 VERSION 을 올린다. */
const VERSION = "piyak-web-39";
const FILES = ["./", "index.html", "style.css", "app.js", "sprites.js", "manifest.webmanifest",
  "cloud1.png", "cloud2.png", "icons/icon-192.png", "icons/icon-512.png", "icons/maskable-512.png", "icons/apple-touch-icon.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

/* 먼저 담아 둔 것을 보여 주고, 뒤에서 새 판을 받아 다음에 쓴다. */
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(caches.open(VERSION).then(async (cache) => {
    const hit = await cache.match(e.request, { ignoreSearch: true });
    const net = fetch(e.request).then((res) => {
      if (res.ok) cache.put(e.request, res.clone());
      return res;
    }).catch(() => hit);
    return hit || net;
  }));
});

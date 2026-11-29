// Service worker: network first, cache fallback, so the site opens offline with the last data it loaded.
const CACHE = "job-watcher-v3";
const SHELL = [
  "./", "index.html", "browse.html", "market.html", "tracker.html",
  "assets/style.css", "assets/app.js", "manifest.webmanifest",
  "icons/icon-192.png", "icons/icon-512.png",
  "data/status.json", "data/history.csv",
  "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js",
];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(cache =>
    Promise.all(SHELL.map(url => cache.add(new Request(url, { cache: "reload" })).catch(() => {})))));
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const key = req.url.split("?")[0];
    try {
      const res = await fetch(req);
      if (res && (res.ok || res.type === "opaque")) cache.put(key, res.clone());
      return res;
    } catch (err) {
      const hit = await cache.match(key, { ignoreSearch: true }) ||
                  (req.mode === "navigate" ? await cache.match("index.html") : undefined);
      if (hit) return hit;
      throw err;
    }
  })());
});

// Service worker da Vila Dark: guarda só o "casco" do app.
// Nunca guarda chamadas /api/ (dados sempre ao vivo).
const V = "vila-pwa-1";
const CASCO = ["./", "app.css", "app.js", "manifest.webmanifest", "icons/icon-192.png"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(V).then(c => c.addAll(CASCO).catch(() => {})));
  self.skipWaiting();
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.pathname.includes("/api/")) return;
  e.respondWith(fetch(e.request).then(r => {
    const copia = r.clone();
    caches.open(V).then(c => c.put(e.request, copia));
    return r;
  }).catch(() => caches.match(e.request)));
});

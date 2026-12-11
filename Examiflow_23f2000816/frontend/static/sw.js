// Minimal service worker: makes the app installable ("Add to desktop") and caches static assets.
const CACHE = 'emp-static-v1';
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || !url.pathname.startsWith('/static/')) return;
  e.respondWith(caches.open(CACHE).then(async c => {
    const hit = await c.match(e.request);
    const net = fetch(e.request).then(r => { c.put(e.request, r.clone()); return r; }).catch(() => hit);
    return hit || net;
  }));
});

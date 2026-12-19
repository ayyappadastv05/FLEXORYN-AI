/* Flexoryn service worker. It makes the app installable and gives a friendly offline page.
 * It deliberately never stores anything from /api/ or /media/: those responses hold personal data (progress photos, nutrition, tickets),
 * so they are always fetched live and are never kept on the device by this worker. */
const VERSION = 'flexoryn-v4';
const SHELL = ['/offline.html', '/favicon.svg', '/icon-192.png'];

self.addEventListener('install', (e) => { e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/media/')) return;           // never cached
  if (req.mode === 'navigate') {                                                                // pages: network first, offline page if it fails
    e.respondWith(fetch(req).catch(() => caches.match('/offline.html')));
    return;
  }
  if (url.pathname.startsWith('/assets/')) {                                                    // hashed build files never change: cache first
    e.respondWith(caches.open(VERSION).then(async (c) => {
      const hit = await c.match(req);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok) c.put(req, res.clone());
      return res;
    }));
  }
});

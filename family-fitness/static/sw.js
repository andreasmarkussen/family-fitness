// Starter fra cache og henter en nyere version i baggrunden.
const CACHE = 'family-fitness-v3';
const SHELL = ['/', '/manifest.webmanifest', '/static/icon-192.png', '/static/icon-512.png', '/static/apple-touch-icon.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return;
  const isPage = req.mode === 'navigate';
  const key = isPage ? '/' : url.pathname;

  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const cached = await cache.match(key);
    const old = cached && isPage ? cached.clone() : null;

    const refresh = (async () => {
      try {
        const res = await fetch(key, { cache: 'no-store' });
        if (!res.ok) return cached;
        await cache.put(key, res.clone());
        if (old) {
          const [a, b] = await Promise.all([old.text(), res.clone().text()]);
          if (a !== b) {
            const clients = await self.clients.matchAll({ type: 'window' });
            clients.forEach((c) => c.postMessage({ type: 'updated' }));
          }
        }
        return res;
      } catch (err) {
        return cached;
      }
    })();

    if (cached) {
      e.waitUntil(refresh);
      return cached;
    }
    return (await refresh) || new Response('Ingen forbindelse', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  })());
});

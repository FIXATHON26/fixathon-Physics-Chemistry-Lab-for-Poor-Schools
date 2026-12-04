// Service worker template. server.py (api_sw) puts two lines in front of it, computed from the
// files themselves: `const VERSION` (a hash of everything listed) and `const PRECACHE` (every
// file under web/ plus the page's API reads). So the worker's bytes change exactly when a
// cached file does, and the browser then installs the new version in the background.
//
// Everything in PRECACHE is answered from the cache, so the page opens and runs with no
// network. A new version waits until the teacher presses "Update" (a SKIP_WAITING message),
// never in the middle of a lesson.
const CACHE = 'lab-' + VERSION;
const KNOWN = new Set(PRECACHE);

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(PRECACHE.map((u) => new Request(u, { cache: 'reload' })))));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(names.filter((n) => n.startsWith('lab-') && n !== CACHE).map((n) => caches.delete(n))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting();
});

function needsInternet() {
  return new Response(
    JSON.stringify({ error: 'This needs the internet, and there is none now. The built-in experiments still work.' }),
    { status: 503, headers: { 'Content-Type': 'application/json' } },
  );
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const path = new URL(request.url).pathname;
  if (request.method === 'GET' && KNOWN.has(path)) {
    event.respondWith(
      caches.open(CACHE)
        .then((cache) => cache.match(request, { ignoreSearch: true }))
        .then((hit) => hit || fetch(request)),
    );
  } else if (path.startsWith('/api/')) {
    // Make panel, Claude planner: network only, and a clear answer when there is none.
    event.respondWith(fetch(request).catch(needsInternet));
  }
});

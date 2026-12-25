/* Il Torneo del Presidente: salva il sito sul telefono, così con la rete lenta si apre subito.
   - pagina: prima la rete (4 secondi al massimo), poi la copia salvata; ogni risposta buona aggiorna la copia
   - cartella vendor/ (librerie che non cambiano): prima la copia salvata
   - tutto il resto (Google, collegamento tra telefoni, Wikipedia) passa senza toccarlo
   Con questi file salvati il gioco si apre anche senza internet (modalità col QR) */
const CACHE = 'torneo-v2';
const PAGE = './';
const CORE = [PAGE, 'vendor/peerjs.min.js', 'vendor/qrcode.js', 'vendor/jsqr.js'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE.map(u => new Request(u, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
async function pageFirst(req) {
  const cache = await caches.open(CACHE), saved = await cache.match(PAGE);
  const net = fetch(req).then(res => { if (res && res.ok) cache.put(PAGE, res.clone()); return res; });
  if (!saved) return net;
  net.catch(() => {});
  const slow = new Promise(ok => setTimeout(() => ok(null), 4000));
  const res = await Promise.race([net.catch(() => null), slow]);
  return res && res.ok ? res : saved;
}
self.addEventListener('fetch', e => {
  const req = e.request, u = new URL(req.url);
  if (req.method !== 'GET' || u.origin !== location.origin) return;
  if (u.pathname.includes('/vendor/')) {
    e.respondWith(caches.match(req).then(m => m || fetch(req).then(res => { if (res.ok) { const c = res.clone(); caches.open(CACHE).then(x => x.put(req, c)); } return res; })));
  } else if (req.mode === 'navigate' || /\/(index\.html)?$/.test(u.pathname)) {
    e.respondWith(pageFirst(req));
  }
});

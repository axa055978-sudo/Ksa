const CACHE='alkashif-v4';
const ASSETS=[
  '/Ksa/alkashif/',
  '/Ksa/alkashif/index.html',
  '/Ksa/alkashif/manifest.json',
  '/Ksa/alkashif/icon-192.png',
  '/Ksa/alkashif/icon-512.png',
  '/Ksa/alkashif/og-image.png'
];

self.addEventListener('install',e=>{
  e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS)));
  self.skipWaiting();
});

self.addEventListener('activate',e=>{
  e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))));
  self.clients.claim();
});

self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET')return;
  e.respondWith(
    fetch(e.request).then(r=>{
      if(r.ok){const c=r.clone();caches.open(CACHE).then(ca=>ca.put(e.request,c))}
      return r;
    }).catch(()=>caches.match(e.request))
  );
});

// Only so that the app opens and can say that the PC is off. Nothing of a conversation is ever kept.
const NAME='maya-1',SHELL=['/','/app.js','/app.css','/ears.js','/app.webmanifest','/icon-180.png','/icon-512.png']
addEventListener('install',e=>{skipWaiting();e.waitUntil(caches.open(NAME).then(c=>c.addAll(SHELL)))})
addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(n=>n!==NAME).map(n=>caches.delete(n)))).then(()=>clients.claim())))
addEventListener('fetch',e=>{
 const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin||!SHELL.includes(u.pathname))return
 // The newest one from the PC. The kept one only when the PC does not answer
 e.respondWith(fetch(e.request).then(r=>{if(r.ok){const c=r.clone();caches.open(NAME).then(k=>k.put(u.pathname,c))}return r.ok?r:caches.match(u.pathname).then(m=>m||r)}).catch(()=>caches.match(u.pathname)))
})

const C='naanaa-v6-2026.12.21-5';
self.addEventListener('install',e=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{if(e.request.url.includes('/api/'))return;e.respondWith(fetch(e.request).then(r=>{let x=r.clone();caches.open(C).then(c=>c.put(e.request,x));return r}).catch(()=>caches.match(e.request)))});
self.addEventListener('notificationclick',e=>{e.notification.close();const url=(e.notification.data&&e.notification.data.url)||'/';
 e.waitUntil(clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>{for(const c of cs){if('focus' in c){c.navigate(url);return c.focus()}}return clients.openWindow(url)}))});
self.addEventListener('push',e=>{let d={title:'نعناع',body:'لديك تحديث جديد',url:'/'};
 try{d={...d,...e.data.json()}}catch(_){if(e.data)d.body=e.data.text()}
 e.waitUntil(self.registration.showNotification(d.title,{body:d.body,icon:'/assets/icon-192.png',dir:'rtl',lang:'ar',data:{url:d.url}}))});
self.addEventListener('message',e=>{if(e.data&&e.data.type==='SHOW_NOTIFICATION'){
 const d=e.data;e.waitUntil(self.registration.showNotification(d.title||'نعناع',{body:d.body||'',icon:'/assets/icon-192.png',dir:'rtl',lang:'ar',data:{url:d.url||'/'}}))}});

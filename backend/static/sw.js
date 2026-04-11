// Service Worker for PWA offline support
const CACHE = 'xianyu-bridge-v2';

self.addEventListener('install', e => {
    e.waitUntil(clients.claim());
    console.log('SW installed');
});

self.addEventListener('fetch', e => {
    e.respondWith(fetch(e.request).catch(() => new Response('offline', { status: 503 })));
});

self.addEventListener('activate', e => {
    e.waitUntil(clients.claim());
});

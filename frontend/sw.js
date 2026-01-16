/**
 * Service Worker for Favor Trader PWA
 * ====================================
 * 
 * Enables offline functionality by caching static assets.
 * 
 * TEACHING POINT: Service workers run separately from your web page.
 * They intercept network requests and can serve cached responses
 * when offline. This is what makes PWAs feel "native".
 * 
 * LIFECYCLE:
 * 1. Install: Download and cache assets
 * 2. Activate: Clean up old caches
 * 3. Fetch: Intercept requests, serve from cache or network
 */

const CACHE_NAME = 'favor-trader-v1';

// Files to cache for offline use
const STATIC_ASSETS = [
    '/app',
    '/static/styles.css',
    '/static/app.js',
    '/static/manifest.json'
];

// ---------------------------------------------------------------------------
// INSTALL EVENT
// ---------------------------------------------------------------------------

/**
 * Triggered when the service worker is first installed.
 * Download and cache all static assets.
 */
self.addEventListener('install', (event) => {
    console.log('[SW] Installing...');
    
    event.waitUntil(
        caches.open(CACHE_NAME)
            .then(cache => {
                console.log('[SW] Caching static assets');
                return cache.addAll(STATIC_ASSETS);
            })
            .then(() => {
                // Skip waiting - activate immediately
                return self.skipWaiting();
            })
    );
});

// ---------------------------------------------------------------------------
// ACTIVATE EVENT
// ---------------------------------------------------------------------------

/**
 * Triggered when the service worker takes control.
 * Clean up old caches from previous versions.
 */
self.addEventListener('activate', (event) => {
    console.log('[SW] Activating...');
    
    event.waitUntil(
        caches.keys()
            .then(cacheNames => {
                return Promise.all(
                    cacheNames
                        .filter(name => name !== CACHE_NAME)
                        .map(name => {
                            console.log('[SW] Deleting old cache:', name);
                            return caches.delete(name);
                        })
                );
            })
            .then(() => {
                // Take control of all pages immediately
                return self.clients.claim();
            })
    );
});

// ---------------------------------------------------------------------------
// FETCH EVENT
// ---------------------------------------------------------------------------

/**
 * Intercept all network requests.
 * 
 * Strategy: "Network First with Cache Fallback"
 * - Try the network first (get fresh data)
 * - If offline, serve from cache
 * - Cache successful responses for next time
 * 
 * TEACHING POINT: Different caching strategies suit different needs:
 * - Cache First: Faster, but might show stale data
 * - Network First: Fresh data, but needs connectivity
 * - Stale While Revalidate: Shows cached, updates in background
 */
self.addEventListener('fetch', (event) => {
    // Only handle GET requests
    if (event.request.method !== 'GET') {
        return;
    }
    
    // Don't cache API requests (they need fresh data)
    if (event.request.url.includes('/users') || 
        event.request.url.includes('/favors') || 
        event.request.url.includes('/matches')) {
        return;
    }
    
    event.respondWith(
        fetch(event.request)
            .then(response => {
                // Clone the response (can only be consumed once)
                const responseClone = response.clone();
                
                // Cache the new response
                caches.open(CACHE_NAME)
                    .then(cache => {
                        cache.put(event.request, responseClone);
                    });
                
                return response;
            })
            .catch(() => {
                // Network failed, try cache
                return caches.match(event.request)
                    .then(response => {
                        if (response) {
                            return response;
                        }
                        
                        // Nothing in cache either - show offline page
                        // (You could create an offline.html page here)
                        return new Response('Offline - please reconnect', {
                            status: 503,
                            statusText: 'Service Unavailable'
                        });
                    });
            })
    );
});

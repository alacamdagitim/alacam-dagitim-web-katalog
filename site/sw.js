/* Alaçam Dağıtım · çevrimdışı açılma (service worker)
   İlke: bağlantı varken her şey her zaman ağdan gelir (katalog canlıdır, eski sayfa gösterilmez); yalnız ağ yanıt vermezse
   en son başarılı kopya kullanılır. Ürün görselleri (Shopify CDN, adresleri sürümlüdür) önce önbellekten gelir.
   Yalnız aşağıdaki istekler ele alınır; geri kalan her şey (PDF, /api/durum, /api/katalog?p=veri …) tarayıcıya bırakılır.
   Sürümü değiştirmek eski önbellekleri siler. */
var SURUM = "alacam-1", KABUK = SURUM + "-kabuk", GORSEL = SURUM + "-gorsel", GORSEL_SINIR = 900;
var SAYFA = /^\/(?:index\.html|liste\.html)?$/;
var DOSYA = /^\/(?:[\w-]+\/)*[\w.-]+\.(?:js|css|png|jpg|svg|woff2|webmanifest)$/;
var API = /[?&]p=(?:kitap|arama|ana|css|iletisim|bant-\d{1,2})(?:&|$)/;

self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return k.indexOf("alacam-") === 0 && k !== KABUK && k !== GORSEL; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

function agOnce(istek) {
  return fetch(istek).then(function (y) {
    if (y && y.ok && y.type === "basic") { var k = y.clone(); caches.open(KABUK).then(function (c) { c.put(istek, k); }); }
    return y;
  }).catch(function () {
    return caches.match(istek).then(function (m) { if (m) return m; throw new Error("çevrimdışı ve önbellekte yok"); });
  });
}
function buda(c) {
  return c.keys().then(function (ks) {
    if (ks.length <= GORSEL_SINIR) return;
    return Promise.all(ks.slice(0, ks.length - GORSEL_SINIR + 100).map(function (k) { return c.delete(k); }));
  });
}
function onbellekOnce(istek) {
  return caches.open(GORSEL).then(function (c) {
    return c.match(istek).then(function (m) {
      return m || fetch(istek).then(function (y) {
        if (y && (y.ok || y.type === "opaque")) { c.put(istek, y.clone()).then(function () { return buda(c); }).catch(function () {}); }
        return y;
      });
    });
  });
}
self.addEventListener("fetch", function (e) {
  var r = e.request;
  if (r.method !== "GET") return;
  var u;
  try { u = new URL(r.url); } catch (x) { return; }
  if (u.origin === self.location.origin) {
    if (/[?&](?:yazdir|test)=/.test(u.search)) return;
    if (SAYFA.test(u.pathname) || DOSYA.test(u.pathname) && u.pathname !== "/sw.js" || u.pathname === "/api/katalog" && API.test(u.search)) e.respondWith(agOnce(r));
    return;
  }
  if (u.hostname === "cdn.shopify.com") e.respondWith(onbellekOnce(r));
});

/* Alaçam Dağıtım · çevrimdışı açılma (service worker)
   İlke: bağlantı varken her şey her zaman ağdan gelir (katalog canlıdır, eski sayfa gösterilmez); yalnız ağ yanıt vermezse
   en son başarılı kopya kullanılır. Ürün görselleri (Shopify CDN, adresleri sürümlüdür) önce önbellekten gelir.
   Yalnız aşağıdaki istekler ele alınır; geri kalan her şey (PDF, /api/durum, /api/katalog?p=veri …) tarayıcıya bırakılır.
   Firma girişi: /api/toptan ve /toptan/ altındaki istekler hiç ele alınmaz (kişiye özel; doğrudan ağa gider, önbelleğe girmez).
   Fiyat sütunlu düzen (?f=1) fiyat taşımaz; herkese açık düzen gibi ele alınır, adresi farklı olduğu için ayrı kayıttır.
   Dosya listesi değişince SURUM artırılır: eski kabuk silinir; yerine CEKIRDEK ile eski kabuktaki adresler yeniden indirilir (çevrimdışı
   açılma sürüm geçişinde kesilmez). Görsel önbelleğinin adı sabittir, görseller yeniden indirilmez. */
var SURUM = "alacam-2", KABUK = SURUM + "-kabuk", GORSEL = "alacam-1-gorsel", GORSEL_SINIR = 900;
var CEKIRDEK = ["ortak.js", "galeri.js", "zemin.js", "arama-ek.js", "toptan.js", "kitap.js", "liste.js", "sepet.js", "tara.js", "telefon.js",
  "kitap.css", "liste.css", "liste-temel.css", "galeri.css", "sepet.css", "toptan.css"];
var SAYFA = /^\/(?:index\.html|liste\.html)?$/;
var DOSYA = /^\/(?:[\w-]+\/)*[\w.-]+\.(?:js|css|png|jpg|svg|woff2|webmanifest)$/;
var API = /[?&]p=(?:kitap|arama|suz|ana|css|iletisim|bant-\d{1,2})(?:&|$)/;

self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    var eski = ks.filter(function (k) { return k.indexOf("alacam-") === 0 && k !== KABUK && k !== GORSEL; });
    if (!eski.length) return;
    // önce yeni kabuk doldurulur, sonra eskisi silinir
    return Promise.all(eski.map(function (k) { return caches.open(k).then(function (c) { return c.keys(); }); })).then(function (l) {
      var a = CEKIRDEK.map(function (d) { return new URL(d, self.location.origin).href; });
      l.forEach(function (x) { x.forEach(function (r) { a.push(r.url); }); });
      return kabugaAl(a);
    }).then(function () { return Promise.all(eski.map(function (k) { return caches.delete(k); })); });
  }).then(function () { return self.clients.claim(); }));
});
/* verilen adreslerden kabuğa ait olanları (sayfa, betik, stil, yazı tipi, katalog verisi) indirip saklar; inmeyen atlanır */
function kabugaAl(adresler) {
  var gorulen = {}, liste = [];
  adresler.forEach(function (a) {
    try { var u = new URL(a, self.location.origin); if (kabukMu(u) && !gorulen[u.href]) { gorulen[u.href] = 1; liste.push(u.href); } } catch (x) {}
  });
  return caches.open(KABUK).then(function (c) {
    return Promise.all(liste.map(function (a) {
      return fetch(a, { credentials: "same-origin" }).then(function (y) { if (y && y.ok && y.type === "basic") return c.put(a, y); }).catch(function () {});
    }));
  });
}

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
function kisiselMi(u) { return u.pathname === "/api/toptan" || u.pathname.indexOf("/toptan/") === 0; }
function kabukMu(u) {
  if (u.origin !== self.location.origin || /[?&](?:yazdir|test)=/.test(u.search) || kisiselMi(u)) return false;
  return SAYFA.test(u.pathname) || DOSYA.test(u.pathname) && u.pathname !== "/sw.js" || u.pathname === "/api/katalog" && API.test(u.search);
}
/* İlk ziyaret: sayfa, service worker kurulmadan yüklendiği için istekleri buradan geçmedi. Sayfa yüklediklerinin adreslerini bildirir;
   kabuğa ait olanlar bir kez daha istenip önbelleğe yazılır. Ürün görselleri alınmaz. */
self.addEventListener("message", function (e) {
  var v = e.data;
  if (!v || v.tur !== "ilk-ziyaret" || !Array.isArray(v.adresler)) return;
  e.waitUntil(kabugaAl(v.adresler.slice(0, 200)));
});
self.addEventListener("fetch", function (e) {
  var r = e.request;
  if (r.method !== "GET") return;
  var u;
  try { u = new URL(r.url); } catch (x) { return; }
  if (u.origin === self.location.origin) {
    if (kisiselMi(u)) return;
    if (kabukMu(u)) e.respondWith(agOnce(r));
    return;
  }
  if (u.hostname === "cdn.shopify.com") e.respondWith(onbellekOnce(r));
});

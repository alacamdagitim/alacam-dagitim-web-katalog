"""Toptan giriş (dal: toptan-giris): e-postayla Shopify müşteri girişi, şirket kataloğunun fiyatları, taslak sipariş, başvuru.

Sözleşme: canli/toptan/SOZLESME.md. Mimari notları: CANLI-MIMARI.md > "Toptan giriş (dal: toptan-giris)".
  koruma.py  köken / içerik türü / gövde sınırı, alan doğrulama, süreç içi istek sınırları
  oturum.py  imzalı çerezler (oturum ve giriş: PKCE + state)
  kimlik.py  Shopify Customer Account API (OpenID keşfi, yetki adresi, kod değişimi, müşteri sorgusu)
  magaza.py  Shopify arka ucu: bütün Admin GraphQL belgeleri ve çevresi (hazir, konum, fiyat, taslak, başvuru)
  ortak.py   arka uçtan bağımsız hizmet mantığı (durum, fiyat biçimi, satır seçenekleri, önbellek)
  siparis.py ozet ve siparis;  basvuru.py başvuru;  deneme.py yerel örnek arka uç;  http.py ?i= yönlendirmesi
Dış bağımlılık yok (yalnız standart kütüphane). Kalıcı depo yok: yalnız süreç belleği (deneme: sistem geçici klasörü).
"""

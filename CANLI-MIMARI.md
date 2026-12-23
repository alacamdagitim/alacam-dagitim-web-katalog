# Canlı katalog: bugünkü durum

Bu belge kataloğun **bugün nasıl çalıştığını** anlatır (24 Aralık 2026). Neyin neden böyle olduğu, tarihli kararlar ve sahibin sözleri: `KARARLAR.md`. Toptan uçlarının sözleşmesi: `canli/toptan/SOZLESME.md`. Mağaza sayfasına gömme: `site/GOMME.md`.

Katalog Shopify'daki güncel üründen kendiliğinden üretilir: durumu ACTIVE olan her ürün görünür, başka ürün görünmez. Elle yeniden üretme, elle dışlama ve "bu veri beklenmiyordu" diye üretimi durduran kural yoktur.

## Değişmez kurallar

1. **Ürünü yalnız sahip yönetir.** Kod ürün eklemez, çıkarmaz, birleştirmez, yeniden adlandırmaz. Bölüm = Shopify ürün türü (`productType`), grup = marka (`vendor`).
2. **Dondurulmuş dosyalar:** `canli/esitle.py`, `canli/shopify.py`, `canli/urunler.py` (Shopify'dan veri okuma). Sahip orada bir değişikliği adıyla istemeden dokunulmaz. Koruma ve denetim bu dosyaların dışına (`canli/derle.py`, `canli/yanit.py`) yazılır.
3. **Eksik veri "—" olarak kalır.** Boş sütun, satır ya da ürün gizlenmez.
4. **Yerleşim genel kuraldır.** Ürüne, türe ya da sayfa numarasına özel istisna yazılmaz.
5. **Herkese açık katalog fiyatsızdır.** Fiyat yalnız `/api/toptan` yanıtlarında, kişiye özel gider; önbelleklenen hiçbir yanıta, PDF'e ya da depoya girmez.
6. Gizli değerler (Shopify anahtarı, belirteç) hiçbir yanıta, günlüğe ya da dosyaya yazılmaz.

## Mimari

| Parça | Yer |
|---|---|
| Barındırma | Vercel; proje kökü depo köküdür. Statik dosyalar `site/`, işlevler `api/*.py`. Derleme adımı yok, Python standart kütüphanesi (3.9 uyumlu) |
| Shopify okuma | `canli/shopify.py` (taşıyıcı), `canli/esitle.py` (artımlı eşitleme), `canli/urunler.py` (normalleştirme, satır kuralları) |
| Veri ve önbellek | `canli/derle.py`: veri → yapı → sayfalar; süreç içi önbellek (en çok 12 sonuç) |
| HTTP | `canli/yanit.py` (`/api/katalog`, `/api/durum`), `canli/onizleme.py` (`/`), `canli/duz.py` (makine çıktıları), `canli/toptan/` (`/api/toptan`) |
| Üreticiler | `scripts/yapi_kur.py` (yapı), `scripts/katalog_uret.py` (A4 kitap), `scripts/web_uret.py` (liste görünümü), `scripts/bant.py` (harf bantları, Türkçe sıralama). Ağ kullanmaz, dosya yazmaz |
| Görüntüleyici | `canli/sablon_kitap.html` + `site/kitap.js` (kitap), `site/liste.html` + `site/liste.js` (liste), ortak betikler `site/` |
| Ayarlar (elle) | `veri/kaynak/iletisim.json` (iletişim), `tasarim.json` (`katalog_yili`, `atmosfer.siparis_gorseli`, `atmosfer.haric`), `aile_kurallari.json`, `baslik_kelimeleri.json`; isteğe bağlı `veri/kutu_olculeri.csv` |
| Ölçülen listeler | `veri/kaynak/kapak_gorselleri.json`, `atmosfer_gorselleri.json`, `atmosfer_olcum.json` (iş akışı yazar) |
| Acil durum kopyası | `veri/yedek/urunler.json` (iş akışı yazar) |
| Yayında olmayan | `arsiv-tasarim/` (denenen tasarımların durağan arşivi; yalnız yerel sunucuda), `oneriler/` (şartnameler), `marka/` (logonun aslı), `shopify-uygulama/` (uygulama ayar dosyası) |

Ortam değişkenleri: `SHOPIFY_SHOP`, `SHOPIFY_CLIENT_ID`, `SHOPIFY_CLIENT_SECRET`. Başka anahtar ya da veritabanı yoktur.

## Veri akışı ve korumalar

1. **Yalnız `?p=veri` Shopify'ı okur**, artımlı olarak. Taban: süreçteki son Shopify verisi → kendi `?p=veri` önbelleği → acil durum kopyası. Adım: koleksiyon listesi, ACTIVE ürünlerin kimlik taraması, yalnız değişen ürünlerin getirilmesi (süre bütçesi 22 sn). Bitmeyen okuma sonraki adımda sürer; katalog bu sırada boşalmaz.
2. **Yarım tarama koruması** (`derle.eksik_tarama`): bir adımda 10'dan ve ürünlerin %1'inden (hangisi büyükse) çok ürün eksilirse Shopify'ın etkin ürün sayımına bir kez bakılır. Sayım taramadan belirgin büyükse (3'ten ve %0,5'ten çok) ya da okunamazsa önceki veri korunur (`hata_kodu: eksik_tarama`). Gerçek toplu kapatmada sayım taramayla aynıdır, değişiklik hemen geçer.
3. **Sayfa istekleri** (`kitap`, `ana`, `bant-N` …) veriyi süreçten ya da kendi `?p=veri` adresinden alır. Eldeki veri yoksa, yedekse ya da eşitlemesi 10 dakikadan eskiyse canlı veri en çok 9 sn beklenir (`SABIR`, `ESKI_VERI`); süre dolarsa yanıt kısa ömürlü önbelleklenir.
4. **Hata olursa** katalog 500 dönmez: süreçteki son sağlam yanıt (en çok 60 yanıt / 48 MB) → acil durum kopyasıyla kurulan yanıt → sade bir bekleme yanıtı.
5. **Üretici bir parçayı çizemezse** yedek çizime döner ve sayar (`meta.yedek_cizim`); ürün kaybolmaz. PDF bu sayı 0 değilse yayımlanmaz.
6. **Satır kuralı (Adet):** en küçük değer paket içi; koli içi, kanıtı olan değer (değerde "Koli", açıklamadaki miktar, stok kodu eki), kanıt yoksa ikinci değer. Bu kural değişirse `canli/esitle.py` içindeki `SEMA` artırılır ve `gorsel-olcum` iş akışı bir kez çalıştırılır; yoksa değişmeyen ürünlere işlemez.

## Yanıt biçimleri

`GET` / `HEAD` `/api/katalog?p=…` (`p` yoksa `kitap`):

| `p` | Tür | Gövde |
|---|---|---|
| `veri` | JSON | `{kaynak, zaman, surum, hata_kodu?, tani?, esitleme?, yapi_ozeti?, kirpildi?, urun, satir, urunler}` |
| `kitap` | JSON | `{meta, html, css, sayfa_sayisi, sayfa_boyu, dizin, bantlar, ozel, aileler, iletisim, yer_tutucu, yedek_cizim, parca, parca_sayisi}`. `meta`: `{kaynak, zaman, surum, urun, satir, aile, sayfa_sayisi, yedek_cizim, …}` |
| `kitap&on=N` | JSON | aynı bilgi, yalnız ilk N sayfanın HTML'i (N 1–12; görüntüleyici 6 ister) |
| `kitap&parca=N` | JSON | yalnız gzip kabul etmeyen istemci için bölünmüş kitap (N 1–20) |
| `ana`, `bant-1` … `bant-8` | HTML | liste görünümünün parçaları; ürünü olmayan bant 404 `bant_yok` |
| `arama`, `suz` | JSON | arama dizini, süzgeç dizini (tür, marka, etiket) |
| `css`, `iletisim` | CSS, HTML | liste görünümünün stili, iletişim bloğu |
| `duz`, `besleme`, `robots`, `harita`, `llms` | HTML, JSON, metin, XML | `/urunler`, `/urunler.json`, `/robots.txt`, `/sitemap.xml`, `/llms.txt` |
| başka | JSON | 404 `bilinmeyen_sayfa` |

- `&f=1` (`kitap`, `ana`, `bant-N`, `css`): fiyatlı düzen; boş fiyat hücreleri ve sepet düğmeleri. Fiyat içermez, ayrı anahtarla herkese açık önbelleklenir.
- Tanınmayan parametreler yok sayılır. Eski tasarım adresleri (`?tema=`, `?kapak=`, `?renk=`) bugünkü kataloğu açar; gövde, ETag ve süreç önbelleği anahtarı aynıdır.
- Gövde sınırı 4 MB'tır (Vercel sınırı 4,5 MB). gzip kabul eden istemcide sıkıştırılmış boy ölçülür. `veri` sınırı aşarsa açıklamalar kısalır (`kirpildi`); ürün ve satır atılmaz.

| Yanıt | `Cache-Control` | ETag |
|---|---|---|
| `/api/katalog` (olağan) | `public, max-age=0, s-maxage=60, stale-while-revalidate=604800` | zayıf ETag, değişmediyse 304; `?p=veri` taşımaz |
| `/api/katalog` (yedek, bayat ya da süren okuma) | `public, max-age=0, s-maxage=15` | aynı |
| `/`, `/index.html` | `public, max-age=0, s-maxage=600, stale-while-revalidate=86400` | zayıf ETag |
| `/api/durum` | `public, max-age=0, s-maxage=15` | yok |
| `/api/toptan` | `private, no-store` | yok |

Başlıklar: `X-Katalog-Surum` (veri sürümü), `X-Katalog-Zaman` (son eşitleme), `X-Katalog-Kaynak` (`shopify` / `yedek`), hata varsa `X-Katalog-Hata`, son çare yanıtlarında `X-Katalog-Durum`. Kitapta yalnız eşitleme zamanı değiştiyse ETag aynı kalır; yeni zaman `X-Katalog-Zaman`'dadır.

**`/api/durum`** yaklaşık 3 sn içinde döner. Shopify bölümü (yetkiler, etkin ürün sayımı) süreçte 60 sn saklanır (hatalı ya da tutmayan sayım 10 sn). Bakılacak alanlar: `urun_sayilari.esit` (Shopify = katalog = yerleşen; `true` olmalı), `kaynak`, `son_esitleme`, `surum`, `sayilar`, `kontrol`, `uyarilar` (yinelenen stok kodları dahil, ilk 20), `uretim.yedek_cizim`, `ortam.surum_kaydi` (yayındaki commit), `shopify.toptan_yetkileri_tam`. Yetki listesi ve Shopify hata metinleri yazılmaz; metinler işlev günlüğündedir.

## Kitap düzeni

Sıra: kapak → içindekiler (altında "Bu katalog nasıl okunur" şeridi; sığmazsa ayrı sayfa) → her harf bandı için açılış ve içerik → marka dizini → "Nasıl sipariş verilir". Sayfalama tarayıcıda değil, üreticide sabit mm ölçüleriyle yapılır; tarayıcı yalnız çizer. Yılı `tasarim.json` > `katalog_yili` verir (yoksa Ekim–Aralık'ta gelecek yıl).

**Harf bantları** (`scripts/bant.py`; sınırlar sabittir). Renk, `katalog_uret.UCLU_BANT` / `UCLU_AILE` tablosundan gelir:

| Bant | Harfler | Renk ailesi | Koyu renk |
|---|---|---|---|
| 1 | A–B | sarı | `#16181D` (yazı `#FEC61F`) |
| 2 | C–J | petrol | `#1D5C63` |
| 3 | K | kiremit | `#9A4A2A` |
| 4 | L–P | sarı | `#16181D` |
| 5 | R–S | petrol | `#1D5C63` |
| 6 | Ş | kiremit | `#9A4A2A` |
| 7 | T–Z ve listede olmayan baş karakterler | sarı | `#16181D` |
| 8 | Türü girilmemiş | nötr | `#4A4F59` |

**Aile ve kademe.** Çok varyantlı ürün kendi ailesidir; tek varyantlı kardeşler marka + tür + ölçüyle toplanır. Ailenin çizimini tablosunun istediği genişlik seçer (`Family._kademe_olc`):

| Kademe | Koşul | Çizim |
|---|---|---|
| yarım | tablo ≤ 88 mm | ardışık aileler iki sütunda akar |
| orta | tablo ≤ 118 mm, tek tablo, görselli, en az 4 satır | solda 57 mm görsel ve künye, sağda tablo |
| tam | kalan her şey, teknik föy, iki katlı işaret tablosu | 183 mm |

Öteki kurallar:
- Tür başlığı üç biçimdedir: ortam fotoğraflı (en az 10 kalem ve kullanılmamış fotoğraf), ürün kareli bant, sade. Sığmazsa sıradaki denenir; sayfanın son 60 mm'sinde başlamaz.
- Aile sayfa sonunda bölünürse iki yanda en az 3 satır kalır; devam başlığı "(devam)" yazar.
- **Bant sonu:** bandın son sayfası %40'tan az doluysa araları daraltma, son türlerin başlığını sadeleştirme ya da son iki sayfayı dengeleme denenir. Aile sırası değişmez.
- **Fotoğraf çözünürlüğü:** geniş fotoğraf yerine asıl dosyası baskıda 120 dpi'yi tutan görsel konur (bant açılışında son çare 90 dpi); yoksa sıradaki ya da fotoğrafsız başlık.
- Her satır kendi görselini taşır; yoksa yer tutucu. Ürün görseli künyesiz durmaz. Görsel zemini `site/zemin.js` ile görselin kenarından örneklenir.
- Sütunlar sığmazsa önce barkod düşer, sonra başlıklar iki satıra sarar, en son tablo "Ölçü ve ambalaj" olarak ikiye bölünür.
- Harf genişlikleri (`_KAR_NM`, `_KAR_TH`) tarayıcıda ölçülmüş sabit listedir; yazı tipi ya da boyu değişirse yeniden ölçülür.
- Fiyatlı düzende her tabloya 17 mm fiyat ve 4 mm sepet sütunu girer, işaret tablosu kurulmaz.
- Başlığında ya da türünde "baskılı" geçen ailede "Mağazada gör" yerine "Teklif al" (WhatsApp) yazar.

**Sayfa HTML'i** (görüntüleyici, PDF ve testler buna güvenir): `<section class="sayfa" id="s{N}" data-no data-bolum data-bant>`; özel sayfaların `data-bolum`'u `_` ile başlar. Ürün görseli `.foto` + `data-galeri`, `data-baslik`, `data-url`; aile `data-aile`; tür `id="t-{no}"`; sipariş verilebilir öğe `data-v` (varyant), verisi varsa `data-pk` (paket içi), `data-kl` (koli içi); liste görünümünde satır ayrıca `data-u` (süzgeç birimi).

**Liste görünümü** aynı yapıdan gelir; tablo genişliği sınırsızdır (ikinci tablo açılmaz). Süzgeç: aynı başlıkta "ya da", başlıklar arası "ve"; seçim adrestedir (`#/f/t=…&m=…&e=…`). Etiketler Shopify'daki gibi görünür.

## Görüntüleyici kuralları

- **`site/ortak.js` öteki betiklerden önce yüklenir** ve ortak yardımcıları taşır (`AlacamOrtak`: adres, metin, odak, kaydırma, geçmiş, tazelik).
- **Kaydırma `O.kaydir` / `O.gorunur` ile yapılır, `scrollIntoView` kullanılmaz:** gömülü kipte mağaza sayfasını da kaydırır.
- **Açılan her katman** (kart, panel, form, galeri, içindekiler) `O.katman(kapat)` ile geçmişe bir kayıt koyar: Geri tuşu önce onu kapatır.
- **Açılış iki aşamalıdır:** `?p=kitap&on=6`, ardından tam kitap. Baskıda ve belirli sayfaya açılan bağlantıda ilk parça istenmez. QR matrisi sunucudan gelir (`data-qrm`), kareleri görüntüleyici çizer.
- **Tazelik:** açık sayfa sürümü `HEAD` ile sorar (kitap `?p=kitap`, liste `?p=ana`): veri eskiyse 15 / 45 / 120 sn sonra, değilse 10 dakikada bir. Yenisi gelince sayfalar yerinde değişir; okur meşgulse bekler. Canlı veriden yedeğe dönülmez.
- **Arama** (`site/arama-ek.js`): önce ürün türü adı, sonra aile, sonra satır; tam sözcük sözcük başından önce. Üstte en çok 4 "Ürün türleri" sonucu. Eş anlam listesi (`ESANLAM`) elle yazılır; oz–ml karşılığı ve yazım hatası payı vardır.
- **Sipariş listesi** (`site/sepet.js`) yalnız cihazda durur (`localStorage`). Düğmesi liste boşken de görünür: kitapta üst çubukta, liste görünümünde 1000 px altında alt çubukta (yanında ikinci sırada PDF). "1 paket = N adet · Koli içi N" yalnız veride varsa yazılır.
- **Gömülü kip** (`?gomulu=1`): varsayılan görünüm kitaptır; liste `g=liste`, `?bant=`, `?tur=` ya da `#/…` ile açılır. Dikey kaydırma mağaza sayfasına geçer.
- **Service worker** (`site/sw.js`): ağ önceliklidir; ağ yoksa son kopya. Dosya eklenir ya da çıkarılırsa `CEKIRDEK` düzeltilir ve `SURUM` artırılır. `/api/toptan`, PDF ve `?p=veri` ele alınmaz.
- **Denemeler:** `?test=…` kodu `site/deneme.js`'tedir, yalnız o adreste iner.
- Dokunma hedefi en az 40 px, dokunmatik ekranda yazı kutusu 16 px. Ok karakteri (U+2190–21FF, U+2B00–2BFF) yazılmaz, satır içi SVG kullanılır (telefonda emoji olur; test denetler).

## Toptan giriş

Uçlar, alanlar ve hata kodları: `canli/toptan/SOZLESME.md`. Arayüz adı "Firma girişi"dir.

- **Giriş yalnız e-postayladır** (`GIRIS_KIPI = "eposta"`, `canli/toptan/http.py`; sahibin kararı: "Doğrulamasız olsun"). E-postanın yazana ait olduğu kanıtlanmaz. Bu yüzden müşterinin adı hiç dönmez, taslak ve başvuru "E-posta doğrulanmadı" etiketi taşır. Shopify'ın kodlu girişi kodda durur; bu kipte `i=giris`, `i=donus` ve `/toptan/donus` 404 verir.
- **Durum:** şirketin konumuna atanmış ACTIVE katalog varsa `toptan` (fiyat açılır), yoksa `bekliyor`; şirket yoksa `tanimsiz` (başvuru formu). Sahibin Shopify'da katalog ataması onaydır. Üyelik 6 saatte bir (`bekliyor` / `tanimsiz` 15 dakikada) ve her siparişten önce yeniden denetlenir.
- **Oturum** imzalı, durumsuz çerezdir (30 gün). Gömülü kipte `X-Alacam-Oturum` başlığıyla taşınır ve sekmenin `sessionStorage`'ında durur.
- **Firma siparişi** şirket adına fiyatsız satırlarla taslak olur; fiyatı Shopify yazar. Göndermeden önce fiyat ve miktar kuralı yeniden okunur.
- **Girişsiz sipariş talebi** (`i=talep`): form bilgileriyle şirketsiz taslak; yanıtta fiyat yoktur. E-posta kayıtlıysa o müşteriye bağlanır (kart değiştirilmez), değilse yeni müşteri açılır.
- **Yineleme koruması:** taslak `talep-<uuid>` etiketi taşır, yazmadan önce aranır. Arama okunamazsa 503, hiçbir şey gönderilmez. Sonuç belirsizse tarayıcı aynı `talep` kodunu ancak `bekle` süresi dolunca gönderir; girişsiz talepte 75 sn geçtiyse ve başarılı arama taslağı bulamadıysa bir kez daha oluşturulur. Firma siparişi hiç yeniden oluşturulmaz.
- **Süre:** bir istekteki bütün Shopify çağrıları 24 sn'yi paylaşır; 8 sn'den az kaldıysa yazma başlatılmaz.
- **Kötüye kullanım:** aynı köken, JSON, 20 KB, bot tuzağı, süreç başına istek sınırları (`koruma.KURALLAR`). Bir saatte 20 girişsiz taslak olduysa yeni müşteri kartı açılmaz; taslak yalın düşer, bilgilerin tamamı nottadır.
- İki formda da gönderme düğmesinin üstünde kişisel veri satırı ve Gizlilik Politikası bağlantısı durur.

## Güncellik ve açılış hızı

Mağazadaki değişiklik kataloğa birkaç dakika içinde yansır. Uzun süre kimse girmezse işlev uyur; `nobet` iş akışı kitabı 285 sn'de bir isteyerek bunu önler. Yeni yayından sonraki ilk açılış birkaç saniye sürer (ölçüm: 3,6 ve 7,4 sn), sonrakiler saniyenin altındadır. Kitap yaklaşık 340 KB (fiyatlı 400 KB), ilk parça 32 KB iner; değişmediyse 304 döner.

| İş akışı | Ne zaman | Ne yapar |
|---|---|---|
| `test` | `main`'e push, çekme isteği | dört test takımı (tarayıcı denetimiyle) |
| `nobet` | kendini sürdürür (~50 dk'lık nöbetler) | kataloğu uyanık tutar; veri ya da kod sürümü PDF'inkinden farklıysa `katalog-pdf`'i başlatır |
| `katalog-pdf` | testi geçen push, nöbet, elle; saatte bir yedek yoklama | PDF üretir ve yayımlar |
| `gorsel-olcum` | her gün 05:23 (İstanbul), elle | görsel ölçümü ve acil durum kopyası; testler geçerse `main`'e commit |

Durdurmak: GitHub → Actions → iş akışı → **Disable workflow**. GitHub, 60 gün commit olmayan depoda zamanlanmış işleri kapatır; kopyanın haftalık commit'i bunu önler.

### Görsel ölçüm listeleri

Hangi fotoğrafın "temiz kesik" ya da "ortam fotoğrafı" olduğu ölçülür (`scripts/kapak_gorselleri.py`, `scripts/atmosfer_gorselleri.py`); yalnız yeni görseller indirilir. Listeler ürünün yerini ya da sırasını değiştirmez, yalnız hangi fotoğrafın büyük yerde kullanılacağını söyler. Bir çalışmada görsel sayısı %20'den çok düşecekse yazılmaz (`--zorla`). Acil durum kopyası (`scripts/yedek_guncelle.py`) yalnız ürünler değiştiyse ya da kopya 7 günden eskiyse yazılır.

## İndirilebilir PDF

`/katalog.pdf`, GitHub sürümündeki hazır dosyaya yönlenir (`vercel.json`); "PDF indir" düğmeleri bu adresi açar.

1. `scripts/pdf_uret.mjs` yayındaki `index.html?yazdir=1&otomatik=0` sayfasını headless Chrome'da basar, `scripts/pdf_gezinme.py` yer imlerini ve bağlantıları ekler. Şu durumlarda reddeder: `esit` true değil, veri Shopify'dan değil, basılan kitabın sürümü `/api/durum`'unkiyle aynı değil, sayfa hazır olmadı, JS hatası, sayfa sayısı tutmadı, `yedek_cizim` > 0, yer imi ya da iç bağlantı yok.
2. 20 MB'ı aşarsa `scripts/pdf_sikistir.py` görselleri 150 dpi'ye indirir.
3. `scripts/pdf_yukle.py` yeni dosyayı geçici adla yükler, doğrular, sonra eskisiyle yer değiştirir. Hata olursa eski PDF yerinde kalır. Sürüm notundaki "veri sürümü … · kod sürümü …" satırını iş akışları okur; biçimi değiştirilmez.

## Testler ve yayın denetimi

```bash
python3 -I scripts/test_ureticiler.py --tarayici   # üreticiler + Chrome denetimi (birkaç dakika)
python3 -I scripts/test_dayaniklilik.py
python3 -I scripts/test_esitleme.py
python3 -I scripts/test_toptan.py
```

Düzen değişikliği `--tarayici` geçmeden gönderilmez. Tarayıcı denetimi sayfaları ölçer: taşan blok, kesilen yazı ve alt bilgiyle çakışma sıfır olmalıdır. **Vercel her push'u testlerden bağımsız yayına alır**; yalnız PDF testi bekler.

Yayından sonra bakılacaklar:
1. `/api/durum`: `urun_sayilari.esit: true`, `kaynak: shopify`, `kontrol.tamam: true`, `ortam.surum_kaydi` yeni commit, `uretim.yedek_cizim: 0`.
2. `/`, `/liste.html` ve eski bir adres (`/?tema=klasik`) açılıyor.
3. `/api/toptan?i=ben`: `hazir: true`, `talep: true`.
4. `katalog-pdf` çalışması yeşil; PDF'in sürüm notunda yeni kod sürümü.

Yerelde: `python3 -I scripts/yerel_sunucu.py` (`http://127.0.0.1:8780`). Shopify ayarı yoksa acil durum kopyasıyla ve toptan girişin yerel deneme arka ucuyla (uydurma fiyatlar; kayıtlar `/api/toptan?i=deneme-kutu`) çalışır.

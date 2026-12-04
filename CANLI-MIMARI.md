# Canlı katalog mimarisi

Hedef: katalog, Shopify'daki güncel veriden kendiliğinden üretilir. Elle yeniden üretme, elle ürün dışlama ve derlemeyi durduran kural yoktur.

## Kullanıcının istekleri (3 Aralık 2026)
1. v4 düzeni kalır; her bölüm kendi rengini alır (açılış, kenar sekmesi, aile başlığı çizgisi, tablo çizgileri). Kapak ve arka kapak siyah-sarı kalır.
2. Sürekli veri akışı: mağazada yapılan her değişiklik kataloğa kendiliğinden yansır.
3. Hiçbir ürün dışarıda kalmaz. Shopify'da status'u ACTIVE olan her ürün katalogda görünür; başka ürün görünmez. Kod ürün eklemez, çıkarmaz, birleştirmez, yeniden adlandırmaz (sahibin kuralı, 4 Aralık 2026: "Ürünleri Shopify'da ben yönetiyorum; ACTIVE olanların hepsi listelenmeli"). Elle dışlama, üst sınır ya da "bu veri beklenmiyordu" diye derlemeyi durduran kontrol olmaz.
4. Heyzine gibi: Shopify sayfasına yapıştırılan kısa bir kodla gömülür, sayfalar çevrilerek gezilir, PDF olarak indirilebilir.
5. Daha çok görsel, daha etkileşimli, daha renkli.

## Çalışma şekli
- Barındırma: Vercel, depo kökü proje köküdür. Statik kabuk `site/` klasöründen, veri ve sayfalar Python işlevlerinden (`api/*.py`, yalnızca standart kütüphane) gelir.
- `GET /api/katalog?p=veri` → Shopify Admin API'den okunan, normalleştirilmiş ürün verisi (JSON).
- `GET /api/katalog?p=kitap` → sayfa çevirmeli görünümün bütün A4 sayfaları (HTML parçası + meta).
- `GET /api/katalog?p=bolum-03` (01–07), `?p=ana`, `?p=arama` → liste görünümünün parçaları.
- `GET /api/durum` → bağlantı ve son derleme tanısı (gizli bilgi içermez).
- Önbellek: her yanıt `Cache-Control: public, s-maxage=60, stale-while-revalidate=604800` ile döner. Ziyaretçi hep önbellekteki kopyayı anında alır; kopya bir dakikadan eskiyse arka planda yenilenir. Ayrı zamanlayıcı ya da webhook gerekmez.
- Sayfa işlevleri veriyi önce kendi `?p=veri` adresinden (önbellekten) ister; olmazsa aynı süreç içinde Shopify'dan okur.
- Dayanıklılık: Shopify'a ulaşılamazsa ya da yanıt bozuksa depodaki son sağlam veri (`veri/yedek/urunler.json`) kullanılır ve yanıtta `kaynak: "yedek"` yazar. Katalog hiçbir koşulda boş ya da hata sayfası göstermez.

## Shopify bağlantısı (eski alacam-katalog uygulamasıyla aynı)
- Ortam değişkenleri: `SHOPIFY_SHOP` (dx0nin-1q.myshopify.com), `SHOPIFY_CLIENT_ID`, `SHOPIFY_CLIENT_SECRET`.
- Belirteç: `POST https://{shop}/admin/oauth/access_token`, form gövdesi `grant_type=client_credentials&client_id=…&client_secret=…`; yanıt `{access_token, expires_in}`.
- Sorgu: `POST https://{shop}/admin/api/2026-10/graphql.json`, başlık `X-Shopify-Access-Token`. Yanıttaki `extensions.cost.throttleStatus` bütçesine uyulur; `THROTTLED`/429'da beklenip yeniden denenir.
- Yetkiler: `read_products`, `read_publications` (menü okuma yetkisi olmayabilir; yoksa depodaki menü dosyası kullanılır).
- Kapsam: `status: ACTIVE` olan bütün ürünler; başka süzgeç yok (çevrimiçi mağazada yayında olup olmamasına bakılmaz). "Mağazada gör" bağlantısı `onlineStoreUrl`, yoksa `https://alacamdagitim.com/products/<handle>`. Ürün katalogdan yalnızca Shopify'da silinince ya da ACTIVE olmaktan çıkınca düşer.
- `veri/yedek/urunler.json` yalnızca canlı verinin acil durum kopyasıdır (`scripts/yedek_guncelle.py` yayındaki `?p=veri`'den yazar; eşitleme kaydını da taşır, böylece soğuk başlangıçta yalnız o zamandan beri değişen ürünler okunur).
- `/api/durum` > `urun_sayilari`: Shopify'daki ACTIVE ürün sayısı (`productsCount(query:"status:active")`), katalogdaki ürün sayısı ve yapıya yerleşen ürün sayısı yan yana; `esit: true` olmalıdır.
- Gizli değerler hiçbir çıktıya, günlüğe ya da hata mesajına yazılmaz.

## Dosya sahipliği (aynı anda çalışan üç iş)
| İş | Sahip olduğu dosyalar |
|---|---|
| A · Veri ve sunucu | `canli/` (shopify.py, urunler.py, derle.py), `api/`, `vercel.json`, `.vercelignore`, `scripts/yerel_sunucu.py`, `scripts/yapi_kur.py`, `veri/yedek/`, `veri/kaynak/tur_esleme.json` |
| B · Tasarım üreticileri | `scripts/katalog_uret.py`, `scripts/web_uret.py` |
| C · Görüntüleyici | `site/` (index.html, kitap.js, kitap.css, liste sayfası, fontlar, logo), `site/GOMME.md` |

## Arayüz sözleşmesi

### Normalleştirilmiş ürün (A üretir; bugünkü `veri/katalog.json` ile aynı biçim)
`{handle, title, brand, type, tags[], collections[{handle,title}] ya da başlık listesi, url, image, images[], description, bullets[], specs{columns,rows}|null, options[], rows[{id, traits, sku, barcode, caseBarcode, packSize, caseSize, caseUnit, image, gramsPerUnit, box{dims_cm,gross_kg,pallet_qty}}]}`

### Yapı (A üretir; bugünkü `veri/katalog_yapi.json` ile aynı biçim)
`scripts/yapi_kur.py` içinde: `yapi_kur(urunler: list, *, menu_metni: str|None = None) -> dict`. Dosya okumaz/yazmaz (komut satırı sarmalayıcısı ayrı kalır). Hiçbir veri durumunda istisna fırlatmaz; her ürün tam bir kez yerleşir.

### Sayfa üreticileri (B üretir)
- `katalog_uret.kitap_uret(yapi: dict, urunler: list, *, gorsel: str = "cdn") -> dict`
  döner: `{"html": "<section class=\"sayfa\" …>…</section>…", "css": "…", "sayfa_sayisi": N, "dizin": [{"no","ad","sayfa","renk","gruplar":[{"ad","sayfa","yapraklar":[{"ad","sayfa"}]}]}], "aileler": {aile_id: sayfa_no}}`
  `gorsel="cdn"`: görseller doğrudan `cdn.shopify.com` adresleriyle (`width` parametresi) gelir, yerel dosya ya da `sips`/`curl` kullanılmaz. `gorsel="yerel"`: bugünkü davranış (PDF için).
- `web_uret.site_uret(yapi: dict, urunler: list) -> dict[str, str]` : `{"ana": html_parcasi, "bolum-01": …, "arama": json_metni, "css": …}`.
- İkisi de dosya sistemine yazmaz, ağ kullanmaz, hiçbir veri durumunda istisna fırlatmaz.

### Sayfa HTML'i (B üretir, C kullanır)
- Her A4 sayfa: `<section class="sayfa" id="s{N}" data-no="{N}" data-bolum="{01..07|kapak|icindekiler|siparis}" style="--bolum:{renk}">`. Ölçüler mm; sayfa 210 × 297 mm.
- Ürün fotoğrafı taşıyan her öğe: `class="foto"` ve `data-galeri="url1|url2|…"` (ürünün bütün görselleri, en çok 8), `data-baslik="Ürün adı"`, `data-url="mağaza adresi"`.
- İç bağlantılar `href="#s{N}"` biçimindedir. Aile kapsayıcısı `data-aile="{aile_id}"` taşır.
- Baskı: `@page{size:A4;margin:0}`; her sayfa `break-after: page`.

### Bölüm renkleri
| No | Bölüm | Renk |
|---|---|---|
| 01 | Gıda Ürünleri | `#C2334D` |
| 02 | Kullan At Grubu | `#E0782F` |
| 03 | Bardak & Kapaklar | `#2F5BD3` |
| 04 | Ekipman & Makineler | `#7357C9` |
| 05 | Sarf Malzemeleri | `#1597A8` |
| 06 | Ambalaj, Kağıt Çanta & Torbalar | `#2E8B57` |
| 07 | Baskılı Ürünler | `#D0368A` |

Menüden gelen yeni bir bölüm çıkarsa renk sırayla şu yedeklerden alınır: `#8B5A3C`, `#3F4A59`, `#B8860B`.

## Yerelde çalıştırma
`python3 -I scripts/yerel_sunucu.py` → `http://127.0.0.1:8780`. Shopify değişkenleri yoksa (ya da `.env` dosyası yoksa) yedek veriyle çalışır.

## Yanıt biçimleri
(İş A yazar; `canli/yanit.py`. Görüntüleyici bu bölüme göre okur.)

**Ortak başlıklar** — her `/api/*` yanıtı:
- `Cache-Control: public, s-maxage=60, stale-while-revalidate=604800`, `Vary: Accept-Encoding`, `Access-Control-Allow-Origin: *`
- `X-Katalog-Kaynak: shopify | yedek` — verinin geldiği yer. `X-Katalog-Surum: <16 hex>` — veri sürümü (ürünler + menü özetinden); iki yanıtın aynı veriden kurulduğunu bununla anlayın.
- `X-Katalog-Hata: <kod>` yalnız Shopify okunamadıysa (ör. `configuration_missing`, `authentication_failed`, `access_denied`, `rate_limited`, `timeout`, `bulk_failed`). Yanıt yine 200 ve doludur.
- `X-Katalog-Durum: son-saglam | yedek-derleme` yalnız bir hata sonrası önceki sağlam yanıt ya da yedek veriyle kurulan yanıt döndüyse.
- İstemci `Accept-Encoding: gzip` gönderiyorsa gövde gzip'lidir (tarayıcılar her zaman gönderir).

| İstek | Content-Type | Gövde |
|---|---|---|
| `?p=veri` | `application/json` | `{kaynak, zaman, surum, hata_kodu?, kirpildi?, tani?:{okuma_yolu, sure_sn, istek_sayisi, menu}, menu_metni, urun, satir, urunler:[normalleştirilmiş ürün]}`. Gövde 4 MB'ı aşarsa açıklamalar ve maddeler kısaltılır (`kirpildi: 1..4`); ürün ve satır asla atılmaz. |
| `?p=kitap` | `application/json` | `{meta:{kaynak, zaman, surum, hata_kodu?, urun, satir, aile, sayfa_sayisi, uretici_uyarisi?}, html, css, sayfa_sayisi, dizin, aileler, parca, parca_sayisi}` — `html`, `css`, `dizin`, `aileler` doğrudan `kitap_uret()` çıktısıdır. Tarayıcıda `parca_sayisi` hep 1'dir. |
| `?p=kitap&parca=N` | `application/json` | Yalnız gzip kabul etmeyen istemci ve 4 MB'ı aşan kitapta: ilk yanıt `parca_sayisi > 1` ve ilk parçanın `html`'ini taşır; `parca=2..K` → `{meta, parca, parca_sayisi, html}`. Parçaların `html`'i sırayla eklenir (`</section>` sınırlarından bölünür). Görüntüleyicinin bunu desteklemesi gerekmez. |
| `?p=ana` | `text/html` | Liste görünümünün ana sayfa parçası (`site_uret()["ana"]`), doğrudan `innerHTML` olarak eklenir. |
| `?p=bolum-NN` | `text/html` | Bölüm parçası (`site_uret()["bolum-NN"]`, `NN` = 01, 02, … menüden yeni bölüm gelirse 08, 09 …). Olmayan bölüm → 404 + JSON `{hata:"bolum_yok"}`. |
| `?p=arama` | `application/json` | `site_uret()["arama"]` metni olduğu gibi (arama dizini). |
| `?p=css` | `text/css` | Liste görünümünün CSS'i (`site_uret()["css"]`). |
| bilinmeyen `p` | `application/json` | 404 `{hata:"bilinmeyen_sayfa", gecerli:[…]}` |
| `/api/durum` | `application/json` | `{zaman, kaynak, veri_yolu, son_esitleme, surum, veri_hata_kodu, shopify_okumasi:{okuma_yolu, sure_sn, istek_sayisi, menu}, sayilar:{urun, satir, bolum, yaprak, aile, sayfa_tahmini, kitap_sayfa?}, menu_kaynagi: shopify\|dosya, kontrol:{urun_girdi, urun_yerlesen, satir_girdi, satir_cikti, tamam…}, uyari_sayisi, uyarilar[≤20], shopify:{ayar_var, erisilebilir, hata_kodu, magaza, yetkiler[], eksik_yetki[], menu_yetkisi, okuma_yolu: toplu\|sayfali, sure_sn, istek_sayisi, son_basarili, son_deneme}, sure_sn}`. Gizli değer içermez. |

`p` verilmezse `kitap` kabul edilir. Katalog yanıtı hiçbir koşulda 500 dönmez: hata olursa aynı süreçteki son sağlam yanıt, o da yoksa `veri/yedek/urunler.json` ile kurulan yanıt, o da olmazsa kısa ömürlü (`s-maxage=10`) sade bir yanıt döner.

**Veri akışı:** Yalnızca `?p=veri` Shopify'ı okur ve bunu **artımlı** yapar (`canli/esitle.py`): bir önceki sağlam veriyi (süreç içi kopya → kendi `?p=veri` önbelleği, `X-Katalog-Ic: taban` başlığıyla, karşı taraf bu başlıkta asla Shopify okumaz → son çare `veri/yedek/urunler.json`) taban alır; koleksiyon listesi (1 istek) + ACTIVE ürünlerin kimlik taraması (`products(first:250, query:"status:active"){id handle updatedAt status}`, ~6 istek) yapar; yalnız yeni / `updatedAt`'i değişen ürünleri `nodes(ids:)` ile getirir; Shopify'da silinen ya da ACTIVE olmaktan çıkanları çıkarır. `updatedAt`'i değişen koleksiyonun yalnız üyeleri okunur (adımda en çok 5; kalanı sonraki adımda); ayrıca her adımda dönen bir dilim (2 × 85 etkin ürün, ~2 istek) ürünlerin bütün koleksiyon kimliklerini yeniler, ~8 adımda bir tur tamamlanır ve iz bırakmayan üyelik değişiklikleri de yakalanır. Bir adımın süre bütçesi 22 sn'dir; getirilemeyen ürünler tabandaki halleriyle kalır ve sonraki adımda getirilir (soğuk başlangıçta tam okuma böylece birkaç adıma bölünür, katalog hiç boşalmaz; bu sırada `esitleme.yenileme_suruyor: true` ve yanıtlar `s-maxage=15`). Eşitleme durumu `?p=veri` gövdesindeki `esitleme` alanında taşınır (`{sema, zaman, urunler:{pid:[handle, updatedAt, [koleksiyon id]]}, koleksiyonlar:{id:[handle, title, updatedAt]}, kol_imlec, kol_tur_basi, kol_tarama, tam_okuma, bekleyen, yenileme_suruyor}`). Toplu işlem (`bulkOperationRunQuery`) bu uygulamanın yetkisiyle `ACCESS_DENIED` verir; yalnızca tanıya yazılır ve 6 saat yeniden denenmez.

Sayfa istekleri (`kitap`, `ana`, `bolum-NN`, `arama`, `css`) ve `/api/durum` Shopify'ı **hiç beklemez**: süreç içi veri (<120 sn) → kendi `?p=veri` önbelleği (≤3 sn) → süreç içi eski veri → yedek dosya. Yedek veriyle ya da süren bir tam okuma sırasında kurulan yanıt `Cache-Control: public, s-maxage=15` ile döner. `/api/durum` ~3 sn içinde döner; `esitleme` alanı yenilemenin sürüp sürmediğini, `shopify_okumasi` son adımın istek / süre / fark sayılarını ve her denenen yolun hata kodu ile Shopify'ın temizlenmiş hata metnini (`denemeler`, `toplu`, `son_hata_denemeleri`) gösterir. Yapı ve sayfalar veri sürümü başına süreç içinde önbelleklenir.

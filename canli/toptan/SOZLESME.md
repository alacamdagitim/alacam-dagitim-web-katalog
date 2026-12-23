# Toptan giriş · sunucu–tarayıcı sözleşmesi (dal: toptan-giris)

Herkese açık katalog fiyatsızdır ve öyle kalır. Fiyatlar yalnız girişten sonra, kişiye özel yanıtlarda gider.
Bütün yanıtlar JSON, `Cache-Control: private, no-store`, `X-Robots-Tag: noindex`. Hata gövdesi: `{"kod": "...", "ileti": "Türkçe açıklama"}`.
POST istekleri: aynı köken (Origin sunucusu = Host; `Sec-Fetch-Site: cross-site` reddedilir), `Content-Type: application/json`, gövde en çok 20 KB.
Para değerleri kuruş cinsinden tam sayıdır (125000 = 1.250,00 TL). Varyant kimlikleri Shopify varyant numarasıdır (rakam dizisi; sayfada `data-v`).

## Oturum
- `GET /api/toptan?i=ben`
  - giriş yok: `{"hazir": true|false, "giris": false, "kip": "eposta"|"shopify", "talep": true|false}` — `hazir: false` ise giriş henüz kurulmamıştır, arayüz giriş düğmesini hiç göstermez. `kip` giriş penceresini seçer.
  - giriş var: `{"hazir": true, "giris": true, "kip": "...", "dogrulanmamis": true|false, "durum": "toptan"|"bekliyor"|"tanimsiz", "eposta": "...", "ad": "...", "firma": "..."|null, "konum": "..."|null, "para": "TRY", "kdv_dahil": true|false|null, "deneme": true|false}`
    - `toptan`: e-posta, toptan kataloğu tanımlı bir şirketin kişisi; fiyatlar açılır.
    - `bekliyor`: şirket kaydı var ama katalog atanmamış (fiyat açılmaz; ya da başvurusu inceleniyor).
    - `tanimsiz`: şirket kaydı yok; başvuru formu gösterilir.
- **Geçerli giriş (kip `eposta`; sahibin kararı, 6 Aralık 2026: "Doğrulamasız olsun"):** `POST /api/toptan?i=eposta` gövde `{"eposta": "..."}` → 200 `{"giris": true, "durum": "toptan"|"bekliyor"|"tanimsiz"}` + oturum çerezi; 400 `gecersiz` (`alanlar.eposta`), 429, 503. Sunucu Shopify'da o e-postanın müşterisine ve şirketine bakar; şirketine etkin katalog atanmışsa `toptan`. E-postanın yazana ait olduğu DOĞRULANMAZ: oturum `dogrulanmamis: true` taşır, `ad` boş döner, bu oturumdan giden taslak sipariş ve başvuru Shopify'da "E-posta doğrulanmadı" etiketi ve not satırı alır. Shopify'da müşterisi olmayan e-posta `tanimsiz` oturum alır (başvuru formu; başvuruda şirket kişisiyle birlikte oluşturulur). E-posta gövdede gider, adrese yazılmaz.
- Kip `shopify` (kod duruyor, arayüz kullanmıyor; kip `eposta` iken `i=giris`, `i=donus` ve `/toptan/donus` 404 `bilinmeyen` döner): `GET /api/toptan?i=giris&don=/yol[&eposta=...]` → 302 ile kimlik doğrulamaya gider (Shopify müşteri girişi: e-postaya tek kullanımlık kod; yerel denemede örnek giriş sayfası). Dönüşte `don` adresine (yalnız aynı sitedeki yol) 302; adresin sonuna `#toptan=toptan|bekliyor|tanimsiz|hata` eklenir.
- `POST /api/toptan?i=cikis` → `{"giris": false}`
- Sunucu oturumla birlikte tarayıcının okuyabildiği `alacam_t=1` çerezini de koyar (içinde bilgi yoktur; ilk boyamada fiyat sütunlu düzeni istemek için). Oturum çerezi `HttpOnly`'dir.
- **Gömülü kip (`?gomulu=1`; katalog başka bir sitenin çerçevesinde, tarayıcı çerezi göndermez):** oturum çerez yerine `X-Alacam-Oturum` başlığıyla taşınır. Tarayıcı her isteğe bu başlığı koyar: elindeki oturum değeri, yoksa `0`. Başlık geldiyse sunucu çerezi hiç okumaz ve hiç çerez yazmaz; oturum doğduğunda ya da yenilendiğinde (giriş, yeniden denetim) yeni değeri aynı adlı yanıt başlığında verir, çıkışta `0` verir; değişmeyen oturumda başlık dönmez. Değer çerezdekiyle aynı imzalı metindir (en çok 3000 karakter; bozuk, süresi geçmiş ya da boş değer = giriş yok). Tarayıcı değeri bellekte ve sekmenin oturum deposunda (`sessionStorage`: `alacam-toptan-oturum`) tutar, fiyatlı düzen işaretini `alacam-toptan-f` anahtarında; sekme kapanınca ikisi de silinir. Gömülü kipte yalnız `eposta` kipi çalışır (Shopify'ın giriş sayfası çerçevede açılmaz): `kip` başka ise düğme çizilmez.

## Fiyat (yalnız `durum: toptan`; yoksa 401 `giris_gerekli` / 403 `toptan_degil`)
- `POST /api/toptan?i=fiyat` gövde `{"v": ["50897567711538", ...]}` (en çok 120 kimlik) →
  `{"para": "TRY", "kdv_dahil": true|false|null, "f": {"<v>": {"k": 125000, "e": 150000|null, "min": 1, "art": 1, "mak": null, "kd": [[10, 118000], [50, 110000]]} | null}}`
  - `k` birim fiyat, `e` üstü çizili karşılaştırma fiyatı, `min/art/mak` miktar kuralı (en az, artış, en çok), `kd` miktar kademeleri (adet ve üstü için birim fiyat).
  - `null`: varyant bu müşterinin kataloğunda yok; sayfada "—" görünür.
- `GET /api/toptan?i=urun&v=<v>` → `{"v": "<v>", "secenekler": [{"v": "...", "ad": "1 Koli (150 Adet)", "sku": "...", "k": ..., "e": ..., "min": ..., "art": ..., "mak": ..., "kd": [...]}]}` — satırın ürünündeki, o satıra ait bütün varyantlar (satırın kendi varyantı ilk sırada; paket ve koli seçenekleri). Tek varyant varsa tek öğe.

## Sipariş (yalnız `durum: toptan`)
- `POST /api/toptan?i=ozet` gövde `{"kalemler": [{"v": "...", "adet": 12}]}` → `{"kalemler": [{"v", "adet", "k", "tutar"}], "ara": ..., "kdv": ...|null, "toplam": ..., "uyari": ["..."]}` — Shopify'ın hesapladığı tutarlar; hiçbir şey oluşturmaz.
- `POST /api/toptan?i=siparis` gövde `{"talep": "<uuid v4>", "kalemler": [{"v": "...", "adet": 12, "k": 125000}], "not": "..."}` (1–50 kalem, not en çok 500 karakter)
  - 201 `{"durum": "olustu", "ad": "#D1234", "talep": "..."}` — Shopify'da şirket adına taslak sipariş.
  - 200 aynı gövde: aynı `talep` kodu daha önce oluşturulmuş (yinelenen gönderim ikinci taslağı oluşturmaz).
  - 409 `{"kod": "fiyat_degisti"|"miktar"|"katalogda_yok"|"tukendi", "ileti": "...", "kalemler": [{"v": "...", "k": ..., "min": ..., "art": ..., "mak": ...}]}` — güncel değerlerle; kullanıcı onaylayıp yeniden gönderir.
  - 409 `{"kod": "sonuc_belirsiz", "ileti": "...", "talep": "..."}` — yeniden gönderilmez, aynı `talep` koduyla sorulur.
  - 429 / 503 `{"kod": "...", "ileti": "...", "bekle": saniye}` — hiçbir şey oluşmadı; `bekle` saniye sonra aynı `talep` koduyla yeniden gönderilir. Yineleme denetimi (Shopify'da `talep-<uuid>` etiketi araması) okunamazsa da 503 `shopify_yok` döner ve sipariş gönderilmez.

## Başvuru (giriş var, `durum: tanimsiz`)
- `POST /api/toptan?i=basvuru` gövde
  `{"talep": "<uuid v4>", "firma": "...", "ad": "...", "soyad": "...", "telefon": "...", "vergi_dairesi": "...", "vergi_no": "...", "il": "...", "ilce": "...", "adres": "...", "posta_kodu": "...", "isletme_turu": "...", "not": "...", "liste": [{"ad": "...", "kod": "...", "adet": 3}], "web": ""}`
  - e-posta gövdede yoktur: oturumdaki doğrulanmış e-posta kullanılır. `web` görünmeyen bot tuzağıdır, boş olmalıdır.
  - zorunlu: firma, ad, soyad, telefon, vergi_no (10 ya da 11 rakam), il, adres. `liste` isteğe bağlı: başvuranın o anki sipariş listesi (en çok 50 satır).
  - 201 `{"durum": "alindi"}`; sonraki `i=ben` yanıtı `bekliyor` döner.
  - 400 `{"kod": "gecersiz", "ileti": "...", "alanlar": {"vergi_no": "10 ya da 11 rakam olmalı"}}`

## Girişsiz sipariş talebi (oturum gerekmez; sahibin isteği, 7 Aralık 2026)
- `GET /api/toptan?i=ben` her yanıtta `"talep": true|false` taşır: uygulamada `write_draft_orders` yetkisi varsa `true` (giriş kurulu olmasa da). Arayüz "Siparişi gönder" düğmesini yalnız `true` iken çizer.
- `POST /api/toptan?i=talep` gövde
  `{"talep": "<uuid v4>", "eposta": "...", "firma": "...", "ad": "...", "soyad": "...", "telefon": "...", "vergi_dairesi": "...", "vergi_no": "...", "il": "...", "ilce": "...", "adres": "...", "posta_kodu": "...", "isletme_turu": "...", "not": "...", "web": "", "kalemler": [{"v": "<varyant>", "adet": 3}], "liste": [{"ad": "...", "kod": "...", "adet": 2}]}`
  - zorunlu: eposta, firma, ad, soyad, telefon, vergi_no (10 ya da 11 rakam), il, adres (başvuru formunun alanları + e-posta). `web` görünmeyen bot tuzağıdır.
  - `telefon_ulke` (isteğe bağlı; başvuruda da geçerli): telefonun ülke kodu, artısız rakam (`"90"`, `"49"`). Gönderilmezse `"90"` sayılır; `""` ise numara `+` ya da `00` ile başlamalıdır. Sunucu numarayı `+<ülke kodu><numara>` biçimine çevirir (baştaki 0 atılır; numara `+` / `00` ile başlıyorsa ülke kodu numaranın içinden alınır) ve Shopify'a hep bu biçimde yazar. Türkiye numarası alan koduyla 10 hane olmalıdır; değilse 400 `gecersiz`, `alanlar.telefon`.
  - `kalemler`: sayfadaki `data-v` kimlikleri (en çok 50; aynı varyant bir kez). `liste`: varyant kimliği bilinmeyen satırlar (eski kayıtlar; en çok 50). İkisi birden boş olamaz. Fiyat gönderilmez.
  - 201 `{"durum": "olustu", "ad": "#D1042", "talep": "<uuid>"}`; aynı `talep` yeniden gelirse 200 ve aynı ad (ikinci taslak oluşmaz). Yanıt fiyat ya da tutar TAŞIMAZ.
  - 400 `gecersiz` (`alanlar` ile), 409 `sonuc_belirsiz` (aşağıda), 422 `reddedildi`, 429, 503 `kapali` (yetki yok), 503 `shopify_yok` + `bekle` (yineleme denetimi okunamadı; hiçbir şey gönderilmedi).
  - 409 `{"kod": "sonuc_belirsiz", "ileti": "...", "talep": "<uuid>", "bekle": saniye}`: Shopify yazmaya yanıt vermedi. Arayüz `bekle` saniye dolmadan yeniden göndermez, sonra AYNI `talep` koduyla gönderir: sunucu önce sorar; ilk denemeden 75 sn geçtiyse ve başarılı arama taslağı bulamadıysa bir kez daha oluşturur. `bekle` YOKSA bu hak kullanılmıştır: yeniden gönderim yalnız sorar, arayüz `talep` kodunu gösterip firmaya iletilmesini ister. `ileti` iki durumda da kodu içerir. (Firma girişli `i=siparis` hiç yeniden oluşturmaz.)
  - Oturum okunmaz ve değişmez; taslak şirket adına açılmaz (toptan katalog uygulanmaz, Shopify'ın varsayılan fiyatları yazılır).
  - Müşteri kaydı (sunucu içi; yanıtı değiştirmez, e-postanın kayıtlı olup olmadığı yanıttan anlaşılmaz): e-posta Shopify'da kayıtlıysa taslak o müşteriye bağlanır (`purchasingEntity.customerId`; müşteri kartı değiştirilmez). Kayıtlı değilse ve uygulamada `write_customers` varsa `customerCreate` ile yeni müşteri açılır (ad, soyad, e-posta, telefon, firma adlı adres; etiketler `Dijital Katalog`, `Girişsiz talep`, `E-posta doğrulanmadı`) ve taslak ona bağlanır. Yetki yoksa, müşteri açılamazsa ya da istek süresi azaldıysa taslak müşterisiz düşer.
  - Fren (sunucu içi; yanıtı değiştirmez): son bir saatte 20 `Girişsiz talep` taslağı varsa kayıtlı olmayan e-postaya müşteri açılmaz ve taslak yalın düşer (e-posta, telefon ve adres alanları boş: Shopify e-posta alanından kendisi müşteri açar); bütün bilgiler nottadır.

## Sayfa (üretici)
- Sipariş verilebilir her öğe `data-v="<varyant>"` taşır: satır tablolarında `tr`, işaret tablosunda varyant hücresi (`td`), tek ürün bloğu.
- `f=1` parametresi (`/api/katalog?p=kitap|ana|bant-N|css`) fiyat sütunlu düzeni verir: başlık `th.fy` "Fiyat", gövde `td.fy[data-v]` boş; tek ürün bloğunda `span.fy[data-v]` boş. Bu düzende fiyat yoktur (herkese açık önbelleklenir); hücreleri tarayıcı `i=fiyat` yanıtıyla doldurur.
- Aynı düzende her satır tablosu satırının son hücresi `td.se`'dir (bağlantı okundan sonra; başlıkta `th.se`): satırın `data-v`'si varsa içinde `button.se-b` ("Listeye ekle"; ürün listedeyse "Listede, miktarı değiştir"), yoksa boş. Tek ürün bloğunda düğme `span.fy`'nin ardındadır. Düğme sunucuya bir şey göndermez: `site/sepet.js` satırın sipariş kartını açar.

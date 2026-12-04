# Canlı katalog mimarisi

Hedef: katalog, Shopify'daki güncel veriden kendiliğinden üretilir. Elle yeniden üretme, elle ürün dışlama ve derlemeyi durduran kural yoktur.

## Kullanıcının istekleri (3 Aralık 2026)
1. v4 düzeni kalır; renkler harf bantlarından gelir (açılış, kenar sekmesi, tür başlığı, aile başlığı çizgisi, tablo çizgileri). Kapak ve arka kapak siyah-sarı kalır.
2. Sürekli veri akışı: mağazada yapılan her değişiklik kataloğa kendiliğinden yansır.
3. Hiçbir ürün dışarıda kalmaz. Shopify'da status'u ACTIVE olan her ürün katalogda görünür; başka ürün görünmez. Kod ürün eklemez, çıkarmaz, birleştirmez, yeniden adlandırmaz (sahibin kuralı, 4 Aralık 2026: "Ürünleri Shopify'da ben yönetiyorum; ACTIVE olanların hepsi listelenmeli"). Elle dışlama, üst sınır ya da "bu veri beklenmiyordu" diye derlemeyi durduran kontrol olmaz.
4. Heyzine gibi: Shopify sayfasına yapıştırılan kısa bir kodla gömülür, sayfalar çevrilerek gezilir, PDF olarak indirilebilir.
5. Daha çok görsel, daha etkileşimli, daha renkli.
6. Düzeni yalnız Shopify belirler (sahibin kararı, 4 Aralık 2026): bölüm = Shopify ürün türü (`productType`), grup = marka (`vendor`). Site menüsü, koleksiyonlar ve elle yazılmış yerleşim kuralları kullanılmaz (`site_menu.txt`, `tur_esleme.json` silindi). Aile mantığı yalnız satırların nasıl gruplanıp çizildiğini belirler, ürünün nerede durduğunu ya da görünüp görünmediğini belirlemez.

## Kullanıcının istekleri (4 Aralık 2026, ikinci tur)
1. Renk ve genel tasarımda seçenek: dört tema, tek üretici (aşağıda **Tasarım temaları**); karşılaştırma `site/tasarimlar.html`.
2. Daha çok ürün görseli: sayfa sonu fotoğraf dolgusu, kapakta ve bant açılışlarında daha çok görsel.
3. Adres ve e-posta her yerde: `veri/kaynak/iletisim.json` (sahibi düzenler) kapakta, her içerik sayfasının altında, bant açılışlarında, sipariş sayfasında, görüntüleyici çekmecesinde ve liste görünümünde.
4. Telefonda ok karakteri (U+2197) renkli emoji olarak çiziliyordu: bütün ok işaretleri satır içi SVG (`stroke: currentColor`). `scripts/test_ureticiler.py` üretilen HTML/CSS/JS'de ve `site/` dosyalarında U+2190–U+21FF ve U+2B00–U+2BFF aralığını yasaklar.
5. Çok ürünlü aileler satır olarak: tek varyantlı kardeşlerden oluşan aile ya da alt grup `SATIR_ESIK` (8) ve üstü ürün taşıyorsa her ürün kendi görselli satırında (8 mm satır, 7 mm görsel; sütunlar stok kodu, ürün + alt satır, hacim/ölçü, koli içi, barkod, bağlantı). Küçük kümeler hücre olarak kalır. Liste görünümü aynı kuralı izler.

## Kullanıcının istekleri (4 Aralık 2026, üçüncü tur)
Sahibin dört tema üzerine görüşü: Görsel'den yalnız içerik sayfalarındaki tür başlığı (büyük kahraman görsel + küçük görseller) beğenildi; renkler karışık; Canlı kapaktaki ürün ızgarası kötü; Klasik'in bant açılışı beğenildi; bunun dışında Canlı iyi. Karşılığı:
1. Yeni tema `secki` (varsayılan): Canlı'nın her şeyi + Klasik'in bant açılışları + Görsel'in tür başlıkları (sayfalama ölçüleriyle: `TUR_H` 52, `TUR_IMG` 21, `TUR_FREE_ZONE` 60) + sade kapak + sakin renk.
2. Kapak seçenekleri `?kapak=` (her temayla): `sade` (tipografik; logo, başlık, sayılar, logodaki eğik A, tür sayılı harf bantları, iletişim), `serit` (sade + alt üçte birde beş eşit beyaz karede temiz kesik ürün fotoğrafı; liste boşsa `sade`), `kartlar` (Klasik'in 8 bant kartı, fotoğraflar temiz listeden). Temaların kendi kapakları da ad olarak geçerli (`canli`, `klasik`, `vitrin`, `gorsel`).
3. Renk paletleri `?renk=` (her temayla; `katalog_uret.PALETLER`, veri tablosu): `sakin` (OKLCH L 0,52 C 0,085, eşit aralıklı tonlar; renk yalnız açılışta, kenar sekmesinde ve tür başlığında, çizgiler ve marka çubukları nötr arduvaz `#586070`), `gecis` (A–B laciverten T–Z yeşile sıralı geçiş), `marka` (yalnız siyah + sarı; harfler ayırır), `canli` (eski doygun renkler), `klasik` (v1). Paletin `ek` alanı sayfa CSS değişkenlerini verir: `--cizgi`, `--imle`, `--aksan`, `--pno-z`, `--pno-y`, `--sekme-harf` (boşsa bant renginden). Kontrast değişkenleri her renkten hesaplanır.
4. Temiz ürün görselleri: `scripts/kapak_gorselleri.py` (çevrimdışı, elle) bantların en büyük ailelerinden ~200 ürünün ilk görselini cdn.shopify.com'dan küçük indirir, `sips` ile BMP'ye çevirip kenar halkasının beyazlığını / tekdüzeliğini ve ürünün kareyi doldurma oranını ölçer; en iyi 40'ı `veri/kaynak/kapak_gorselleri.json` > `kapak`, eşiği geçemeyenleri `elenen` listesine yazar. Canlı üretici ağ kullanmaz, yalnız bu dosyayı okur; ürünün görseli değişmişse kaydı yok sayar. Açılış görselleri, tür başlığı görselleri ve fotoğraf dolgusu `elenen` görselleri sona bırakır.
5. Karar panosu `site/tasarimlar.html`: önce Seçki (varsayılan kapak ve renkle dört sayfa), sonra üç kapak, sonra dört palet (aynı açılış ve içerik sayfası, renk kutuları hex ve beyaz kontrastıyla), en altta kapalı "Önceki seçenekler". Her döşeme tam adres parametreleriyle açılır.

## Kullanıcının istekleri (4 Aralık 2026, beşinci tur: Atmosfer, varsayılan)
Sahip Yatay'ı beğendi ama dikey A4 istedi; bant açılışlarındaki görsel kullanımını ve kenardaki ürünleri sevdi, dikey boydan boya panel istemedi. Yeni varsayılan tema `atmosfer` (`tasarim.json` > `"varsayilan": "atmosfer"`, kapak `atmosfer`, renk `marka`; `?renk=sakin` da çalışır):
1. Yatay'ın dili (tek vurgu, ince gri üst şerit, sarı alt şerit, iki ağırlıklı tür başlığı); hiçbir yerde boydan boya dikey panel yok.
2. Bant açılışı (`opener_atmosfer`): üstte kenardan kenara bandın türlerinden bir atmosfer fotoğrafı (sayfanın %47'si; ≤ 6 türde %50, çok türde %38; yoksa açık gri zeminde büyük temiz kesik ürün), altta orta gri zeminde dev harf, ince "N ürün türü", sarı çizgi, sayılar, iki sütunlu tür listesi, iletişim.
3. Tür açılışı (`tur_banner`): tam içerik genişliğinde 55 mm yatay fotoğraf bandı ve türün adı küçük beyaz etikette; türün kullanılmamış atmosfer fotoğrafı yoksa açık gri zeminde 3–5 temiz kesik ürün. İkisi de yoksa sade başlık. Atmosfer fotoğrafı en az `ATMOSFER_MIN_PUAN` (78) puan ister; `tasarim.json` > `atmosfer` > `haric` elle çıkarılanlar. 40 ve üstü kalemli tür bandsız başlamaz (sığmazsa yeni sayfada başlar).
4. Kenar kümesi (`kenar_kumesi`): sayfa sonunda ≥ 40 mm boşluk varsa sayfadaki türlerin 1–3 büyük (35–60 mm) temiz kesik ürün görseli dış kenara dayalı, biraz taşarak, gövdenin altına hizalı; sayfada görünenler ve önceki kümeler yinelenmez; fotoğraf dolgusunun yerini alır. "Temiz" = `kapak_gorselleri.json` > `temiz` (bütün ürünlerin ilk görselleri ölçülür).
5. İçerik: ürün kartları (iki sütun), kalabalık aileler satır; çok varyantlı ailede büyük görselin hemen yanında başlık, açıklama ve özellik satırı (`kart_ozeti`: çeşit, ölçü, koli/paket içi), tablo görselin hemen altında.
6. Kapak: üst yarıda ortam fotoğrafı (`tasarim.json` > `atmosfer` > `kapak_gorseli`), altta logo, iki ağırlıklı başlık, sayılar, harf bantları, iletişim, sarı şerit. Sipariş sayfası: altta yatay ortam fotoğrafı (`siparis_gorseli`) ve sarı şerit; bütün iletişim ve WhatsApp QR'ı.

## Kullanıcının istekleri (4 Aralık 2026, altıncı tur: Atmosfer v2)
Şartname: `oneriler/atmosfer-v2-sartname.md`. Sahip: "Kocaman bloklar yok, hep satır; bir ürün sayfanın bir kısmında Rubikap formülüyle öne çıkabilir; az detaylı ürünlerde satırlar yarım sayfaya sıkışır, sağa büyük görsel gelir; kapağın alt kısmı iyi, yarısı fotoğraf olmasın." Yalnız `atmosfer` teması değişti:
1. İçerik yalnız satır (`SATIR_ESIK` 1, `hucre` "satir"): ürün kartı, vitrin ızgarası, aile başındaki görsel yok; aynı görselli satırlar tabloda birleşik görsel hücresinde (8 / 9 / 14,6 mm). Tek ürün satırı 14 mm (`single_block`). Teknik föy yalnız en az iki ana değerli makinelerde; diğerleri liste.
2. Dar kolon (`Family.dar`, `_dar_mi`): düzen liste / satır / tek, matris / iki sütun / ikinci tablo yok; sütunlar `fit_split(width=DAR_W)` ile 110 mm'ye hiçbir şey düşmeden ve ad kesilmeden sığar (ad genişliği üst sınırsız tahmin), aile başı sığar (başlık markayla başlıyorsa marka yazılmaz), görsel var. Dar ailenin bütün blokları `blk dar` (110 mm); yükseklik aynı, sayfalama değişmez. Bütün satırlarda aynı hacim / ağırlık sütun olmaz, aile başına çıkar; alt satır ölçüyü yinelemez.
3. Vurgu kolonu (`vurgu_kolonu`): sayfalama bittikten sonra her sayfadaki dar bölge (art arda dar bloklar) yüksekliğine göre sağdaki 65 mm'de yalın (yalnız görsel) / orta (görsel + kısa künye) / tam (görsel + ek açılar + Rubikap künyesi) / çift (üstte tam, altta türün atmosfer fotoğrafı ya da ikinci orta panel). Ürün belirlenimli seçilir: temiz kesik görsel önce (`kapak_gorselleri.json > temiz > puan`), sonra künye doluluğu, sonra sıra; her ürün katalogda bir kez (`R.vurgu_kul`), kapaktaki ve kenardaki ürünler hariç. Temiz görsel yoksa türün kullanılmamış atmosfer fotoğrafı, o da yoksa gri zeminde görsel. Öne çıkan satırın solunda sarı çizgi (`tr.vr`). `kitap_uret()["vurgu"]` panellerin kaydıdır (testler kullanır).
4. Tür bandı yalnız türün kullanılmamış atmosfer fotoğrafıyla (kapak ve bant açılışlarının alacağı fotoğraflar sayfalamadan önce `atm_plani` ile düşülür); gri kesik ürünlü bant ve marka başlığı görsel şeridi yok. Kenar kümesi yerine panelsiz ve ≥ 70 mm boşluklu sayfada tek kesik görsel, gövdenin sağ altında (`kenar_tek`).
5. Kapak `cerceve` (varsayılan): tipografi üstte, ortada solda 104 × 104 mm kare fotoğraf (`tasarim.json > atmosfer > kapak_gorseli`; yoksa oran ≥ 0,95 ve puan ≥ 78 olan en iyi aday, `kapak_haric` ve sipariş fotoğrafı hariç), yanında harf bantları; alt kısım eskisi gibi. `raf`: fotoğraf yerine taban çizgisinde dört dikey kesik ürün (`raf_gorselleri`). Eski kapak `?kapak=atmosfer`. Karar panosunda altı kapak adayı (`site/kapak-adaylari/`, yerelde üretilmiş görüntüler).
6. "Bu katalog nasıl okunur" örneği bir dar bölge + orta panel. Liste görünümünde de kart yok (yalnız satır).

## Atmosfer v3 (4 Aralık 2026, yedinci tur)
Şartname: `oneriler/atmosfer-v3-sartname.md` (baş tasarımcı). Yalnız `atmosfer` teması (`bayrak v3`); yapı v2'nin aynısı, yüzey yeniden:
1. Kapak `sade` (sarı zemin, eğik A); `cerceve` / `raf` / `atmosfer` önceki seçenekler. Palet `uclu` (`PALETLER["uclu"]`, `UCLU_AILE`): bantlar sarı / petrol / kiremit / nötr; `page_wrap` bandın değişkenlerini (`--b-koyu`, `--b-koyu-yazi`, `--b-ana`, `--b-ton2`, `--b-ton1` ve türevleri) sayfanın style'ına yazar (`bant_stil`).
2. Tür başlığı (`tur_bant`): F (44 mm atmosfer fotoğrafı + 26 mm bant, ≥ 10 kalem ve kullanılmamış fotoğraf), B (26 mm bant: ad, künye, 3–5 beyaz ürün karesi, tür QR'ı), C (13 mm). Sayfalayıcı sığmazsa sıradaki biçimi dener (`tur_bicimleri`); 40+ kalemli tür C ile başlamaz.
3. Her gövde satırı birinci sütunda kendi kare görseliyle (`HerSatir`, `satir_gorselleri`; görsel yoksa kum zeminli yer tutucu): liste, ikinci tablo, iki sütun, matris, föy tabloları. Birleşik hücre (`rowspan`) yok. Satır sonundaki küçük bağlantı işareti kalır (proje yöneticisinin kararı: her ürünün yanında "Mağazada gör"), açık gri.
4. Vurgu paneli kum zeminli kutuda, görsel iki eksende ortalı; kademeler 45 / 70 / 104 / 180 mm; sayfada en çok iki panel; ek açı ve "Mağazada gör" yok. Kenar görseli yok. Aile QR'ı yalnız 6+ satırlı ailelerde (`qr_esik`), marka etiketi yok.
5. Tek çizgi türü (satır kılı `#E6E3DA`); 700 ağırlık içerik sayfasında yalnız sayfa numarasında. Tarayıcı denetimi (`katalog_uret.JS`, `?denetim=1` > `v3`) ağırlık, renk, kenarlık, satır görseli, rowspan, object-position ve panel ortalamasını ölçer; `scripts/test_ureticiler.py --tarayici` bunları sıfır bekler.

## Atmosfer v3 düzeltmeleri (4 Aralık 2026, sekizinci tur)
Sahip: "Görsel iki kez çerçeveye giriyor; her görselin zemini beyaz değil", "öne çıkan ürünün yanındaki çizgi daha güzeldi", "satırları çok hafif zebra yap". Yalnız `atmosfer` teması:
1. Görsel kutularında renkli / kum zemin ve `mix-blend-mode: multiply` yok (satır, tür bandı karesi, vurgu paneli, teknik föy, tek ürün satırı, liste görünümü). Üretici bu ürün görsellerine `crossorigin="anonymous" data-zm` yazar (Shopify CDN her yanıtta `Access-Control-Allow-Origin: *`). `site/zemin.js` (görüntüleyici, liste, baskı) yüklenen görseli 48 × 48 tuvale çizip kenar halkasını okur: a) beyaz (≥ 250, tekdüze ya da halkanın yarısı beyaz: kenara değen ürün) olduğu gibi; b) tekdüze ama beyaz değil: kutunun zemini o renk (`data-zemin="b:#rrggbb"`); c) tekdüze değil: `object-fit: cover`, kutuyu tamamen doldurur (`.zm-kapla`). Kararlar adres başına bellekte ve `sessionStorage`'da (`alacam-zemin-2`); iş `requestIdleCallback` ile, sayfa çevirmeyi beklemez; CORS / kirli tuval hatasında görsel crossorigin'siz yeniden yüklenir, olduğu gibi kalır (`x`). Baskı kipi (`?yazdir=1`) bütün kararları bekler. Zebra satırındaki beyaz kenarlı (a) satır görseli satır zeminine karışır (multiply yalnız burada).
2. Öne çıkan satır: zemin yok; satırın solunda 0,5 mm boşlukla 0,9 mm, satır boyunca çizgi (`--b-ana`; sarı ailede `#FEC61F`).
3. Zebra: bütün ürün tablolarının (geniş, dar, alt gruplu, matris, föy tabloları, iki sütun, liste görünümü) çift gövde satırları nötr `#FAFAFA` (baskıda `#F7F7F7`; `ZEBRA`, `ZEBRA_BASKI`, `--zebra`); tablo ve alt grup başında yeniden başlar (üretici `z` sınıfı); gövde satır kılları saydam, tablo başı ve alt grup kılları kalır.
4. Marka başlığı (sahibin seçimi, "kenar çubuğu"; yalnız 2+ markalı türde): zemin, çizgi, monogram yok; solda iki satır boyu 1,4 mm çubuk (`--b-ana`), 3,2 mm boşluk, ad Poppins 600 5,6 mm m1, 0,8 mm altında "Tür · N ürün" Instrument Sans 500 2,6 mm m3. Çizimi yalnız `leaf_heading()`; ölçüleri `TEMALAR["atmosfer"]["olcu"]`: `LEAF_H` 10, `LEAF_GAP` 7, `AFTER_LEAF_GAP` 3,5. Liste görünümünde `.lh--k`.
Denetim (`?denetim=1` > `v3`): `zemin` (kutu zemini yalnız örneklenen renk, kaplama yalnız örneklemenin seçtiği, multiply yalnız zebra + a), `isaret` (öne çıkan satır ve marka çubuğu), `zebra`, `zm` (a / b / c sayıları). `scripts/test_ureticiler.py --tarayici` ayrıca üç yerel test görseliyle (beyaz, tekdüze gri, dokulu) + saydam PNG + CORS başlıksız başka köken + önbellek için `zemin.js`'i sınar.

## Tasarım arşivi (4 Aralık 2026)
`site/tasarimlar.html` artık bütün tasarımların arşivi (aynı adres): "Şu an yayında" (varsayılan seçim, `?p=temalar` > `varsayilan`), "Temalar" (sekiz tema, kendi kapak ve rengiyle: kapak, açılış, Şurup tür başlığı, içerik), "Kapaklar" (on kapak, Atmosfer + varsayılan renk üstünde), "Renk paletleri" (altı palet, Atmosfer'in aynı açılış ve Bar Sos sayfasında), "Önceki denemeler" (v2 görüntüleri, kapak adayları, `site/arsiv/` altında ilk öneriler (v4) ve marka başlığı seçenekleri, görüntüsüz kararlar). Her kartın durumu (Şu an varsayılan / Beğenildi / Reddedildi + neden / Denendi) sahibin geri bildiriminden, sayfadaki `TEMA` / `KAPAK` / `PALET` tablolarında elle yazılır; yeni tema, kapak ya da palet eklenince oraya da eklenir. Süzgeç Tümü / Beğenilen / Reddedilen. Küçük sayfalar kart görünüme yaklaşınca (`IntersectionObserver`) ve aynı anda en çok iki istekle yüklenir. `site/arsiv/ilk-oneriler.html`, `oneriler/katalog-tasarim-onerileri.html`'in kopyasıdır (ok karakterleri satır içi SVG).

## Kullanıcının istekleri (4 Aralık 2026, dördüncü tur: Rubikap)
Sahip referans kataloglardan en çok Rubikap'ı ve satır satır düzeni beğendi; market broşürü görünümü kesinlikle istenmiyor (fiyat yıldızı, kurdele, renkli kart çerçevesi, degrade, yuvarlak kart, "sepete ekle" düğmesi, kalabalık zemin, birbiriyle yarışan renkler yok). Rubikap dili: bol beyaz alan, tek vurgu rengi, ince gri üst şerit (küçük büyük harfle "TÜR / Marka"), kalın vurgu renginde alt şerit (kutulu sayfa numarası), logo altta; gri zeminli seri açılışları (iki ağırlıklı dev başlık, kısa sayı satırı, tek büyük fotoğraf). Üç tema (`RUBIKAP_TEMALARI`; varsayılan renk `marka`, `?renk=sakin` ile de):
1. `satir`: bugünkü satır düzeni Rubikap diliyle; satır 10 mm, görsel 9 mm, yoğun (dar, kalın) aile başlıkları, iki ağırlıklı tür başlığı (kalın ad + ince sayı, uzun ince çizgi).
2. `urunkarti`: dikey A4'te ürün blokları; ayrı görselli kardeşler ve arka arkaya gelen tek ürünlü aileler (`kart_gruplari`, en çok `SATIR_ESIK` − 1) iki sütunlu katı ızgarada kart (38 mm kesik görsel; stok kodu büyük ve kalın, ad, alt etiket, ölçü satırı `Ø / h / w`, paket ve koli içi, barkod); çok varyantlı ailelerde solda büyük görsel, sağda başlık, altta tablo; kalabalık aileler (≥ `SATIR_ESIK`) yine satır.
3. `yatay`: yatay A4 (297 × 210 mm). İçerik iç üçte ikide (183 mm; tek sayfalarda solda, çift sayfalarda sağda), dış üçte birde panel: tür açılan sayfada ve her 3 sayfada bir türün atmosfer fotoğrafı (`veri/kaynak/atmosfer_gorselleri.json`, `scripts/atmosfer_gorselleri.py` çevrimdışı yazar: ürünlerin ikinci ve sonraki görsellerinden kenarı beyaz olmayan, dokulu, renkli ~60 görsel, türe en çok 3), yoksa büyük kesik ürün görseli; tür adı sessizce panelin altında. Görüntüleyici yatay sayfayı tanır (`sayfa_boyu`): geniş ekranda iki sayfa yan yana, dar ekranda tek; baskıda `@page { size: A4 landscape }`. Dikey temalar etkilenmez.
Karar panosunun en üstünde "Rubikap'tan esinlenen seçenekler": her biri için kapak, bant açılışı, birkaç markalı içerik sayfası, Şurup ve sipariş sayfası.

## Tasarım temaları
`scripts/katalog_uret.py` > `TEMALAR` tablosu: her tema bant paleti (`palet`), ölçü geçersiz kılmaları (`olcu`: modül sabitleri, sayfalama aynı değerlerle yapılır), bayraklar (`bayrak`: kapak, açılış, tür başlığı türü, görsel sayıları, dolgu ızgarası) ve CSS ekleri (`TEMA_CSS`; liste görünümü için `web_uret.WEB_TEMA_CSS`). `tema_baglami(ad)` üretim süresince temayı etkin kılar (kilitli; çıkışta geri alır).
| Tema | Fikir |
|---|---|
| `atmosfer` | Varsayılan. Yatay'ın dili dikey A4'te: fotoğraflı bant açılışları, tür bantları; içerik yalnız satır, az sütunlu aileler 110 mm'lik dar kolonda, sağda vurgu paneli (v2). |
| `satir` | Rubikap dili + satır düzeni (marka rengi). |
| `urunkarti` | Rubikap ürün blokları, dikey A4. |
| `yatay` | Ürün kartı, yatay A4; dış üçte birde atmosfer paneli. |
| `secki` | Canlı + Klasik bant açılışları + Görsel tür başlıkları; kapak ve renk `tasarim.json` > `"secki"` (bugün `sade`, `sakin`). |
| `canli` | Bugünkü tasarım: doygun bant renkleri, beyaz sayfa; çizgi, hiza, boşluk. |
| `klasik` | v1 ruhu, Uline gibi: v1 paleti (koyu tonlar), bant renginde tablo başlık çubukları ve beyaz büyük harf etiketler, zebra satırlar, büyük harfli aile başlıkları; mürekkep üst bloklu kapak ve harf bandı kartları. |
| `vitrin` | v2 renk havası: sarı imza (sayfa numarası, "Mağazada gör", tür başlığı alt çizgisi), açık renkli tür panelleri, açık gri aile başı panelleri, gri karelerde büyük görseller. |
| `gorsel` | Canlı + bol görsel: kesik ürün kartlarından kolaj kapak, 15 görselli açılış mozaiği, büyük kahraman görselli tür başlıkları, büyük satır görselleri. |
Varsayılan tema `veri/kaynak/tasarim.json` > `"varsayilan"` (yoksa `VARSAYILAN_TEMA = "secki"`); bir temanın adressiz kapağı ve rengi `tasarim.json` > `"<tema>": {"kapak", "renk"}`, yoksa temanın kendisininki. Bilinmeyen tema, kapak ya da renk adı varsayılana düşer. Bant açılışı, tür başlığı ve kapak CSS'i temadan bağımsız tablolarda (`ACILIS_CSS`, `TUR_CSS`, `KAPAK_CSS`); tema bayrağı ve `?kapak=` seçer. Köşeler her temada kare; hap etiket yok.

**Fotoğraf dolgusu:** sayfalama bittikten sonra, `DOLGU_MIN` (30 mm) ya da daha çok boşlukla biten içerik sayfasına sayfadaki türlerin o sayfada görünmeyen görsellerinden ızgaraya oturan bir şerit / kolaj (2+ satırda ilk kare 2 × 2) eklenir; her görsel `.foto` + `data-galeri`/`data-url` taşır. İçeriği asla itmez (yalnız boş alana yerleşir). Kitap yanıtında `dolgu` dolgu alan sayfaların listesidir.

## Düzen: tür → marka, harf bantları
- **Bölümler** ACTIVE ürünlerin `productType` değerleridir, Türkçe alfabeyle A–Z (büyük/küçük harf duyarsız; Ç C'den, Ğ G'den, İ I'dan, Ö O'dan, Ş S'den, Ü U'dan sonra). Türü boş ürünler en sonda tek bölümde: "Türü girilmemiş ürünler". Shopify'da yazımı farklı iki tür (ör. "Kapak" ve "KAPAK") iki ayrı bölümdür; birleştirme Shopify'da yapılır (`python3 -I scripts/yapi_kur.py` yerelde `veri/yapi_raporu.md` yazar; > 4 yakın adları listeler).
- **Gruplar** bir türdeki markalardır, Türkçe A–Z; markası boş ürünler en sonda "Markasız". Her grupta tek yaprak (aynı ad).
- **Aileler** (değişmedi): çok varyantlı ürün kendi ailesi; tek varyantlı kardeşler marka + tür + ölçüyle; marka koleksiyonları (alt gruplu), matrisler. Ayarlar `veri/kaynak/aile_kurallari.json` (alt türler, seriler, çoğul adlar, kaplama kelimeleri, marka koleksiyonu bölme anahtarları — türe göre) ve `baslik_kelimeleri.json` (yalnız yazım).
- **Şablon** yalnız ailenin verisinden: teknik satırlı tablo (güç, kapasite, sigorta, gaz…, su girişi ya da ebat + ağırlık) → `teknik`; ayrı görselli tek varyantlı kardeşler → `vitrin`; diğerleri `liste`. Başlığında ya da türünde "baskılı" geçen ailede "Mağazada gör" yerine "Teklif al" (WhatsApp).
- **Harf bantları** (`scripts/bant.py`, sabit; ürünler değiştikçe kaymaz):

| Bant | Harfler | Renk |
|---|---|---|
| 1 | A–B | `#2F5BD3` |
| 2 | C–J (C, Ç, D, E, F, G, Ğ, H, I, İ, J) | `#7357C9` |
| 3 | K | `#E0782F` |
| 4 | L–P (L, M, N, O, Ö, P) | `#2E8B57` |
| 5 | R–S | `#1597A8` |
| 6 | Ş | `#C2334D` |
| 7 | T–Z (T, U, Ü, V, Y, Z ve listede olmayan her baş karakter) | `#D0368A` |
| 8 | Türü girilmemiş | `#3F4A59` |

Her renkten `--bolum-yazi`, `--bolum-ust`, `--bolum-no` kontrast değişkenleri türetilir (`katalog_uret.renk_degiskenleri`).
- **Kitap**: kapak (bant listesi, "N ürün türü · N marka · N ürün") → içindekiler (bütün türler A–Z, bant renkleriyle, 4 sütun, gerektiği kadar sayfa) → "Bu katalog nasıl okunur" (sığmazsa ayrı sayfa) → her bant için açılış sayfası (büyük bant etiketi, bandın türleri sayfa numarası ve markalarıyla, 7 görsel) ve içerik → marka dizini (her marka, geçtiği türler ve sayfaları) → sipariş / arka kapak. Akış içinde her tür renkli bir **tür başlığıyla** (ad, ürün/kalem sayısı, markalar; yer varsa 4–6 görsel) başlar; tür başlığı sayfanın son 40 mm'sinde başlamaz, küçük tür öncekinin sayfasında devam eder. Birden çok markalı türde her marka bir **marka başlığıyla** (kısa renkli çizgi + ad) başlar; tek markalı türde marka tür başlığındadır. **Kenar sekmesi** bandın harflerini gösterir ve banda göre 8 basamakta iner; üst şeritte "tür › marka" ve bant renginde sayfa numarası.
- **Liste görünümü**: ana sayfa bantlar ve türleri; her bant bir sayfa (`?p=bant-N`), türler `#t-<tür>` ve markalar `#t-<tür>--<marka>` çapalarıyla, solda bandın türleri/markaları ve bütün bantlar.

## Çalışma şekli
- Barındırma: Vercel, depo kökü proje köküdür. Statik kabuk `site/` klasöründen, veri ve sayfalar Python işlevlerinden (`api/*.py`, yalnızca standart kütüphane) gelir.
- `GET /api/katalog?p=veri` → Shopify Admin API'den okunan, normalleştirilmiş ürün verisi (JSON).
- `GET /api/katalog?p=kitap` → sayfa çevirmeli görünümün bütün A4 sayfaları (HTML parçası + meta).
- `GET /api/katalog?p=bolum-03` (01–07), `?p=ana`, `?p=arama` → liste görünümünün parçaları.
- `&tema=<atmosfer|secki|satir|urunkarti|yatay|canli|klasik|vitrin|gorsel>&kapak=<sade|serit|kartlar|…>&renk=<sakin|gecis|marka|canli|klasik>` → `kitap` ve `ornek` üçüyle, `ana`, `bant-N`, `css` tema ve renkle (her bileşim ayrı önbellek; CDN adrese göre, süreç `kitap:tema|kapak|renk`). `?p=ornek&…` karşılaştırmanın örnek sayfaları (kapak, açılış, içerik, Şurup, sipariş); `?p=temalar` temalar, kapaklar, paletler (renk ve kontrastlarıyla) ve varsayılan seçim; `?p=iletisim` iletişim bloğu (HTML).
- Görüntüleyici `index.html?tema=…&kapak=…&renk=…` (gömülü `?gomulu=1&…` ve baskı `?yazdir=1&…` dahil), liste `liste.html?tema=…&renk=…`, karşılaştırma `tasarimlar.html`.
- `GET /api/durum` → bağlantı ve son derleme tanısı (gizli bilgi içermez).
- Önbellek: her yanıt `Cache-Control: public, s-maxage=60, stale-while-revalidate=604800` ile döner. Ziyaretçi hep önbellekteki kopyayı anında alır; kopya bir dakikadan eskiyse arka planda yenilenir. Ayrı zamanlayıcı ya da webhook gerekmez.
- Sayfa işlevleri veriyi önce kendi `?p=veri` adresinden (önbellekten) ister; olmazsa aynı süreç içinde Shopify'dan okur.
- Dayanıklılık: Shopify'a ulaşılamazsa ya da yanıt bozuksa depodaki son sağlam veri (`veri/yedek/urunler.json`) kullanılır ve yanıtta `kaynak: "yedek"` yazar. Katalog hiçbir koşulda boş ya da hata sayfası göstermez.

## Shopify bağlantısı (eski alacam-katalog uygulamasıyla aynı)
- Ortam değişkenleri: `SHOPIFY_SHOP` (dx0nin-1q.myshopify.com), `SHOPIFY_CLIENT_ID`, `SHOPIFY_CLIENT_SECRET`.
- Belirteç: `POST https://{shop}/admin/oauth/access_token`, form gövdesi `grant_type=client_credentials&client_id=…&client_secret=…`; yanıt `{access_token, expires_in}`.
- Sorgu: `POST https://{shop}/admin/api/2026-10/graphql.json`, başlık `X-Shopify-Access-Token`. Yanıttaki `extensions.cost.throttleStatus` bütçesine uyulur; `THROTTLED`/429'da beklenip yeniden denenir.
- Yetkiler: `read_products`, `read_publications`. Menü okunmaz.
- Kapsam: `status: ACTIVE` olan bütün ürünler; başka süzgeç yok (çevrimiçi mağazada yayında olup olmamasına bakılmaz). "Mağazada gör" bağlantısı `onlineStoreUrl`, yoksa `https://alacamdagitim.com/products/<handle>`. Ürün katalogdan yalnızca Shopify'da silinince ya da ACTIVE olmaktan çıkınca düşer.
- `veri/yedek/urunler.json` yalnızca canlı verinin acil durum kopyasıdır (`scripts/yedek_guncelle.py` yayındaki `?p=veri`'den yazar; eşitleme kaydını da taşır, böylece soğuk başlangıçta yalnız o zamandan beri değişen ürünler okunur).
- `/api/durum` > `urun_sayilari`: Shopify'daki ACTIVE ürün sayısı (`productsCount(query:"status:active")`), katalogdaki ürün sayısı ve yapıya yerleşen ürün sayısı yan yana; `esit: true` olmalıdır.
- Gizli değerler hiçbir çıktıya, günlüğe ya da hata mesajına yazılmaz.

## Dosya sahipliği (aynı anda çalışan üç iş)
| İş | Sahip olduğu dosyalar |
|---|---|
| A · Veri ve sunucu | `canli/` (shopify.py, urunler.py, derle.py), `api/`, `vercel.json`, `.vercelignore`, `scripts/yerel_sunucu.py`, `scripts/yapi_kur.py`, `scripts/bant.py`, `veri/yedek/`, `veri/kaynak/aile_kurallari.json` |
| B · Tasarım üreticileri | `scripts/katalog_uret.py`, `scripts/web_uret.py` |
| C · Görüntüleyici | `site/` (index.html, kitap.js, kitap.css, liste sayfası, fontlar, logo), `site/GOMME.md` |

## Arayüz sözleşmesi

### Normalleştirilmiş ürün (A üretir; `veri/yedek/urunler.json` > `urunler` ile aynı biçim)
`{handle, title, brand, type, tags[], collections[{handle,title}] ya da başlık listesi, url, image, images[], description, bullets[], specs{columns,rows}|null, options[], rows[{id, traits, sku, barcode, caseBarcode, packSize, caseSize, caseUnit, image, gramsPerUnit, box{dims_cm,gross_kg,pallet_qty}}]}`

### Yapı (A üretir; `veri/katalog_yapi.json` ile aynı biçim)
`scripts/yapi_kur.py` içinde: `yapi_kur(urunler: list) -> dict`. Dosya okumaz/yazmaz (komut satırı sarmalayıcısı ayrı kalır). Hiçbir veri durumunda istisna fırlatmaz; her ürün tam bir kez yerleşir.

`{meta, bolumler:[{no, ad, tur, renk, bant:{no, etiket, harfler, renk}, gruplar:[{ad, marka, yapraklar:[{ad, aileler:[…]}]}]}]}`
- bölüm = tür: `no` türün kalıcı URL anahtarı (`bant.tur_slug`: "Şurup" → `surup`, boş tür → `turu-girilmemis`; aynı anahtara düşen ikinci tür `-2` alır), `ad` tür adı (boş türde "Türü girilmemiş ürünler"), `tur` Shopify'daki değer (boş olabilir).
- grup = marka: `ad` marka (boşsa "Markasız"), `marka` Shopify'daki değer; her grupta tek yaprak (`ad` = grup adı).
- `meta`: `tur`, `marka`, `bant`, `bolum`, `grup`, `aile`, `kontrol` (ürün girdi = yerleşen, satır girdi = çıktı), `uyarilar`.

### Sayfa üreticileri (B üretir)
- `katalog_uret.kitap_uret(yapi: dict, urunler: list, *, gorsel: str = "cdn", tema: str = None) -> dict` (ek anahtarlar: `tema`, `temalar`, `iletisim`, `ornek` {kapak, acilis, icerik, siparis}, `dolgu`)
  döner: `{"html": "<section class=\"sayfa\" …>…</section>…", "css": "…", "sayfa_sayisi": N, "dizin": [{"no","ad","sayfa","son","renk","bant","gruplar":[{"ad","sayfa","yapraklar":[]}]}], "bantlar": [{"no","etiket","harfler","renk","sayfa","son","turler":[no…]}], "ozel": {"icindekiler","markalar","siparis",…: sayfa}, "aileler": {aile_id: sayfa_no}}` — `dizin` türler (gruplar = markalar), `bantlar` harf bantları (sayfa = açılış).
  `gorsel="cdn"`: görseller doğrudan `cdn.shopify.com` adresleriyle (`width` parametresi) gelir, yerel dosya ya da `sips`/`curl` kullanılmaz. `gorsel="yerel"`: bugünkü davranış (PDF için).
- `web_uret.site_uret(yapi: dict, urunler: list, *, tema: str = None) -> dict[str, str]` (ek: `iletisim`, `tema`) : `{"ana": html_parcasi, "bant-1": …, "bant-8": …, "arama": json_metni, "css": …}` (yalnız ürünü olan bantlar). Arama dizini `s` satırları türlerdir: `[no, ad, bant sayfası, bant no]`.
- İkisi de dosya sistemine yazmaz, ağ kullanmaz, hiçbir veri durumunda istisna fırlatmaz.

### Sayfa HTML'i (B üretir, C kullanır)
- Her A4 sayfa: `<section class="sayfa" id="s{N}" data-no="{N}" data-bolum="{tür no|_kapak|_icindekiler|_nasil|_bant|_markalar|_siparis}" data-bant="{1..8}" style="--bolum:{bant rengi}">`. İçerik sayfasında `data-bolum` sayfadaki ilk türün `no`'sudur; özel sayfalar `_` ile başlar (tür anahtarları yalnız a-z, 0-9, - içerir). `data-bant` içerik ve bant açılışı sayfalarında vardır. Ölçüler mm; sayfa 210 × 297 mm.
- Ürün fotoğrafı taşıyan her öğe: `class="foto"` ve `data-galeri="url1|url2|…"` (ürünün bütün görselleri, en çok 8), `data-baslik="Ürün adı"`, `data-url="mağaza adresi"`.
- İç bağlantılar `href="#s{N}"` biçimindedir. Aile kapsayıcısı `data-aile="{aile_id}"` taşır; tür başlığı `id="t-{no}"`, marka başlığı `id="t-{no}--{marka}"`.
- Görüntüleyici derin bağlantıları: `#s{N}` (sayfa), `#bant-{1..8}` (bant açılışı), `#t-{no}` (türün başladığı sayfa), `#f-{aile}` ya da aile kimliği. Liste: `liste.html#/b{N}`, `#/b{N}/t-{no}`, `#/t/{no}`, `?bant=N`, `?tur=no`.
- Baskı: `@page{size:A4;margin:0}`; her sayfa `break-after: page`.

### Bölüm renkleri
Bölümün rengi türünün harf bandının rengidir (yukarıdaki tablo; `scripts/bant.py`). Bant sınırları ve renkleri sabittir.

## Yerelde çalıştırma
`python3 -I scripts/yerel_sunucu.py` → `http://127.0.0.1:8780`. Shopify değişkenleri yoksa (ya da `.env` dosyası yoksa) yedek veriyle çalışır.

## Yanıt biçimleri
(İş A yazar; `canli/yanit.py`. Görüntüleyici bu bölüme göre okur.)

**Ortak başlıklar** — her `/api/*` yanıtı:
- `Cache-Control: public, s-maxage=60, stale-while-revalidate=604800`, `Vary: Accept-Encoding`, `Access-Control-Allow-Origin: *`
- `X-Katalog-Kaynak: shopify | yedek` — verinin geldiği yer. `X-Katalog-Surum: <16 hex>` — veri sürümü (ürünlerin özetinden); iki yanıtın aynı veriden kurulduğunu bununla anlayın.
- `X-Katalog-Hata: <kod>` yalnız Shopify okunamadıysa (ör. `configuration_missing`, `authentication_failed`, `access_denied`, `rate_limited`, `timeout`, `bulk_failed`). Yanıt yine 200 ve doludur.
- `X-Katalog-Durum: son-saglam | yedek-derleme` yalnız bir hata sonrası önceki sağlam yanıt ya da yedek veriyle kurulan yanıt döndüyse.
- İstemci `Accept-Encoding: gzip` gönderiyorsa gövde gzip'lidir (tarayıcılar her zaman gönderir).

| İstek | Content-Type | Gövde |
|---|---|---|
| `?p=veri` | `application/json` | `{kaynak, zaman, surum, hata_kodu?, kirpildi?, tani?:{okuma_yolu, sure_sn, istek_sayisi, …}, urun, satir, urunler:[normalleştirilmiş ürün]}`. Gövde 4 MB'ı aşarsa açıklamalar ve maddeler kısaltılır (`kirpildi: 1..4`); ürün ve satır asla atılmaz. |
| `?p=kitap` | `application/json` | `{meta:{kaynak, zaman, surum, hata_kodu?, urun, satir, aile, sayfa_sayisi, uretici_uyarisi?}, html, css, sayfa_sayisi, dizin, bantlar, ozel, aileler, parca, parca_sayisi}` — `html`, `css`, `dizin`, `bantlar`, `ozel`, `aileler` doğrudan `kitap_uret()` çıktısıdır. Tarayıcıda `parca_sayisi` hep 1'dir. |
| `?p=kitap&parca=N` | `application/json` | Yalnız gzip kabul etmeyen istemci ve 4 MB'ı aşan kitapta: ilk yanıt `parca_sayisi > 1` ve ilk parçanın `html`'ini taşır; `parca=2..K` → `{meta, parca, parca_sayisi, html}`. Parçaların `html`'i sırayla eklenir (`</section>` sınırlarından bölünür). Görüntüleyicinin bunu desteklemesi gerekmez. |
| `?p=ana` | `text/html` | Liste görünümünün ana sayfa parçası (`site_uret()["ana"]`), doğrudan `innerHTML` olarak eklenir. |
| `?p=bant-N` | `text/html` | Harf bandı parçası (`site_uret()["bant-N"]`, N = 1–8). Ürünü olmayan bant → 404 + JSON `{hata:"bant_yok"}`. |
| `?p=arama` | `application/json` | `site_uret()["arama"]` metni olduğu gibi (arama dizini). |
| `?p=css` | `text/css` | Liste görünümünün CSS'i (`site_uret()["css"]`). |
| bilinmeyen `p` | `application/json` | 404 `{hata:"bilinmeyen_sayfa", gecerli:[…]}` |
| `/api/durum` | `application/json` | `{zaman, kaynak, veri_yolu, son_esitleme, surum, veri_hata_kodu, shopify_okumasi:{okuma_yolu, sure_sn, istek_sayisi, …}, sayilar:{urun, satir, tur, bolum, marka, bant, aile, sayfa_tahmini, kitap_sayfa?}, kontrol:{urun_girdi, urun_yerlesen, satir_girdi, satir_cikti, tamam…}, uyari_sayisi, uyarilar[≤20], urun_sayilari:{shopify_aktif, katalog_urun, yapi_urun, esit}, shopify:{ayar_var, erisilebilir, hata_kodu, magaza, yetkiler[], eksik_yetki[], okuma_yolu, sure_sn, istek_sayisi, son_basarili, son_deneme}, sure_sn}`. Gizli değer içermez. |

`p` verilmezse `kitap` kabul edilir. Katalog yanıtı hiçbir koşulda 500 dönmez: hata olursa aynı süreçteki son sağlam yanıt, o da yoksa `veri/yedek/urunler.json` ile kurulan yanıt, o da olmazsa kısa ömürlü (`s-maxage=10`) sade bir yanıt döner.

**Veri akışı:** Yalnızca `?p=veri` Shopify'ı okur ve bunu **artımlı** yapar (`canli/esitle.py`): bir önceki sağlam veriyi (süreç içi kopya → kendi `?p=veri` önbelleği, `X-Katalog-Ic: taban` başlığıyla, karşı taraf bu başlıkta asla Shopify okumaz → son çare `veri/yedek/urunler.json`) taban alır; koleksiyon listesi (1 istek) + ACTIVE ürünlerin kimlik taraması (`products(first:250, query:"status:active"){id handle updatedAt status}`, ~6 istek) yapar; yalnız yeni / `updatedAt`'i değişen ürünleri `nodes(ids:)` ile getirir; Shopify'da silinen ya da ACTIVE olmaktan çıkanları çıkarır. `updatedAt`'i değişen koleksiyonun yalnız üyeleri okunur (adımda en çok 5; kalanı sonraki adımda); ayrıca her adımda dönen bir dilim (2 × 85 etkin ürün, ~2 istek) ürünlerin bütün koleksiyon kimliklerini yeniler, ~8 adımda bir tur tamamlanır ve iz bırakmayan üyelik değişiklikleri de yakalanır. Bir adımın süre bütçesi 22 sn'dir; getirilemeyen ürünler tabandaki halleriyle kalır ve sonraki adımda getirilir (soğuk başlangıçta tam okuma böylece birkaç adıma bölünür, katalog hiç boşalmaz; bu sırada `esitleme.yenileme_suruyor: true` ve yanıtlar `s-maxage=15`). Eşitleme durumu `?p=veri` gövdesindeki `esitleme` alanında taşınır (`{sema, zaman, urunler:{pid:[handle, updatedAt, [koleksiyon id]]}, koleksiyonlar:{id:[handle, title, updatedAt]}, kol_imlec, kol_tur_basi, kol_tarama, tam_okuma, bekleyen, yenileme_suruyor}`). Toplu işlem (`bulkOperationRunQuery`) bu uygulamanın yetkisiyle `ACCESS_DENIED` verir; yalnızca tanıya yazılır ve 6 saat yeniden denenmez.

Sayfa istekleri (`kitap`, `ana`, `bant-N`, `arama`, `css`) ve `/api/durum` Shopify'ı **hiç beklemez**: süreç içi veri (<120 sn) → kendi `?p=veri` önbelleği (≤3 sn) → süreç içi eski veri → yedek dosya. Yedek veriyle ya da süren bir tam okuma sırasında kurulan yanıt `Cache-Control: public, s-maxage=15` ile döner. `/api/durum` ~3 sn içinde döner; `esitleme` alanı yenilemenin sürüp sürmediğini, `shopify_okumasi` son adımın istek / süre / fark sayılarını ve her denenen yolun hata kodu ile Shopify'ın temizlenmiş hata metnini (`denemeler`, `toplu`, `son_hata_denemeleri`) gösterir. Yapı ve sayfalar veri sürümü başına süreç içinde önbelleklenir.

## Giriş sayfası ve bağlantı önizlemesi (4 Aralık 2026)
- `/` ve `/index.html` statik dosya değil: `vercel.json` rewrites ile `api/sayfa.py`'ye gider. Kitap görünümünün HTML'i artık `canli/sablon_kitap.html` (eski `site/index.html`); görüntüleyicide bir değişiklik gerekirse bu şablon düzenlenir.
- `canli/onizleme.py` şablondaki `<title>` ve description satırının yerine Open Graph / Twitter bilgilerini yazar: başlık "Alaçam Dağıtım Ürün Kataloğu · <gün Ay yıl>" (İstanbul saati), açıklama tarih + yuvarlanmış ürün ve tür sayısı, görsel `site/paylasim.jpg` (1200×630). Yanıt 10 dakika CDN önbelleğinde kalır.
- WhatsApp önizlemeyi kendi tarafında bir süre saklar; aynı linkte yeni tarih, WhatsApp önbelleği yenilenince görünür.

## İndirilebilir PDF (4 Aralık 2026)
Sahip: "PDF indir telefonda şak diye insin." Baskı sayfasını (`?yazdir=1`: ~151 sayfa, ~2.900 görsel, sonra yazdırma penceresi) telefonda açmak yavaş ve bellek yiyor, sonunda da indirme değil yazdırma penceresi çıkıyor. Vercel işlevi de üretemez (yanıt sınırı 4,5 MB, Python çalışma ortamında Chrome yok). Bu yüzden PDF önceden üretilir:
1. **Üretici** `scripts/pdf_uret.mjs` (bağımlılıksız; Node 22+, Node 20.10+ için `--experimental-websocket`): önce `/api/durum` > `urun_sayilari.esit` true olmalı; sonra yayındaki `index.html?yazdir=1&otomatik=0` sayfasını headless Chrome'da (DevTools Protocol) açar; `html[data-baski-hazir="1"]` (kitap.js `baskiKur`) **ve** bütün görsellerin yüklenmesini, `site/zemin.js`'in bütün `img[data-zm]` kararlarını (`data-zemin`), QR'ları ve yazı tiplerini bekler (hazır işareti 40 sn'de kendiliğinden de konduğu için yalnız ona güvenilmez); `Page.printToPDF` (`preferCSSPageSize`, A4, kenar boşluğu 0, arka planlar). Yayımlamaz (çıkış ≠ 0): durum eşit değilse, 600 sn'de hazır olmazsa, sayfada JS hatası varsa (`Runtime.exceptionThrown`, `window.__hatalar`), PDF'in sayfa sayısı görüntüleyicinin `AlacamKitap.durum().N` ve sayfa öğesi sayısından farklıysa (bir sayfa A4'e sığmamış demektir). Yanına `<çıktı>.json` rapor yazar.
2. **Sıkıştırma** `scripts/pdf_sikistir.py` (PyMuPDF): Chrome Shopify'ın WebP görsellerini sıkıştırılmamış piksel olarak gömer (ham ~73 MB). Ham dosya 20 MB'ı aşarsa görseller çizildikleri boyuta göre 150 dpi'ye küçültülür ve JPEG (kalite 80) olur; saydam görseller (logo, kesik PNG) kayıpsız kalıp yalnız küçülür. Yazı, çizgiler, QR kodları (SVG → vektör) ve gömülü yazı tipleri olduğu gibi kalır (4 Aralık ölçümü: 72,9 MB → 9,0 MB, 151 sayfa). Sayfa sayısı değişirse ya da gömülü olmayan yazı tipi çıkarsa yayımlanmaz.
3. **Otomasyon** `.github/workflows/katalog-pdf.yml` (yalnız `GITHUB_TOKEN`): saatte bir (her saatin 37. dakikası), elle (`workflow_dispatch`) ve `main`'e her push'ta (`workflow_run`: önce `.github/workflows/test.yml` aynı commit'te başarılı bitmeli, yoksa PDF üretilmez; sonra Vercel commit'e "Vercel: success" durumu yazana dek bekler, en çok 15 dk). Sonuç `katalog-pdf` etiketli sürüme (ön sürüm; deponun "en son sürümü" sayılmaz) `alacam-dagitim-katalog.pdf` adıyla `gh release upload --clobber` ile yüklenir; sürüm notunda son üretim zamanı, sayfa, boyut ve veri sürümü yazar. PDF depoya işlenmez (Vercel yayını tetikler, git şişer).
4. **Sunum** `vercel.json` > `redirects`: `/katalog.pdf` ve `/alacam-katalog.pdf` → `https://github.com/alacamdagitim/alacam-dagitim-web-katalog/releases/download/katalog-pdf/alacam-dagitim-katalog.pdf` (geçici, 307). GitHub dosyayı `Content-Disposition: attachment` ile verir: telefon indirir, boş sayfa açmaz.
5. **Düğmeler**: kitap görünümü `#k-pdf`, liste `#l-pdf` ve `#l-pb` varsayılan tasarımda doğrudan `/katalog.pdf` (HEAD denemesi ve yazdırma yedeği yok; `download` özniteliği). Gömülü kipte (`?gomulu=1`, Shopify iframe'i) `target="_blank"`, böylece indirme iframe'de engellenmez. Adreste `?tema=`, `?kapak=` ya da `?renk=` varsa (yalnız varsayılan tasarımın hazır dosyası var) düğme eskisi gibi o tasarımın baskı sayfasını açar (`index.html?yazdir=1&…`). `?yazdir=1` çalışmaya devam eder (üretici onu kullanır).

Elle yeniden üretmek: GitHub → Actions → **katalog-pdf** → **Run workflow** (dal `main`). Yerelde: `node --experimental-websocket scripts/pdf_uret.mjs --cikti cikti/katalog-ham.pdf` ve `python3 scripts/pdf_sikistir.py cikti/katalog-ham.pdf cikti/katalog.pdf` (`pip install pymupdf`).
**60 gün kuralı:** GitHub, herkese açık depoda 60 gün hiç commit olmazsa zamanlanmış iş akışlarını kendiliğinden kapatır (PDF o zaman eskir; site çalışmaya devam eder, düğme son PDF'i indirir). Yeniden açmak: Actions → katalog-pdf → üstteki sarı uyarıda **Enable workflow** (ya da `gh workflow enable katalog-pdf.yml`), sonra bir kez **Run workflow**. Depoya herhangi bir commit de sayacı sıfırlar.

## Tasarım incelemesi düzeltmeleri (4 Aralık 2026)
- **T6 · İçindekiler (sayfa 2):** her tür satırında sayfa numarasının önünde küçük gri ürün sayısı; başlığın altında tek açıklama satırı (her temada). Atmosfer'de (`v3`) "Bu katalog nasıl okunur" sayfanın altında sabit yükseklikli şerit (`how_serit`: solda gerçek bir ailenin iki satırı, 1–4 işaretli; sağda 2 × 2 açıklama). Şeridin yüksekliği sayfalamada ayrılır (`HOW_S_H` 40 + `HOW_S_ARA` 4 + `HOW_S_ALT` 6 mm; "Marka dizini" satırı `TOC_Z_H`); liste kalan yere tek sayfada sığan en büyük satır boyuyla akar (`TOC_LINE_H_MAX` 5,8 → `TOC_LINE_H_MIN` 4,2; sığmazsa eski düzen: şerit ayrı sayfada). Tarayıcı denetimi `footerOverlap`: içindekiler, nasıl okunur ve marka dizini sayfalarında alt bilgiyle kesişen öğe ve şeridinden taşan öğe yok (`scripts/test_ureticiler.py --tarayici` sıfır bekler).
- **M3 · Gezilebilir PDF:** baskı kipinde (`?yazdir=1`) sayfa kopyaları kimliklerini (`id="sN"`) taşır; Chrome içindekiler satırlarını, bant açılışlarındaki tür satırlarını ve marka dizini girdilerini (`<a href="#sN">`) PDF'te iç bağlantı olarak yazar (4 Aralık yerel ölçüm: 342 iç bağlantı). `scripts/pdf_uret.mjs` yazdırdıktan sonra `scripts/pdf_gezinme.py`'yi (PyMuPDF; `--python` / `PYTHON`, varsayılan `python3`) çalıştırır: kitabın kendi dizininden (`AlacamKitap.gezinme()`: `?p=kitap` > `bantlar`, `dizin`, `ozel`) yer imleri (düzey 1: İçindekiler, harf bantları, Marka dizini, Sipariş; düzey 2: türler), belge başlığı "Alaçam Dağıtım Ürün Kataloğu · <gün Ay yıl>" (İstanbul), yazar "Alaçam Dağıtım". Chrome hiç iç bağlantı yazmazsa sayfadan ölçülen bağlantı kutularından bağlantı eklenir. Yer imi yoksa ya da iç bağlantı 0 ise üretici (çıkış 11) ve `pdf_sikistir.py` (çıkış 1) yayımlamaz. Görüntüleyicide `?yazdir=1&otomatik=0` başlığa "Yazdır ·" eklemez.
- **S2 · Yedek çizim sayacı:** üretici bir parçayı çizemeyince sessizce yedeğe döner (blok → `fallback_block`, sayfa → boş gövde, aile → düz aile, bant → `plain` sayfalama, kitap → `plain` yeniden deneme, vurgu / kenar / yatay paneli, dolgu, nasıl okunur, dar kolon kararı, `atm_plani`). Her dönüş `katalog_uret.yedek_say(tür, kimlik, istisna)` ile sayılır (istisnanın iletisi yazılmaz); `kitap_uret()["yedek_cizim"] = {"toplam", "tur": {tür: n}, "ornek": [ilk 10]}`. `canli/derle.kitap` toplamı `meta.yedek_cizim`'e yazar (üretici hiç çalışmadıysa en az 1); `/api/durum` > `uretim: {yedek_cizim: N}` varsayılan tasarımın kitabı süreç önbelleğindeyse görünür. `scripts/pdf_uret.mjs` `meta.yedek_cizim > 0` ise yayımlamaz (çıkış 12; alan yoksa 0). Testler: gerçek veriyle her temada toplam 0 (kapsama); bir blok çizicisi istisna fırlatınca sayaç artar, kitap aynı sayfa sayısıyla çizilir. Liste görünümü (`web_uret`) için sayaç yok.
- **T9 · Panel adları ve katalog yılı:** vurgu panelinde ürün adı orta panelde iki, tam panelde üç satıra dek sarar (künye yükseklikleri `VURGU_KUNYE_ORTA` 24 / `VURGU_KUNYE_TAM` 44 mm bunu taşır; ötesi kesilir; 4 Aralık: 78 panelde kesilen ad 3 → 0). Ürün adları hiçbir yerde değiştirilmez. Katalog yılı `veri/kaynak/tasarim.json` > `"katalog_yili"` (`katalog_uret.katalog_yili()`; yoksa İstanbul saatiyle Ekim–Aralık'ta gelecek yıl, diğer aylarda bu yıl): kapaklar, üst şeritler, sipariş sayfası, liste görünümü (`web_uret.baslik()`; parçalar `data-katalog-yili` taşır, `site/liste.js` sayfa başlığını, üst ve alt bilgiyi buna göre yazar). Görüntüleyicinin başlığı zaten tarihlidir (`canli/onizleme.py`).

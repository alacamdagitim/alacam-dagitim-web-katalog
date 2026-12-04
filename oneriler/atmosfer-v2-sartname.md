# Atmosfer v2 — tasarım şartnamesi

Hazırlayan: baş tasarımcı (Fable), 4 Aralık 2026. Uygulayan: mühendis (Opus).
Kapsam: yalnız `atmosfer` teması (varsayılan). Diğer temalar değişmez.
Dosyalar: `scripts/katalog_uret.py` (tema tablosu, bileşenler, CSS), `scripts/web_uret.py` (liste görünümü), `veri/kaynak/tasarim.json` (kapak adı ve fotoğrafı), `CANLI-MIMARI.md` (yeni tur notu), `scripts/test_ureticiler.py` (testler geçmeye devam eder).

## 0. Karar özeti

Sahibin geri bildirimi: "Bu kocaman şeyleri istemiyorum, hep satır olsun. Ama bir ürünü sayfanın bir kısmında görsel olarak öne çıkarabiliriz, orada Rubikap formülü iyi olur. Satırlar her zaman tam genişlik olmak zorunda değil; az detaylı ürünlerde yarım sayfaya sıkışır, sağa büyük ürün görseli gelir. Kapağın alt kısmı iyi, üstteki fotoğraf kötü; yarısı fotoğraf olmasın."

1. **İçerik yalnız satırdır.** Ürün kartı (iki sütunlu 36 mm hücre), 36 mm'lik tek ürün bloğu ve aile başındaki 30 mm görsel kalkar.
2. **İki satır genişliği:** geniş (183 mm) ve dar (110 mm). Az sütunlu aileler dar kolonda dizilir.
3. **Dar kolonun sağındaki 65 mm'lik kolon vurgu kolonudur:** bir ürün büyük kesik görselle ve Rubikap künyesiyle (stok kodu büyük ve kalın, ad, ölçü, ambalaj, barkod) öne çıkar. Büyük görsel artık yalnız burada yaşar; her zaman bir satırın yanında ve o satırın verisiyle.
4. **Sayfalama değişmez.** Dar satır ile geniş satır aynı yüksekliktedir; vurgu paneli sayfalama bittikten sonra boş kolona yerleşir, içeriği itmez (bugünkü `kenar_kumesi` gibi).
5. **Kapak:** tipografi üstte ve baskın; fotoğraf ortada, solda, çerçeveli kare (sayfanın %17'si). Alt kısmın bileşenleri ve hizası aynen korunur.

Yan yana ölçüler (gövde `BODY_W` = 183 mm, x = 12…195):

```
|<------------ dar kolon 110 ------------>|<- 8 ->|<------ vurgu 65 ------>|
 aile başı + satırlar                               büyük kesik görsel + künye
```

Yansıtma yok: dar kolon her sayfada solda, vurgu kolonu her sayfada sağda. Gerekçe: stok kodu ve ürün adı her sayfada aynı x'te başlar, geniş tablolarla sol kenar hizası bozulmaz; görüntüleyici çoğunlukla tek sayfa gösterir.

---

## A. Satırlar

### A.1 Kaldırılanlar (yalnız `atmosfer`)
- `bayrak.hucre = "kart"` kalkar: `vitrin_cell` kart dalı, `kart_gruplari`, `kart_ozeti`, `KART_CSS` bu temada kullanılmaz.
- Vitrin ızgarası (`vgrid`) hiç üretilmez: `SATIR_ESIK` bu temada 1'dir, vitrin şablonlu her aile ve alt grup satır düzenine (`_satir_sutunlari`, `SatirFoto`) düşer.
- Aile başında görsel yok: `head` yalnız `full` (20,5 mm) ya da `compact` (12 mm). `_head` içindeki iki görsel dalı (12+ satırlı vitrinde 4 görsel; kart temasında tek büyük görsel) bu temada çalışmaz. `HEAD_IMG_H`, `FIM`, `VROW_H`, `VIMG` geçersiz kılmaları tema tablosundan silinir.
- `_liste` içindeki "bütün satırlar aynı görsel → görsel aile başına taşınır" kuralı bu temada çalışmaz: görsel tabloda birleşik hücre olarak kalır (`PhotoPlan`, kutu 8 / 9 / 14,6 mm, bugünkü kurallar). Böylece aile başı yüksekliği görselden bağımsızdır.

### A.2 Satır türleri

| Tür | Kimde | Satır yüksekliği | Görsel | Sütunlar (soldan sağa) |
|---|---|---|---|---|
| **G1 · geniş ürün satırı** | vitrin şablonlu aileler (şurup, sos, püre…), dar koşulunu sağlamayanlar | `SROW_H` 9,0 | 8 × 8 mm | görsel 9,6 · stok kodu · ürün (ad kalın + alt satır) · hacim/ölçü · koli içi · barkod · bağlantı simgesi 4 |
| **G2 · geniş ölçü satırı** | liste şablonlu aileler (bardak, torba, kapak…) | `ROW_H` 5,8; kendi görselini taşıyan satır `ROW_PH_H` 9,0 | birleşik hücre 8 / 9 / 14,6 | (görsel) · stok kodu · ölçü/çeşit · teknik sütunlar · paket içi · koli içi · koli ebatı · koli kg · barkod · bağlantı |
| **D · dar satır** | A.3 koşulunu sağlayan G1 ve G2 aileleri | G1/G2 ile **aynı** | aynı | G1/G2 ile **aynı sütun kümesi**; yalnız tablo genişliği 110 mm |
| **T · tek ürün satırı** | tek satırlı aile | `SINGLE_H` 14,0 | `SXI` 11 × 11 | görsel · ad (üst satır) + değerler (alt satır) · QR 8,6 mm |

Tipografi mevcut `.lt` kurallarıdır, değişmez: stok kodu Instrument Sans %75 genişlik, 700, 2,5 mm; ad 600; alt satır 1,95 mm; başlık satırı küçük büyük harf `#8a8f98`; satır çizgisi `#ececE9`; `TH_H` 5,0.

Boş sütun kuralı (bugünkü `fit_split`): hiçbir satırda değeri olmayan sütun çizilmez. Dar satırda sütun düşürme ve "Ölçü ve ambalaj" ikinci tablosu **yoktur** (A.3 bunu koşul yapar).

### A.3 Dar koşulu (aile başına, sayfalamadan önce, `Family` kurulurken): `fam.dar`

Bir aile dardır ancak ve ancak dördü birden doğruysa:

1. **Düzen:** `layout` ∈ {`liste`, `satir`, `single`}; ailede matris (`matrix`), iki sütuna akan liste (`twocol`) ve ikinci tablo yok; teknik föy (kahraman bloklu) değil.
2. **Sütunlar 110 mm'ye sığar, hiçbir şey düşmeden:**
   `görsel sütunu (varsa kutu + 1,6) + 4 (bağlantı) + Σ sabit sütun genişlikleri + ad_genişliği ≤ 110`
   `ad_genişliği = max(40, col_width(ad başlığı, en uzun ad, bold=True))`; alt satır varsa en uzun alt satırın `0,8 × CH_VAL` ile hesaplanan genişliği de ≤ ad sütunu olmalı. Yani ad üç noktayla kesilmeden sığar. Pratikte: stok kodu + ad + en çok iki kısa sayısal sütun, ya da bir sayısal sütun + barkod.
   Uygulama: `fit_split`'e genişlik parametresi eklenir (`width=BODY_W` varsayılan); dar denemesi `width=DAR_W` ile yapılır ve `second is None and not dropped` istenir.
3. **Aile başı sığar:** `1,95 mm × len(başlık) + (marka yazılıyorsa 1,5 mm × len(marka) + 4) ≤ 110 − 18`. Dar aile başında marka etiketi, başlık markanın adıyla başlıyorsa yazılmaz ("Unicomix bazları, 700 ml" → marka yazılmaz).
4. **Görseli var:** ailenin en az bir satırında görsel var.

Tek ürün satırı (T) için 2. koşulun yerine: değerler satırının tahmini genişliği (`1,1 mm × karakter`) ≤ 84 mm.

Dar ailede aile başı da 110 mm'dir (üst çizgi 110 mm'de biter): başlık tek satır, açıklama en çok 2 satır (`-webkit-line-clamp:2`), özellik satırı en çok 3 öğe, QR 13 mm kolonun sağ ucunda. **Aile başı yüksekliği değişmez** (`full` 20,5 / `compact` 12).

Dar olmayan her aile bugünkü gibi 183 mm'dir.

Gerçek veriyle beklenen sonuç (kontrol listesi G'de doğrulanır):

| Aile | Satır | Sütunlar | Sonuç |
|---|---|---|---|
| Baz › Unicomix bazları, 700 ml | 6 | ad | **dar** (bugün 6 kart) |
| Baz › FO Madame Sorrel kuzukulaklı içecek karışımı 900 g | 1 | barkod | **tek ürün satırı**, dar (bugün 36 mm blok) |
| Şurup › DaVinci Gourmet şurupları, 750 ml | 36 | hacim, barkod | **dar** |
| Bar Sos › Unicomix bar sosları, 2500 g | 9 | ağırlık | **dar** |
| Islak Mendil › Baskılı ıslak mendil | 6 | yalnız etiket | **dar** ("Teklif al") |
| Flat Bottom › Şeffaf kilitsiz flat bottom torba | 6 | en, boy, koli içi | **dar** (birleşik görsel hücresi) |
| Demlik › Bakır çay kazanı demlik | 2 | model | **dar** (D.4 ile föyden listeye iner) |
| Bar Standı › Decorelax bar standları | 13 | adlar 59 karaktere kadar | geniş |
| Kadeh › Rubikap kadehleri | 20 | 10 sütun | geniş |
| Artizan Bitki Çayı › Nice Match çeşitleri | 80 | yalnız etiket | geniş, iki sütuna akan liste (değişmez) |
| Çay Kazanı › Bakır Pro Compact elektrikli çay makinesi | 5 | 3 ana değer | teknik föy (değişmez) |

### A.4 Tek ürün satırı (T)
`single_block` yeniden çizilir, 14 mm:
- Üstte aile çizgisi (0,35 mm mürekkep), 110 ya da 183 mm.
- Sol: 11 × 11 mm görsel. Orta üst satır: ürün adı (Instrument Sans %75, 700, 4,0 mm, tek satır, taşarsa üç nokta) + bağlantı simgesi (SVG). Orta alt satır: `props_line(fam.single_bits)` (Stok kodu, ölçü, paket içi, koli içi, barkod; 2,4 mm). Sağ: 8,6 mm QR; "Mağazada gör" yazısı yalnız geniş hâlde.
- Geniş hâlde marka etiketi bugünkü yerinde; dar hâlde A.3/3 kuralı.

### A.5 Tema tablosu (`TEMALAR["atmosfer"]`)
```
olcu:   TUR_H 77, TUR_H_C 17, TUR_GAP 8, TUR_AFTER 4, TUR_FREE_ZONE 60,
        ROW_H 5.8, ROW_PH_H 9.0, PHOTO_BOX_1 8.0, SROW_H 9.0, SROW_IMG 8.0,
        FAM_GAP 6.0, LEAF_GAP 7.0, SINGLE_H 14.0, SXI 11.0, SATIR_ESIK 1
bayrak: kapak "cerceve", acilis "atmosfer", tur "rubikap", kafa "rubikap", serit "atmosfer",
        hucre "satir", dar True, kenar "tek", acilis_foto 1, kapak_foto 0, dolgu_sutun 6, dolgu_satir 0
```
Yeni modül sabitleri: `DAR_W = 110.0`, `DAR_ARA = 8.0`, `VURGU_W = 65.0`, `VURGU_YALIN_MIN = 30.0`, `VURGU_ORTA_MIN = 58.0`, `VURGU_TAM_MIN = 104.0`, `VURGU_CIFT_MIN = 180.0`.
`aciklama` metni güncellenir: "… içerik yalnız satır; az sütunlu aileler dar kolonda, sağda bir ürün büyük kesik görsel ve künyesiyle öne çıkar."

---

## B. Uyarlanır genişlik: dar bölge

### B.1 Tanım
Sayfalama bittikten sonra, `content_page` içinde, her sayfada **dar bölge** = art arda gelen ve ailesi `fam.dar` olan blokların (`head`, `seg`, `cont`, tek ürün satırı) oluşturduğu kesintisiz dikey aralık; aradaki `FAM_GAP` boşlukları dahildir. Bölgeyi şunlar keser: tür başlığı / tür bandı, marka (yaprak) başlığı, dar olmayan bir ailenin herhangi bir bloğu. Bu bloklar 183 mm çizilir.

Bölgenin `y0` (üst) ve `H` (yükseklik) değerleri blokların `gap + h` toplamından mm olarak hesaplanır (CSS ölçümü yok).

Marka başlığının bölgeyi kesmesi istenen bir sonuçtur: birkaç markalı türde (Bar Sos: DaVinci Gourmet, FO, Monin, Unicomix) her markanın kendi öne çıkan ürünü olur.

### B.2 Bölge yüksekliğine göre vurgu kolonu

| `H` (mm) | Vurgu kolonunda | Görsel yüksekliği |
|---|---|---|
| < 30 | boş (beyaz) | — |
| 30 – 58 | **yalın**: yalnız büyük kesik görsel, yazı yok (veri hemen solundaki satırda) | `min(H − 2, 50)` |
| 58 – 104 | **orta**: görsel + kısa künye (24 mm) | `H − 28`, 30…74 arası |
| 104 – 180 | **tam**: görsel + tam künye (44 mm) | `min(78, H − 46)` |
| ≥ 180 | **çift**: üstte tam panel, altta ikinci panel (C.5) | üst: `min(78, H − 122)`, en az 58 |

Panel bölgenin üstüne hizalıdır (`top = y0`); çift durumda ikinci panel bölgenin altına hizalıdır. Bir bölgede en çok iki panel. Panel hiçbir zaman bölgenin dışına taşmaz.

Dar aile her zaman dar çizilir; bölge 30 mm'den kısaysa (yalnız tek başına kalmış bir tek ürün satırı) sağ kolon beyaz kalır. Sayfa sonunda bölünen ailenin devamı da dardır ve kendi bölgesini kurar (3 satır + "devam" başı = 35 mm → yalın panel).

### B.3 Uzun aileler
Satırlar hiçbir noktada tam genişliğe dönmez (aynı tabloda sütun hizası değişmesin). 36 satırlık DaVinci Gourmet şurupları: ilk sayfada bölge ≈ 150 mm → tam panel; ikinci sayfada bölge ≈ 180+ mm → çift panel. Her panel başka bir ürünü gösterir (C.2), aynı ürün katalogda bir kez öne çıkar.

---

## C. Vurgu paneli (Rubikap formülü)

### C.1 Bileşim (65 mm kolon, her şey sola hizalı, kutu / çerçeve / zemin / gölge yok)
Yukarıdan aşağıya:

1. **Görsel:** 65 mm genişlikte, yüksekliği B.2'deki kutu; `object-fit: contain; object-position: left bottom`; beyaz zeminde temiz kesik görsel, `mix-blend-mode: multiply`. Görsel ürünün mağaza sayfasına bağlıdır ve galeri özniteliklerini (`data-galeri`, `data-url`, handle) taşır.
2. **Ek açılar** (yalnız tam panel, `H ≥ 130` ve ürünün galerisinde başka görsel varsa): görselin altında 2 mm arayla en çok 3 adet 13 × 13 mm küçük görsel (ürünün `images[1:4]`, `elenen_gorseller()` dışında kalanlar). Rubikap'taki renk karelerinin karşılığı.
3. 3 mm boşluk.
4. **Stok kodu:** Instrument Sans %75 genişlik, 700, 6,0 mm, mürekkep, tek satır. Stok kodu yoksa bu satır atlanır ve ürün adı 4,4 mm / 700 / %75 olur.
5. **Ad:** Instrument Sans 600, 3,1 mm, satır aralığı 1,2, en çok 2 satır.
6. **Alt etiket** (Türkçe karşılık; varsa): 2,4 mm, `#5b606b`, tek satır.
7. **Ölçü satırı:** `olcu_satiri(r, size)` çıktısı (`Ø 80 mm / h 85 mm / w 90 g` ya da `700 ml`); %87 genişlik, 2,5 mm, `#3d414a`.
8. **Ambalaj satırı:** `paket_satiri(r)` (`Paket içi 50 · Koli içi 1000`); aynı stil.
9. **Barkod:** `Barkod 8691123475886`; etiket gri, değer tabular rakam, 2,5 mm.
10. **Bağlantı:** "Mağazada gör" + `OK_SVG` (2,4 mm, 600, altında 0,5 mm sarı çizgi; mevcut `.mg` dili). Baskılı ürünlerde "Teklif al". Ok karakteri yok, yalnız SVG.

Orta panelde (24 mm künye): 4, 5 (tek satır), 7 ile 8 tek satırda birleşik (`700 ml · Koli içi 6`), 10. Alt etiket, barkod ve ek açılar yok.
Yalın panelde yalnız 1.

QR panelde yok: ailenin QR'ı aile başında durur; panel bağlantısı PDF'te ve görüntüleyicide tıklanır.

**Satır işareti:** öne çıkan ürünün dar tablodaki satırına `vr` sınıfı; görsel hücresinin sol kenarında satır boyunca 0,9 mm sarı dikey çizgi. Büyük görsel ile satırı bağlayan tek işaret budur; "öne çıkan" yazısı, rozet, çerçeve yok.

### C.2 Hangi ürün öne çıkar (belirlenimli)
Adaylar: bölgenin **o sayfadaki** satırları (tek ürün satırları dahil), görseli olanlar. Sıralama:
1. Görseli `temiz_kume()` içinde olanlar önce (temiz kesik görsel); kendi aralarında `kapak_gorselleri.json > temiz > puan` büyükten küçüğe.
2. Eşitlikte künyesi daha dolu olan (stok kodu, ölçü, koli/paket içi, barkod: her biri 1 puan).
3. Yine eşitse bölgede daha üstteki satır.

Elenenler: daha önce öne çıkmış ürün (`R.vurgu_kul`, handle ile; katalog boyunca tek kez), kapakta kullanılan ürün, o sayfada kenar görseli olarak kullanılan ürün. Çift panelde üst panel bölgenin üst yarısındaki, alt panel alt yarısındaki satırlardan seçer.

### C.3 Temiz görsel yoksa
Sırayla:
1. Bölgedeki türün kullanılmamış atmosfer fotoğrafı (`atmosfer_tur`, `R.atm_kul` ile tek kullanım): 65 × `min(H, 86)` mm, `object-fit: cover`, köşeler dik, yazı ve etiket yok.
2. Yoksa en iyi adayın (C.2'nin 2. ve 3. ölçütü) temiz olmayan görseli, `#F3F3F1` zeminli 65 mm genişlikte kutuda, 4 mm iç boşlukla, `multiply`; künye bölge kademesine göre.
3. Aday yoksa kolon boş.

### C.4 Aralıklar
- Dar kolon ile vurgu kolonu arası 8 mm; dikey çizgi yok.
- Panelin üstü bölgenin ilk bloğunun üst çizgisiyle aynı hizada (görsel kutusu `y0 + 1 mm`).
- Panel ile sonraki tam genişlik blok arasında en az 3 mm (B.2 yükseklikleri bunu sağlar).

### C.5 Çift panelin altı (`H ≥ 180`)
Üst panel kullandıktan sonra kalan yükseklik `h2 = H − (üst panel yüksekliği) − 12`. Alt yuva, bölgenin altına hizalı:
- türün kullanılmamış atmosfer fotoğrafı varsa: 65 × `clamp(h2, 60, 96)` mm fotoğraf (Rubikap'ın ürün sayfalarındaki dikey ortam fotoğrafı; yazısız);
- yoksa ikinci bir **orta** panel (alt yarıdaki satırlardan, C.2).

Atmosfer fotoğrafı vurgu kolonunda yalnız bu iki yerde (C.3/1 ve C.5) kullanılır; tek panelli bölgede ilk tercih her zaman kesik ürün görselidir.

---

## D. Diğer bileşenlerle ilişki

### D.1 Tür açılışı bandı (`tur_banner`)
- **Kalır:** 183 × 55 mm atmosfer fotoğrafı + beyaz etikette tür adı (yalnız türün kullanılmamış atmosfer fotoğrafı varsa). 40+ kalemli türün bandsız başlamama kuralı bu türler için sürer.
- **Kalkar:** açık gri zeminde 3–5 küçük kesik ürünlü bant (`tub--k`). Kesik görseller artık vurgu panelinde, büyük ve verisiyle. Atmosfer fotoğrafı olmayan tür sade başlıkla (`TUR_H_C` 17) açılır: `tur_strip_imgs` bu temada yalnız atmosfer fotoğrafı döndürür.
- Tür başlığı ve tür bandı her zaman 183 mm'dir; dar bölge başlığın altında başlar.

### D.2 Kenar kümesi (`kenar_kumesi`)
Azaltılır (`bayrak.kenar = "tek"`):
- yalnız sayfada **hiç vurgu paneli yoksa** ve sayfa sonu boşluğu ≥ 70 mm ise;
- **tek** temiz kesik görsel, 46–60 mm (`min(60, boşluk − 14)`), her sayfada sağda, gövdenin sağ kenarına ve altına hizalı, **sayfadan taşmaz** (bugünkü −7 mm taşma ve alt bilgi logosuyla çakışma kalkar);
- sayfanın son türünden, `R.vurgu_kul` ve `R.kenar_kul` dışından; seçilen ürün `R.kenar_kul`'a yazılır ve sonradan vurgu adayı olmaz.
Sayfa sonu fotoğraf dolgusu kapalı kalır (`dolgu_satir 0`).

### D.3 Satır eşiği
`SATIR_ESIK` bu temada 1: "küçük küme hücre, kalabalık küme satır" ayrımı yok, her şey satır. `MIN_KEEP_ROWS` 3, `FILL_KEEP`, `HEAD_FREE_ZONE`, `TUR_FREE_ZONE` değişmez. `MIN_KEEP_VROWS` ve `first_keep`'in vitrin dalı bu temada hiç kullanılmaz (düzen `satir` olur).

### D.4 Teknik föy
Kahraman bloklu föy (57 mm) yalnız gerçek makinelerde kalır: `len(key_figures) ≥ 2`. Değilse aile `_liste(teknik=True)` yolundan liste olur ve A.3'e girer. Örnek: "Bakır çay kazanı demlik" (2 satır, tek ana değer) bugün 57 mm föy; v2'de dar bölgede iki satır + yalın/orta panelde demlik görseli. "Bakır Pro Compact elektrikli çay makinesi" (3 ana değer) föy olarak kalır.

### D.5 Sayfalayıcı
- **Yükseklik hesabı değişmez.** Dar blok ile geniş blok aynı `h` değerini taşır (aynı sütun kümesi, aynı satır yükseklikleri, aynı baş yükseklikleri). `place_family`, `take_units`, `can_start` aynen çalışır; bölünme kuralları aynı.
- Değişen ölçüler: `SINGLE_H` 36 → 14; vitrin ızgarası birimi (`VROW_H` 36) hiç oluşmaz; görselli aile başı (33) hiç oluşmaz. Sayfa sayısı düşer; mühendis eski ve yeni sayfa sayısını raporlar.
- Vurgu paneli ve kenar görseli `content_page` içinde, sayfa blokları kesinleştikten sonra hesaplanır ve `.body` içinde `position:absolute; top:<y0>mm; right:0; width:65mm; height:<H>mm` ile çizilir (`dek` sınıfı; görsel ve bağlantı tıklanır). `data-bos` (kullanılmayan yükseklik) hesabına girmez.
- Sayfalar baştan sona sırayla işlendiği için `R.vurgu_kul`, `R.atm_kul`, `R.kenar_kul` belirlenimlidir; aynı veri → aynı sayfalar.
- Hata olursa panel çizilmez, sayfa bozulmaz (bugünkü `try/except` kalıbı).

### D.6 Diğer görünümler
- `scripts/web_uret.py` liste görünümü: aynı kural, yalnız satır (kart yok). Dar kolon ve vurgu paneli liste görünümünde yok (tek sütunlu akış).
- "Bu katalog nasıl okunur" sayfası: örnek, bir dar bölge + orta panel olur; kart örneği kalkar.

---

## E. Kapak

Kapak adı `cerceve` (birincil) ve `raf` (alternatif); ikisi de `KAPAKLAR`'a eklenir, `KAPAK_CSS`'te kendi blokları olur. `tasarim.json > atmosfer > kapak` = `"cerceve"`. Eski `atmosfer` kapağı "Önceki seçenekler"e iner.

### E.1 Birincil: `cerceve`
Beyaz sayfa, 210 × 297 mm, sol ve sağ pay 16 mm. Bileşenler bugünkü alt kısımla aynı (logo, iki ağırlıklı başlık, sarı çizgi, slogan, sayılar, harf bantları, iletişim, sarı şerit); başlık büyür ve üste çıkar, fotoğraf küçülür ve ortaya iner.

| Bileşen | Konum (mm, sayfa üstünden / solundan) | Biçim |
|---|---|---|
| Logo (`logo-yatay.png`) | sol 16, üst 18 | yükseklik 11 |
| "Ürün Kataloğu" | sol 16, üst 50 | Poppins 700, 20 mm, harf aralığı −0,035em, tek satır (≈ 146 mm; 178'i aşarsa 19 mm) |
| "2027" | başlığın altında | Instrument Sans 400, 20 mm, `#8a8f98`, satır aralığı 0,98 |
| Sarı çizgi | sol 16, üst 97 | 16 × 1,6 mm, `#FEC61F` |
| Slogan "Tüm ihtiyaçlarınız, tek adres." | sol 16, üst 103 | 4,2 mm, 500 |
| Sayılar "90 ürün türü · 30 marka · 1.326 ürün" | sloganın altında 1,6 mm | Poppins 600, 3,5 mm, tabular |
| **Fotoğraf** | sol 16, üst 128, **104 × 104 mm kare** (alt kenar 232) | `object-fit: cover`, dik köşe, çerçeve çizgisi ve gölge yok |
| Harf bantları başlığı + liste | sol 132, sağ 16, üst 128 | bugünkü `cva-b` / `cva-l`; kutu sütunu 14 mm, yazı 3,1 mm, satır arası 2,2 mm |
| İletişim bloğu | sol 16, sağ 16, üst 246 | bugünkü `ilt--cva` (üstte 0,35 mm mürekkep çizgi, dört sütun) |
| Sarı şerit | alt 0, yükseklik 8 | bugünkü `fb-r` (solda "Ürün Kataloğu 2027", sağda web adresi) |

Fotoğraf alanı 10.816 mm², sayfanın %17,3'ü. Üst 110 mm tümüyle tipografi. Fotoğrafın üst kenarı harf bantları başlığının üst kenarıyla, sol kenarı logo ve başlıkla aynı hizadadır.

**Fotoğraf kaynağı:** `veri/kaynak/atmosfer_gorselleri.json`.
- `tasarim.json > atmosfer > kapak_gorseli` geçerliyse o.
- Sahip "görseli değiştir" dedi: bugünkü `rubikap-festival-bira-polikarbonat-bardagi` kapakta kullanılmaz. Yeni varsayılan: A–B bant açılışında bugün görünen fotoğraf (kafe ortamında siyah bardak standı; handle'ı açılış sayfasındaki görselin `data-handle` değerinden okunur) `kapak_gorseli` olarak yazılır; A–B açılışı `R.atm_kul` sayesinde sıradaki fotoğrafı alır.
- Seçim kuralı (anahtar boş ya da geçersizse): `oran ≥ 0,95` (kareye yakın, kırpma kaybı yok) ve `puan ≥ 78` olanlardan en yüksek puanlı; sipariş sayfasının fotoğrafıyla aynı olamaz.
- Mühendis ilk 6 adayla kapağın 6 ekran görüntüsünü üretir (G.9); son seçim sahibindir.
- Hiç atmosfer fotoğrafı yoksa kapak kendiliğinden `raf` olur.

### E.2 Alternatif: `raf`
`cerceve` ile her şey aynı; yalnız 104 × 104 mm fotoğrafın yerinde dört temiz kesik ürün ortak taban çizgisinde durur:
- taban çizgisi: y = 232, x = 16…120, 0,35 mm mürekkep;
- dört kutu, her biri 23 mm genişlik, aralarında 4 mm; yükseklikleri soldan sağa 60, 88, 52, 74 mm; `object-fit: contain; object-position: 50% 100%`; görseller `trim=True` (ürün çizgiye otursun); zemin yok, kutu yok;
- kaynak: `serit_gorselleri(ctx, band_info, adet=4)` (`kapak_gorselleri.json > kapak`; önce farklı bant ve farklı tür). Bu ürünler vurgu adayı olmaz (C.2).

---

## F. Ek iyileştirmeler (öncelik sırasıyla)

1. **Yinelenen alt satır:** alt satır yalnız ölçüyü yineliyorsa yazılmaz. "Net ağırlık: …" ile başlayan parça, satırın hacim/ölçü sütunundaki değerle aynı sayı ve birimi taşıyorsa atılır ("Net ağırlık: 750ml" + "Hacim 750" → alt satır boş; "Raf ömrü: 18 ay · Net ağırlık: 750ml" → "Raf ömrü: 18 ay").
2. **Tek sütun değerli aileler:** bütün satırlarda aynı olan hacim/ağırlık değeri sütun olarak yinelenmez, aile başının özellik satırına çıkar (paket içi / koli içi için bugün uygulanan kuralın aynısı; "Unicomix bar sosları, 2500 g" altında yedi kez "2500" yazılmaz). Bu, dar koşulunu sağlayan aile sayısını da artırır.
3. **Kenar görseli alt bilgiyle çakışmaz** (D.2).
4. **Karar panosu (`site/tasarimlar.html`)** en üstte Atmosfer v2: kapak `cerceve`, kapak `raf`, bir bant açılışı, G'deki dört içerik sayfası.
5. Veri notu (tasarım değil, sahibine bildirilecek): DaVinci Gourmet "Banana" ve "Banana Cream" aynı barkodu taşıyor (9556592849547).

---

## G. Kabul kontrol listesi

Mühendis `?tema=atmosfer` ile üretir, aşağıdaki sayfaların ekran görüntüsünü alır ve her maddeyi doğrular. Sayfa numaraları değişeceği için sayfalar aile adıyla bulunur.

1. **Kart yok:** üretilen HTML'de `vc--k` ve `class="vg"` hiç geçmiyor; hiçbir aile başında `fims` yok; tek ürün bloğu 14 mm.
2. **Baz › Unicomix bazları, 700 ml:** 6 satır 110 mm dar tabloda; sağda büyük şişe görseli + stok kodu/ad künyesi; öne çıkan satırda sarı işaret; sahibin 1. ekran görüntüsündeki altı kart yok.
3. **Baz › FO Madame Sorrel:** 14 mm tek satır; önceki FO ailesiyle aynı dar bölgede; sahibin 2. ekran görüntüsündeki büyük blok yok.
4. **Şurup › DaVinci Gourmet şurupları, 750 ml:** ilk sayfada tam panel; devam sayfasında çift panel (alt yuvada fotoğraf ya da ikinci ürün); iki sayfada farklı ürünler; satırlar hiçbir yerde 183 mm'ye dönmüyor; ad ile hacim arasında bugünkü 120 mm'lik boşluk yok.
5. **Bar Sos (DaVinci Gourmet, FO, Monin, Unicomix):** marka başlıkları 183 mm; her markanın bölgesi ayrı; her bölgede en çok iki panel.
6. **Geniş kalanlar:** Rubikap kadehleri ve Decorelax bar standları 183 mm, sütun düşmesi bugünküyle aynı; Nice Match iki sütunlu liste aynı.
7. **Teknik:** Bakır Pro Compact elektrikli çay makinesi föy olarak duruyor; Bakır çay kazanı demlik artık satır + panel.
8. **Tür açılışı:** Bar Standı (fotoğraflı) bandı duruyor; Bar Sos ve Şurup gri kesik ürün bandı olmadan, sade başlıkla açılıyor.
9. **Kapak:** `cerceve` ekran görüntüsünde fotoğraf 104 × 104 mm, üst 110 mm'de fotoğraf yok, başlık tek satır ve taşmıyor, harf bantları fotoğrafın üst kenarıyla hizalı, iletişim ve sarı şerit bugünkü yerinde; 6 fotoğraf adayıyla 6 kapak görüntüsü; `raf` için bir görüntü.
10. **Yinelenme yok:** `R.vurgu_kul` içinde aynı handle iki kez yok; öne çıkan ürün kapakta ya da kenar görselinde tekrar etmiyor.
11. **Taşma yok:** hiçbir panel bölgesinin altına, gövdenin dışına ya da alt bilgiye taşmıyor; dar tablolarda üç noktayla kesilen ad yok (sayfa içi taşma denetimi sıfır uyarı).
12. **Sayfalama:** aynı veriyle iki üretim bayt bayt aynı; her ACTIVE ürün tam bir kez (mevcut test); toplam sayfa sayısı eskiye göre azalmış, rakam raporlanır.
13. **Yasaklar:** ok karakteri yok (yalnız SVG), yuvarlak köşe / hap / gölge / degrade yok, her içerik sayfasında iletişim satırı ve logo var, `scripts/test_ureticiler.py` geçiyor.
14. **Rapor:** dar aile sayısı / toplam aile, vurgu paneli olan içerik sayfası oranı (beklenti ≥ %25; %15'in altındaysa uygulamayı durdurup tasarımcıya dön), kademe dağılımı (yalın / orta / tam / çift), kenar görseli olan sayfa sayısı.
15. **Canlı:** `https://alacam-dagitim-web-katalog.vercel.app` varsayılan açılışta yeni kapak ve yeni içerik; `site/tasarimlar.html` en üstte v2.

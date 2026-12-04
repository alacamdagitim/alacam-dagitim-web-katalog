# Atmosfer v3 — eleştiri ve tasarım şartnamesi

Hazırlayan: baş tasarımcı (Fable), 4 Aralık 2026. Uygulayan: mühendis (Opus).
Kapsam: yalnız `atmosfer` teması (varsayılan). Diğer temalar ve `scripts/test_ureticiler.py` beklentileri değişmez.
Dosyalar: `scripts/katalog_uret.py` (`PALETLER`, `TEMALAR["atmosfer"]`, `ATMOSFER_CSS`, `RUBIKAP_CSS` geçersiz kılmaları, `tur_heading`, `fam_head`, `table_html`, `matrix_html`, `two_col_html`, `vurgu_paneli`, `footer`, `running_head`), `scripts/web_uret.py`, `veri/kaynak/tasarim.json`, `CANLI-MIMARI.md`.
Değişmeyen bağlar: dik köşe; hap / yuvarlak kart / gölge / degrade yok; market broşürü dili yok; gerçek logo; Poppins + Instrument Sans; her ACTIVE ürün tam bir kez; tür → marka, 8 harf bandı; yalnız SVG simge; her sayfada iletişim.

## 0. v2 eleştirisi (kendi işime)

Bakılan sayfalar: 2, 3, 7, 8, 15, 25, 46, 48, 59, 121, 141 ve sahibin iki ekran görüntüsü.

1. **Hiyerarşi ters ve tek sesli.** Aile başlığı (4,6 mm, 700, dar) marka başlığından (3,6 mm, 600) büyük ve koyu; oysa marka üst basamak. Tür adı 700, aile adı 700, stok kodu 700, alt grup 600, panel kodu 700 (6 mm), sayfa numarası 700, "Mağazada gör" 600: sayfada altı ayrı öğe aynı siyahla, aynı kalınlıkta bağırıyor. Ayrımı boyut değil yalnız konum yapıyor; göz nereden başlayacağını bilemiyor.
2. **Gri yok.** Metin ya `#111` ya da `#8a8f98`; arası boş. Değerler (barkod, koli içi) başlıkla aynı siyah.
3. **Çizgi enflasyonu.** Bir sayfada (s. 8) saydım: üst şerit çubuğu, marka çizgisi, 4 aile üst çizgisi (siyah), 4 tablo başlığı alt çizgisi (siyah), 17 satır çizgisi, 4 sarı "Mağazada gör" alt çizgisi, 3 sarı satır işareti, alt şerit. Kadeh sayfasında (s. 46) buna 6 siyah alt grup çizgisi ekleniyor. Siyah çizgi üç ayrı anlam taşıyor (aile, tablo başı, alt grup), yani hiçbir anlam taşımıyor.
4. **Tür başlığında yineleme.** Fotoğrafın üstünde "Kadeh" etiketi, hemen altında "Kadeh 11 ürün", altında "20 kalem · Rubikap", altında aile başında yine "RUBİKAP". "258 ürün" tür adıyla aynı boyda; bir sayı başlık kadar önemli değil.
5. **Satırların yarısı görselsiz.** Birleşik görsel hücresi (3 satıra 1 görsel), "Ölçü ve ambalaj" ikinci tablosu, "Teknik özellikler" tablosu ve devam sayfaları (sahibin 2. görüntüsü: Rubikap polikarbonat bardakları) hiç görsel taşımıyor. "Yalnız satır" kararını verip satırı görselsiz bırakmak benim hatam.
6. **Vurgu paneli yüzüyor.** Görsel `object-position:left bottom` ile kutunun soluna yapışık (sahibin 1. görüntüsü: Kaphi; gri kutuda sola kaymış). Zeminsiz kesik görseller farklı boylarda, beyaz boşlukta asılı; s. 8'de sağ kolonda üç şişe, aralarında 90 mm boşluk. 3 satırlık devam bölgesine bile panel konmuş.
7. **QR ve bağlantı kalabalığı.** s. 8'de 3 QR + 3 "Mağazada gör" + 2 panel bağlantısı + 17 ok. Baskıda ok işe yaramaz; ekranda satırın tamamı zaten bağlantı.
8. **Renk: iki uç.** Siyah + doygun sarı, arada ton yok; bant açılışı nötr gri (`#74777C`), yani renk sistemi 154 sayfada tek sarı şerit. Harf bantları renkle hiç ayrışmıyor.
9. **Kapak.** Çerçeve kapak "broşür" oldu; sarı A kapağı markanın kendisi. Geri dönüyoruz.
10. İyi olan ve kalan: yalnız satır, dar kolon + sağda öne çıkan ürün, atmosfer fotoğrafı, sayfalayıcı.

Özet teşhis: v2 yapıyı doğru kurdu, yüzeyi yanlış giydirdi. v3 yapıya dokunmaz; ağırlığı, çizgiyi ve rengi yeniden dağıtır.

---

## A. Tipografi: sekiz basamak

Kural: **700 yalnız üç yerde** (kapak başlığı, bant açılışındaki harfler, sayfa numarası). 600 yalnız "ad" taşıyan dört öğede (tür, aile, alt grup, panel kodu). Geri kalan her şey 400 ya da 500. Basamakları ağırlık değil **aile + boy + renk** ayırır.

Metin renkleri (beyazda kontrast): `--m1 #16181D` (17,8) · `--m2 #3A3E47` (10,7) · `--m3 #5F646E` (5,9) · `--m4 #7A7F89` (4,0; yalnız ≥ 2,3 mm ve ikincil bilgi). `#111` ve `#8a8f98` bu temada metin rengi olarak kullanılmaz.

| # | Öğe | Aile | Boy | Ağırlık | Renk | Harf aralığı / not |
|---|---|---|---|---|---|---|
| 1 | Tür adı (bant içinde) | Poppins | 7,0 mm (kompakt bantta 5,0) | 600 | m1 | −0,02em |
| 1a | Tür künyesi ("38 ürün · DaVinci Gourmet, FO, Monin") | Instrument Sans %100 | 2,5 mm | 400 | m3 | tek satır, üç nokta |
| 2 | Marka başlığı | Poppins | 4,2 mm | 500 | m1 | −0,01em; önünde 2,2 mm kare (bant vurgu rengi) |
| 2a | Marka sayısı ("8 ürün") | Instrument Sans | 2,4 mm | 400 | m3 | tür adı yinelenmez |
| 3 | Aile başlığı | Instrument Sans **%85** | 3,8 mm | 600 | m1 | 0 |
| 3a | Aile açıklaması | Instrument Sans %100 | 2,4 mm | 400 | m3 | satır aralığı 1,3 |
| 3b | Özellik satırı (etiket / değer) | Instrument Sans %100 | 2,3 mm | 400 / 500 | m3 / m2 | öğeler arası 3 mm boşluk, ayırıcı çizgi yok |
| 4 | Alt grup etiketi | Instrument Sans %100 | 2,6 mm | 600 | m2 | Poppins değil |
| 5 | Stok kodu (satır) | Instrument Sans **%80** | 2,4 mm | 500 | m1 | tabular |
| 5a | Ürün adı (G1 satırı) | Instrument Sans %87 | 2,4 mm | 500 | m1 | |
| 5b | Ölçü / çeşit etiketi (G2 satırı), matris satır adı | Instrument Sans %87 | 2,4 mm | 400 | m1 | |
| 5c | Alt satır (Türkçe karşılık vb.) | Instrument Sans %87 | 1,95 mm | 400 | m3 | |
| 6 | Değerler (hacim, koli içi, ebat, kg) | Instrument Sans %87 | 2,3 mm | 400 | m2 | tabular, sağa hizalı |
| 6a | Barkod | Instrument Sans %87 | 2,2 mm | 400 | m3 | tabular |
| 7 | Sütun başlıkları | Instrument Sans %100 | 1,7 mm | 500 | m3 | büyük harf, .06em |
| 8 | Üst şerit, alt bilgi, "devam" | Instrument Sans %100 | 2,1 / 1,9 mm | 400 (tür adı 500) | m3 (tür adı m2) | |

Ek öğeler:
- Vurgu paneli: kod Instrument Sans %85 **600 4,2 mm** m1 (6 mm 700 değil); ad 500 2,8 mm m2, en çok 2 satır; ölçü / ambalaj / barkod 400 2,3 mm m3. Kod yoksa ad 600 3,6 mm %85 m1.
- Tek ürün satırı (T): ad Instrument Sans %85 600 3,4 mm; değerler 3b gibi.
- Teknik föy ana değerleri: Poppins 600 7,5 mm m1; etiketi 2,2 mm m3.
- "Aile adı (devam)": Instrument Sans %85 **500** 3,0 mm m3; "· devam" yerine parantez içinde, aynı stilde.
- Sayfa numarası: Poppins 700 3,0 mm. İçindekiler başlığı ve bant açılışı harfleri 700 kalır; içindekiler tür satırları 400, sayfa numaraları 500.
- `.mg` ("Mağazada gör" / "Teklif al"): 500, 2,0 mm, m2; sarı alt çizgi kalkar.

---

## B. Çizgi bütçesi

**İçerik sayfasında siyah çizgi sayısı: 0. Dikey çizgi sayısı: 0. Tek çizgi türü kalır: satır kılı.**

Kalan:
- Satır kılı: `.lt td{border-bottom:.2mm solid #E6E3DA}`; tablo başlığı satırının altı da aynı kıl (ilk satırın üst kenarı). Ailenin son satırında kıl **yok**.
- İçindekiler ve marka dizini satır kılları: aynı renk ve kalınlık.

Kalkan → yerine gelen:

| Kalkan | Yerine |
|---|---|
| Üst şeritteki 1,1 mm gri çubuk (`.rh-c`) | boşluk; solda "TÜR / Marka", sağda web adresi |
| Tür başlığındaki 12 × 1,4 mm sarı çubuk ve uzun siyah çizgi | renkli tür bandı (D) |
| Marka başlığındaki sarı çizgi | 2,2 × 2,2 mm kare (bant vurgu rengi), adın solunda, x-yüksekliğine ortalı |
| Aile üst çizgisi (0,35 mm siyah; `.fam`, `.fam--s`, `.fam--t`, `.tf`, `.how-l`) | `FAM_GAP` 6 → **8 mm** boşluk |
| Tablo başlığı altındaki koyu çizgi | satır kılı (aynı `#E6E3DA`) |
| Alt grup altındaki siyah çizgi (`.lt tr.sg td`) | satır kılı; alt grup satırı 6,5 mm, etiket alta hizalı, üstünde boşluk |
| Özellik satırındaki dikey ayırıcılar (`.props span{border-left}`) | 3 mm boşluk |
| "Mağazada gör" sarı alt çizgisi (0,5–0,8 mm) | yok (düz yazı + SVG ok) |
| Öne çıkan satırın sarı dikey işareti (`tr.vr`) | satırın tamamında zemin `--b-ton1` (C); çizgi yok |
| Teknik föy: görsel çerçevesi, ana değerler arası dikey çizgiler, özellik listesi çizgileri | görsel kutusu `--kum-1` zemin; ana değerler arası 8 mm boşluk; özellikler iki sütun, çizgisiz, satır arası 1,2 mm |
| İçindekiler: bant başlıkları altındaki siyah çizgiler, alttaki kalın çizgi | bant etiketi kutusu yeter; kıl kalır |
| Matriste üst başlık alt çizgisi (`.th2a th.mt`) | kıl rengi `#E6E3DA` |
| Bant açılışı liste çizgileri | `rgba(255,255,255,.28)` / açık zeminde `#E6E3DA`, 0,2 mm |

Denetim: üretilen HTML'de (atmosfer, içerik sayfaları) `border` rengi yalnız `#E6E3DA` ve açılışın saydam beyazı olabilir; `solid #111`, `var(--cizgi)`, `var(--yellow)` kenarlık olarak hiç geçmez.

---

## C. Renk sistemi

### C.1 Sabitler
- Çapa: mürekkep `#16181D`, sarı `#FEC61F`. İkisi de kalır ama **yüzey olarak yalnız kapakta**; içeride sarı küçük vurgu (2,2 mm kare, sarı bantlarda), siyah yalnız metin.
- Sıcak nötrler (yeni): `--kum-1 #F7F5EF` (görsel kutusu zemini: vurgu paneli, teknik föy, yer tutucu), `--kum-2 #EFECE3` (nötr bant zemini, içindekiler etiketi), `--kil #E6E3DA` (tek çizgi rengi). Soğuk `#f3f3f2`, `#eceef0`, `#d9dbdf`, `#ececE9` bu temadan çıkar.
- **İki yeni renk:** petrol `#1D5C63` (beyazda 7,6) ve kiremit `#9A4A2A` (beyazda 6,2). İkisi de sarının yanında durur (petrol tamamlayıcı-soğuk, kiremit komşu-sıcak), ikisi de gıda / kafe dünyasından; neon ya da market kırmızısı değil.

### C.2 Harf bantları yeniden renklenir: üç aile, dönüşümlü
Sekiz ayrı ton değil; üç renk ailesi sırayla. Bandı harf ayırır, renk yalnız "yeni banda geçtin" der.

| Bant | Aile | `--b-koyu` | `--b-koyu-yazi` | `--b-ana` | `--b-ton2` | `--b-ton1` |
|---|---|---|---|---|---|---|
| 1 A–B, 4 L–P, 7 T–Z | sarı | `#16181D` | `#FEC61F` | `#FEC61F` | `#FFE9A6` | `#FFF4D1` |
| 2 C–J, 5 R–S | petrol | `#1D5C63` | `#FFFFFF` | `#2E8A8F` | `#CFE3E2` | `#E6F0EF` |
| 3 K, 6 Ş | kiremit | `#9A4A2A` | `#FFFFFF` | `#C96A3F` | `#F2D6C7` | `#FAEDE5` |
| 8 Türü girilmemiş | nötr | `#4A4F59` | `#FFFFFF` | `#8A8F98` | `#E4E2DC` | `#EFECE3` |

Kontrastlar (ölçüldü): m1 / ton1 ≥ 15; m3 / ton1 ≥ 5,1 (üç ailede); petrol / ton1 6,5; kiremit / ton1 5,4.

Uygulama: `PALETLER`'e yeni palet `"uclu"` ("Üçlü"): `renk` = bant → `--b-koyu`; yeni alan `bant_ek` = bant → yukarıdaki beş değişken; `renk_stil` / `renk_degiskenleri` sayfanın `style`'ına yazar. `ek`: `--cizgi:#E6E3DA; --imle:var(--b-ana); --aksan:var(--b-koyu); --pno-z:var(--b-koyu); --pno-y:var(--b-koyu-yazi); --vurgu:var(--b-ana)`. `TEMALAR["atmosfer"]["palet"] = "uclu"`, `tasarim.json > atmosfer > renk = "uclu"`. `marka` paleti seçenek olarak kalır.

### C.3 Hangi renk nerede

| Yer | Renk |
|---|---|
| Tür bandı zemini | `--b-ton1`; içindeki ürün kareleri beyaz |
| Marka başlığı karesi, matris karesi (`.sq`) | `--b-ana` |
| Üst şeritte tür adı | sarı ailede m2; petrol / kiremitte `--b-koyu` |
| Öne çıkan satır zemini | `--b-ton1` (satırın bütün hücreleri; görsel `mix-blend-mode:multiply`) |
| Alt şerit (6 mm) | `--b-ton2`; sayfa numarası kutusu `--b-koyu`, rakam `--b-koyu-yazi`; sağdaki yazı m2, 500 |
| Bant açılışı alt paneli (bugün `#74777C`) | petrol / kiremit / nötr: `--b-koyu`, yazı beyaz; **sarı aile: `--b-ton2` (`#FFE9A6`), yazı m1**, liste kılları `#E6D08A` |
| Açılıştaki 16 × 1,6 mm çubuk | sarı ailede `#16181D`, diğerlerinde `#FEC61F` |
| İçindekiler bant etiketleri, kapak bant listesi kutuları | `--b-koyu` / `--b-koyu-yazi` |
| Vurgu paneli ve teknik föy görsel kutusu | `--kum-1` (her bantta aynı; ürün rengiyle yarışmasın) |
| Tablo başlığı, zebra | zemin yok, zebra yok (kıl yeter; zemin + kıl birlikte yeniden kalabalık olur) |
| Sipariş sayfası, arka kapak | değişmez (sarı şerit burada kalır) |

Sonuç: sarı doygun hâliyle yalnız kapakta, 2,2 mm karelerde ve 3 açılışta küçük çubukta; siyah yüzey yalnız 9 × 6 mm sayfa numarası kutusunda (sarı bantlarda).

---

## D. Tür başlığı: renkli bant + yan yana ürünler + atmosfer fotoğrafı

Üç biçim; hepsi 183 mm, dik köşe, eğik kesim yok.

### D.1 Biçim B · bant (varsayılan)
183 × **26 mm**, zemin `--b-ton1`.
- Sol: iç boşluk 6 mm. Tür adı (A/1), altında 1 mm arayla künye (A/1a): `"<n_urun> ürün · <markalar virgülle>"`; `n_satir ≠ n_urun` ise `"<n_urun> ürün · <n_satir> kalem · …"`. Metin bloğu dikeyde ortalı. Sayı artık başlığın yanında büyük yazılmaz.
- Sağ: 3–5 beyaz kare, her biri **18 × 18 mm**, aralarında 2 mm, sağ iç boşluk 4 mm, üst / alt 4 mm. Kare içinde ürün görseli 15 × 15 mm, `contain`, iki eksende ortalı (F). Kareler ürün sayfasına bağlıdır, galeri özniteliklerini taşır.
- Kare sayısı: `n = 5`'ten başlayıp `4,1 mm × len(tür adı) ≤ 183 − 18 − (20n − 2)` sağlanana dek azalt; `n < 3` ise ad 6,0 mm ile yeniden dene; yine `n < 3` ise biçim C.
- Görsel kaynağı: `temiz_tur(sec, ctx, adet=6)`; 3'ten azsa türün en büyük ailelerinden farklı ürünlerin ilk görselleri (`opener_pics` mantığı; bütün ilk görseller 1:1 beyaz zeminli). Önce farklı aile, sonra farklı marka. Seçilen handle'lar `R.bant_kul`'a yazılır; aynı sayfanın vurgu paneli bu ürünleri seçmez.

### D.2 Biçim F · fotoğraf + bant (büyük türler)
Koşul: türün kullanılmamış atmosfer fotoğrafı var **ve** `n_satir ≥ 10`.
- Üstte fotoğraf 183 × **44 mm**, `object-fit:cover`; üstünde **etiket yok** (v2'deki beyaz "Kadeh" kutusu kalkar; ad hemen alttaki bantta).
- Altında, boşluksuz, biçim B bandı (26 mm); kare sayısı en çok 4.
- Toplam **70 mm** (v2: 77).
- Fotoğrafı olup 10 kalemden küçük tür biçim B kullanır; fotoğraf v2 C.3/1 kuralıyla vurgu kolonuna düşebilir.

### D.3 Biçim C · kompakt
183 × **13 mm**, zemin `--b-ton1`; ad 5,0 mm ve künye aynı satırda (ad solda, künye 3 mm sonra, taban çizgisi ortak); kare yok. Kullanım: 3 görsel bulunamayan tür ya da sayfa sonunda B sığmadığında.

### D.4 Sayfalayıcı
- Ölçüler: `TUR_H 70` (F), yeni `TUR_H_B 26`, `TUR_H_C 13`, `TUR_GAP 9`, `TUR_AFTER 5`, `TUR_FREE_ZONE 60` (değişmez).
- `fam.tur_h` seçimi: F koşulu → 70; değilse kare ≥ 3 → 26; değilse 13. Sığmazsa sırayla F → B → C denenir (bugünkü `TUR_H → TUR_H_C` düşüşüne ara basamak eklenir). 40+ kalemli tür en az B ile başlar (bugünkü "bandsız başlamaz" kuralı).
- `tur_heading` blok yüksekliğinden biçimi okur: `h ≥ 70 − ε` F; `h ≥ 26 − ε` B; değilse C.
- `tur_strip_imgs` bu temada `[("atm", atmosfer listesi, temiz/ilk görseller)]` döndürür (v2'de boşaltılan üçüncü öğe geri gelir).

### D.5 Marka başlığı
`LEAF_H` 8 → 9 mm; kare + ad (A/2) + sayı (A/2a). Çizgi ve görsel şeridi yok. Tek markalı türde marka başlığı yok (bugünkü kural).

---

## E. Satırlar: birinci sütun her zaman görsel

**Kural: bu temada her tablo türünün her gövde satırı birinci sütunda kendi kare görselini taşır. Birleşik hücre (`rowspan`) yoktur.** Aynı görsel art arda da gelse her satırda yinelenir.

| Tablo | Bugün | v3 |
|---|---|---|
| G1 ürün satırı (`SatirFoto`) | 9,0 mm satır, 8 mm görsel | **aynı** |
| G2 ölçü satırı (`PhotoPlan`) | 5,8 mm; kendi görseli varsa 9,0; birleşik hücre 8 / 9 / 14,6 | **her satır 7,0 mm, görsel 6,0 mm**, birleştirme yok |
| Alt gruplu tablo | alt grup başına bir birleşik görsel | her satırda 6,0 mm görsel; alt grup satırında görsel yok |
| İki sütuna akan liste (`two_col_html`) | birleşik hücre | her satırda 6,0 mm görsel, satır 7,0 |
| Matris (`matrix_html`) | görsel varsa 8 mm, yoksa sütun yok | **her zaman** görsel sütunu; satır 7,0, görsel 6,0 |
| "Ölçü ve ambalaj" ikinci tablosu | görselsiz | 6,0 mm görsel (ana tablodaki aynı `img_of`) |
| "Teknik özellikler" tablosu (föy) | görselsiz | 6,0 mm görsel |
| Tek ürün satırı (T) | 11 mm | aynı |

Uygulama:
- Tema ölçüleri: `ROW_H 7.0`, `ROW_PH_H 7.0`, `PHOTO_BOX_1 = PHOTO_BOX_2 = PHOTO_BOX_3 = 6.0`, `SROW_H 9.0`, `SROW_IMG 8.0`. Yeni bayrak `satir_gorsel: "her"`: `_liste` içinde `PhotoPlan` yerine satır başına plan (`runs` hep 1; `row_h` hep `ROW_H`); `photo_pieces` her satır için `(1, h)` döndürür. `Seg(... list_units(its, None) ...)` çağrıları (ikinci tablo, teknik tablo) aynı planı alır. Görsel sütunu genişliği: kutu + 2,0 mm (G2: 8,0; G1: 10,0).
- Görsel kaynağı sırası (satır başına): satırın `image`'ı → alt grubun `gorsel`'i → ailenin `gorsel`'i → föyde `hero_img` → matriste satır ekseninin görseli (`photos[v]`) → ailede görseli olan ilk satırın görseli → **yer tutucu**: `--kum-1` zeminli kare, ortasında `a_mark` SVG (%45 genişlik, `#D9D5C9`). Yer tutucu sayısı raporlanır (veride 2.453 satırın 14'ünde `image` yok; çoğu aile görseliyle kapanır).
- Hücre: `td.im{padding:0;text-align:left}`; `.tim` kare, `display:grid;place-items:center`; `transform:scale(1.18)` **kalkar** (F). Çerçeve yok.
- Bağlantı oku sütunu (`td.go`, `COL_GO` 4 mm) kalkar (H.3); kazanılan 4 mm ad sütununa gider.
- Dar koşulu (v2 A.3/2) yeni sütun genişlikleriyle yeniden hesaplanır; formül aynı.

Yoğunluk dengesi: G2'de birleşik satırlar 5,8 → 7,0 (+1,2), kendi görselli satırlar 9,0 → 7,0 (−2,0). Karşılığında: tür başlığı 77 → 70 / 26, aile başı kısalır (H.1), kenar görseli ve çift panel kalkar. Hedef: toplam sayfa **≤ v2 + %6** (154 → en çok 163). Aşarsa önce `ROW_H 6.6` / görsel 5,8 dene, sonucu raporla; 6,0 mm'nin altına inme (görsel okunmaz).

---

## F. Görseller: her yerde kare, her yerde ortalı

Bütün ilk görseller 1:1. Tek kalıp:

```
.kare{display:grid;place-items:center;overflow:hidden}
.kare>img{width:100%;height:100%;object-fit:contain;object-position:50% 50%}
```

- Bu temada ürün görsellerinde `trim=True` **kullanılmaz** (kırpma oranı bozar, ortalamayı kaydırır), `transform:scale` kullanılmaz, `object-position:left bottom` / `50% 100%` kullanılmaz. `R.img.tag(..., mm=(s, s))` her zaman kare ister.
- Renkli ya da kum zemin üstünde `mix-blend-mode:multiply`; beyaz zeminde gerek yok.

| Bağlam | Kutu | Görsel | Zemin |
|---|---|---|---|
| G1 satırı | 8,0 × 8,0 | 8,0 | beyaz |
| G2 / matris / ikinci tablo / teknik tablo satırı | 6,0 × 6,0 | 6,0 | beyaz |
| Tek ürün satırı | 11 × 11 | 11 | beyaz |
| Tür bandı karesi | 18 × 18 | 15 × 15 | beyaz kare, `--b-ton1` bantta |
| Vurgu paneli | 65 × `g` (aşağıda) | kare, kenar = `min(65, g) − 10` | `--kum-1` |
| Teknik föy kahramanı | 57 × 57 | 49 × 49 | `--kum-1`, çerçevesiz |
| Bant açılışı kesik görseli (`opa-f--k`) | değişmez | kare, ortalı | değişmez |

### F.1 Vurgu paneli (sahibin 1. görüntüsündeki hata)
- Hata: `.vp-g .vpi{object-position:left bottom}` + `.vp-g--z{padding:4mm}`. Düzeltme: `.vp-g{display:grid;place-items:center;background:var(--kum-1)}`; görsel kare ve ortalı; **temiz / temiz olmayan ayrımı kalkar**, her panel aynı kum zeminli kutuyu kullanır (yüzen kesik görsel yok; kutu sayfaya oturur).
- Kutu: genişlik 65, yükseklik `g`: tam panel `g = 65` (kare); orta `g = clamp(H − 26, 40, 65)`; yalın `g = min(H − 2, 65)`. Görsel karesi kutuda iki eksende ortalı.
- Künye: kutunun altında 3 mm; A'daki panel tipografisi; sıra: kod · ad · ölçü · ambalaj · barkod. **"Mağazada gör" bağlantısı ve ek açı küçük görselleri kalkar** (görsel ve ad zaten bağlantı). Tam künye 34 mm, orta 20 mm (`VURGU_KUNYE_TAM 34`, `VURGU_KUNYE_ORTA 20`).
- Kademeler: `H < 45` boş (v2'de 30; 3 satırlık devam bölgesine panel konmaz) · 45–70 yalın · 70–104 orta · ≥ 104 tam. **Çift panel kalkar**: `H ≥ 180` bölgede altta yalnız türün kullanılmamış atmosfer fotoğrafı varsa 65 × `clamp(h2, 60, 96)` fotoğraf; yoksa boş. İkinci ürün paneli yok.
- **Sayfa başına en çok 2 panel** (fotoğraf yuvası dahil); üçüncü bölge boş kalır. Öncelik: yüksek bölge.
- Satır işareti: öne çıkan satır `--b-ton1` zemin (B, C); başka işaret yok.
- Seçim kuralları (v2 C.2) aynı; `R.bant_kul` da elenir.

---

## G. Kapak: sarı zemin, büyük eğik A (varsayılan)

`TEMALAR["atmosfer"]["bayrak"]["kapak"] = "sade"`, `tasarim.json > atmosfer > kapak = "sade"`. `cerceve`, `raf`, `atmosfer` kapakları "Önceki seçenekler"e iner; `kapak_gorseli` anahtarı kapakta artık okunmaz (A–B açılışı o fotoğrafı geri alır).

Referans: `scratchpad/secki/kapak-sade-kapak.png` (bugünkü `sade` kapağı). Aynen bu; ölçüler (210 × 297 mm, sayfa üst / sol köşesinden):

| Bileşen | Konum | Biçim |
|---|---|---|
| Zemin | tam sayfa | `#FEC61F` |
| Logo (`logo-yatay.png`, siyah) | sol 16, üst 16 | yükseklik 13,5 mm (`lg--cover`) |
| İletişim bloğu (`ilt--cv ilt--sag`) | sağ 16, üst 16, sağa hizalı | dört öğe: Adres, Telefon · WhatsApp, E-posta, Web; etiket 2,0 mm 500 büyük harf .12em `#3d3a2c`; değer Instrument Sans 600 2,9 mm `#16181D`; öğeler arası 3 mm |
| Başlık "Ürün / Kataloğu / 2027" | sol 16, üst ≈ 62 (logo altından 34 mm) | Poppins **700**, 22 mm, satır aralığı .93, −0,04em, `#16181D`; üç satır |
| Slogan | başlığın 8 mm altı | Instrument Sans 500, 4,8 mm |
| Sayılar "90 ürün türü · 30 marka · 1.326 ürün" | sloganın 2,2 mm altı | Poppins 600, 3,6 mm, tabular (veriden) |
| Eğik A (`a_mark`, `A_PATH`) | sol 48, üst 95; yükseklik 215, genişlik 237,3 | dolgu `#16181D`; sağdan ve alttan sayfa dışına taşar (kırpılır) |
| Bant listesi | sol 16, alt 16, genişlik 70 | başlık "Ürün türleri, harf bantlarında" 2,0 mm 600 büyük harf `#3d3a2c`; 8 satır: 13 mm kutu + "14 ürün türü" (3,0 mm, 500); satır arası 1,6 mm |
| Bant kutuları | | zemin `--b-koyu`, yazı `--b-koyu-yazi` (sarı aile: siyah kutu, sarı harf; petrol; kiremit; nötr `#4A4F59`); Poppins 700 3,0 mm |

Kontroller: ürün fotoğrafı yok; alt sarı şerit yok (zemin zaten sarı); A hiçbir yazının üstünden geçmez (bant listesinin sağ kenarı ile A arasında en az 6 mm, başlığın "Kataloğu" satırı ile A arasında en az 8 mm); iletişim değerleri `iletisim.json`'dan. Kapak, 700 ağırlığın ve dolu sarının katalogdaki tek büyük kullanımıdır; içerinin sakinliği bunu taşır.

---

## H. Sadeleştirme listesi (öncelik sırasıyla)

1. **Aile başı incelir.** Üst çizgi yok (B). Marka etiketi (`.br`) aile başında, devam başında ve tek ürün satırında **hiç** yazılmaz (marka üst şeritte, marka başlığında ve çoğu aile adında zaten var). Özellik satırında değeri aile adında geçen öğe atılır ("DaVinci Gourmet şurupları, 750 ml" + "Hacim 750 ml" → özellik satırı boş). Açıklama dar ailede 1, geniş ailede 2 satır. Ölçüler: `HEAD_FULL_H 20.5 → 17.0`, `HEAD_COMPACT_H 12 → 10.0`, `HEAD_CONT_H 8 → 7.0`. Açıklaması ve özelliği kalmayan `full` aile `compact` olur.
2. **QR azalır.** Aile QR'ı yalnız **6+ satırlı** ailelerde; 10 × 10 mm, altında etiket yok (`.mg` yalnız görüntüleyicide `aria-label`). Daha küçük ailelerde ve tek ürün satırında QR yok. Tür bandının (B ve F) en sağında, ürün karelerinin sağında 2 mm arayla, 12 × 12 mm beyaz zeminli tür QR'ı (`search_url(tür adı)`), altında 1,7 mm "Mağazada gör": sayfadaki tek etiketli QR. QR ürün karesi sayılmaz (3–5 kare ayrıca durur); D.1 kare sayısı formülünde kullanılabilir genişlikten 16 mm düşülür. Kompakt bantta (C) QR yok. Bayrak: `qr_esik 6`; sahibi isterse 1'e çekilir.
3. **Satır sonu okları kalkar** (`td.go`). Satırın ad hücresi bağlantı olarak kalır; görüntüleyicide `@media screen{.lt tr:hover td.nm{text-decoration:underline}}`. "Nasıl okunur"da 4. madde çıkar.
4. **Tür başlığı yinelemeleri:** fotoğraf üstü etiket, büyük "N ürün", ayrı "N kalem · markalar" satırı → tek künye satırı (D.1). Marka başlığında "Bar Sos · 8 ürün" → "8 ürün".
5. **Vurgu paneli:** "Mağazada gör", ek açılar, çift panel kalkar; sayfada en çok 2 (F.1).
6. **Kenar görseli kalkar** (`bayrak.kenar = None`): sayfa sonunda verisiz yüzen ürün yok; boşluk beyaz kalır.
7. **Üst şerit:** gri çubuk kalkar; `RUNHEAD_H` değişmez (hiza bozulmasın).
8. **Alt bilgi:** tek satır iletişim m3, web adresi 500 m2 (600 değil); logo 4,2 mm kalır; şerit rengi C.3.
9. **"devam":** "Aile adı (devam)" tek öğe, m3; marka yok; alt grup "(devam)" aynı stil.
10. **Yinelenen alt satır ve tek değerli sütun** (v2 F.1–F.2) kuralları korunur; ek: alt satır ürün adının Türkçe karşılığıyla birebir aynıysa yazılmaz.
11. **İçindekiler / nasıl okunur:** çizgiler B'ye, etiketler C'ye uyar; örnek blok yeni satır ve paneli gösterir, numaralı açıklama 6 → 4 madde (stok kodu, ürün, ölçü ve ambalaj, öne çıkan ürün + tür QR'ı).
12. `scripts/web_uret.py` liste görünümü: her satır görselle başlar, ok sütunu yok, aynı metin renkleri.

---

## I. Kabul kontrol listesi

Mühendis `?tema=atmosfer` ile üretir; sayfa numaraları kayacağı için sayfalar aile adıyla bulunur. Her madde için ekran görüntüsü (1240 × 1754) ve geçti / kaldı.

1. **Kapak:** sarı zemin, eğik A, logo, sağ üstte iletişim, başlık, slogan, sayılar, 8 bant kutusu üç aile renginde; fotoğraf yok; A hiçbir yazıya değmiyor.
2. **Bar Sos (v2 s. 7–8):** tür bandı biçim B, `#FFF4D1` zemin, 3–5 beyaz karede şişeler ortalı; "DaVinci Gourmet" Poppins 500, önünde sarı kare; aile adı ondan küçük; sayfada siyah çizgi yok; s. 8 karşılığında en çok 2 panel, en çok 1–2 QR, ok yok.
3. **Kadeh › Rubikap kadehleri (v2 s. 46):** biçim F (44 mm fotoğraf + 26 mm bant, fotoğrafta etiket yok); **20 satırın 20'sinde** 6 mm görsel; alt grup etiketleri 2,6 mm, altlarında siyah çizgi yok; "RUBİKAP" etiketi yok.
4. **Polikarbonat Bardak › Rubikap polikarbonat bardakları, devam sayfası (sahibin 2. görüntüsü):** her satır görselle başlıyor; başlık "… (devam)" gri ve ince.
5. **Çay Kazanı › Anka çay kazanları + Bakır Pro Compact (v2 s. 25):** birleşik hücre yok, her satırda görsel; föyde görsel kutusu kum zeminli, çerçevesiz, görsel ortalı; ana değerler arasında dikey çizgi yok; "Teknik özellikler" tablosunun 5 satırında görsel var.
6. **Karton Bardak › Baskılı karton bardak (matris, v2 s. 59):** her matris satırında 6 mm görsel; kareler `--b-ana`; tek ürün satırında (COOK ahşap karıştırıcı) QR ve marka etiketi yok.
7. **Baharat › Baskılı baharatlar ve tuz (iki sütunlu liste, v2 s. 7):** iki sütunun her satırında görsel; rowspan yok.
8. **Kahve (v2 s. 48):** Türk Kahve Seti paneli: 65 × 65 mm kum kutu, görsel tam ortada (sol / sağ ve üst / alt boşluklar ±0,5 mm eşit; DOM'dan ölç), ek açı yok, "Mağazada gör" yok; öne çıkan satır açık zeminli; sayfada en çok 2 panel.
9. **Kaphi Türk kahvesi paneli (sahibin 1. görüntüsü):** görsel kutuda yatay ve dikey ortalı.
10. **Şurup › DaVinci Gourmet şurupları, 750 ml (v2 s. 121–122):** "Hacim 750 ml" özellik satırı yok; her sayfada tek ürün paneli (+ varsa fotoğraf yuvası); tür adı 7 mm, "258 ürün" künye satırında 2,5 mm.
11. **Torba (v2 s. 141):** üç COOK ailesinde "COOK" etiketi yok; 6 satırdan küçük ailelerde QR yok; aileler arası 8 mm boşluk, çizgi yok.
12. **Baz (v2 s. 15):** FO Madame Sorrel tek ürün satırı QR'sız; iki panel kum kutuda, ortalı.
13. **Renk:** A–B (sarı), C–J (petrol), K (kiremit) bantlarından birer içerik sayfası ve birer açılış: tür bandı, marka karesi, alt şerit ve sayfa numarası kutusu bandın ailesinde; alt şerit artık `#FEC61F` değil; açılış paneli `#74777C` değil.
14. **Tipografi denetimi (betikle):** içerik sayfalarında hesaplanan `font-weight ≥ 700` yalnız `.fb-n` (sayfa numarası); `color` değerleri yalnız m1–m4, `--b-koyu`, `--b-koyu-yazi`, beyaz; `rgb(17,17,17)` metin yok.
15. **Çizgi denetimi (betikle):** B'nin sonundaki kural; `rowspan` özniteliği atmosfer çıktısında hiç yok; `td.go` yok; `object-position` yalnız `50% 50%` (atmosfer fotoğrafları hariç).
16. **Görsel denetimi (betikle):** her `.lt tbody tr` (alt grup satırı dışında) ilk hücresinde bir `img` ya da yer tutucu taşıyor; yer tutucu sayısı raporda.
17. **Sayfalama:** her ACTIVE ürün tam bir kez; aynı veriyle iki üretim bayt bayt aynı; taşma denetimi sıfır; toplam sayfa ≤ 163 (v2: 154), rakam ve tür başlığı biçim dağılımı (F / B / C), panel kademesi dağılımı, QR sayısı (v2'ye göre) raporlanır.
18. **Yasaklar:** yuvarlak köşe / hap / gölge / degrade yok; ok karakteri yok; her içerik sayfasında iletişim satırı ve logo; `scripts/test_ureticiler.py` geçiyor.
19. **Not:** `?tek=1#s3` (A–B açılışı) başsız Chrome görüntüsünde üst fotoğraf alanı boş geldi; tembel yükleme mi, eksik fotoğraf mı kontrol et ve raporla.
20. **Canlı:** varsayılan açılışta sarı kapak ve v3 içerik; `site/tasarimlar.html` en üstte v3, altında v2 karşılaştırma için.

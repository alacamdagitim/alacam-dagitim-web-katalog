# Alaçam Kataloğu — tasarım kritiği ve v4 brifi

Hazırlayan: baş tasarımcı / planlayıcı incelemesi, 3 Aralık 2026.
Kapsam: v3 öneri sayfası (kapak, bölüm açılışı, A/B/C şablonları), veri seti ve sitenin kendisi.

## 1. Siteden öğrendiklerimiz (tasarımın dayanağı)

- **Logo:** Sitenin üst kısmında görünen logo `marka/logo-yatay.png` (eğik "A" işareti + ALAÇAM + "DAĞITIM TOPTAN HORECA"). v3'te kullanılan dosya işaretsiz, gizli bir alternatifti; yanlış.
- **Renk:** Siyah, beyaz, logo altyazısındaki arduvaz grisi ve duyuru şeridindeki sarı `#FEC61F`. Sitede başka marka rengi yok.
- **Yazı:** Başlık ve menüde **Poppins 600**, gövdede **Instrument Sans**.
- **Slogan:** "Tüm ihtiyaçlarınız, tek adres."
- **İletişim:** Telefon ve WhatsApp +90 530 148 00 40.
- **Menü:** 7 ana grup, üç seviye (`veri/kaynak/site_menu.txt`):
  1. Gıda Ürünleri  2. Kullan At Grubu  3. Bardak & Kapaklar  4. Ekipman & Makineler
  5. Sarf Malzemeleri  6. Ambalaj, Kağıt Çanta & Torbalar  7. Baskılı Ürünler

## 2. Veriden öğrendiklerimiz

- 1.325 ürün, 2.450 satır. **1.049 ürün tek satırlı** (%79). Uline'daki "bir ürün, çok ölçü" kalıbı yalnızca 276 üründe var.
- Ürünlerin **%56'sı gıda** (şurup 258, pastacılık 101, püre 75, çay 72…). Kataloğun asıl işi çeşit ürünlerini dizmek.
- Sonuç: kataloğun birimi Shopify ürünü değil, **aile**dir. "Monin Vanilya Şurubu, 700 ML" tek başına bir blok olamaz; "Monin şurupları, 700 ml" ailesinin bir satırıdır.
- Çok satırlı 276 ürünün 98'inde bütün satırlar aynı görseli taşıyor.
- 285 ürün menüdeki hiçbir koleksiyona bağlı değil (kapak 43, bar sos 38, çay kazanı 23…). 109 ürün birden fazla ana grupta görünüyor.

## 3. v3 kritiği

| # | Sorun | Neden sorun |
|---|---|---|
| 1 | Bölümler uydurma (8 renkli bölüm) | Site 7 gruplu; katalog ile site aynı haritayı kullanmalı. |
| 2 | Ana şablon yanlış seçilmiş | A (çok ölçülü liste) ana şablon sayıldı; oysa kataloğun çoğu tek satırlı çeşit ürünü. |
| 3 | Yoğunluk düşük | Sayfada 18 satır. Hedef listede 30–36, vitrinde 24. Sayfaların alt üçte biri boş. |
| 4 | Satır görseli gürültü yapıyor | Aynı kapak resmi 9 kez tekrar ediyor; gri kare içinde beyaz bardak görünmüyor. |
| 5 | Kutu/etiket estetiği | Renkli zemin kutusu, hap etiketler, mono kod kutucukları, her satırda sarı kare: şablon hissi veriyor. Köşeyi düzleştirmek kutuyu çözmüyor. |
| 6 | Sarı her yerde | Vurgu rengi her satırda kullanılınca vurgu olmaktan çıkıyor. Basılı sayfada ok düğmesinin anlamı da yok. |
| 7 | Örnek değerler bozuk görünüyor | Gri italik sütunlar sayfayı yarım gösteriyor. |
| 8 | Sütunlar dağınık | Tablo genişliği serbest; başlıklar ve sayılar hizasız. |
| 9 | Yazı markayla ilgisiz | Bricolage + Manrope + JetBrains Mono; sitede hiçbiri yok. |
| 10 | Kapak ve açılış zayıf | Küçük, düşük çözünürlüklü ürün kareleri; açılış sayfasının yarısı boş. |
| 11 | Teknik föy dağınık | QR ve etiketler boşlukta yüzüyor. |
| 12 | Eksik sayfalar | İçindekiler, "nasıl okunur", sipariş/iletişim sayfası ve arka kapak hiç tasarlanmadı. |
| 13 | Web sürümü yok | İstenen üç kullanımdan ikisi (link, siteye gömme) hiç gösterilmedi. |
| 14 | Renk sistemi | 8 pastel ton markada yok; siyah-sarı-beyaz daha güçlü ve sahiplenilebilir. |

## 4. v4 tasarım yönü

**Fikir:** Logodaki eğik "A". Kapakta ve bölüm açılışlarında o eğim kullanılır; iç sayfalar tamamen düz, sakin ve yoğun bir ızgaradır. Kutu yok; çizgi, hiza ve boşluk var.

### Sistem
- **Renk:** mürekkep `#111`, beyaz, sarı `#FEC61F`, arduvaz (logodan örneklenecek, yaklaşık `#6B7280`), iki nötr gri (ince çizgi `#E2E2DE`, zemin `#F4F4F1`). Bölüm rengi yok.
- **Sarı yalnızca:** kapak ve açılış zemini, kenar sekmesindeki bölüm numarası, QR altındaki "Mağazada gör" işareti, rozetler.
- **Yazı:** başlıklar Poppins 600/700 (harf aralığı −0,02em); metin ve tablolar Instrument Sans (tablolarda `font-stretch: 87%`, tabular rakam). Mono yazı yok.
- **Köşe:** her yerde 0. Gölge yok (kâğıdın kendi gölgesi hariç).
- **Bölüm ayrımı:** renk yerine kenar sekmesinin konumu. 7 bölüm için 7 basamak; sekme siyah, numara sarı.

### İç sayfa iskeleti (A4 dikey)
- Kenar boşlukları: üst 10 mm, alt 12 mm, iç 12 mm, dış 15 mm (sekme payı).
- Üst şerit: solda logo (yükseklik 7 mm), ortada `Bölüm › alt grup`, sağda siyah kutuda sayfa numarası. Altında 0,6 mm siyah çizgi.
- Alt şerit: `alacamdagitim.com · +90 530 148 00 40 · Güncel fiyat ve stok mağazada`.

### Aile bloğu (bütün şablonlarda ortak başlık)
- Üstte 0,6 mm siyah çizgi. Altında tek satır: aile adı (Poppins 700, ~4,4 mm) solda, marka adı küçük büyük harfle sağda.
- Altında: 1–3 ayırt edici görsel (22 mm, beyaz zemin, kutusuz), tek cümle açıklama ve **özellik satırı** (`Malzeme PE kaplı karton | Renk Beyaz, kraft | Uyumlu kapak Ø80, Ø90`; etiket gri, değer koyu, aralarında ince dikey çizgi). Sağda 13 mm QR ve altında "Mağazada gör" (sarı alt çizgi).
- Renkli zemin kutusu ve hap etiket yok.

### A · Liste (çok ölçülü ürünler)
- Sabit sütun genişlikleri (`table-layout: fixed` + `colgroup`). Başlık 1,7 mm büyük harf arduvaz, altında 0,3 mm siyah çizgi. Satır 5,2 mm; küçük görselli satır 8 mm. İnce çizgi `#E2E2DE`, zebra yok.
- Stok kodu koyu ve düz yazı. Paket içi ve koli içi ayrı sayısal sütun. Satır sonunda küçük arduvaz `↗`; PDF'te bütün satır bağlantı.
- **Görsel kuralı:** ardışık satırlar aynı görseli taşıyorsa görsel bir kez gösterilir (birleşik hücre). Bütün satırlar aynıysa görsel sütunu hiç açılmaz, görsel aile başlığında kalır.
- Hedef: sayfada 30–36 satır, 3–4 aile.

### B · Vitrin (çeşit ürünleri; kataloğun ana şablonu)
- İki sütunlu satır ızgarası: her hücrede 15 mm görsel, ad (koyu), Türkçe alt satır, tek satır künye (`IT0876 · 700 ml · koli 6 · 3052910056469`).
- Sayfada 2 × 12 = 24 ürün. Hücreler ince çizgiyle ayrılır.

### C · Teknik föy (ekipman)
- Üstte görsel (70 mm) + ad + tek paragraf + **üç ana değer** (büyük Poppins rakam, kutusuz, ince çizgiyle ayrılmış) + iki sütun özellik listesi + QR.
- Altında "Teknik özellikler" ve "Ambalaj ve lojistik" tabloları, liste tablosuyla aynı stilde.
- Sayfa dolu olmalı: iki ürün, ikisi de iki tablolu.

### Kapak
- Sarı zemin. Sağ alttan taşan dev siyah "A" işareti (vektör olarak yeniden çizilecek). Sol üstte logo (60 mm). "Ürün Kataloğu 2027" Poppins 700. Slogan. Altta 7 bölümün numaralı listesi, site ve telefon. Ürün karesi yok.

### İçindekiler + nasıl okunur
- 7 bölüm, numara, alt gruplar ve sayfa aralıkları. Sayfanın alt üçte birinde "Bu katalog nasıl okunur": örnek bir satır üzerinde sütunların açıklaması, QR ve `↗` kullanımı.

### Bölüm açılışı
- Siyah sayfa. Sarı dev numara, beyaz başlık, eğik kesimle ayrılan beyaz alt bantta 4–5 ürün görseli. İki sütun alt grup listesi sayfa numaralarıyla. `192 ürün · 441 kalem`.

### Sipariş sayfası / arka kapak
- "Nasıl sipariş verilir": 1) QR'ı okut ya da satıra tıkla 2) mağazada sepete ekle ya da WhatsApp'tan yaz 3) teslimat. Telefon, WhatsApp QR'ı, site. Baskılı ürünler için "teklif al" notu.

### Web sürümü (telefon görünümü)
- Aynı veriden akan sayfa: üstte arama, bölüm listesi, vitrin hücreleri tek sütun, sabit "PDF indir". 390 px genişlikte tek bir örnek ekran.

## 5. Örnek sayfalarda kullanılacak gerçek veri (`veri/katalog.json`)

- **A:** Bardak & Kapaklar › Karton Bardaklar. Aileler: tek duvarlı (beyaz 4/7/9/12/14/16 oz, kraft 4/8/14 oz), çift duvarlı (kraft DW 4/8/14, beyaz DW 8/14, siyah DW 8/14, kraft ripple 8/14), Rubikap polikarbonat tabak kapağı (9 satır, teknik tablosu gerçek), Rubikap Ekon kumlu bardak (3 satır).
- **B:** Gıda Ürünleri › Şurup, Sos & Püreler › Şuruplar. Monin 700 ml şuruplar, 24 ürün; stok kodu, barkod, koli içi gerçek.
- **C:** Ekipman & Makineler › Çay kazanları. `eko-bakir-cay-kazani-pleytli` ve `bakir-pro-plus-hibrit-smart-cay-makinesi`; teknik tablolar gerçek.
- Sitede olmayan koli ebatı / ağırlık değerleri normal yazıyla doldurulur; sayfa altına tek not: "Örnek sayfa: koli ebatı ve ağırlık değerleri temsilidir."
- Kod uydurulmaz. Stok kodu olmayan satırda `—` gösterilir.

## 6. Yol haritası

1. **Tasarım sistemi (şimdi):** v4 öneri sayfası, onay.
2. **Veri yapısı:** bölüm eşleme + aile kurucu (`veri/katalog_yapi.json`), kutu ölçülerinin eklenmesi.
3. **Katalog üretici:** aynı veriden A4 sayfalar (PDF) ve web sürümü; içindekiler, dizinler, sayfa numaraları otomatik.
4. **Yayın:** web linki, sitede "Katalog" sayfası, PDF indirme.
5. **Bakım:** ürün değişince tek komutla yeniden üretim.

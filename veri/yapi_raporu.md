# Katalog yapısı raporu

`scripts/yapi_kur.py` tarafından üretildi. Kaynak: `veri/yedek/urunler.json` (canlı Shopify verisinin kopyası). Yerleşimi yalnız Shopify belirler: bölüm = ürün türü (productType), grup = marka (vendor). Aile kuralları (`veri/kaynak/aile_kurallari.json`) yalnız bir tür + marka içinde satırların nasıl gruplandığını belirler.

## 1. Toplamlar

- Yerleşen ürün: **1326**, dışlanan: **0**, satır: **2453**, aile: **308** (90 tür, 30 marka, 8 bant, 148 tür × marka grubu)
- Şablon: liste 170, teknik 23, vitrin 115 (teknik = güç/kapasite/sigorta/gaz/su girişi ya da ebat + ağırlık satırı olan tablo; vitrin = ayrı görselli tek varyantlı kardeşler; diğerleri liste)
- Aile türü: coklu_satir 126, kaplama_birlesik 7, kardes 112, karma 1, marka_koleksiyonu 26, tekil 36 (kardes = tek satırlı kardeşlerden, coklu_satir = çok satırlı ürünün kendisi, karma = artan tekler, tekil = tek kalan ürün, marka_koleksiyonu = aynı markanın küçük ailelerinin alt gruplu birleşimi, kaplama_birlesik = yalnız kaplama/malzemesi farklı, teknik tablosu aynı ürünler)

**Satır temsili:** Bir ailenin satırları = `satirlar` + `alt_gruplar[].satirlar`. Alt grubu olan ailede `satirlar` boştur.

**Dışlanan ürün yok.** Kontrol: ürün girdi 1326 = yerleşen 1326 (tek ailede 1326); satır girdi 2453 = çıktı 2453 (satırı olmadığı için eklenen 0) → tamam

**Uyarılar (0):** yok

## 2. Harf bantları

| No | Bant | Harfler | Renk | Tür | Ürün | Satır | Pay |
|---|---|---|---|---:|---:|---:|---:|
| 1 | A–B | AB | `#2F5BD3` | 14 | 172 | 354 | %14.4 |
| 2 | C–J | CÇDEFGĞHIİJ | `#7357C9` | 14 | 102 | 347 | %14.1 |
| 3 | K | K | `#E0782F` | 19 | 192 | 387 | %15.8 |
| 4 | L–P | LMNOÖP | `#2E8B57` | 15 | 288 | 488 | %19.9 |
| 5 | R–S | RS | `#1597A8` | 13 | 149 | 237 | %9.7 |
| 6 | Ş | Ş | `#C2334D` | 3 | 272 | 277 | %11.3 |
| 7 | T–Z | TUÜVYZ | `#D0368A` | 12 | 135 | 274 | %11.2 |
| 8 | Türü girilmemiş | — | `#3F4A59` | 1 | 16 | 89 | %3.6 |

## 3. Türler (bölümler)

| Bölüm no | Tür | Bant | Markalar | Ürün | Satır | Aile | Tahmini sayfa |
|---|---|---|---|---:|---:|---:|---:|
| `aluminyum-folyo` | Alüminyum Folyo | A–B | COOK, Supercut | 5 | 13 | 4 | 2 |
| `artizan-bitki-cayi` | Artizan Bitki Çayı | A–B | Nice Match | 1 | 80 | 1 | 3 |
| `baharat` | Baharat | A–B | Alaçam Dağıtım | 1 | 36 | 1 | 2 |
| `bar-sos` | Bar Sos | A–B | DaVinci Gourmet, FO, Monin, Unicomix | 38 | 38 | 6 | 2 |
| `bar-standi` | Bar Standı | A–B | Decorelax | 14 | 15 | 2 | 2 |
| `bardak-standi` | Bardak Standı | A–B | Decorelax | 29 | 35 | 1 | 2 |
| `bardak-tasiyici` | Bardak Taşıyıcı | A–B | Alaçam Dağıtım | 4 | 4 | 1 | 1 |
| `bardak-tutacagi` | Bardak Tutacağı | A–B | Alaçam Dağıtım | 4 | 4 | 2 | 1 |
| `baz` | Baz | A–B | FO, Unicomix | 38 | 38 | 4 | 3 |
| `bicak` | Bıçak | A–B | COOK, Rubikap | 3 | 4 | 3 | 1 |
| `bitki-cayi` | Bitki Çayı | A–B | Doğuş, Guri | 27 | 59 | 6 | 3 |
| `bulasik-makinesi` | Bulaşık Makinesi | A–B | Alaçam Dağıtım | 1 | 1 | 1 | 1 |
| `buz-kovasi` | Buz Kovası | A–B | Rubikap | 4 | 21 | 2 | 1 |
| `buzdolabi-poseti` | Buzdolabı Poşeti | A–B | COOK | 3 | 6 | 2 | 2 |
| `catal` | Çatal | C–J | COOK, Rubikap | 3 | 4 | 3 | 1 |
| `cay-kazani` | Çay Kazanı | C–J | Anka | 23 | 93 | 10 | 5 |
| `cay-sunum` | Çay Sunum | C–J | Anka | 1 | 2 | 1 | 1 |
| `cubuk` | Çubuk | C–J | Alaçam Dağıtım, COOK | 3 | 3 | 2 | 2 |
| `damlalik` | Damlalık | C–J | Anka | 1 | 2 | 1 | 1 |
| `davlumbaz` | Davlumbaz | C–J | Anka | 3 | 15 | 1 | 1 |
| `dekor-sos` | Dekor Sos | C–J | FO, Unicomix | 15 | 15 | 2 | 1 |
| `demlik` | Demlik | C–J | Anka | 2 | 5 | 2 | 1 |
| `diger-urunler` | Diğer Ürünler | C–J | Rubikap | 7 | 9 | 3 | 2 |
| `doypack` | Doypack | C–J | Eska Ambalaj | 14 | 85 | 14 | 3 |
| `fincan` | Fincan | C–J | Rubikap | 3 | 5 | 1 | 1 |
| `flat-bottom` | Flat Bottom | C–J | Eska Ambalaj | 17 | 54 | 3 | 2 |
| `islak-mendil` | Islak Mendil | C–J | Alaçam Dağıtım | 1 | 6 | 1 | 1 |
| `izgara` | Izgara | C–J | Anka | 9 | 49 | 7 | 5 |
| `kadeh` | Kadeh | K | Rubikap | 11 | 20 | 1 | 1 |
| `kagit-helva` | Kağıt Helva | K | Şirinkos | 1 | 1 | 1 | 1 |
| `kahve` | Kahve | K | Kurukahveci Mehmet Efendi, The Coffe Warehouse | 25 | 120 | 10 | 5 |
| `kahve-filtresi` | Kahve Filtresi | K | COOK | 1 | 2 | 1 | 1 |
| `kahve-tezgahi` | Kahve Tezgahı | K | Anka | 1 | 4 | 1 | 1 |
| `kapak` | Kapak | K | Alaçam Dağıtım, Rubikap | 70 | 90 | 11 | 5 |
| `karistirici` | Karıştırıcı | K | Ardin, COOK | 4 | 4 | 2 | 2 |
| `karton-bardak` | Karton Bardak | K | Alaçam Dağıtım, COOK | 28 | 54 | 10 | 2 |
| `kase` | Kase | K | COOK, Rubikap | 8 | 15 | 2 | 1 |
| `kasik` | Kaşık | K | Alaçam Dağıtım, COOK, Rubikap | 7 | 14 | 4 | 1 |
| `kek-kapsulu` | Kek Kapsülü | K | COOK | 2 | 2 | 1 | 1 |
| `kisisel-bakim-urunu` | Kişisel Bakım Ürünü | K | Alaçam Dağıtım | 1 | 1 | 1 | 1 |
| `kokteyl-bardagi` | Kokteyl Bardağı | K | Rubikap | 21 | 42 | 2 | 3 |
| `kolluk` | Kolluk | K | Alaçam Dağıtım | 1 | 1 | 1 | 1 |
| `kornet` | Kornet | K | Toka | 3 | 3 | 1 | 1 |
| `kristal-bardak` | Kristal Bardak | K | Alaçam Dağıtım, COOK, Rubikap | 3 | 4 | 3 | 1 |
| `kupa` | Kupa | K | Rubikap | 2 | 5 | 2 | 1 |
| `kulah` | Külah | K | Toka | 1 | 1 | 1 | 1 |
| `kurdan` | Kürdan | K | Alaçam Dağıtım, COOK | 2 | 4 | 2 | 1 |
| `matcha-cayi` | Matcha Çayı | L–P | Nice Match | 1 | 3 | 1 | 1 |
| `milkshake` | Milkshake | L–P | DaVinci Gourmet, FO, Monin, Unicomix | 33 | 33 | 8 | 3 |
| `opp-torba` | OPP Torba | L–P | Eska Ambalaj | 2 | 16 | 2 | 1 |
| `paketleme-ekipmani` | Paketleme Ekipmanı | L–P | COOK | 1 | 1 | 1 | 1 |
| `parti-bardagi` | Parti Bardağı | L–P | Alaçam Dağıtım | 1 | 1 | 1 | 1 |
| `pastacilik` | Pastacılık | L–P | FO | 101 | 101 | 10 | 5 |
| `pet-bardak` | PET Bardak | L–P | Alaçam Dağıtım | 11 | 11 | 4 | 1 |
| `pet-sise` | PET Şişe | L–P | Alaçam Dağıtım, Rubikap | 8 | 13 | 4 | 2 |
| `pipet` | Pipet | L–P | Alaçam Dağıtım, Ardin, COOK, Wastepresso | 9 | 107 | 9 | 4 |
| `pisirme-kagidi` | Pişirme Kağıdı | L–P | Alaçam Dağıtım, COOK | 11 | 15 | 4 | 2 |
| `plastik-bardak` | Plastik Bardak | L–P | Alaçam Dağıtım, Rubikap | 7 | 13 | 3 | 2 |
| `polikarbonat-bardak` | Polikarbonat Bardak | L–P | Rubikap | 23 | 94 | 8 | 4 |
| `pompa` | Pompa | L–P | DaVinci Gourmet, FO | 4 | 4 | 2 | 2 |
| `pres` | Pres | L–P | Alaçam Dağıtım | 1 | 1 | 1 | 1 |
| `pure` | Püre | L–P | DaVinci Gourmet, FO, Maestro del Gelato, Monin, Unicomix | 75 | 75 | 5 | 4 |
| `sabun` | Sabun | R–S | Alaçam Dağıtım | 2 | 2 | 1 | 1 |
| `sabun-dispanseri` | Sabun Dispanseri | R–S | Alaçam Dağıtım | 8 | 8 | 2 | 1 |
| `salep` | Salep | R–S | FO, Unicomix | 2 | 2 | 2 | 1 |
| `salep-makinesi` | Salep Makinesi | R–S | Anka | 1 | 3 | 1 | 1 |
| `semaver` | Semaver | R–S | Anka | 6 | 15 | 1 | 1 |
| `shot-bardagi` | Shot Bardağı | R–S | Rubikap | 6 | 12 | 1 | 1 |
| `sicak-cikolata` | Sıcak Çikolata | R–S | DaVinci Gourmet, FO, Monbana, Unicomix | 7 | 7 | 4 | 2 |
| `siyah-cay` | Siyah Çay | R–S | Ayder Timya, Başarslan Vera, Ceyhan Çay, Çay City, Doğuş, Guri, Kaptan Çay, Süzer Çay, Ünver Çay | 72 | 131 | 18 | 5 |
| `slush-buzlas` | Slush (Buzlaş) | R–S | Unicomix | 8 | 8 | 1 | 1 |
| `sos` | Sos | R–S | Alaçam Dağıtım, FO | 3 | 11 | 2 | 2 |
| `sos-standi` | Sos Standı | R–S | Alaçam Dağıtım, DaVinci Gourmet | 3 | 3 | 2 | 2 |
| `strec-film` | Streç Film | R–S | Alaçam Dağıtım, COOK | 30 | 32 | 5 | 3 |
| `surahi` | Sürahi | R–S | Rubikap | 1 | 3 | 1 | 1 |
| `seker` | Şeker | Ş | Alaçam Dağıtım, Doğuş | 6 | 11 | 5 | 2 |
| `surup` | Şurup | Ş | DaVinci Gourmet, FO, Monin, Unicomix | 258 | 258 | 10 | 11 |
| `surup-standi` | Şurup Standı | Ş | Decorelax | 8 | 8 | 1 | 1 |
| `tabak` | Tabak | T–Z | COOK, Rubikap | 12 | 92 | 10 | 4 |
| `tabak-kornet` | Tabak Kornet | T–Z | Toka | 1 | 1 | 1 | 1 |
| `tatli-kasesi` | Tatlı Kasesi | T–Z | Rubikap | 2 | 8 | 2 | 1 |
| `temizlik-arabasi` | Temizlik Arabası | T–Z | Alaçam Dağıtım | 2 | 2 | 1 | 1 |
| `tepsi` | Tepsi | T–Z | Alaçam Dağıtım, Rubikap | 7 | 8 | 3 | 2 |
| `topping-sos` | Topping Sos | T–Z | FO, Unicomix | 33 | 33 | 4 | 2 |
| `torba` | Torba | T–Z | COOK | 17 | 36 | 5 | 2 |
| `toz-dondurma` | Toz Dondurma | T–Z | FO | 41 | 41 | 3 | 2 |
| `tulum` | Tulum | T–Z | Alaçam Dağıtım | 1 | 1 | 1 | 1 |
| `turk-kahvesi-makinesi` | Türk Kahvesi Makinesi | T–Z | Anka | 6 | 11 | 1 | 1 |
| `vakum-poseti` | Vakum Poşeti | T–Z | Alaçam Dağıtım | 4 | 4 | 1 | 1 |
| `yan-koruklu-torba` | Yan Körüklü Torba | T–Z | Eska Ambalaj | 9 | 37 | 2 | 2 |
| `turu-girilmemis` | Türü girilmemiş ürünler | Türü girilmemiş | Alaçam Dağıtım, GODDARD'S | 16 | 89 | 10 | 4 |

## 4. Shopify'da gözden geçirilebilecekler (katalog bunları olduğu gibi gösterir)

- Türü boş ürün: **16** — `deneme-urunu`; `dondurma-kabi`; `ekonomik-amerikan-servis-90-gr`; `ekspres-cepli-airlaid-pecete`; `fast-food-menu-kutusu-hazir-tasarimli`; `goddard-s-gumus-cilasi`; `hamburger-kutusu-hazir-tasarimli`; `i̇cten-sapli-kraft-canta`; `karton-bardak-soguk-i-cecek`; `karton-bardak-tasiyici-2li-100-adet-kopya`; `karton-bardak-tutacagi`; `kurdan-bayrak`; `masa-karti-tent-card`; `ofset-baskili-kilitli-doypack`; `paket-ketcap-dolum`; `paket-mayonez-dolum`
- Markası boş ürün: **0**
- Tek ürünlü tür: **20** — Artizan Bitki Çayı, Baharat, Bulaşık Makinesi, Çay Sunum, Damlalık, Islak Mendil, Kağıt Helva, Kahve Filtresi, Kahve Tezgahı, Kişisel Bakım Ürünü, Kolluk, Külah, Matcha Çayı, Paketleme Ekipmanı, Parti Bardağı, Pres, Salep Makinesi, Sürahi, Tabak Kornet, Tulum
- Yazımı çok yakın tür adları: **8**
  - "Artizan Bitki Çayı" ~ "Bitki Çayı" (aynı ana ad (biri ötekinin sonunda geçiyor))
  - "Bar Sos" ~ "Sos" (aynı ana ad (biri ötekinin sonunda geçiyor))
  - "Dekor Sos" ~ "Sos" (aynı ana ad (biri ötekinin sonunda geçiyor))
  - "Kase" ~ "Tatlı Kasesi" (aynı ana ad (biri ötekinin sonunda geçiyor))
  - "Kornet" ~ "Tabak Kornet" (aynı ana ad (biri ötekinin sonunda geçiyor))
  - "OPP Torba" ~ "Torba" (aynı ana ad (biri ötekinin sonunda geçiyor))
  - "Sos" ~ "Topping Sos" (aynı ana ad (biri ötekinin sonunda geçiyor))
  - "Torba" ~ "Yan Körüklü Torba" (aynı ana ad (biri ötekinin sonunda geçiyor))
- Yazımı çok yakın marka adları: **0**

## 5. Aileler

Satır sayısına göre aile dağılımı: 1 satır: 36, 2-3 satır: 85, 4-8 satır: 103, 9-20 satır: 61, 21-40 satır: 18, 41+ satır: 5

### En büyük 15 aile

| Aile | Marka | Tür | Şablon | Satır |
|---|---|---|---|---:|
| Nice Match artizan bitki çayı çeşitleri | Nice Match | Artizan Bitki Çayı | liste | 80 |
| FO şurupları, 700 ml | FO | Şurup | vitrin | 74 |
| Ekonomik dökme pipet | Alaçam Dağıtım | Pipet | liste | 64 |
| Ofset baskılı kilitli doypack | Alaçam Dağıtım | Türü girilmemiş ürünler | liste | 46 |
| COOK köpük tabak | COOK | Tabak | liste | 43 |
| Rubikap kokteyl bardakları | Rubikap | Kokteyl Bardağı | liste | 40 |
| Monin şurupları, 700 ml | Monin | Şurup | vitrin | 37 |
| Baskılı baharatlar ve tuz | Alaçam Dağıtım | Baharat | liste | 36 |
| DaVinci Gourmet şurupları, 750 ml | DaVinci Gourmet | Şurup | vitrin | 36 |
| Unicomix şurupları, 700 ml | Unicomix | Şurup | vitrin | 36 |
| Decorelax standları | Decorelax | Bardak Standı | vitrin | 35 |
| Eska yan körüklü torbaları | Eska Ambalaj | Yan Körüklü Torba | liste | 32 |
| Rubikap polikarbonat bardakları | Rubikap | Polikarbonat Bardak | liste | 31 |
| Kapaklar | Alaçam Dağıtım | Kapak | vitrin | 30 |
| Eska flat bottom torbaları — kilitsiz | Eska Ambalaj | Flat Bottom | liste | 27 |

### Karma (artan tekler) aileler: 1 aile, 2 satır

- **Diğer pastacılık ürünleri** (2): Beyaz Şeker Hamuru 1 kg; First Class Toz Krem Şanti 1 kg

## 6. Teknik tablo eşleşmesi

- `teknik` değeri olan satır: **712**
- Tablosu olduğu hâlde hiçbir sütuna eşleşmeyen satır: **0**
- Sütun başlığı ne varyantla ne stok koduyla eşleşmediği için sütun sırasıyla eşlenen satır: **0** (sütun ve satır sayısı eşit olan ürünlerde; kontrol edilmeli)
- Hiçbir satıra eşleşmeyen tablo sütunu: **0**

- Eşleme sırası: sütun başlığı = varyant adı → varyantın bir parçası → başlık varyant içinde geçiyor → aynı sayılar → sütunun sayıları varyantta sırayla geçiyor → sütun başlığı = stok kodu → tek sütun tüm satırlara.

## 7. Veri kalitesi notları

| Tür | Satır | SKU yok | Barkod yok | Koli içi yok |
|---|---:|---:|---:|---:|
| Alüminyum Folyo | 13 | 10 | 10 | 7 |
| Artizan Bitki Çayı | 80 | 80 | 80 | 80 |
| Baharat | 36 | 36 | 36 | 36 |
| Bar Sos | 38 | 19 | 10 | 34 |
| Bar Standı | 15 | 0 | 15 | 15 |
| Bardak Standı | 35 | 0 | 35 | 35 |
| Bardak Taşıyıcı | 4 | 4 | 4 | 4 |
| Bardak Tutacağı | 4 | 4 | 4 | 4 |
| Baz | 38 | 18 | 6 | 38 |
| Bıçak | 4 | 0 | 1 | 1 |
| Bitki Çayı | 59 | 26 | 35 | 59 |
| Bulaşık Makinesi | 1 | 1 | 1 | 1 |
| Buz Kovası | 21 | 0 | 21 | 10 |
| Buzdolabı Poşeti | 6 | 0 | 0 | 0 |
| Çatal | 4 | 0 | 1 | 1 |
| Çay Kazanı | 93 | 1 | 93 | 93 |
| Çay Sunum | 2 | 0 | 2 | 2 |
| Çubuk | 3 | 1 | 1 | 1 |
| Damlalık | 2 | 0 | 2 | 2 |
| Davlumbaz | 15 | 0 | 15 | 15 |
| Dekor Sos | 15 | 7 | 7 | 15 |
| Demlik | 5 | 0 | 5 | 5 |
| Diğer Ürünler | 9 | 0 | 9 | 9 |
| Doypack | 85 | 85 | 85 | 0 |
| Fincan | 5 | 0 | 5 | 5 |
| Flat Bottom | 54 | 54 | 54 | 0 |
| Islak Mendil | 6 | 6 | 6 | 6 |
| Izgara | 49 | 0 | 49 | 49 |
| Kadeh | 20 | 0 | 20 | 13 |
| Kağıt Helva | 1 | 1 | 1 | 1 |
| Kahve | 120 | 120 | 101 | 120 |
| Kahve Filtresi | 2 | 0 | 0 | 0 |
| Kahve Tezgahı | 4 | 0 | 4 | 4 |
| Kapak | 90 | 50 | 90 | 70 |
| Karıştırıcı | 4 | 3 | 3 | 3 |
| Karton Bardak | 54 | 38 | 52 | 52 |
| Kase | 15 | 0 | 14 | 8 |
| Kaşık | 14 | 1 | 11 | 11 |
| Kek Kapsülü | 2 | 0 | 0 | 0 |
| Kişisel Bakım Ürünü | 1 | 1 | 1 | 1 |
| Kokteyl Bardağı | 42 | 0 | 42 | 23 |
| Kolluk | 1 | 1 | 1 | 1 |
| Kornet | 3 | 3 | 3 | 3 |
| Kristal Bardak | 4 | 1 | 3 | 3 |
| Kupa | 5 | 0 | 5 | 1 |
| Külah | 1 | 1 | 1 | 1 |
| Kürdan | 4 | 2 | 2 | 2 |
| Matcha Çayı | 3 | 3 | 3 | 3 |
| Milkshake | 33 | 11 | 8 | 32 |
| OPP Torba | 16 | 16 | 16 | 11 |
| Paketleme Ekipmanı | 1 | 0 | 0 | 0 |
| Parti Bardağı | 1 | 1 | 1 | 1 |
| Pastacılık | 101 | 13 | 0 | 101 |
| PET Bardak | 11 | 8 | 11 | 11 |
| PET Şişe | 13 | 7 | 13 | 13 |
| Pipet | 107 | 104 | 104 | 80 |
| Pişirme Kağıdı | 15 | 5 | 5 | 5 |
| Plastik Bardak | 13 | 5 | 13 | 13 |
| Polikarbonat Bardak | 94 | 0 | 94 | 14 |
| Pompa | 4 | 4 | 2 | 4 |
| Pres | 1 | 1 | 1 | 1 |
| Püre | 75 | 41 | 23 | 63 |
| Sabun | 2 | 2 | 2 | 2 |
| Sabun Dispanseri | 8 | 8 | 8 | 8 |
| Salep | 2 | 1 | 1 | 2 |
| Salep Makinesi | 3 | 0 | 3 | 3 |
| Semaver | 15 | 0 | 15 | 15 |
| Shot Bardağı | 12 | 0 | 12 | 8 |
| Sıcak Çikolata | 7 | 4 | 4 | 5 |
| Siyah Çay | 131 | 54 | 55 | 131 |
| Slush (Buzlaş) | 8 | 8 | 8 | 8 |
| Sos | 11 | 10 | 9 | 11 |
| Sos Standı | 3 | 3 | 3 | 3 |
| Streç Film | 32 | 25 | 25 | 25 |
| Sürahi | 3 | 0 | 3 | 0 |
| Şeker | 11 | 11 | 11 | 11 |
| Şurup | 258 | 130 | 57 | 210 |
| Şurup Standı | 8 | 0 | 8 | 8 |
| Tabak | 92 | 43 | 88 | 73 |
| Tabak Kornet | 1 | 1 | 1 | 1 |
| Tatlı Kasesi | 8 | 0 | 8 | 8 |
| Temizlik Arabası | 2 | 2 | 2 | 2 |
| Tepsi | 8 | 5 | 8 | 7 |
| Topping Sos | 33 | 11 | 10 | 33 |
| Torba | 36 | 0 | 0 | 0 |
| Toz Dondurma | 41 | 8 | 0 | 41 |
| Tulum | 1 | 1 | 1 | 1 |
| Türk Kahvesi Makinesi | 11 | 0 | 11 | 11 |
| Vakum Poşeti | 4 | 4 | 4 | 4 |
| Yan Körüklü Torba | 37 | 37 | 37 | 0 |
| Türü girilmemiş ürünler | 89 | 42 | 88 | 88 |

- Aynı başlıklı birden çok ürün (2 başlık): Doğuş Siyah Çay; FO Yumurtalı Kakaolu Muffin Kek Karışımı 1 kg
- Birden çok satırda kullanılan SKU: 8 SKU. Örnekler: BSK-KRTN-8OZ (karton-bardak-sicak-i-cecek); BSOSPR03 (fo-tuzlu-karamel-aromali-profesyonel-sos-2-5-kg-pompa-hediyeli, fo-tuzlu-karamelli-premium-sos-2-5-kg-pompa-hediyeli); C.D.2.2.05.020.050.10 (dogus-avantaj-demlik-poset, dogus-avantaj-demlik-poset-cay); KAP1017 (fo-bebek-mavisi-fodekor-kaplama-dekor-ve-cicek-yapimi-icin-seker-hamuru-1-kg, fo-bebek-mavisi-pasta-kaplama-seker-hamuru-1-kg); KMMF 04-1 (fo-kakaolu-muffin-kek-karisimi-1-kg, fo-yumurtali-kakaolu-muffin-kek-karisimi-1-kg); PCE-G3 (pro-chef-cay-makinesi); ŞRF452 (fo-tiramisu-aromali-surup-700-ml, fo-tiramisu-aromali-surup-sekerli-700-ml); ŞRF461 (fo-tarcin-aromali-surup-700-ml, fo-tarcin-aromali-surup-sekerli-700-ml)
- Başlığı bozuk görünen ve yalnız katalog için onarılan ürün: 13. Örnekler: "ve Karton Dondurma Kase Kapağı Bombe, 200 CC 230 CC" → "Karton Dondurma Kase Kapağı Bombe, 200 ve 230 CC"; "ve Karton Dondurma Kase Kapağı Düz, 200 CC 230 CC" → "Karton Dondurma Kase Kapağı Düz, 200 ve 230 CC"; "COOK BAS&KES Streç Film ( 30 CM. x 30 m ) Karma Kutulu 6 Adet" → "COOK BAS&KES Streç Film (30 CM. x 30 m) Karma Kutulu 6 Adet"; "Kraft Karton Salata Kase Kapağı Sıcak 550 ve, 750 CC" → "Kraft Karton Salata Kase Kapağı Sıcak, 550 ve 750 CC"; "Kraft Karton Salata Kase Kapağı Soğuk 550 ve, 750 CC" → "Kraft Karton Salata Kase Kapağı Soğuk, 550 ve 750 CC"; "Kraft ve Beyaz Karton Salata Kase Kapağı Sıcak ve, 1000 CC 1100 CC" → "Kraft ve Beyaz Karton Salata Kase Kapağı Sıcak, 1000 ve 1100 CC"
- SEO cümlesi gibi uzun başlıklar (97): "14-16 Perfore Delikli Karton Sıcak İçecek Kapağı Beyaz, 16 OZ - 480 ML"; "14-16 Perfore Delikli Karton Sıcak İçecek Kapağı Kraft, 16 OZ - 480 ML"; "Siyah Karton Bardak Kılıfı, 14 OZ - 400 ML 16 OZ - 480 ML"; "8-9-12 Perfore Delikli Karton Sıcak İçecek Kapağı Beyaz, 12 OZ - 350 ML"; "8-9-12 Perfore Delikli Karton Sıcak İçecek Kapağı Kraft, 12 OZ - 350 ML"; "Siyah Karton Bardak Kılıfı, 8 OZ 9 OZ 12 OZ - 350 ML"; "COOK BAS&KES Streç Film ( 30 CM. x 30 m ) Karma Kutulu 6 Adet"; "COOK EDT Çöp Torbası (Fiyat Listesi)"; "COOK EKO PE Streç Film 100 mt Kayar Bıçak Hediyeli"; "COOK Hediyeli 5+3 Sütlaç Kasesi"
- Handle'ı SEO cümlesi olan ürün (16, başlıkları temiz): ör. `13-bolmeli-bardaklikli-self-servis-organizer-cay-ve-kahve-standi-ile-duzenli-alanlar`
- Markası 'Alaçam Dağıtım' olan 191 ürün katalogda markasız (`marka: null`) gösteriliyor.

## 8. Aileleştirme: parçalanmanın azaltılması

- Aile sayısı: önce **458**, sonra **308** (aile başı bloğu sayısı kadar azaldı).
- Satır sayısına göre dağılım (önce → sonra): 1: 44 → 36, 2-3: 217 → 85, 4-8: 140 → 103, 9-20: 43 → 61, 21-40: 9 → 18, 41+: 5 → 5
- Şablon (önce → sonra): liste 279 → 170, vitrin 131 → 115, teknik 48 → 23

### Sayfa tahmini (akış simülasyonu)

Ölçüler: 262 mm kullanılabilir sütun; tür başlığı 22 mm (sayfanın son 40 mm'sinde başlamaz), marka başlığı 8 mm; liste aile başı 24 mm (≤3 satır ve tek görsel ise 12 mm), tablo başlığı 5, satır 5,2, alt grup başlığı 6,5, aile sonrası 5 mm; vitrin başı 30 mm + iki sütun hücre çifti 16 mm; teknik 62 mm görsel + (6 + 5 + 5,2×satır) teknik tablo + aynısı ambalaj tablosu + 8 mm; aile başı sayfanın son 35 mm'sinde başlamaz; her bant 1 açılış sayfası + yeni sayfa; +5 ön/arka.

| Bant | Eski yöntem (satır/sayfa) | Simülasyon, aileleştirmeden önce | Simülasyon, aileleştirmeden sonra |
|---|---:|---:|---:|
| A–B | 14 | 18 | 18 |
| C–J | 25 | 32 | 26 |
| K | 15 | 26 | 22 |
| L–P | 20 | 27 | 25 |
| R–S | 13 | 21 | 17 |
| Ş | 14 | 13 | 13 |
| T–Z | 13 | 18 | 15 |
| Türü girilmemiş | 5 | 5 | 5 |
| **Toplam (+5 ön/arka)** | **124** | **165** | **146** |

Not: simülasyon aile başlarının, alt başlıkların ve sayfa sonu boşluklarının maliyetini sayar; eski yöntem saymıyordu. Bu yüzden simülasyon eski yöntemden yüksek çıkabilir; bu turun etkisi 'önce → sonra' sütunlarında okunmalı.

### Marka koleksiyonları (26)

Kural: bir tür + markada ≥3 küçük (≤4 satır) ve aynı şablonlu aile tek aileye alt grup olarak toplanır; ≥5 satırlı aileler ayrı kalır; şablon karışmaz; 45 satırı aşan koleksiyon `aile_kurallari.json > marka_koleksiyonu > bolme` anahtarlarıyla bölünür.

| Koleksiyon | Tür › marka | Şablon | Alt grup | Satır |
|---|---|---|---:|---:|
| Decorelax standları | Standlar | liste | 5: 2 bölmeli 16 oz karton bardaklık seti; 4 bölmeli kademeli karton bardak standı; Çay ve kahve organizer standı; Kapaklı bar konteyneri; Standlar | 35 |
| Guri bitki çayları | Bitki çayları | liste | 4: Bitki çayları; Kuşburnu; Tarçın; Yeşil çay | 26 |
| Rubikap buz kovaları | Buz kovaları | liste | 3: Exclusive şampanya kovası, 28 x 24 x 25 cm - 5 L; Şampanya kovası buzlu, 35 x 26 cm - 7 L; Şişe soğutucu buz kovası, 24 cm | 8 |
| Anka çay kazanları | Çay kazanları | teknik | 8: Bakır Pro Max elektrikli çay makinesi; Bardak ısıtıcısı; Black yeni nesil Jumbo çay makinesi; Eko bakır çay kazanı; Eko bakır çay kazanı pleytli; Mega çay makinesi… | 21 |
| Rubikap fincanları | Fincanlar | liste | 3: Espresso & Türk kahvesi fincanı, 70 ml; Fincan takımı, 200 ml; Şeffaf espresso & Türk kahvesi fincanı | 5 |
| Eska flat bottom torbaları — kilitsiz | Flat bottom torbalar | liste | 9: Beyaz kraft pencereli kilitsiz flat bottom torba; Gri metalize kilitsiz flat bottom torba; Kraft metalize kilitsiz flat bottom torba; Kraft pencereli kilitsiz flat bottom torba; Mat beyaz metalize kilitsiz flat bottom torba; Mat siyah metalize kilitsiz flat bottom torba… | 27 |
| Eska flat bottom torbaları — pocket kilitli | Flat bottom torbalar | liste | 7: Pocket kilitli kraft metalize flat bottom torba; Pocket kilitli mat beyaz metalize flat bottom torba; Pocket kilitli mat siyah metalize flat bottom torba; Pocket kilitli parlak beyaz metalize flat bottom torba; Pocket kilitli parlak bronz metalize flat bottom torba; Pocket kilitli parlak gri metalize flat bottom torba… | 21 |
| Rubikap kadehleri | Kadehler | liste | 6: Ayaklı kadeh, 150 ml; Exclusive Prisma ayaklı kokteyl kadehi, 280 ml; Exclusive Prisma polikarbonat goblet; Kadehler; Kapadokya kadeh Tritan; Premium polikarbonat goblet | 20 |
| Mehmet Efendi kahveleri | Kahveler | liste | 7: Colombian; Espresso No.1; Espresso No.3; Ethiopia filtre kahve; Kakao 250 g; Türk kahvesi 6 g… | 17 |
| Rubikap kapakları | Kapaklar | liste | 7: Cupcycle tekli kutu kapak, 355 ml; Kapaklar; Polikarbonat tabak kapağı dörtgen; Polipropilen kapaklı sos kabı; Polipropilen Tender kokteyl bardağı - kapak; Sıcak içecek kapağı, 75 mm… | 24 |
| Rubikap kaseleri | Kaseler | liste | 5: Çorba kasesi, 18,5 cm; Exclusive Prisma tatlı polikarbonat kasesi; Kaseler; Kristal kare kase, 300 ml; Yuvarlak polikarbonat kase | 14 |
| Rubikap kaşıkları | Kaşıklar | liste | 4: Çin büfe kaşığı; Elite kaşık, 3,6 g; Naturel ekolojik compostable kaşık, 4,2 g; Sundae dondurma kaşığı, 2,6 g | 10 |
| Rubikap kokteyl bardakları | Kokteyl bardakları | liste | 15: Exclusive Prisma kokteyl polikarbonat bardağı; Exclusive Prisma şampanya bardağı, 180 ml; Flüt şampanya bardağı, 180 ml; Kokteyl bardakları; Kokteyl bardakları, 350 ml; Kokteyl polikarbonat bardağı… | 40 |
| FO pastacılık ürünleri | Pastacılık ürünleri | vitrin | 7: Fodekor şeker hamurları, 2,5 kg; Fodekor şeker hamurları, 250 g; Krema sosları, 940 g; Pastacılık ürünleri; Pasta kaplama şeker hamurları, 1 kg; Special soslar… | 21 |
| Rubikap polikarbonat bardakları | Polikarbonat bardaklar | liste | 11: Avanos stoklanabilir kumlu polikarbonat bardak; Avanos stoklanabilir polikarbonat bardak; Casablanca stoklanabilir kumlu polikarbonat bardak; Ekon kumlu bardak; Festival bira polikarbonat bardağı; Olimpos polikarbonat bardak… | 31 |
| Anka semaverleri | Semaverler | teknik | 6: Bakır odunlu semaver; Çay kulesi; Demlikli bakır semaver; Demlik tipi bakır semaver; İşlemeli bakır semaver; Otantik ocak bakır semaver | 15 |
| Rubikap shot bardakları | Shot bardakları | liste | 6: Exclusive shot polikarbonat bardağı; Shot bardağı, 50 ml; Shot bardağı, 60 ml; Shot polikarbonat bardağı; Shot polistiren bardağı; Şeffaf ayaklı shot bardağı, 50 ml | 12 |
| Ayder Timya siyah çayları | Siyah çaylar | vitrin | 3: Siyah çaylar; Siyah çaylar, 400 g; Siyah çaylar, 1000 g | 9 |
| Doğuş siyah çayları — bardak poşet | Siyah çaylar | liste | 7: Black Label bardak poşet; Earl Grey bardak poşet; Gurme bardak poşet; Karadeniz bardak poşet; Karadeniz bardak poşet 1000'li; Royal Breakfast bardak poşet… | 14 |
| Doğuş siyah çayları — demlik poşet | Siyah çaylar | liste | 7: Avantaj bergamot aromalı demlik poşet çay; Black Label demlik poşet; Black Label Jumbo demlik poşet; Gurme demlik poşet; Karadeniz demlik poşet; Rize demlik poşet çay… | 15 |
| Doğuş siyah çayları — dökme | Siyah çaylar | liste | 8: 3'ü 1 arada; Bergamot aromalı siyah çay; Karadeniz; Karadeniz Export; Kırmızı Dem çay; Rize sarı çay… | 18 |
| Kaptan Çay siyah çayları | Siyah çaylar | liste | 5: Bergamot aromalı çay süzen demlik poşet yeşil koli, 6 kg; Demlik poşet çay ev tipi, 1 kg; Siyah çaylar; Süzen demlik poşet siyah koli, 5 kg; Süzen demlik poşet yeşil koli, 6 kg | 10 |
| FO şurupları | Şuruplar | vitrin | 3: Baz şurupları, 700 ml; Çay şurupları, 700 ml; Simli şuruplar, 700 ml | 10 |
| COOK torbaları | Torbalar | liste | 7: EDT çöp torbası (fiyat listesi); Ekonomik büzgülü çam kokulu çöp torbası; Ekstra güçlü çöp torbası; Fırın torbası; Kokulu çöp torbası; Profesyonel çöp torbası… | 16 |
| Anka Türk kahvesi makineleri | Türk kahvesi makineleri | teknik | 5: Davlumbazlı setüstü kumda kahve; Kumda kahve; Tepsili kumda kahve; Türk kahvesi makineleri; Yuvarlak kumda kahve | 11 |
| Eska yan körüklü torbaları | Yan körüklü torbalar | liste | 8: Beyaz alüminyum yan körüklü torba; Bordo alüminyum yan körüklü torba; Gold alüminyum yan körüklü torba; Gri alüminyum yan körüklü torba; Mat beyaz alüminyum yan körüklü torba; Mat siyah alüminyum yan körüklü torba… | 32 |

### Kaplama varyantları (teknik tablosu aynı ürünler)

Birleşen (7):

- **Pro Compact elektrikli çay makinesi** ← Black, Inoks (10 satır)
- **Pro Compact hibrit çay makinesi** ← Black, Inoks (10 satır)
- **Pro Plus hibrit Smart çay makinesi** ← Bakır, Black, Inoks (15 satır)
- **Turbo hibrit çay makinesi** ← Inoks, Statik (10 satır)
- **Yeni nesil Jumbo çay makinesi** ← Bakır, Inoks (6 satır)
- **Çay kazanı davlumbaz** ← Bakır, Inoks, Statik boyalı (15 satır)
- **Izgara ocağı** ← Bakır, Paslanmaz (14 satır)

Birleşmeyen (6):

- Bakır Pro Compact elektrikli çay makinesi — teknik tablosu kardeşlerinden farklı (Ağırlık)
- Bakır Pro Compact hibrit çay makinesi — teknik tablosu kardeşlerinden farklı (Ağırlık)
- Bakır Turbo hibrit çay makinesi — teknik tablosu kardeşlerinden farklı (Ağırlık)
- Black yeni nesil Jumbo çay makinesi — teknik tablosu kardeşlerinden farklı (Ağırlık)
- Bakır çay kazanı demlik — teknik tablosu kardeşlerinden farklı (Kapasite)
- Çelik çay kazanı demlik — teknik tablosu kardeşlerinden farklı (Kapasite)

### Aynı başlıklar

- Birleşti: "Doğuş siyah çay" (2 aile → 1, 4 satır), Siyah çaylar

### Başlık düzeni

Başlıklar cümle düzeninde: ilk kelime, baştaki marka, kısaltmalar, rakamlı kelimeler ve `veri/kaynak/baslik_kelimeleri.json` içindeki özel adlar (119 ifade) büyük harfini korur; tanımlayıcılar (642 kelime) Türkçe küçük harfe iner (İ→i, I→ı).
 Listelerde olmayan ve küçültülen kelimeler: Kağıt (4), Kakao (1), Chai (1), Salepli (1)

Sıralama: ölçü etiketleri sayısal miktara göre ("N x M g" toplam miktara, sonra N'ye göre), ad etiketleri Türk alfabesine göre; yaprak içinde aileler başlığa göre alfabetik, "Diğer …" karma aile en sonda.


## 9. Eksenler, tablo temizliği, tek satırlılar

- **Eksenler (`eksenler`, satırda `eksen`):** 37 aile + 10 alt grup eksen aldı; seçenek adları katalog.json'daki seçeneklerden, değerler satır sıralama kuralıyla. Varyant adı seçeneklere güvenilir biçimde bölünemediği için eksensiz bırakılan: 0. `Adet` seçeneği miktar değil gerçek bir eksen olduğunda (ör. 50 kg / 100 kg) eksen adı `Ağırlık` yazıldı.
  - Nice Match artizan bitki çayı çeşitleri: Çeşit × Ambalaj (80 satır)
  - Ekonomik dökme pipet: Renk × Ağırlık × Boyut (64 satır)
  - Ofset baskılı kilitli doypack: Ölçü × Tasarım (46 satır)
  - COOK köpük tabak: Model ve Tip × Renk (43 satır)
  - Baskılı baharatlar ve tuz: Çeşit × Ebat × Baskı Rengi (36 satır)
  - Brezilya Santos filtre kahve: Gramaj × Öğütme Derecesi (18 satır)
- **Boy sırası:** boy kelimeleriyle başlayan etiketler Mini < Küçük < Orta < Büyük < Battal < Jumbo ve XS < S < M < L < XL < XXL sırasıyla dizilir; baştaki sayı sayısal sıralanır (1 Demlikli < 2 Demlikli).
- **Şablonu farklı aynı başlıklı aileler ("— diğer ürünler" / "— demlik poşet" ekleri kaldırıldı):**
  - "Decorelax standları": koleksiyon liste (10 satır) + aynı başlıklı vitrin aile (25 satır) → tek aile, şablon vitrin, eski aile alt grup oldu.
  - "Guri bitki çayları": koleksiyon liste (7 satır) + aynı başlıklı vitrin aile (19 satır) → tek aile, şablon vitrin, eski aile alt grup oldu.
  - "Rubikap kadehleri": koleksiyon liste (14 satır) + aynı başlıklı vitrin aile (6 satır) → tek aile, şablon liste, eski aile alt grup oldu.
  - "Rubikap kapakları": koleksiyon liste (12 satır) + aynı başlıklı vitrin aile (12 satır) → tek aile, şablon liste, eski aile alt grup oldu.
  - "Rubikap kaseleri": koleksiyon liste (11 satır) + aynı başlıklı vitrin aile (3 satır) → tek aile, şablon liste, eski aile alt grup oldu.
  - "Rubikap polikarbonat bardakları": koleksiyon liste (28 satır) + aynı başlıklı vitrin aile (3 satır) → tek aile, şablon liste, eski aile alt grup oldu.
  - "Kaptan Çay siyah çayları": koleksiyon liste (8 satır) + aynı başlıklı vitrin aile (2 satır) → tek aile, şablon liste, eski aile alt grup oldu.
  - "COOK torbaları": koleksiyon liste (13 satır) + aynı başlıklı vitrin aile (3 satır) → tek aile, şablon liste, eski aile alt grup oldu.
- **Teknik değerler:** birimler ayrık ve standart (mm, cm, g, kg, ml, L, kW, W, V, A), ölçü ayırıcı ×, metin değerin ilk harfi büyük; etiketler cümle düzeninde (Max. → Maks.); aynı sütunda birimli değerlerin hepsi aynı birimdeyse çıplak sayılara o birim eklendi.
- **Tablodan çıkarılan sütunlar:** uzun serbest metin (medyan > 24 karakter; metin satırda `not` anahtarına taşındı) 14; satır etiketini tekrar eden 41.
  - uzun metin: Supercut alüminyum folyoları / Yapı
  - uzun metin: Supercut alüminyum folyoları / Formül uyumu
  - uzun metin: SUPERCUT gıda alüminyum folyo / Gıda güvenliği
  - uzun metin: Nice Match artizan bitki çayı çeşitleri / İçindekiler
  - tekrar: Rubikap polistiren şampanya kovası / Maks. hacim
  - tekrar: Bakır Pro Compact elektrikli çay makinesi / Kapasite
  - tekrar: Bakır Pro Compact hibrit çay makinesi / Kapasite
  - tekrar: Bakır Turbo hibrit çay makinesi / Kapasite
- **Tek satırlı aileler:** 0 yaprakta 2+ tek satırlı aile vardı ve "Diğer …" ailesine toplandı. Kalan 36 tek satırlı ailenin her biri kendi yaprağındaki tek tek-satırlı aile; kurala göre yerinde kaldı.

### Örnekler

```
Doğuş siyah çayları — demlik poşet  [liste, marka_koleksiyonu, marka: Doğuş, 15 satır]
  ▸ Avantaj bergamot aromalı demlik poşet çay
      25 x 40 g
      50 x 20 g
  ▸ Black Label demlik poşet
      48 x 3,2 g
      100 x 3,2 g
      160 x 3,2 g
  ▸ Black Label Jumbo demlik poşet
      30 x 25 g
      50 x 25 g
  ▸ Gurme demlik poşet
      100 x 3,2 g
      80 x 5 g
  … +3 alt grup

Pro Plus hibrit Smart çay makinesi  [teknik, kaplama_birlesik, marka: Anka, 15 satır]
  ▸ Bakır
      20 L - 2 Demlik
      30 L - 3 Demlik
      40 L - 4 Demlik
  ▸ Black
      20 L - 2 Demlik
      30 L - 3 Demlik
      40 L - 4 Demlik
  ▸ Inoks
      20 L - 2 Demlik
      30 L - 3 Demlik
      40 L - 4 Demlik

Rubikap kokteyl bardakları  [liste, marka_koleksiyonu, marka: Rubikap, 40 satır]
  ▸ Exclusive Prisma kokteyl polikarbonat bardağı
      300 ml · Berrak
      300 ml · Berrak Füme
      400 ml · Berrak
  ▸ Exclusive Prisma şampanya bardağı, 180 ml
      Berrak
      Berrak Füme
  ▸ Flüt şampanya bardağı, 180 ml
      Berrak
      Beyaz
  ▸ Kokteyl bardakları
      Flüt Şampanya 180 ml
      Grand Kokteyl 400 ml
      Premium Kokteyl 320 ml
  … +11 alt grup

Monin şurupları, 700 ml  [vitrin, kardes, marka: Monin, 37 satır]
    Badem
    Beyaz Çikolata
    Blue Curacao / Portakal kabuğu
    Böğürtlen
    Bubble Gum / Balonlu sakız

```


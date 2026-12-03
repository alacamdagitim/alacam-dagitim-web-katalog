# Katalog yapısı raporu

`scripts/yapi_kur.py` tarafından üretildi. Kaynak: `veri/katalog.json`, `site_menu.txt`, `collection_members.json`, `tur_esleme.json`.

## 1. Toplamlar

- Yerleşen ürün: **1324**, dışlanan: **1**, satır: **2449**, aile: **280** (7 bölüm, 30 grup, 92 yaprak)
- Şablon: liste 191, teknik 21, vitrin 68
- Aile türü: coklu_satir 118, kaplama_birlesik 7, kardes 94, karma 12, marka_koleksiyonu 30, tekil 19 (kardes = tek satırlı kardeşlerden, coklu_satir = çok satırlı ürünün kendisi, karma = yaprakta artan tekler, tekil = yaprakta tek kalan ürün, marka_koleksiyonu = aynı markanın küçük ailelerinin alt gruplu birleşimi, kaplama_birlesik = yalnız kaplama/malzemesi farklı, teknik tablosu aynı ekipmanlar)

**Satır temsili:** Bir ailenin satırları = `satirlar` + `alt_gruplar[].satirlar`. Alt grubu olan ailede `satirlar` boştur; alt grup = `{baslik, gorsel, aciklama, satirlar}` (sayfada kalın alt başlık satırı, ardından varyant satırları). Alt grubu olmayan ailede `alt_gruplar` boş listedir. Satır sayısı kontrolü bu birleşik listeyle yapılır.

| # | Bölüm | Ürün | Satır | Aile | Liste satır | Vitrin hücre | Teknik aile | Tahmini sayfa |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 01 | Gıda Ürünleri | 788 | 1058 | 103 | 330 | 728 | 0 | 42 |
| 02 | Kullan At Grubu | 55 | 132 | 14 | 132 | 0 | 0 | 5 |
| 03 | Bardak & Kapaklar | 204 | 385 | 43 | 385 | 0 | 0 | 13 |
| 04 | Ekipman & Makineler | 86 | 251 | 31 | 61 | 0 | 21 | 14 |
| 05 | Sarf Malzemeleri | 128 | 271 | 49 | 271 | 0 | 0 | 9 |
| 06 | Ambalaj, Kağıt Çanta & Torbalar | 43 | 195 | 22 | 195 | 0 | 0 | 7 |
| 07 | Baskılı Ürünler | 20 | 157 | 18 | 157 | 0 | 0 | 6 |

**Sayfa tahmini (kaba): 96 iç sayfa + 6 ön/arka = ~102 sayfa.** Hesap: liste 34 satır/sayfa, vitrin 24 hücre/sayfa, teknik 2 aile/sayfa, her bölüme +1 açılış; aile başlıkları ve yarım kalan sayfalar hesaba katılmadı, gerçek sayı %10-20 fazla çıkabilir.

**Dışlananlar:** `deneme-urunu` (deneme/yer tutucu (handle))

## 2. Yerleşim kuralları (öncelik tablosu)

Bir ürün için ilk uyan kural kazanır; ürün tek yere konur, uyduğu diğer menü yaprakları `diger_yerler`'de tutulur.

| Öncelik | Kural | Ürün |
|---|---|---:|
| 1 | `urun_atamalari` (handle bazlı elle atama) | 0 |
| 2 | Başlık/tür/etiket 'Baskılı' içeriyor → Baskılı Ürünler (önce o bölümdeki koleksiyon, yoksa anahtar kelime) | 0 |
| 3 | `anahtar_kurallari`: tür + başlık kelimesi (sırayla, ilk uyan) | 0 |
| 4 | `turler[tür].zorla=true`: sitenin koleksiyonu karışık olan türler, doğrudan türün yaprağı | 1071 |
| 5 | Koleksiyon yaprakları içinden türün ana grubundakiler: türün yaprağı varsa o, yoksa en dar koleksiyon | 112 |
| 6 | Koleksiyonu türün ana grubunda değilse ya da hiç yoksa türün yaprağı | 1 |
| 7 | Türün kuralı yok: en dar koleksiyonun yaprağı | 0 |

Eşitlikte: en az ürünlü (en dar) koleksiyon, sonra menü sırası. Aynı koleksiyon menüde iki yaprağa bağlıysa (ör. `pasta-malzemeleri`, `cop-torbasi`, `kagit-havlular`) menüde önce gelen yaprak birincildir.

### tur_esleme.json kullanımı

| Kural | Ürün |
|---|---:|
| 2 baskılı (anahtar) → Baskılı Baharatlar | 1 |
| 2 baskılı (anahtar) → Baskılı Hamburger Kutusu | 1 |
| 2 baskılı (anahtar) → Baskılı Karton Bardaklar | 1 |
| 2 baskılı (anahtar) → Baskılı Plastik Bardaklar | 1 |
| 2 baskılı (anahtar) → Baskılı Servis ve Tanıtım Ürünleri | 6 |
| 2 baskılı (anahtar) → Baskılı Soslar | 1 |
| 2 baskılı (anahtar) → Diğer Kutular | 2 |
| 2 baskılı (koleksiyon) → Baskılı Bardak Aksesuarları | 2 |
| 2 baskılı (koleksiyon) → Baskılı Karton Bardaklar | 1 |
| 2 baskılı (koleksiyon) → Baskılı Soslar | 2 |
| 2 baskılı (koleksiyon) → Baskılı Şekerler | 1 |
| 2 baskılı (koleksiyon) → Ofset Baskılı Doypack | 1 |
| 3 anahtar #01: Kapak + 'klozet' → Dispenser ve Aparatlar | 1 |
| 3 anahtar #02: Kapak/Kase/Tepsi/Tabak + 'polikarbonat' → Diğer Polikarbonat Ürünler | 8 |
| 3 anahtar #03: Kapak + 'sıcak içecek kapağı'/'kapak tıkacı' → Karton Bardak Kapakları | 18 |
| 3 anahtar #04: Kapak + 'emzik' → PET Şişeler ve Kapakları | 1 |
| 3 anahtar #05: Kapak + '(mc.'/'(dc.' → Tatlı ve Sunum Kapları | 5 |
| 3 anahtar #06: Kapak + 'pet '/'bardak kapağı'/'soğuk içecek kapağı' → PET Bardaklar ve Kapakları | 11 |
| 3 anahtar #07: Kapak + 'salata kase' → Salata Kaseleri | 6 |
| 3 anahtar #08: Kapak/Kase + 'çorba' → Çorba Kaseleri | 2 |
| 3 anahtar #09: Kapak/Tepsi + 'tabak kapağı'/'tabldot' → Plastik Tabaklar | 5 |
| 3 anahtar #10: Kapak + 'cupcycle' → Diğer Plastik Bardaklar | 1 |
| 3 anahtar #11: Tabak + 'fincan' → Kupa ve Fincanlar | 1 |
| 3 anahtar #12: Tabak + 'karton' → Karton Tabaklar | 1 |
| 3 anahtar #13: Karton Bardak + 'double wall'/'çift duvar' → Çift Duvarlı Karton Bardaklar | 11 |
| 3 anahtar #14: Karton Bardak + 'desenli' → Desenli Karton Bardaklar | 2 |
| 3 anahtar #15: Kaşık + 'dondurma kaşı' → Dondurma Kaşıkları | 1 |
| 3 anahtar #16: Topping Sos + 'dondurma sosu' → Dondurma Sosları | 21 |
| 3 anahtar #17: Kahve + 'kakao' → Sıcak Çikolata | 1 |
| 3 anahtar #18: Polikarbonat Bardak + 'şarap'/'bira'/'viski' → Diğer Polikarbonat Ürünler | 7 |
| 3 anahtar #19: Tepsi + 'karton tava' → Sunum Ekipmanları | 1 |
| 3 anahtar #20: Diğer Ürünler + 'shaker'/'tirbişon'/'tirbuşon' → Kokteyl ve Bar Aksesuarları | 2 |
| 3 anahtar #21: Diğer Ürünler + 'kulplu bardak' → Diğer Plastik Bardaklar | 1 |
| 3 anahtar #22: Diğer Ürünler + 'örtü klipsi' → Sunum Ekipmanları | 1 |
| 3 anahtar #23: Diğer Ürünler + 'sürahi' → Diğer Polikarbonat Ürünler | 1 |
| 3 anahtar #24: Diğer Ürünler + 'tatlı kabı'/'dondurmalık' → Tatlı ve Sunum Kapları | 2 |
| 3 anahtar #25: Torba + 'fırın torbası' → Pişirme Kağıdı | 1 |
| 3 anahtar #26: Torba + 'buz torbası'/'lezzet küpü'/'sebze ve meyve' → Buzdolabı ve Vakum Poşetleri | 3 |
| 3 anahtar #27: Sabun + 'aparat'/'dispenser' → Dispenser ve Aparatlar | 1 |
| 3 anahtar #28: (boş) + 'içten saplı' → İçten Saplı Çantalar | 1 |
| 3 anahtar #29: (boş) + 'cila' → Temizlik Kimyasalları | 1 |
| 3 anahtar #30: Bar Standı + 'bardaklık' → Bardak Standları | 2 |
| 5 koleksiyon: en dar (türün ana grubunda) | 22 |
| 5 koleksiyon: türün yaprağı | 90 |
| 6 tür (varsayılan): Çubuk | 1 |

**Tür (zorla)**, 83 tür / 1071 ürün: Şurup 258, Pastacılık 101, Püre 75, Toz Dondurma 41, Bar Sos 38, Baz 38, Milkshake 33, Streç Film 30, Bardak Standı 29, Bitki Çayı 27, Çay Kazanı 23, Kokteyl Bardağı 21, Kapak 19, Flat Bottom 17, Polikarbonat Bardak 16, Dekor Sos 15, Karton Bardak 14, Torba 13, Bar Standı 12, Topping Sos 12, Pişirme Kağıdı 11, Kadeh 11, PET Bardak 11, Pipet 9, Yan Körüklü Torba 9, Izgara 9, Şurup Standı 8, Tabak 8, PET Şişe 8, Slush (Buzlaş) 8, Sabun Dispanseri 8, Sıcak Çikolata 7, Kaşık 6, Shot Bardağı 6, Plastik Bardak 6, Türk Kahvesi Makinesi 6, Semaver 6, Şeker 5, Kase 5, Karıştırıcı 4, Alüminyum Folyo 4, Buz Kovası 4, Pompa 4, Bardak Taşıyıcı 4, Vakum Poşeti 4, Tepsi 4, Bardak Tutacağı 4, Kristal Bardak 3, Bıçak 3, Çatal 3, Buzdolabı Poşeti 3, Davlumbaz 3, Fincan 3, Kornet 3, Sos Standı 3, Kek Kapsülü 2, Tatlı Kasesi 2, Kupa 2, OPP Torba 2, Demlik 2, Salep 2, Sos 2, Temizlik Arabası 2, Kürdan 1, Kahve Filtresi 1, Paketleme Ekipmanı 1, Artizan Bitki Çayı 1, Sürahi 1, Kahve Tezgahı 1, Çay Sunum 1, Salep Makinesi 1, Damlalık 1, Kağıt Helva 1, Tabak Kornet 1, Külah 1, Matcha Çayı 1, Parti Bardağı 1, Kişisel Bakım Ürünü 1, Bulaşık Makinesi 1, Sabun 1, Kolluk 1, Tulum 1, Pres 1

Koleksiyonu karışık sayılıp şüphe hesabında yok sayılan koleksiyonlar: `karton-bardak-kapaklari`, `dondurma-soslari`, `diger-plastik-bardaklar`, `diger-polikarbonat-urunler`, `tabaklar`, `karton-tabaklar`, `plastik-tabaklar`, `kayik-tabaklar`, `parti-tabaklari`, `kullan-at-grubu`, `kokteyl-ekipmanlari`, `baharat-ve-soslar`

### Menü düzeltmesi

- Gıda Ürünleri > Toz Grubu > Dondurma Tozları → `toz-dondurma-karisimlari`. Menüde 'Dondurma Tozları' yanlışlıkla dekor-soslar koleksiyonuna bağlı; doğru koleksiyon toz-dondurma-karisimlari.

### Eklenen (menüde olmayan) düğümler

- Gıda Ürünleri > Şurup, Sos & Püreler > **Bar Sosları** (38 ürün) — Bar Sos türündeki 38 ürünün menüde yeri yok (marka koleksiyonları 'Bar Sos' diye ayırıyor).
- Gıda Ürünleri > Şurup, Sos & Püreler > **Dondurma Külahları ve Kornetler** (6 ürün) — Külah/kornet/kağıt helva koleksiyonu var, menüde yok.
- Kullan At Grubu > Servis Kapları > **Tatlı ve Sunum Kapları** (33 ürün) — Tatlı kasesi, sunum kabı ve kap kapakları (43 'Kapak' ürününün çoğu) için yer yok.
- Ekipman & Makineler > Çay Ekipmanları *(grup da eklendi)* > **Çay Kazanları** (23 ürün)
- Ekipman & Makineler > Çay Ekipmanları *(grup da eklendi)* > **Semaverler** (6 ürün)
- Ekipman & Makineler > Çay Ekipmanları *(grup da eklendi)* > **Çay Kazanı Aksesuarları** (7 ürün) — Davlumbaz, demlik, damlalık, sunum.
- Ekipman & Makineler > Sıcak İçecek Makineleri *(grup da eklendi)* > **Türk Kahvesi Makineleri** (7 ürün)
- Ekipman & Makineler > Sıcak İçecek Makineleri *(grup da eklendi)* > **Salep Makineleri** (1 ürün)
- Ekipman & Makineler > Pişirme Ekipmanları *(grup da eklendi)* > **Izgaralar ve Ocakbaşı** (9 ürün)
- Ekipman & Makineler > Bar ve Kafe Ekipmanları *(grup da eklendi)* > **Kokteyl ve Bar Aksesuarları** (10 ürün) — Buz kovası, shaker, tirbuşon, şurup/sos pompası.
- Ekipman & Makineler > Bar ve Kafe Ekipmanları *(grup da eklendi)* > **Stand ve Organizerler** (23 ürün) — Decorelax bar/şurup/sos standları.
- Sarf Malzemeleri > Çatal Bıçak Kaşıklar > **Çatal, Kaşık ve Bıçaklar** (12 ürün) — Menüde bu grubun tek yaprağı Dondurma Kaşıkları.
- Sarf Malzemeleri > Poşetler > **Buzdolabı ve Vakum Poşetleri** (10 ürün)
- Baskılı Ürünler > Servis ve Tanıtım *(grup da eklendi)* > **Baskılı Servis ve Tanıtım Ürünleri** (6 ürün) — Baskılı peçete, ıslak mendil, amerikan servis, kürdan, masa kartı.

### Boş kalan menü yaprakları (çıktıya alınmadı)

Çaylar > Soğuk Demleme Çaylar, Çaylar > Bergamot Aromalı Çaylar, Kahveler > Hazır Kahveler, Şurup, Sos & Püreler > Krem Şanti, Tuz, Şeker & Baharatlar > Tuz, Toz Grubu > Süt Tozu, Toz Grubu > Matcha Tozu, Servis Kapları > Mikrodalga Kapları, Servis Kapları > Sushi Kapları, Servis Kapları > Sızdırmaz Kaplar, Karton Kutular > Hamburger Kutuları, Karton Kutular > Pizza Kutuları, Karton Kutular > Pide Kutuları, Karton Kutular > Noodle Kutuları, Karton Kutular > Döner Box, Tabaklar > Kayık Tabaklar, Tabaklar > Parti Tabakları, Paket Servis Kutuları > Hamburger Kutuları, Paket Servis Kutuları > Nugget Kutuları, Paket Servis Kutuları > Pizza ve Pide Kutuları, Paket Servis Kutuları > Noodle Kutuları, Peçete ve Mendiller > Hijyenik Mendiller, Peçete ve Mendiller > Lüks Peçeteler, Peçete ve Mendiller > Servis Peçeteler, Peçete ve Mendiller > Yemek Setleri, Peçete ve Mendiller > Dispenser Peçeteler, Peçete ve Mendiller > Kağıt Havlular, Servis Gereçleri > Amerikan Servisler, Servis Gereçleri > Çatal Kaşık Kılıfları, Mutfak Gereçleri > Termal Rulo Kağıtlar, Eldivenler > Lateks Eldivenler, Eldivenler > Nitril Eldivenler, Eldivenler > Hibrit Eldivenler, Eldivenler > Şeffaf Eldivenler, Poşetler > Naylon Poşetler, Poşetler > Hışır Poşetler, Temizlik Ürünleri > Temizlik Bezleri, Temizlik Ürünleri > Temizlik Süngerleri, Temizlik Ürünleri > Kağıt Havlular, Temizlik Ürünleri > Koruyucu Örtüler, Temizlik Ürünleri > Çamaşır Suları, Temizlik Ürünleri > Oda Kokuları, Temizlik Ürünleri > Çöp Torbası, Kişisel Bakım > Kolonyalar, Kişisel Bakım > Hijyenik Mendiller, Kişisel Bakım > Galoş, Kişisel Bakım > Maske, Kişisel Bakım > Bone, Doypack Ambalaj > Kraft Doypack, Yan Körüklü Torbalar > Şeffaf Torbalar, Çantalar > Düz Saplı Çantalar, Çantalar > Flat Saplı Çantalar, Çantalar > Burgu Saplı Çantalar, Çantalar > Beyaz Çantalar, Çantalar > Renkli Çantalar, Çantalar > Puantiyeli Çantalar, Kese Kağıtları > Kese Kağıtları, Çantalar > Baskılı Burgu Saplı Çanta, Çantalar > Baskılı Flat Saplı Çanta, Çantalar > Baskılı Bez Çanta, Esnek Ambalaj > Dijital Baskılı Doypack, Esnek Ambalaj > Ofset Baskılı Flat Bottom, Esnek Ambalaj > Ofset Baskılı Yan Körüklü Torba, Kutular > Baskılı Pizza Kutusu, Kutular > Baskılı Pide Kutusu, Kutular > Baskılı Balık Kutusu, Kutular > Baskılı Nugget Kutusu, Kutular > Baskılı Patates Kutusu, Kutular > Baskılı Çikolata Kutusu, Gıda Dolum Ürünleri > Baskılı Tuz

### Şüpheli yerleşimler

| handle | başlık | yer | neden |
|---|---|---|---|
| `baskili-sargili-kurdan` | Baskılı Sargılı Kürdan | Servis ve Tanıtım > Baskılı Servis ve Tanıtım Ürünleri | Site ürünü yalnızca Sarf Malzemeleri altında gösteriyor; tür kuralı Baskılı Ürünler'e taşıdı. |
| `cook-firin-torbasi` | COOK Fırın Torbası | Mutfak Gereçleri > Pişirme Kağıdı | Fırın torbası pişirme kağıdı yaprağına kondu. |
| `rubikap-polipropilen-tender-kokteyl-bardagi-kapak` | Rubikap Polipropilen Tender Kokteyl Bardağı - Kapak | Servis Kapları > Tatlı ve Sunum Kapları | Site ürünü yalnızca Bardak & Kapaklar altında gösteriyor; tür kuralı Kullan At Grubu'e taşıdı. |
| `cupcycle-tekli-kutu-kapak-355-ml` | Cupcycle Tekli Kutu Kapak, 355 ML | Plastik Bardaklar > Diğer Plastik Bardaklar | Kutu (teneke) kapağı; plastik bardak grubuna en yakın yer. |
| `seffaf-ortu-klipsi` | Şeffaf Örtü Klipsi | Mutfak Gereçleri > Sunum Ekipmanları | Masa örtüsü klipsi. |
| `seffaf-duz-kapak-mc-24-kapagi-74-x-74-mm` | Şeffaf Düz Kapak (mc.24 Kapağı), 74 X 74 MM | Servis Kapları > Tatlı ve Sunum Kapları | Rubikap mc/dc kapakları; hangi kaba ait olduğu başlıkta yok. |
| `seffaf-duz-kapak-mc-12-kapagi-60-x-60-mm` | Şeffaf Düz Kapak (mc.12 Kapağı), 60 X 60 MM | Servis Kapları > Tatlı ve Sunum Kapları | Rubikap mc/dc kapakları; hangi kaba ait olduğu başlıkta yok. |
| `seffaf-bombe-kapak-dc-03-kapagi` | Şeffaf Bombe Kapak - (dc.03 Kapağı) | Servis Kapları > Tatlı ve Sunum Kapları | Rubikap mc/dc kapakları; hangi kaba ait olduğu başlıkta yok. |
| `seffaf-duz-kapak-dc-25-kapagi-83-mm` | Şeffaf Düz Kapak Ø (dc.25 Kapağı), 83 MM | Servis Kapları > Tatlı ve Sunum Kapları | Rubikap mc/dc kapakları; hangi kaba ait olduğu başlıkta yok. |
| `seffaf-duz-kapak-dc-18-kapagi-75-mm` | Şeffaf Düz Kapak Ø (dc.18 Kapağı), 75 MM | Servis Kapları > Tatlı ve Sunum Kapları | Rubikap mc/dc kapakları; hangi kaba ait olduğu başlıkta yok. |
| `dondurma-kabi` | Dondurma Kabı | Kutular > Diğer Kutular | Baskılı kutu/kap; menüde tam karşılığı yok. |
| `fast-food-menu-kutusu-hazir-tasarimli` | Fast Food Menü Kutusu (Hazır Tasarımlı) | Kutular > Diğer Kutular | Baskılı kutu/kap; menüde tam karşılığı yok. |
| `islak-mendil` | Baskılı Islak Mendil | Servis ve Tanıtım > Baskılı Servis ve Tanıtım Ürünleri | Site ürünü yalnızca Sarf Malzemeleri altında gösteriyor; tür kuralı Baskılı Ürünler'e taşıdı. |
| `karton-tava-40x30x7-cm-50-adet` | Karton Tava 40 x 30 x 7 CM - 50 Adet | Mutfak Gereçleri > Sunum Ekipmanları | Karton tava (40x30x7) sitede karton bardak kapakları koleksiyonunda; sunum/pişirme ürünü. |
| `mavi-set-kovasi-25-lt` | Mavi Set Kovası 25 LT | Temizlik Ürünleri > Temizlik Mopları | Kat arabası kovası/set kovası; menüde temizlik arabası yaprağı yok. |
| `rins-standart-bulasik-makinesi-parlaticisi-20-kg` | Rıns Standart Bulaşık Makinesi Parlatıcısı 20 KG | Temizlik Ürünleri > Bulaşık Deterjanları | Türü 'Bulaşık Makinesi' ama ürün parlatıcı (kimyasal). |
| `yedek-plastik-pres-orjinal-afacan` | Yedek Plastik Pres Orjinal Afacan | Temizlik Ürünleri > Temizlik Mopları | Yedek plastik pres (paspas kovası presi olduğu varsayıldı). |
| `yesil-kat-arabasi-kovasi-7-lt` | Yeşil Kat Arabası Kovası, 7 LT | Temizlik Ürünleri > Temizlik Mopları | Kat arabası kovası/set kovası; menüde temizlik arabası yaprağı yok. |

## 3. Aileler

Satır sayısına göre aile dağılımı: 1 satır: 19, 2-3 satır: 72, 4-8 satır: 95, 9-20 satır: 72, 21-40 satır: 16, 41+ satır: 6

### En büyük 15 aile

| Aile | Marka | Yaprak | Şablon | Satır |
|---|---|---|---|---:|
| Nice Match artizan bitki çayı çeşitleri | Nice Match | Bitki Çayları | liste | 80 |
| FO şurupları, 700 ml | FO | Şuruplar | vitrin | 74 |
| Ekonomik dökme pipet | — | Pipetler | liste | 64 |
| Ofset baskılı kilitli doypack | — | Ofset Baskılı Doypack | liste | 46 |
| COOK köpük tabak | COOK | Plastik Tabaklar | liste | 43 |
| Rubikap kokteyl bardakları | Rubikap | Kokteyl Bardakları | liste | 42 |
| Monin şurupları, 700 ml | Monin | Şuruplar | vitrin | 37 |
| DaVinci Gourmet şurupları, 750 ml | DaVinci Gourmet | Şuruplar | vitrin | 36 |
| Unicomix şurupları, 700 ml | Unicomix | Şuruplar | vitrin | 36 |
| Baskılı baharatlar ve tuz | — | Baskılı Baharatlar | liste | 36 |
| Eska yan körüklü torbalar | Eska Ambalaj | Yan Körüklü Torba | liste | 32 |
| Rubikap su ve meşrubat bardakları | Rubikap | Su ve Meşrubat Bardakları | liste | 27 |
| Eska flat bottom torbalar — kilitsiz | Eska Ambalaj | Flat Bottom Doypack | liste | 27 |
| Guri bitki çayları | Guri | Bitki Çayları | vitrin | 26 |
| Decorelax standları | Decorelax | Bardak Standları | liste | 25 |

### Karma (artan tekler) aileler: 12 aile, 33 satır

- **Çatal, Kaşık ve Bıçaklar** (7): 2'li Lüks Şeffaf Yemek Kaşık Seti; Kağıt Bıçak 8’li; Kağıt Çatal 8’li; Kağıt Kaşık 8’li; Naturel Ekolojik Compostable Bıçak, 3,6 g…
- **Siyah Çaylar** (4): Çay Yumuşak İçim Demlik Süzen Poşet, 3 kg; Demlik Poşet Çay Ev Tipi, 1 kg; Gold Demlik Poşeti Çay, 5 kg; Royal Breakfast Bardak Poşet
- **Dondurma Külahları ve Kornetler** (3): Dondurma Külah, 10 Adet; Dondurma Tabak Korneti, 72 Adet; Kağıt Helva, 45 Adet
- **Milkshake** (3): Chai Tea Latte İçecek Tozu, 1000 g; Frappease Powder İçecek Tozu, 1.5 kg; Vanilya Aromalı Frappe Bazı, 1.36 kg
- **Pastacılık** (2): Beyaz Şeker Hamuru 1 kg; First Class Toz Krem Şanti 1 kg
- **Salep** (2): Salepli İçecek Tozu 1 kg; Salep İçecek Tozu, 1000 g
- **Sıcak Çikolata** (2): Bellagio Sipping Chocolate İçecek Tozu, 1 kg; Kakao 250 g
- **Tatlı ve Sunum Kapları** (2): Hediyeli 5+3 Sütlaç Kasesi; Şeffaf Asimetrik Kap Kapak

## 4. Teknik tablo eşleşmesi

- `teknik` değeri olan satır: **712**
- Tablosu olduğu hâlde hiçbir sütuna eşleşmeyen satır: **0**
- Sütun başlığı ne varyantla ne stok koduyla eşleşmediği için sütun sırasıyla eşlenen satır: **0** (sütun ve satır sayısı eşit olan ürünlerde; kontrol edilmeli)
- Hiçbir satıra eşleşmeyen tablo sütunu: **0**

- Eşleme sırası: sütun başlığı = varyant adı → varyantın bir parçası → başlık varyant içinde geçiyor → aynı sayılar → sütunun sayıları varyantta sırayla geçiyor → sütun başlığı = stok kodu → tek sütun tüm satırlara.

## 5. Veri kalitesi notları

| Bölüm | Satır | SKU yok | Barkod yok | Koli içi yok |
|---|---:|---:|---:|---:|
| Gıda Ürünleri | 1058 | 569 | 422 | 991 |
| Kullan At Grubu | 132 | 64 | 127 | 125 |
| Bardak & Kapaklar | 385 | 87 | 382 | 225 |
| Ekipman & Makineler | 251 | 8 | 249 | 240 |
| Sarf Malzemeleri | 271 | 173 | 186 | 160 |
| Ambalaj, Kağıt Çanta & Torbalar | 195 | 195 | 195 | 14 |
| Baskılı Ürünler | 157 | 103 | 157 | 157 |

- Aynı başlıklı birden çok ürün (2 başlık): Doğuş Siyah Çay; FO Yumurtalı Kakaolu Muffin Kek Karışımı 1 kg
- Birden çok satırda kullanılan SKU: 8 SKU. Örnekler: BSK-KRTN-8OZ (karton-bardak-sicak-i-cecek); BSOSPR03 (fo-tuzlu-karamel-aromali-profesyonel-sos-2-5-kg-pompa-hediyeli, fo-tuzlu-karamelli-premium-sos-2-5-kg-pompa-hediyeli); C.D.2.2.05.020.050.10 (dogus-avantaj-demlik-poset, dogus-avantaj-demlik-poset-cay); KAP1017 (fo-bebek-mavisi-fodekor-kaplama-dekor-ve-cicek-yapimi-icin-seker-hamuru-1-kg, fo-bebek-mavisi-pasta-kaplama-seker-hamuru-1-kg); KMMF 04-1 (fo-kakaolu-muffin-kek-karisimi-1-kg, fo-yumurtali-kakaolu-muffin-kek-karisimi-1-kg); PCE-G3 (pro-chef-cay-makinesi); ŞRF452 (fo-tiramisu-aromali-surup-700-ml, fo-tiramisu-aromali-surup-sekerli-700-ml); ŞRF461 (fo-tarcin-aromali-surup-700-ml, fo-tarcin-aromali-surup-sekerli-700-ml)
- Başlığı bozuk görünen ve yalnız katalog için onarılan ürün: 13. Örnekler: "COOK BAS&KES Streç Film ( 30 CM. x 30 m ) Karma Kutulu 6 Adet" → "COOK BAS&KES Streç Film (30 CM. x 30 m) Karma Kutulu 6 Adet"; "Palet Streç Film 17 mic ( Masura + Streç), 2000 GR 250 GR 1750 GR" → "Palet Streç Film 17 mic (Masura + Streç), 2000 GR 250 GR 1750 GR"; "PET Deliksiz Bardak Kapağı Ø95- 50 Adet" → "PET Deliksiz Bardak Kapağı Ø95 - 50 Adet"; "Roll Up Kahverengi Pişirme Kağıdı x 50m, 37 CM" → "Roll Up Kahverengi Pişirme Kağıdı 37 CM x 50m"; "Streç Film x 10 m, 30 CM" → "Streç Film 30 CM x 10 m"; "Yağlı Servis Kağıdı (Beyaz) 20 x 20 CM - ., 4 KG" → "Yağlı Servis Kağıdı (Beyaz) 20 x 20 CM, 4 KG"
- SEO cümlesi gibi uzun başlıklar (97): "COOK EDT Çöp Torbası (Fiyat Listesi)"; "COOK Hediyeli 5+3 Sütlaç Kasesi"; "COOK BAS&KES Streç Film ( 30 CM. x 30 m ) Karma Kutulu 6 Adet"; "COOK EKO PE Streç Film 100 mt Kayar Bıçak Hediyeli"; "COOK Streç Film 30 cmx100 Mt Kayar Bıçak Hediyeli"; "Davinci Gourmet Mixed Berry (Karışık Orman Meyveleri) Meyve Karışımı, 1 L"; "Hierba De Cuba Küba Nanesi Aromalı ve Misket Limonlu Şurup – Premium 700 ml"; "FO Karamel Aromalı Dondurma ve Pastacılık için Karışım 1600 gr"; "FO Beyaz Çikolatalı Premium Sos 2,5 kg (Pompa Hediyeli)"; "FO Sarı High Class Kaplama, Dekor ve Çiçek Yapımı için Şeker Hamuru 1 kg"
- Handle'ı SEO cümlesi olan ürün (16, başlıkları temiz): ör. `3-ve-4-bolmeli-karton-bardaklik-2-li-tek-yuvali-karistirici-ve-seker-endustriyel-mutfak-kahve-aksesuar-duzenleyici-siyah-cok-bolmeli-kafeofis-kahve-standi`
- Markası 'Alaçam Dağıtım' olan 190 ürün katalogda markasız (`marka: null`) gösteriliyor.
- Shopify türü boş ürün: 15 (i̇cten-sapli-kraft-canta, goddard-s-gumus-cilasi, ofset-baskili-kilitli-doypack, karton-bardak-tasiyici-2li-100-adet-kopya, dondurma-kabi, ekonomik-amerikan-servis-90-gr, ekspres-cepli-airlaid-pecete, fast-food-menu-kutusu-hazir-tasarimli).

## 6. Bu tur: parçalanmanın azaltılması

- Aile sayısı: önce **436**, sonra **280** (aile başı bloğu sayısı kadar azaldı).
- Satır sayısına göre dağılım (önce → sonra): 1: 25 → 19, 2-3: 212 → 72, 4-8: 138 → 95, 9-20: 48 → 72, 21-40: 8 → 16, 41+: 5 → 6
- Şablon (önce → sonra): liste 293 → 191, vitrin 79 → 68, teknik 64 → 21

### Sayfa tahmini (akış simülasyonu)

Ölçüler: 273 mm kullanılabilir sütun; liste aile başı 24 mm (≤3 satır ve tek görsel ise 12 mm), tablo başlığı 5, satır 5,2, alt grup başlığı 6,5, aile sonrası 5 mm; vitrin başı 30 mm + iki sütun hücre çifti 16 mm; teknik 62 mm görsel + (6 + 5 + 5,2×satır) teknik tablo + aynısı ambalaj tablosu + 8 mm; aile başı sayfanın son 35 mm'sinde başlamaz; yaprak sayfa kırmaz; her bölüm 1 açılış sayfası + yeni sayfa; +6 ön/arka.

| Bölüm | Eski yöntem (satır/sayfa) | Simülasyon, bu turdan önce | Simülasyon, bu turdan sonra |
|---|---:|---:|---:|
| Gıda Ürünleri | 42 | 49 | 46 |
| Kullan At Grubu | 5 | 7 | 6 |
| Bardak & Kapaklar | 13 | 20 | 16 |
| Ekipman & Makineler | 33 | 35 | 21 |
| Sarf Malzemeleri | 9 | 14 | 13 |
| Ambalaj, Kağıt Çanta & Torbalar | 7 | 10 | 9 |
| Baskılı Ürünler | 6 | 6 | 6 |
| **Toplam (+6 ön/arka)** | **121** | **147** | **123** |

Not: simülasyon aile başlarının, alt başlıkların ve sayfa sonu boşluklarının maliyetini sayar; eski yöntem saymıyordu. Bu yüzden simülasyon eski yöntemden yüksek çıkabilir; bu turun etkisi 'önce → sonra' sütunlarında okunmalı.

### Marka koleksiyonları (30)

Kural: bir yaprakta aynı markanın ≥3 küçük (≤4 satır) ve aynı şablonlu ailesi tek aileye alt grup olarak toplanır; ≥5 satırlı aileler ayrı kalır; marka ya da şablon karışmaz; 45 satırı aşan koleksiyon `tur_esleme.json > aile > marka_koleksiyonu > bolme` anahtarlarıyla bölünür.

| Koleksiyon | Yaprak | Şablon | Alt grup | Satır |
|---|---|---|---:|---:|
| Ayder Timya siyah çayları | Siyah Çaylar | vitrin | 3: Siyah çaylar; Siyah çaylar, 400 g; Siyah çaylar, 1000 g | 9 |
| Doğuş siyah çayları — bardak poşet | Siyah Çaylar | liste | 6: Black Label bardak poşet; Earl Grey bardak poşet; Gurme bardak poşet; Karadeniz bardak poşet; Karadeniz bardak poşet 1000'li; Royal Breakfast bardak poşet 1000'li | 13 |
| Doğuş siyah çayları — demlik poşet | Siyah Çaylar | liste | 7: Avantaj bergamot aromalı demlik poşet çay; Black Label demlik poşet; Black Label Jumbo demlik poşet; Gurme demlik poşet; Karadeniz demlik poşet; Rize demlik poşet çay… | 15 |
| Doğuş siyah çayları — dökme | Siyah Çaylar | liste | 8: 3'ü 1 arada; Bergamot aromalı siyah çay; Karadeniz; Karadeniz Export; Kırmızı Dem çay; Rize sarı çay… | 18 |
| Kaptan Çay siyah çayları | Siyah Çaylar | liste | 4: Bergamot aromalı çay süzen demlik poşet yeşil koli, 6 kg; Siyah çaylar; Süzen demlik poşet siyah koli, 5 kg; Süzen demlik poşet yeşil koli, 6 kg | 9 |
| Guri bitki çayları | Bitki Çayları | liste | 4: Bitki çayları; Kuşburnu; Tarçın; Yeşil çay | 26 |
| FO şurupları | Şuruplar | vitrin | 3: Baz şurupları, 700 ml; Çay şurupları, 700 ml; Simli şuruplar, 700 ml | 10 |
| FO pastacılık ürünleri | Pastacılık | vitrin | 7: Fodekor şeker hamurları, 2,5 kg; Fodekor şeker hamurları, 250 g; Krema sosları, 940 g; Pastacılık ürünleri; Pasta kaplama şeker hamurları, 1 kg; Special soslar… | 21 |
| Rubikap tatlı ve sunum kapları | Tatlı ve Sunum Kapları | liste | 6: Kaseler; Kristal kare kase, 300 ml; Polipropilen kapaklı sos kabı; Polipropilen Tender kokteyl bardağı - kapak; Silindir polistiren kap; Ürünler | 13 |
| Rubikap plastik tabakları | Plastik Tabaklar | liste | 4: Beyaz tabldot tepsi 4+1 göz, 28 x 40 cm; Kapaklar; Mini yuvarlak tabak, 105 mm; Tabaklar | 10 |
| Rubikap su ve meşrubat bardakları | Su ve Meşrubat Bardakları | liste | 9: Avanos stoklanabilir kumlu polikarbonat bardak; Avanos stoklanabilir polikarbonat bardak; Casablanca stoklanabilir kumlu polikarbonat bardak; Ekon kumlu bardak; Olimpos polikarbonat bardak; Polikarbonat bardaklar… | 27 |
| Rubikap kupa ve fincanları | Kupa ve Fincanlar | liste | 4: Espresso & Türk kahvesi fincanı tabağı; Espresso & Türk kahvesi fincanı, 70 ml; Fincan takımı, 200 ml; Polikarbonat kupa | 10 |
| Rubikap polikarbonat ürünleri | Diğer Polikarbonat Ürünler | liste | 9: Exclusive Prisma tatlı polikarbonat kasesi; Festival bira polikarbonat bardağı; Kapaklı polikarbonat sürahi; Polikarbonat bardaklar; Polikarbonat tabak kapağı dörtgen; Polikarbonat tabldot tepsi 5+1 göz… | 24 |
| Rubikap kadehleri | Kadehler | liste | 6: Ayaklı kadeh, 150 ml; Exclusive Prisma ayaklı kokteyl kadehi, 280 ml; Exclusive Prisma polikarbonat goblet; Kadehler; Kapadokya kadeh Tritan; Premium polikarbonat goblet | 20 |
| Rubikap shot bardakları | Shot Bardakları | liste | 6: Exclusive shot polikarbonat bardağı; Shot bardağı, 50 ml; Shot bardağı, 60 ml; Shot polikarbonat bardağı; Shot polistiren bardağı; Şeffaf ayaklı shot bardağı, 50 ml | 12 |
| Rubikap kokteyl bardakları | Kokteyl Bardakları | liste | 14: Exclusive Prisma kokteyl polikarbonat bardağı; Exclusive Prisma şampanya bardağı, 180 ml; Flüt şampanya bardağı, 180 ml; Kokteyl bardakları; Kokteyl polikarbonat bardağı; Kokteyl polistiren bardağı… | 42 |
| Decorelax bardak standları | Bardak Standları | liste | 5: 2 bölmeli 16 oz karton bardaklık seti; 4 bölmeli kademeli karton bardak standı; Bar standları; Çay ve kahve organizer standı; Kapaklı bar konteyneri | 12 |
| Anka çay kazanları | Çay Kazanları | teknik | 8: Bakır Pro Max elektrikli çay makinesi; Bardak ısıtıcısı; Black yeni nesil Jumbo çay makinesi; Eko bakır çay kazanı; Eko bakır çay kazanı pleytli; Mega çay makinesi… | 21 |
| Anka semaverleri | Semaverler | teknik | 6: Bakır odunlu semaver; Çay kulesi; Demlikli bakır semaver; Demlik tipi bakır semaver; İşlemeli bakır semaver; Otantik ocak bakır semaver | 15 |
| Anka çay kazanı aksesuarları | Çay Kazanı Aksesuarları | liste | 4: Bakır çay kazanı demlik; Çelik çay kazanı demlik; Damlalık; Masaüstü jelli çay sunum | 9 |
| Anka Türk kahvesi makineleri | Türk Kahvesi Makineleri | teknik | 6: Davlumbazlı setüstü kumda kahve; Kahveci tezgahı; Kumda kahve; Tepsili kumda kahve; Türk kahvesi makineleri; Yuvarlak kumda kahve | 15 |
| Rubikap kokteyl ve bar aksesuarları | Kokteyl ve Bar Aksesuarları | liste | 5: Exclusive şampanya kovası, 28 x 24 x 25 cm - 5 L; Şampanya kovası buzlu, 35 x 26 cm - 7 L; Şeffaf shaker, 700 ml; Şişe soğutucu buz kovası, 24 cm; Tirbişon + açacak | 11 |
| COOK çatal, kaşık ve bıçakları | Çatal, Kaşık ve Bıçaklar | liste | 3: Plastik bıçak; Plastik çatal; Plastik kaşık | 6 |
| COOK streç filmleri | Streç Film | liste | 3: BAS&KES streç film (30 cm. x 30 m) karma kutulu 6 adet; Streç film; Streç filmler | 8 |
| COOK pişirme kağıtları | Pişirme Kağıdı | liste | 4: Airfryer pişirme kağıdı; Doğal pişirme kağıdı; Fırın torbası; Pişirme kağıtları | 12 |
| COOK çöp poşetleri | Çöp Poşetleri | liste | 5: EDT çöp torbası (fiyat listesi); Ekonomik büzgülü çam kokulu çöp torbası; Ekstra güçlü çöp torbası; Kokulu çöp torbası; Profesyonel çöp torbası | 11 |
| COOK buzdolabı ve vakum poşetleri | Buzdolabı ve Vakum Poşetleri | liste | 3: Buzdolabı poşeti; Buzdolabı poşetleri; Torbalar | 9 |
| Eska flat bottom torbalar — kilitsiz | Flat Bottom Doypack | liste | 9: Beyaz kraft pencereli kilitsiz flat bottom torba; Gri metalize kilitsiz flat bottom torba; Kraft metalize kilitsiz flat bottom torba; Kraft pencereli kilitsiz flat bottom torba; Mat beyaz metalize kilitsiz flat bottom torba; Mat siyah metalize kilitsiz flat bottom torba… | 27 |
| Eska flat bottom torbalar — pocket kilitli | Flat Bottom Doypack | liste | 7: Pocket kilitli kraft metalize flat bottom torba; Pocket kilitli mat beyaz metalize flat bottom torba; Pocket kilitli mat siyah metalize flat bottom torba; Pocket kilitli parlak beyaz metalize flat bottom torba; Pocket kilitli parlak bronz metalize flat bottom torba; Pocket kilitli parlak gri metalize flat bottom torba… | 21 |
| Eska yan körüklü torbalar | Yan Körüklü Torba | liste | 8: Beyaz alüminyum yan körüklü torba; Bordo alüminyum yan körüklü torba; Gold alüminyum yan körüklü torba; Gri alüminyum yan körüklü torba; Mat beyaz alüminyum yan körüklü torba; Mat siyah alüminyum yan körüklü torba… | 32 |

### Kaplama varyantları (Ekipman)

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

- Birleşti: "Doğuş siyah çay" (2 aile → 1, 4 satır), Siyah Çaylar
- Koleksiyonla aynı başlıklı aile alt grup oldu: "Rubikap kadehleri" ← Rubikap kadehleri
- Koleksiyonla aynı başlıklı aile alt grup oldu: "Rubikap kokteyl bardakları" ← Rubikap kokteyl bardakları

### Başlık düzeni

Başlıklar cümle düzeninde: ilk kelime, baştaki marka, kısaltmalar, rakamlı kelimeler ve `veri/kaynak/baslik_kelimeleri.json` içindeki özel adlar (119 ifade) büyük harfini korur; tanımlayıcılar (642 kelime) Türkçe küçük harfe iner (İ→i, I→ı).
 Listelerde olmayan ve küçültülen kelimeler: Tanıtım (1), Ürünleri (1)

Sıralama: ölçü etiketleri sayısal miktara göre ("N x M g" toplam miktara, sonra N'ye göre), ad etiketleri Türk alfabesine göre; yaprak içinde aileler başlığa göre alfabetik, "Diğer …" karma aile en sonda.


## 7. 3. tur: eksenler, tablo temizliği, tek satırlılar

- **Eksenler (`eksenler`, satırda `eksen`):** 35 aile + 12 alt grup eksen aldı; seçenek adları katalog.json'daki seçeneklerden, değerler satır sıralama kuralıyla. Varyant adı seçeneklere güvenilir biçimde bölünemediği için eksensiz bırakılan: 0. `Adet` seçeneği miktar değil gerçek bir eksen olduğunda (ör. 50 kg / 100 kg) eksen adı `Ağırlık` yazıldı.
  - Nice Match artizan bitki çayı çeşitleri: Çeşit × Ambalaj (80 satır)
  - Ekonomik dökme pipet: Renk × Ağırlık × Boyut (64 satır)
  - Ofset baskılı kilitli doypack: Ölçü × Tasarım (46 satır)
  - COOK köpük tabak: Model ve Tip × Renk (43 satır)
  - Baskılı baharatlar ve tuz: Çeşit × Ebat × Baskı Rengi (36 satır)
  - Brezilya Santos filtre kahve: Gramaj × Öğütme Derecesi (18 satır)
- **Boy sırası:** boy kelimeleriyle başlayan etiketler Mini < Küçük < Orta < Büyük < Battal < Jumbo ve XS < S < M < L < XL < XXL sırasıyla dizilir; baştaki sayı sayısal sıralanır (1 Demlikli < 2 Demlikli).
- **Şablonu farklı aynı başlıklı aileler ("— diğer ürünler" / "— demlik poşet" ekleri kaldırıldı):**
  - "Kaptan Çay siyah çayları": koleksiyon liste (7 satır) + aynı başlıklı vitrin aile (2 satır) → tek aile, şablon liste, eski aile alt grup oldu.
  - "Guri bitki çayları": koleksiyon liste (7 satır) + aynı başlıklı vitrin aile (19 satır) → tek aile, şablon vitrin, eski aile alt grup oldu.
- **Teknik değerler:** birimler ayrık ve standart (mm, cm, g, kg, ml, L, kW, W, V, A), ölçü ayırıcı ×, metin değerin ilk harfi büyük; etiketler cümle düzeninde (Max. → Maks.); aynı sütunda birimli değerlerin hepsi aynı birimdeyse çıplak sayılara o birim eklendi.
- **Tablodan çıkarılan sütunlar:** uzun serbest metin (medyan > 24 karakter; metin satırda `not` anahtarına taşındı) 14; satır etiketini tekrar eden 39.
  - uzun metin: Nice Match artizan bitki çayı çeşitleri / İçindekiler
  - uzun metin: Rubikap Eco bardak / Materyal
  - uzun metin: Rubikap Exclusive Prisma polikarbonat bardak / Renk
  - uzun metin: Rubikap kumlu bardak / Materyal
  - tekrar: Rubikap Casablanca stoklanabilir polikarbonat bardak / Maks. hacim
  - tekrar: Rubikap kumlu bardak / Maks. hacim
  - tekrar: Rubikap premium polikarbonat bardak / Maks. hacim
  - tekrar: Rubikap premium şarap polikarbonat bardağı / Maks. hacim
- **Tek satırlı aileler:** 0 yaprakta 2+ tek satırlı aile vardı ve "Diğer …" ailesine toplandı. Kalan 19 tek satırlı ailenin her biri kendi yaprağındaki tek tek-satırlı aile; kurala göre yerinde kaldı.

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

Eska flat bottom torbalar — pocket kilitli  [liste, marka_koleksiyonu, marka: Eska Ambalaj, 21 satır]
  ▸ Pocket kilitli kraft metalize flat bottom torba
      11,5 x 21,5 + 8 cm
      12,5 x 27,5 + 8 cm
      14 x 36 + 9,5 cm
  ▸ Pocket kilitli mat beyaz metalize flat bottom torba
      11,5 x 21,5 + 8 cm
      12,5 x 27,5 + 8 cm
      14 x 36 + 9,5 cm
  ▸ Pocket kilitli mat siyah metalize flat bottom torba
      11,5 x 21,5 + 8 cm
      12,5 x 27,5 + 8 cm
      14 x 36 + 9,5 cm
  ▸ Pocket kilitli parlak beyaz metalize flat bottom torba
      11,5 x 21,5 + 8 cm
      12,5 x 27,5 + 8 cm
      14 x 36 + 9,5 cm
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

Rubikap kokteyl bardakları  [liste, marka_koleksiyonu, marka: Rubikap, 42 satır]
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
      Grand Kokteyl 400 ml
      Kumlu Flüt Şampanya 180 ml
      Kumlu Premium Kokteyl 320 ml
  … +10 alt grup

Monin şurupları, 700 ml  [vitrin, kardes, marka: Monin, 37 satır]
    Badem
    Beyaz Çikolata
    Blue Curacao / Portakal kabuğu
    Böğürtlen
    Bubble Gum / Balonlu sakız

Tek duvarlı karton bardaklar  [liste, kardes, 11 satır]
    Beyaz 4 oz - 120 ml
    Beyaz 7 oz - 200 ml
    Beyaz 9 oz - 270 ml
    Beyaz 12 oz - 350 ml
    Beyaz 14 oz - 400 ml

```


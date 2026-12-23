# Kararlar ve tarihçe

Kataloğun nasıl bu hale geldiği: sahibin sözleri, verilen kararlar, reddedilenler, ölçümler. Bugünkü durum `CANLI-MIMARI.md`'dedir; ikisi çelişirse kod ve o belge geçerlidir. Bu dosyadaki sayılar yazıldıkları günündür.

Buradaki bölümler, 24 Aralık 2026'ya kadar `CANLI-MIMARI.md`'de duran tarihli notların kısaltılmışıdır. Uzun hali (kaldırılan temaların ölçüleri, ara sürümlerin ayrıntısı) git geçmişindedir: `git show c868cf7:CANLI-MIMARI.md`.

## Geçerli sahip kararları

| Tarih | Karar | Sahibin sözü |
|---|---|---|
| 3 Aralık 2026 | Mağazadaki her değişiklik kataloğa kendiliğinden yansır; hiçbir ürün dışarıda kalmaz | |
| 4 Aralık | ACTIVE olan her ürün listelenir; kod ürün eklemez, çıkarmaz, birleştirmez, yeniden adlandırmaz | "Ürünleri Shopify'da ben yönetiyorum; ACTIVE olanların hepsi listelenmeli" |
| 4 Aralık | Düzeni yalnız Shopify belirler: bölüm = ürün türü, grup = marka. Site menüsü, koleksiyon ve elle yerleşim kuralı kullanılmaz | |
| 4 Aralık | Veri çekme koduna dokunulmaz (`canli/esitle.py`, `shopify.py`, `urunler.py`); eksik veri "—" kalır, bütün ürünler ve satırlar durur | "sadece otomatik veri çekme sistemini bozma, bazı ürünlerde data olmaması normal ve − olabilir … bozma, tüm ürünler olmalı" |
| 4 Aralık | Market broşürü görünümü istenmez: fiyat yıldızı, kurdele, renkli kart çerçevesi, degrade, yuvarlak kart, "sepete ekle" kalabalığı yok | |
| 4 Aralık | Ürünler satır olarak çizilir, kart yok | "Kocaman bloklar yok, hep satır" |
| 4 Aralık | Kapak Sade: sarı zemin, eğik A, fotoğrafsız. Palet üçlü (sarı, petrol, kiremit) | |
| 4 Aralık | Görsel ikinci bir çerçeveye girmez; satırlar çok hafif zebra; öne çıkan ürünün yanında çizgi | "Görsel iki kez çerçeveye giriyor; her görselin zemini beyaz değil", "öne çıkan ürünün yanındaki çizgi daha güzeldi", "satırları çok hafif zebra yap" |
| 4 Aralık | Birden çok markalı türde marka başlığı "kenar çubuğu" (üç seçenekten) | |
| 5 Aralık | Yerleşim kuralları geneldir, tek ürün ya da ekran görüntüsü için düzeltme yapılmaz; kurallar ürün eklenip çıkınca da çalışır | |
| 5 Aralık | Aile başının üstünde 0,25 mm siyah çizgi (dört seçenekten "ince siyah") | "v2'nin yatay çizgileri karakter veriyordu" |
| 5 Aralık | Künyesiz ürün görseli yok | "boş görseller anlamsız, boşlukta süzülüyor gibi; bir formül bul" |
| 5 Aralık | Nöbet iş akışı (GitHub'ın bir makinesi gün boyu meşgul) kurulur; anahtar ya da hesap adımı istenmez | "Evet, kur", "otomatik güncellensin" |
| 6 Aralık | Yerleşimi ailenin verisi seçer: yarım, orta, tam genişlik (S1) | "2 tane veriye sahipse o aile yarı olabilir, daha fazlaysa tam genişlik; orta derecedeyse görsel geniş olur, 1/3 kadarını kaplar, satırlar onun yanına girer" |
| 6 Aralık | Veri sütunlarını adın yanına almak (1A) reddedildi; sahip açmadıkça yeniden önerilmez | "Uygulama" |
| 6 Aralık | Adet seçeneği: 1. değer paket içi, 2. değer koli içi | "Evet, ekle" |
| 6 Aralık | Tasarım arşivi yayında görünmez | "Evet, gizle" |
| 6 Aralık | Liste görünümünde tür, marka, etiket süzgeci | "liste görünümünde marka ve tür ve etiket için filtreleme seçeneği getirmelisin" |
| 6 Aralık | Firma girişi yalnız e-postayla, kod sorulmadan. Risk (e-postayı bilen o firmanın fiyatını görür) anlatıldı, bilerek seçildi | "Doğrulamasız olsun" |
| 6 Aralık | Fiyatı açan tek koşul: şirketin konumuna atanmış etkin toptan katalog | "bu e-posta adresine B2B toptan kataloğu atanmış mı; atandıysa izin ver, atanmamışsa verme" |
| 6 Aralık | Fiyatlı düzende satır sonunda sepet düğmesi | "en sağdaki ok gibi bir de sepet iconu olsun" |
| 7 Aralık | Adı "Firma girişi" ("bayi" değil) | "bayi girişi yerine firma girişi" |
| 7 Aralık | Giriş mağaza sayfasındaki çerçevede de çalışır; yeni sekme ya da alt alan adı çözümü istenmedi | "Evet, canlıya al" |
| 7 Aralık | Girişsiz sipariş talebi, firma bilgisi formuyla | "firma girişi yapmadan da taslak sipariş gönderebilmek için sipariş listesi kısmına ekleme yap, firma bilgilerini vs her şeyi iste sonra taslak sipariş olarak düşsün bana" |
| 7 Aralık | Form bilgileri nota değil Shopify'ın kendi alanlarına ve yeni müşteri kartına yazılır | "Ama hepsi notlara geldi. Oysa otomatik şekilde yeni müşteri olarak eklenebilirdi o datalarla; telefon telefona isim isime" |
| 7 Aralık | Telefon ülke koduyla yazılır | "ülke kodu bilgisini de ekle ki tam geçsin müşteriye" |
| 11 Aralık | Gömülü kipte varsayılan görünüm kitap | "mobilde de masaüstünde de kitap görünümü default olarak açılsın" |
| 23 Aralık | İnceleme paketleri A (hatalar), B (kullanım), C (altyapı) yapılır; C, eski temaların kaldırılmasını içerir | "A B ve C bu üçünü ypamanı stiyorum" |

## Bilerek dokunulmayanlar

- **Klavyeyle ürün satırına ve görsele ulaşma (kitap):** satır ve görsel yalnız fare ve dokunuşla açılır (fiyatlı düzende satırın sepet düğmesi klavyeyle çalışır). Sayfa HTML'ine odaklanabilir düğme eklemek gerekir.
- **Beslemelerin önbelleği:** `/urunler`, `/urunler.json` gibi çıktılar kitapla aynı başlığı taşır; uzun süre istenmemiş adres ilk isteyene en çok bir haftalık eski yanıtı verebilir.
- **`robots.txt` içindeki `/api/` yasağı** durur.
- **`/api/durum` herkese açıktır.** Gizli bilgi, yetki listesi ve hata metni taşımaz; Shopify'a en çok dakikada bir sorar.
- **Telefonda kenar okları 30 × 52 px:** daha genişi sayfanın kenar sütununu örter, sayfa kaydırarak da çevrilir. Yatay tutulan telefonda yazı 4 kat yakınlaşmada yaklaşık 9 px'tir.
- **Tam okuma için toplu işlem** (`bulkOperationRunQuery`) uygulamanın yetkisiyle açılmaz; eşitleme onsuz çalışır.
- **Vercel yayını testleri beklemez.** Beklemesi istenirse: Vercel'de Production Branch `yayin` yapılır, `test.yml`'a testler geçince `main`'i `yayin`'a ileri saran bir iş eklenir (`contents: write`), `katalog-pdf` ve `/api/durum` denetimi `yayin`'a göre ayarlanır. Uygulanmadı.
- **Kurulmayan özellikler ve nedeni:** yeni ürün işareti (veride eklenme tarihi yok, eşitleme dondurulmuş), uyumlu ürünler, malzeme / gıdaya uygunluk, koli ebatı (Shopify'da veri girilmeli), sektör sürümleri (koleksiyonlar ürün kategorisi), ilgi ölçümü (ölçüm hizmeti açılmalı), 2B barkod (izlenecek konu).
- **Etiket adları** süzgeçte Shopify'daki gibi görünür ("Avansas", "Ambalajcim", "Kullan At Pazarı", "Ambalaj Pazarı", "En Çok Satan!" dahil). Gizleme kuralı istenirse sahip karar verir.

Bu listeden düşenler (23–24 Aralık'ta yapıldı): liste görünümünün paylaşım önizlemesi ve `canonical` adresi, `/api/durum`'un her istekte Shopify'a sorması, paylaşım açıklaması ile kapaktaki tür sayısının farklı okunması.

## Tarihçe

### 3 Aralık 2026 · İlk istekler
Sahip: v4 düzeni kalsın, renk harf bantlarından gelsin, kapak siyah-sarı olsun; veri sürekli aksın; hiçbir ürün dışarıda kalmasın; "Heyzine gibi" kısa bir kodla Shopify sayfasına gömülsün, sayfa çevrilsin, PDF insin; daha çok görsel, daha etkileşimli, daha renkli.

### 4 Aralık · Düzeni yalnız Shopify belirler
Bölüm = `productType`, grup = `vendor` oldu; `site_menu.txt` ve `tur_esleme.json` silindi. Aile mantığı yalnız satırların nasıl gruplandığını belirler, ürünün yerini ya da görünürlüğünü belirlemez. Adres, telefon ve e-posta `veri/kaynak/iletisim.json`'dan her yere yazılır. Telefonda ok karakteri renkli emoji olarak çiziliyordu: bütün oklar satır içi SVG oldu, test karakteri yasaklar.

### 4 Aralık · Tasarım turları
Sekiz tema, on kapak ve altı palet denendi. Kararlar:
- **Görsel'den** yalnız içerik sayfasındaki tür başlığı beğenildi, "renkler karışık" bulundu. **Canlı**'nın kapaktaki ürün ızgarası reddedildi. **Klasik**'in bant açılışı beğenildi.
- **Rubikap** kataloğu ve satır satır düzen en çok beğenilen referans oldu. **Yatay**'ın düzeni beğenildi ama dikey A4 istendi; boydan boya dikey fotoğraf paneli istenmedi. **Ürün kartı** reddedildi: "Kocaman kartlar istemiyorum, hep satır."
- Varsayılan **Atmosfer** oldu. v2 (`oneriler/atmosfer-v2-sartname.md`): yalnız satır, bir ürün sayfada öne çıkabilir, "yarısı fotoğraf olmasın" (kapak). v3 (`oneriler/atmosfer-v3-sartname.md`): Sade kapak, üçlü palet, renkli tür bantları, satır başına görsel, tek çizgi türü.
- v3 düzeltmeleri: görsel kutularının zemini kaldırıldı, zemin görselden örneklenir (`site/zemin.js`); öne çıkan satıra ince çizgi; zebra `#FAFAFA`; marka başlığında kenar çubuğu; çizgi basamağı tür = renkli bant, marka = kenar çubuğu, aile = siyah çizgi, satır = zebra. Her satırda "Mağazada gör" bağlantısı kalır.

Denenen her tasarım, durumu ve gerekçesiyle `arsiv-tasarim/tasarimlar.html`'dedir.

### 4 Aralık · İnceleme düzeltmeleri
- İçindekiler tek sayfa; türün ürün sayısı ve altta "nasıl okunur" şeridi.
- PDF gezilebilir: yer imleri, iç bağlantılar, tarihli belge başlığı.
- Yedek çizim sayacı: sessizce yedeğe dönen çizim sayılır, PDF yayımlanmaz.
- Katalog yılı ayar dosyasından.
- Aynı satırların iki tabloda yinelenmesi giderildi: önce tek tablo ve iki satırlı başlık denenir (etikete en az 40 mm kalıyorsa). 151 → 145 sayfa.
- Koleksiyon eşitlemesini kaldırma önerisi sahibin sözüyle iptal edildi.

### 4 Aralık · İndirilebilir PDF
Sahip: "PDF indir telefonda şak diye insin." Baskı sayfasını telefonda açmak yavaştı ve indirme değil yazdırma penceresi çıkıyordu; Vercel işlevi de üretemez (yanıt sınırı, Chrome yok). PDF GitHub Actions'ta üretilip sürüm dosyası olarak sunuldu. O günkü ölçüm: 72,9 MB → 9,0 MB, 151 sayfa.

### 5 Aralık · Görsel listeleri, künye, daraltma
Görsel ölçüm listeleri günlük iş akışına bağlandı. Künyesiz panel kaldırıldı. Sahip: "sol tarafa görsel koymamana rağmen enden kısaltmışsın; madem kısalttın görsel koy, görsel koymuyorsan kısaltma". Yanında görsel olmayan aile daraltılmaz oldu. (Dar kolon ve sağ panel düzeni ertesi gün kademe kuralıyla değişti.)

### 5 Aralık · Güncellik
Sahip: "sürekli güncelleniyor mu, şu an güncel değil; bir de yüklenmesi çok uzun sürüyor". Ölçüm: 15 saat kimse girmemişken ilk istek 28 saatlik kopyayı gösterdi. Yapılanlar: sayfa isteği canlı veriyi 9 sn'ye dek bekler; açık katalog kendini yeniler; acil durum kopyası her gün yenilenir; PDF sürüm değişince üretilir. GitHub zamanlayıcısı bu depoda güvenilmez çıktı (saatlik iş 14 saatte 2 kez, 5 dakikalık iş 50 dakikada 0 kez); bunun yerine kendini sürdüren `nobet` kuruldu. Anahtarlı PDF tetiği (`canli/pdf_tetik.py`) hiç kullanılmadı, 23 Aralık'ta silindi.

### 6 Aralık · Açılış hızı
Sahip: "telefonda da bilgisayarda da biraz yavaş". QR matrisi sunucudan, istek sayfanın başında, iki aşamalı açılış, tek küçük logo. Kapağın görünmesi: yavaş 4G telefonda 4,7 → 1,8 sn, hızlı 4G'de 1,4 → 0,65 sn, bilgisayarda 0,9 → 0,5 sn. QR kitaplığına bırakılmadı: aynı adres için bir boy büyük QR üretiyor, baskıda kareler küçülürdü. Sayfa çevirme akıcılığı ölçülmedi.

### 6 Aralık · Veriye göre kademe (S1)
Beş seçenek gerçek sayfalarda gösterildi, sahip S1'i seçti. 143 → 114 sayfa; 307 ailenin 178'i yarım, 41'i orta, 88'i tam. Basılan satırlar aynı.

### 6 Aralık · 2027 özellikleri
Sahip: "tüm özellikleri ekle". Kuruldu: sipariş listesi (iki görünümde ortak), yazım hatasına dayanıklı ve eş anlamlı arama, kamerayla barkod (yalnız `BarcodeDetector` olan tarayıcıda; gömülü kipte yok), telefonda liste görünümü önerisi, makine çıktıları, ana ekrana ekleme ve çevrimdışı açılma. Kurulmayanlar yukarıdaki listededir.

### 6 Aralık · Adet kuralı
Koli içi 534 satırda vardı, 448 satıra daha geldi. Çelişen tek veri "Rubikap Exclusive Prisma" (açıklamada 36 ve 24, Adet değerleri 1 ve 30): kural gereği 30 yazılır. Sahibin onayıyla `esitle.py`'de yalnız `SEMA` 2'den 3'e çıktı.

### 6 Aralık · Genel gözden geçirme
Sahip: "genel bir elden geçir her şeyi, mobil uyumuna bak, liste görünümünü incele, her şeyi bir toparla". Çift dokunuşla yakınlaştırma (yazı en az 11,5 px olana dek, en çok 4 kat), güvenli alanlar, 40 px dokunma hedefleri, sığmayan tabloda önce sıkışma sonra yana kayma, kaydırma konumunun korunması, kart ve panelde klavye odağı. Kesilen metin hücresi 7 → 0. Kitaptan mağazaya giden bağlantı `utm_medium=kitap`, PDF'ten giden `pdf` taşır.

### 6 Aralık · Tasarım arşivi yayından çıkarıldı
Arşiv, reddedilen tasarımları gerekçeleriyle müşteriye gösteriyordu. Sayfa `arsiv-tasarim/` klasörüne taşındı; yalnız yerel sunucuda açılır.

### 6 Aralık · Toptan giriş
Sahip dalı önizlemede denedi, "Evet, canlıya al" dedi. İlk sürüm Shopify'ın kodlu girişini kullanıyordu; sahip tek ekran istedi, `eposta` kipi yazıldı. Bu mağazada katalog pazar üzerinden bağlıdır (`MarketCatalog`): `companyLocation.catalogs` boş döner, katalog `catalogs(query: "company_location_id:…")` aramasıyla bulunur; kod ikisine de bakar. Fiyatlı kitap 115 yerine 135 sayfaydı. Sepet sütunu 5 mm olunca kitap 2 sayfa uzuyordu, 4 mm seçildi.

### 7 Aralık · Gömülü giriş, girişsiz talep
Tarayıcılar çerçevede başka sitenin çerezini göndermediği için oturum başlıkla taşındı. Girişsiz talep canlıya sahibin sözüyle alındı ("sen canlıya al deniyim"). İlk gerçek taslakta (#D29) bilgiler notta kalmıştı: müşteri kaydı, telefon ve vergi alanları eklendi. `write_customers` yetkisi "Evet, ekle" onayıyla istendi (uygulama sürümü `toptan-katalog-5`).

### 11 Aralık · Gömülü kipte kitap
Mağaza sayfası `liste.html?gomulu=1` gömüyor; bu adres artık kitaba gider, kitabın liste düğmesi `g=liste` ekler.

### 23–24 Aralık · İnceleme paketleri A, B, C
Sahip: "her şeyin üzerinden bi geç bakalım", sonra "A B ve C bu üçünü ypamanı stiyorum".
- **A (hatalar):** gömülü katalogda mağaza sayfası kayar; tür açılınca üst sayfa kaymaz; form gönderilirken kapanmaz; belirsiz sonuçta talep bir kez yinelenir; okunamayan yineleme denetimi siparişi durdurur; bir okuma hatası giriş düğmesini gizlemez; fiyat isteği yinelenir; barkod okuyucunun Enter'ı doğru sonucu açar; bozuk `%` adresi sayfayı bozmaz; yarım tarama kataloğu küçültmez; harf altları kesilmez; PDF yüklemesi boşluk bırakmaz ve sürüm etiketi basılan kitabındır.
- **B (kullanım):** arama tür adını öne alır; sipariş listesi düğmesi her genişlikte; yapışık üst çubuk; Geri tuşu katmanı kapatır; "Nasıl sipariş verilir" bugünkü akış; kartta paket ve koli bilgisi; formlarda kişisel veri satırı; bant sonunda boş sayfa kalmaz; bulanık fotoğraf kullanılmaz.
- **C (altyapı):** `/api/durum` sadeleşti ve önbelleklendi; ETag / 304; girişsiz talepte ortak fren; ürün değişmeyen günde otomatik commit yok; dar kolon ve sağ panel kodu ile **sekiz eski tema, kullanılmayan kapaklar ve paletler, komut satırı araçları** kaldırıldı (son bulundukları kayıt `c868cf7`). Yayındaki kitap ve liste çıktısı aynı kaldı. Yeniden görmek için o kayıt açılıp yerel sunucu çalıştırılır.
- Sahibin Shopify'da düzelteceği veri: yinelenen stok kodları ve türü girilmemiş ürünler (`/api/durum` > `uyarilar`).

## Gerçek mağazada denenenler

| Özellik | Durum |
|---|---|
| E-postayla giriş ve fiyatlar | çalıştı (6 Aralık; sahip: "Denedim, açıldı") |
| Firma siparişi (`i=siparis`) | çalıştı: taslak #D23, şirket ve konum doğru, fiyatı Shopify uyguladı |
| Girişsiz talep | çalıştı: #D29 (7 Aralık). E-posta kayıtlı değilse Shopify, taslağın e-posta alanından müşteriyi kendisi açar (telefonsuz, etiketsiz); bu yüzden müşteri taslaktan önce açılır. Sahip yeni akışı 11 Aralık'ta doğruladı |
| Başvuru formu | çalıştı (7 Aralık 22:45): şirket, kişi, adres ve vergi alanı dolu |
| Gömülü kipte giriş | başka sitedeki çerçevede ve uydurma adresle denendi; gerçek firma e-postasıyla mağaza sayfasında denenmesi sahibe bırakıldı |
| Denenmedi | kademeli fiyatı ya da miktar kuralı olan ürün; kayıtlı müşteriyle başvuru (`companyAssignCustomerAsContact`); taslakla yedek başvuru; talepte 0 TL'lik özel satır; Shopify'ın kodlu girişi yayında (önizlemede çalıştı) |

## Shopify uygulaması

Dev Dashboard'da "Toptan Katalog". Ayarın kopyası `shopify-uygulama/shopify.app.toml` (gizli değer yok).
- Yayımlama: `shopify app deploy --no-release --version AD`, sahibin onayıyla `shopify app release --version=AD` (Node 22.12+).
- Yetkiler: `read_products`, `read_publications`, `read_companies`, `write_companies`, `read_customers`, `write_customers`, `customer_read_customers`, `customer_read_companies`, `read_draft_orders`, `write_draft_orders`. `customer_read_locations` diye bir yetki yoktur.
- Dönüş adresleri (yalnız kodlu giriş için) dosyada kayıtlıdır; yeni adres yeni sürüm ister, yalnız HTTPS.
- Vercel'de üç Shopify değişkeni Production ve Preview'da tanımlıdır; dal önizlemeleri Vercel girişiyle korunur ve mağaza sayfasına gömülemez.

# Alaçam Dağıtım canlı ürün kataloğu

Shopify mağazasındaki güncel üründen kendiliğinden üretilen, sayfa çevirmeli web kataloğu. Shopify'da durumu ACTIVE olan her ürün (ve yalnızca onlar) katalogda görünür; elle yeniden üretme gerekmez.

Düzeni yalnız Shopify belirler: bölüm = ürün türü (productType), grup = marka (vendor), ikisi de Türkçe A–Z. Türler baş harflerine göre 8 renkli harf bandına ayrılır (A–B, C–J, K, L–P, R–S, Ş, T–Z, türü girilmemiş). Bir ürünün yerini değiştirmek için Shopify'da türünü ya da markasını değiştirin.

- Kitap görünümü: `/`
- Liste görünümü: `/liste.html`
- Shopify sayfasına gömme: `site/GOMME.md`
- Tanı: `/api/durum`
- PDF: `/katalog.pdf` (ürünler ya da kod değişince kendiliğinden yenilenir; aşağıda **PDF**)
- Mimari ve sözleşmeler: `CANLI-MIMARI.md`

## Vercel kurulumu
1. vercel.com/new → `alacam-dagitim-web-katalog` deposunu içe aktar.
2. Root Directory boş (depo kökü) kalsın. Framework: Other. Build komutu yok.
3. Environment Variables bölümüne, eski `alacam-katalog` projesindeki değerlerle şu üçünü ekle:
   `SHOPIFY_SHOP`, `SHOPIFY_CLIENT_ID`, `SHOPIFY_CLIENT_SECRET`
4. Deploy.

Değişkenler eksikse ya da Shopify'a ulaşılamazsa katalog depodaki son canlı kopyayla (`veri/yedek/urunler.json`) çalışır ve bunu ekranda belirtir.

## Yerelde çalıştırma
```bash
python3 -I scripts/yerel_sunucu.py
```
`http://127.0.0.1:8780` adresinde açılır. Proje kökünde `.env` dosyası varsa (üç Shopify değişkeni) canlı veriyle, yoksa yedek veriyle çalışır.

## Testler
```bash
python3 -I scripts/test_dayaniklilik.py
python3 -I scripts/test_ureticiler.py
python3 -I scripts/test_esitleme.py
python3 -I scripts/test_toptan.py
```
`--tarayici` ile `test_ureticiler.py` kataloğu (herkese açık ve fiyatlı düzen) ve eski tasarımları headless Chrome'da da denetler: taşan blok, kesilen yazı, alt bilgiyle çakışma (Chrome yolu: `CHROME` ortam değişkeni, yoksa macOS yolu, yoksa PATH'teki `google-chrome` / `chromium`).

### Testler (CI)
`.github/workflows/test.yml` dört takımı (`test_dayaniklilik.py`, `test_esitleme.py`, `test_toptan.py`, `test_ureticiler.py --tarayici`) `main`'e her push'ta ve her çekme isteğinde Python 3.9 + koşucunun Chrome'uyla çalıştırır (en çok 20 dk; yeni push eskisini iptal eder). Push'tan sonraki PDF üretimi bu sonucu bekler: testler geçmezse yeni PDF yayımlanmaz (yoklamayla ve elle başlatılan üretim etkilenmez).
**Vercel ise her push'u testlerden bağımsız olarak yayına alır.** İsteğe bağlı sonraki adım (uygulanmadı):
1. Vercel → Settings → Git → Production Branch `main` yerine `yayin` yapılır.
2. `test.yml`'a, testler geçince `main`'i `yayin`'a fast-forward eden bir iş eklenir (`contents: write`).
3. Böylece yalnız testi geçen commit'ler üretime çıkar; `main`'e push önizleme yayını olur.
4. `katalog-pdf` push tetiklemesi ve `/api/durum` denetimi `yayin`'a göre ayarlanır.

## PDF
"PDF indir" düğmesi `/katalog.pdf` adresini indirir. Dosya GitHub Actions'ta (`.github/workflows/katalog-pdf.yml`) yayındaki baskı sayfasından (`index.html?yazdir=1`) headless Chrome ile üretilir, 20 MB'ı aşarsa görselleri 150 dpi JPEG'e indirilir ve `katalog-pdf` sürümüne `alacam-dagitim-katalog.pdf` olarak yüklenir; `vercel.json` `/katalog.pdf`'i oraya yönlendirir.
- Ne zaman: yayındaki veri ya da kod sürümü PDF'inkinden farklı olunca (`nobet` iş akışı 5 dakikada bir bakar; değişiklik yoksa üretilmez), `main`'e her push'ta (`test` iş akışı geçtikten ve Vercel yayınından sonra; testler geçmezse üretilmez) ve elle.
- Sürüm notundaki veri ve kod sürümü basılan kitabın kendisinden okunur; sayfa yayındaki sürümle aynı değilse yeniden yüklenir, yine tutmazsa basılmaz.
- Yükleme (`scripts/pdf_yukle.py`): yeni dosya geçici adla yüklenip boyutu doğrulanır, sonra eskisiyle ad değiştirir; hata olursa eski PDF yerinde kalır.
- Elle yeniden üretmek: GitHub → **Actions** → **katalog-pdf** → **Run workflow**.
- Ürün sayısı Shopify'la eşit değilse (`/api/durum` > `esit`), sayfada hata varsa ya da sayfa sayısı tutmazsa iş akışı başarısız olur ve eski PDF yerinde kalır.
- GitHub, herkese açık depoda 60 gün commit olmazsa zamanlanmış iş akışını kapatır; acil durum kopyasının haftalık commit'i bunu önler. Yine de kapanırsa yeniden açmak: Actions → katalog-pdf → **Enable workflow** (ya da `gh workflow enable katalog-pdf.yml`), ardından **Run workflow**.
- Yerelde: `node --experimental-websocket scripts/pdf_uret.mjs --cikti cikti/katalog-ham.pdf` ve `python3 scripts/pdf_sikistir.py cikti/katalog-ham.pdf cikti/katalog.pdf` (`pip install pymupdf`). Ayrıntı: `CANLI-MIMARI.md` > "İndirilebilir PDF".

## Acil durum kopyası
`veri/yedek/urunler.json` yalnızca canlı Shopify verisinin kopyasıdır: `python3 -I scripts/yedek_guncelle.py` yayındaki `/api/katalog?p=veri`'yi indirir (tam okuması bitmiş Shopify verisi değilse dosyaya dokunmaz). `gorsel-olcum` iş akışı bunu her gün çalıştırır; dosya yalnız ürünler değiştiyse ya da kopya 7 günden eskiyse yazılır (hemen yazmak için `--zorla`).

## Kutu ölçüleri
`veri/kutu_olculeri.csv` dosyası eklenirse koli ebatı, brüt ağırlık ve palet içi değerleri kataloğa kendiliğinden girer. Biçim: `veri/kutu_olculeri.ornek.csv` (`;` ayraçlı; başlık + iki uydurma örnek satır). Eşleme sırasıyla `stok_kodu`, `barkod`, (`handle`, `varyant`); okunan değerler `koli_ebati_cm`, `koli_brut_kg` (ondalık virgül olabilir), `palet_ici`. Örnek satırları silip gerçek değerleri yazın ve dosyayı `kutu_olculeri.csv` adıyla kaydedin.

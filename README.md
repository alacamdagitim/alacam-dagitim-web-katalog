# Alaçam Dağıtım canlı ürün kataloğu

Shopify mağazasındaki güncel üründen kendiliğinden üretilen, sayfa çevirmeli web kataloğu. Shopify'da durumu ACTIVE olan her ürün (ve yalnızca onlar) görünür; elle yeniden üretme gerekmez. Bir ürünün yerini değiştirmek için Shopify'da türünü ya da markasını değiştirin.

| Adres | Açılan |
|---|---|
| `/` | Kitap görünümü |
| `/liste.html` | Liste görünümü |
| `/katalog.pdf` | Hazır PDF |
| `/urunler`, `/urunler.json` | Bütün ürünler, düz sayfa ve JSON (yalnız yayında; yerelde `/api/katalog?p=duz`, `?p=besleme`) |
| `/api/durum` | Tanı: `urun_sayilari.esit` `true` olmalı |

Belgeler:
- `CANLI-MIMARI.md`: katalog bugün nasıl çalışır (veri akışı, uçlar, düzen, toptan giriş, iş akışları, yayın denetimi)
- `KARARLAR.md`: sahibin kararları, bilerek dokunulmayanlar, tarihçe
- `site/GOMME.md`: Shopify sayfasına gömme
- `canli/toptan/SOZLESME.md`: toptan giriş ve sipariş uçlarının sözleşmesi

## Kurulum (Vercel)

1. vercel.com/new → `alacam-dagitim-web-katalog` deposunu içe aktar.
2. Root Directory boş, Framework "Other", derleme komutu yok.
3. Ortam değişkenleri: `SHOPIFY_SHOP`, `SHOPIFY_CLIENT_ID`, `SHOPIFY_CLIENT_SECRET`.
4. Deploy.

Değişkenler eksikse ya da Shopify'a ulaşılamazsa katalog depodaki acil durum kopyasıyla (`veri/yedek/urunler.json`) çalışır ve bunu ekranda belirtir.

## Yerelde çalıştırma

```bash
python3 -I scripts/yerel_sunucu.py
```

`http://127.0.0.1:8780` adresinde açılır. Proje kökünde `.env` varsa (üç Shopify değişkeni) canlı veriyle, yoksa acil durum kopyasıyla ve uydurma fiyatlı deneme girişiyle çalışır.

## Testler

```bash
python3 -I scripts/test_dayaniklilik.py
python3 -I scripts/test_esitleme.py
python3 -I scripts/test_toptan.py
python3 -I scripts/test_ureticiler.py --tarayici
```

`--tarayici`, kitabı (herkese açık ve fiyatlı düzen) headless Chrome'da ölçer: taşan blok, kesilen yazı, alt bilgiyle çakışma. Chrome'un yeri `CHROME` ortam değişkeniyle verilebilir. Aynı dört takım `main`'e her push'ta ve her çekme isteğinde GitHub'da çalışır. **Vercel push'u testleri beklemeden yayına alır**; göndermeden önce testleri yerelde çalıştırın.

## PDF

PDF'i GitHub Actions üretir (`katalog-pdf`): ürünler ya da kod değişince kendiliğinden, istenirse elle (Actions → **katalog-pdf** → **Run workflow**). Üretim reddedilirse eski PDF yerinde kalır. Yerelde (Node 22+, `pip install pymupdf`):

```bash
node scripts/pdf_uret.mjs --cikti cikti/katalog-ham.pdf
python3 scripts/pdf_sikistir.py cikti/katalog-ham.pdf cikti/katalog.pdf
```

## Elle düzenlenen dosyalar

- `veri/kaynak/iletisim.json`: telefon, adres, e-posta, çalışma saatleri
- `veri/kaynak/tasarim.json`: katalog yılı (`katalog_yili`), sipariş sayfasının fotoğrafı
- `veri/kutu_olculeri.csv` (isteğe bağlı): koli ebatı, brüt ağırlık, palet içi. Biçim ve örnek satırlar `veri/kutu_olculeri.ornek.csv`'dedir (`;` ayraçlı). Satırlar sırasıyla `stok_kodu`, `barkod`, (`handle`, `varyant`) ile eşlenir.

`veri/yedek/urunler.json` ve görsel ölçüm listelerini `gorsel-olcum` iş akışı yazar; elle düzenlenmez.

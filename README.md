# Alaçam Dağıtım canlı ürün kataloğu

Shopify mağazasındaki güncel üründen kendiliğinden üretilen, sayfa çevirmeli web kataloğu. Shopify'da durumu ACTIVE olan her ürün (ve yalnızca onlar) katalogda görünür; elle yeniden üretme gerekmez.

Düzeni yalnız Shopify belirler: bölüm = ürün türü (productType), grup = marka (vendor), ikisi de Türkçe A–Z. Türler baş harflerine göre 8 renkli harf bandına ayrılır (A–B, C–J, K, L–P, R–S, Ş, T–Z, türü girilmemiş). Bir ürünün yerini değiştirmek için Shopify'da türünü ya da markasını değiştirin.

- Kitap görünümü: `/`
- Liste görünümü: `/liste.html`
- Shopify sayfasına gömme: `site/GOMME.md`
- Tanı: `/api/durum`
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
```

## Acil durum kopyası
`veri/yedek/urunler.json` yalnızca canlı Shopify verisinin kopyasıdır: `python3 -I scripts/yedek_guncelle.py` yayındaki `/api/katalog?p=veri`'yi indirir (tam okuması bitmiş Shopify verisi değilse dosyaya dokunmaz).

## Kutu ölçüleri
`veri/kutu_olculeri.csv` dosyası eklenirse (sütunlar `veri/katalog_satirlar.csv` ile aynı) koli ebatı, brüt ağırlık ve palet içi değerleri kataloğa kendiliğinden girer.

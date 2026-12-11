# Kataloğu Shopify sayfasına gömme

Katalog kendi adresinde çalışır (ör. `https://KATALOG-ADRESI/`). Shopify'a iki yoldan eklenir:
bir sayfanın içine **gömerek** (sayfalar mağazanın içinde çevrilir) ya da menüden **bağlantı vererek**
(katalog kendi sekmesinde, tam ekran açılır). Aşağıdaki örneklerde `KATALOG-ADRESI` yazan yere
kataloğun gerçek alan adını yazın (başında `https://`, sonunda `/` olmadan, ör. `katalog.alacamdagitim.com`).

## 1. Basit gömme (önerilen)

Sayfanın içine bu kodu yapıştırın. Katalog sayfa genişliğine uyar, yüksekliği ekranın %85'idir;
telefonda tek sayfa, bilgisayarda çift sayfa gösterir.

```html
<div style="position:relative;width:100%;height:85vh;min-height:520px;max-height:960px">
  <iframe src="https://KATALOG-ADRESI/?gomulu=1"
    title="Alaçam Dağıtım Ürün Kataloğu"
    style="position:absolute;inset:0;width:100%;height:100%;border:0"
    allow="fullscreen" allowfullscreen loading="lazy"></iframe>
</div>
```

- `?gomulu=1` gömülü kipi açar: logo yerine küçük amblem görünür, yalnız ince araç çubuğu kalır; bağlantılar yeni sekmede açılır. Kamerayla barkod okutma düğmesi gömülü çerçevede gösterilmez (çerçevenin kamera izni yoktur). **Firma girişi** düğmesi gömülü katalogda da vardır; firma e-postasını yazınca toptan fiyatlar çerçevenin içinde açılır.
- `allowfullscreen` sayesinde katalogdaki **tam ekran** düğmesi çalışır. (Bu satır silinirse düğme kataloğu yeni sekmede açar.)
- Ürün bağlantıları ve "Mağazada gör" düğmeleri **yeni sekmede** açılır; müşteri katalogdan çıkmış olmaz.

## 2. Yüksekliği kendiliğinden ayarlanan gömme

Katalog, bulunduğu genişlikte en iyi görünen yüksekliği sayfaya bildirir. Aşağıdaki küçük betik bu
bilgiyi alıp çerçeveyi o yüksekliğe getirir (en çok ekran yüksekliğinin %92'si). Boş alan kalmaz.

```html
<div id="alacam-katalog" style="position:relative;width:100%;height:85vh;min-height:520px">
  <iframe src="https://KATALOG-ADRESI/?gomulu=1"
    title="Alaçam Dağıtım Ürün Kataloğu"
    style="position:absolute;inset:0;width:100%;height:100%;border:0"
    allow="fullscreen" allowfullscreen loading="lazy"></iframe>
</div>
<script>
window.addEventListener("message", function (e) {
  if (e.origin !== "https://KATALOG-ADRESI") return;
  var d = e.data && e.data.alacamKatalog;
  if (!d || !d.yukseklik) return;
  var kutu = document.getElementById("alacam-katalog");
  kutu.style.height = Math.min(d.yukseklik, Math.round(window.innerHeight * 0.92)) + "px";
  kutu.style.minHeight = "0";
});
</script>
```

`KATALOG-ADRESI` iki yerde geçer; ikisini de değiştirin. Betik yalnız kataloğun kendi adresinden gelen
mesajı dinler, başka hiçbir şey yapmaz. Temanız sayfa içeriğindeki `<script>` etiketini siliyorsa 1. yolu
kullanın ya da kodu tema düzenleyicideki **Özel Liquid** bölümüne yapıştırın (aşağıya bakın).

## 3. Shopify'da nereye yapıştırılır

1. Shopify yönetimi › **Online Mağaza** › **Sayfalar** › **Sayfa ekle**.
2. Başlık yazın (ör. "Ürün Kataloğu").
3. İçerik alanının araç çubuğunda **HTML'yi göster** düğmesine (`<>` simgesi) basın.
4. Yukarıdaki kodlardan birini yapıştırın, yeniden `<>` düğmesine basmadan **Kaydet**'e basın.
5. Sayfayı görüntüleyip kataloğun açıldığını kontrol edin.

Tema düzenleyiciyle (Online Mağaza › Temalar › **Özelleştir**) bir sayfaya **Özel Liquid** bölümü ekleyip
kodu oraya da yapıştırabilirsiniz; bu yol betikleri her temada korur.

## 4. Gömmek yerine menüden bağlantı

Kataloğu tam ekranda, kendi sekmesinde açmak isterseniz:

Shopify yönetimi › **Online Mağaza** › **Gezinme** › **Ana menü** › **Menü öğesi ekle**:
ad: `Katalog`, bağlantı: `https://KATALOG-ADRESI/` › **Kaydet**.

## Kullanışlı adresler

| Adres | Açılan |
|---|---|
| `https://KATALOG-ADRESI/` | Sayfa çevirmeli katalog (kapak) |
| `https://KATALOG-ADRESI/#s26` | 26. sayfa (`?s=26` de olur) |
| `https://KATALOG-ADRESI/#bant-3` | 3. harf bandının (K) açılışı; bantlar: 1 A–B, 2 C–J, 3 K, 4 L–P, 5 R–S, 6 Ş, 7 T–Z, 8 türü girilmemiş |
| `https://KATALOG-ADRESI/#t-surup` | Bir ürün türünün başladığı sayfa (adres: Shopify'daki tür adının küçük harfli, Türkçe harfsiz yazımı) |
| `https://KATALOG-ADRESI/liste.html` | Liste görünümü (arama, harf bantları ve türler). Gömülü kipte (`liste.html?gomulu=1`) varsayılan kitap görünümüdür: adres kitaba gider; gömülü listeyi açmak için `liste.html?gomulu=1&g=liste` ya da bir bant / tür adresi (`liste.html?gomulu=1#/b3`) kullanılır. |
| `https://KATALOG-ADRESI/liste.html#/b3` | Liste görünümünde 3. harf bandı (`liste.html?bant=3` de olur) |
| `https://KATALOG-ADRESI/liste.html#/t/surup` | Liste görünümünde bir tür (`liste.html?tur=surup` de olur) |
| `https://KATALOG-ADRESI/katalog.pdf` | Hazır katalog PDF'i (katalog değiştikçe kendiliğinden yeniden üretilir, telefonda doğrudan iner; "PDF indir" düğmesi bunu açar) |
| `https://KATALOG-ADRESI/index.html?yazdir=1` | Yazdırma / PDF olarak kaydetme sayfası (`?tema=` / `?kapak=` / `?renk=` verilmiş tasarımlarda "PDF indir" bunu açar) |
| `https://KATALOG-ADRESI/?tema=klasik` | Kataloğu başka bir tasarımla açar: `atmosfer` (varsayılan), `secki`, `satir`, `urunkarti`, `yatay` (yatay sayfa), `canli`, `klasik`, `vitrin`, `gorsel` (liste görünümünde `liste.html?tema=klasik`; gömülü kodda `?gomulu=1&tema=klasik`) |
| `https://KATALOG-ADRESI/?kapak=serit&renk=gecis` | Kapak (`atmosfer`, `sade`, `serit`, `kartlar`) ve renk (`marka`, `sakin`, `gecis`, `canli`) seçimi; her temayla birleşir, gömülü (`?gomulu=1&…`) ve baskı (`?yazdir=1&…`) kipinde de geçer. |

Varsayılan tasarım `veri/kaynak/tasarim.json` dosyasında (`"varsayilan": "atmosfer"`), iletişim bilgileri
`veri/kaynak/iletisim.json` dosyasında durur; ikisi de elle düzenlenebilir.

Gömülü kodda da aynısı geçerlidir: `src="https://KATALOG-ADRESI/?gomulu=1#t-surup"` sayfayı doğrudan
Şurup türüyle açar.

Katalog Shopify'daki ürün türüne ve markaya göre dizilir: bir ürünün türünü ya da markasını Shopify'da değiştirmek
onu katalogda yeni yerine taşır.

Katalog takip ya da analiz kodu kullanmaz. Firma girişi gömülü katalogda da çalışır: oturum çerezle değil, sekme açık kaldıkça
tarayıcının oturum belleğinde tutulur (sekme kapanınca biter). Kataloğun kendi adresinde giriş bir oturum çerezi kullanır. Ürün görselleri Shopify'ın kendi görsel sunucusundan
(`cdn.shopify.com`) gelir. Mağazada yapılan değişiklikler kataloğa birkaç dakika içinde kendiliğinden yansır.

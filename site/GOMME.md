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

- `?gomulu=1` kataloğun kendi logo satırını kaldırır, yalnız ince araç çubuğu kalır.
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

Shopify yönetimi › **Online Mağaza** › **Gezinme** › **Ana menü** › **Menü öğesi ekle** →
ad: `Katalog`, bağlantı: `https://KATALOG-ADRESI/` › **Kaydet**.

## Kullanışlı adresler

| Adres | Açılan |
|---|---|
| `https://KATALOG-ADRESI/` | Sayfa çevirmeli katalog (kapak) |
| `https://KATALOG-ADRESI/#s26` | 26. sayfa (`?s=26` de olur) |
| `https://KATALOG-ADRESI/#b03` | 03. bölümün açılışı |
| `https://KATALOG-ADRESI/liste.html` | Liste görünümü (arama, bölümler) |
| `https://KATALOG-ADRESI/liste.html#/03` | Liste görünümünde 03. bölüm |
| `https://KATALOG-ADRESI/index.html?yazdir=1` | Yazdırma / PDF olarak kaydetme sayfası |

Gömülü kodda da aynısı geçerlidir: `src="https://KATALOG-ADRESI/?gomulu=1#b03"` sayfayı doğrudan
03. bölümle açar.

Katalog çerez, takip ya da analiz kodu kullanmaz. Ürün görselleri Shopify'ın kendi görsel sunucusundan
(`cdn.shopify.com`) gelir. Mağazada yapılan değişiklikler kataloğa birkaç dakika içinde kendiliğinden yansır.

/* Alaçam Dağıtım · sipariş listesi (kitap görünümü ve liste görünümü; stiller sepet.css)
   Okur bir ürün satırına dokunur: alttan kart açılır (görsel, aile, ad, stok kodu, miktar), "Listeye ekle" ile ürün listeye girer.
   Liste WhatsApp'a ya da e-postaya hazır mesaj olarak gider (adresler sayfadaki iletişim bölümünden) ya da panoya kopyalanır. Fiyat yok, üyelik yok:
   liste yalnız bu cihazda (localStorage) durur. Sunucuya yalnız okur "Siparişi gönder" derse gider: girişsiz sipariş talebi (site/toptan.js
   talepAc: firma bilgisi formu; liste Shopify'a taslak sipariş düşer, yanıtta fiyat yoktur). Düğme yalnız sunucu açık dediğinde çizilir (i=ben "talep").
   Yalnız ortak.js'e bağımlıdır (kitap.js ve liste.js'e değil); sayfaların HTML'ini okur (table.lt satırı, işaret tablosu hücresi, tek ürün satırı).
   Giriş düğmesi her genişlikte vardır, liste boşken de: kitapta üst çubuk; listede üst çubuk, dar ekranda alt çubuk (#l-alt-sepet).
   Miktarın ne olduğu (1 paket = kaç adet, koli içi) yalnız satırda yazıyorsa gösterilir (paketBilgisi); yazmıyorsa hiçbir şey eklenmez.
   İki görünüm aynı listeyi paylaşır (aynı anahtar): kitapta eklenen ürün liste görünümünde de işaretlidir.
   Görsele dokunmak galeriyi, satır sonundaki ok mağazayı eskisi gibi açar. Fiyatlı düzende okun ardındaki sepet düğmesi (button.se-b)
   satırın içindedir: tıklanınca (Enter / Boşluk dahil) satırın kartı açılır. Baskı kipinde (?yazdir=1) çalışmaz.
   Firma girişi "toptan" ise (site/toptan.js, AlacamToptan; yüklenmezse ya da giriş yoksa yukarıdaki davranış aynen sürer):
   kart birim fiyatı, kademeleri, miktar kuralını (en az / artış / en çok), satır tutarını ve paket / koli seçeneklerini gösterir;
   panel satır tutarlarını ve ara toplamı gösterir, listeyi Shopify'a taslak sipariş olarak gönderir (önce i=ozet, sonra i=siparis;
   talep kodu sonuç belli olana dek sessionStorage'da, fiyatsız). Son 10 talep bu cihazda fiyatsız saklanır ("Önceki talepler").
   Öğeler varyant kimliğini (v, sayfadaki data-v) de saklar; kimliksiz eski öğeler satırı ekrana gelince eşlenir.
   API: AlacamSiparis.liste() · .ekle(oge) · .cikar(anahtar) · .temizle() · .mesaj() · .ac() */
(function(){
"use strict";
var W=window,d=document,O=W.AlacamOrtak,esc=O.esc,el=O.el,duyur=O.duyur;
if(/[?&]yazdir=1(&|$)/.test(location.search))return;
var ANAHTAR="alacam-siparis-1",SINIR=300;
var KAPSAM=".k-yuva, #l-icerik";      // ürün satırlarının bulunduğu yerler: kitabın sayfaları, liste görünümünün içeriği
var L=[],kartEl=null,panelEl=null,perde=null,btn=null,sonOdak=null,katman=null,acik=null;
/* firma girişi: toptan oturumu varsa AlacamToptan (site/toptan.js), yoksa null; null iken her şey ziyaretçi davranışıdır */
function T(){var t=W.AlacamToptan;return t&&t.acik&&t.acik()?t:null}
function oku(){
  try{var v=JSON.parse(W.localStorage.getItem(ANAHTAR)||"[]");
    L=Array.isArray(v)?v.filter(function(x){return x&&typeof x.k==="string"&&typeof x.ad==="string"}).slice(0,SINIR):[]}
  catch(e){L=[]}
}
function yaz(){try{W.localStorage.setItem(ANAHTAR,JSON.stringify(L))}catch(e){}}
function metin(n){return n?n.textContent.replace(/\s+/g," ").trim():""}
function bul(k){for(var i=0;i<L.length;i++)if(L[i].k===k)return i;return-1}

/* ---- sayfadaki öğeden ürün bilgisi ---- */
function aileAdi(oge){
  var fm=oge.closest("article.fm");
  if(fm){var hb=fm.querySelector(".fh h3");return metin(hb)}       // liste görünümü: aile kendi kutusunda
  var blk=oge.closest(".blk"),id=blk&&blk.getAttribute("data-aile");if(!id)return"";
  var sayfa=oge.closest(".k-sayfa")||oge.closest("section")||d;
  var bas=sayfa.querySelectorAll(".fam[data-aile]");
  for(var i=0;i<bas.length;i++){
    if(bas[i].getAttribute("data-aile")!==id)continue;
    var h=bas[i].querySelector("h3");if(h)return metin(h).replace(/\s*\(devam\)$/,"");
  }
  return"";
}
function gorsel(oge){
  var im=oge.querySelector("img");if(!im)return"";
  var u=im.currentSrc||im.src||"";
  return/^https:\/\/cdn\.shopify\.com\//.test(u)?u.replace(/([?&]width=)\d+/,"$1240"):"";
}
function anahtar(url,ad,kod){return String(url||"").split("?")[0]+"|"+ad+"|"+kod}
var TEK=".fam--s, article.fm--s";       // tek ürünlük aile: kitapta .fam--s, liste görünümünde article.fm--s
function matrisMi(tablo){return tablo.classList.contains("lt--mx")||tablo.classList.contains("mx")}
function ogeBul(t){
  if(!t||!t.closest||!t.closest(KAPSAM))return null;
  // galeri (görsel), satır sonundaki mağaza oku ve ailenin "Mağazada gör" bağlantısı eskisi gibi
  if(t.closest(".foto[data-galeri]")||t.tagName==="IMG"||t.closest("td.go")||t.closest("a.mg"))return null;
  var tr=t.closest("table.lt tbody tr"),a,ad,kod,o;
  if(tr&&!tr.classList.contains("sg")){
    var tablo=tr.closest("table");
    if(matrisMi(tablo)){
      a=t.closest(".mc a");if(!a)return null;
      var td=a.parentNode,th=tablo.querySelectorAll("thead tr:last-child th")[td.cellIndex];
      ad=[metin(tr.querySelector(".nm")),metin(th)].filter(Boolean).join(" · ");
      kod=a.querySelector(".sq")?"":metin(a);
      o={isaret:td,satir:tr};
    }else{
      a=tr.querySelector(".nm a");if(!a)return null;
      ad=metin(a.querySelector("b")||a);
      kod=metin(tr.querySelector("td.sk"));
      o={isaret:tr,satir:tr};
    }
  }else{
    var sx=t.closest(TEK);if(!sx)return null;
    a=sx.querySelector(".sxn, .fh h3 a");if(!a)return null;
    ad=metin(a);kod="";
    var ps=sx.querySelectorAll(".props span, .pr span");
    for(var i=0;i<ps.length;i++)if(/^stok kodu$/i.test(metin(ps[i].querySelector("i")))){kod=metin(ps[i].querySelector("b"))}
    o={isaret:sx,satir:sx,tek:true};
  }
  if(!ad||ad==="—")return null;
  if(kod==="—")kod="";
  o.ad=ad;o.kod=kod;o.url=a.href||"";o.aile=o.tek?"":aileAdi(o.satir);o.img=gorsel(o.satir);
  o.k=anahtar(o.url,ad,kod);
  o.v=o.isaret.getAttribute("data-v")||o.satir.getAttribute("data-v")||"";   // Shopify varyant kimliği (sayfa: data-v)
  return o;
}
/* Satırın paket ve koli bilgisi: "1 paket = 50 adet · Koli içi 2500 adet". Yalnız sayfada o satır için yazan değer okunur:
     1. üreticinin verdiği öznitelikler (data-pk: paket içi, data-kl: koli içi) satırda ya da hücrede,
     2. satırın "Paket içi" / "Koli içi" sütunu,
     3. ürünün ya da ailenin özellik satırı (değer bütün satırlarda aynıysa üretici sütun yerine oraya yazar).
   Paket içi 1 ya da boşsa "1 = …" denmez: satırın kendisi koli de olabilir, birim uydurulmaz. */
function rakam(s){s=String(s||"").replace(/\s+/g," ").trim();return/^\d[\d.]*( [a-zçğıöşü]+)?$/.test(s)?s:""}
function sutun(tr,ad){
  var tb=tr.closest("table"),bas=tb&&tb.querySelectorAll("thead tr:last-child th"),n=bas?bas.length:0;
  for(var i=0;i<n;i++)if(metin(bas[i])===ad){var h=tr.cells[i-(n-tr.cells.length)];return h?rakam(metin(h).replace(ad,"")):""}   // görsel hücresi birkaç satırı kaplıyorsa satır soldan eksiktir: sağdan sayılır
  return"";
}
function ozellik(kok,ad){
  var a=kok?kok.querySelectorAll(".props span, .pr span"):[];
  for(var i=0;i<a.length;i++){var k=a[i].querySelector("i");if(k&&metin(k)===ad)return rakam(metin(a[i].querySelector("b")))}
  return"";
}
function aileBasi(oge){   // ailenin başlık bloğu: liste görünümünde ailenin kutusu, kitapta aynı sayfadaki .fam
  var fm=oge.closest("article.fm");if(fm)return fm;
  var blk=oge.closest(".blk"),id=blk&&blk.getAttribute("data-aile"),sayfa=oge.closest(".k-sayfa")||d;if(!id)return null;
  return[].filter.call(sayfa.querySelectorAll(".fam[data-aile]"),function(x){return x.getAttribute("data-aile")===id})[0]||null;
}
function paketBilgisi(o){
  function al(oz,ad){
    var v=rakam(o.isaret.getAttribute(oz)||o.satir.getAttribute(oz));if(v)return v;
    if(!o.tek&&!matrisMi(o.satir.closest("table"))){v=sutun(o.satir,ad);if(v)return v}
    return ozellik(o.tek?o.satir:aileBasi(o.satir),ad);
  }
  function sayi(v){return parseInt(v.replace(/\./g,""),10)||0}
  function birimli(v){return/[a-zçğıöşü]/.test(v)?v:v+" adet"}
  var p=al("data-pk","Paket içi"),k=al("data-kl","Koli içi"),a=[];
  if(sayi(p)>1)a.push("1 paket = "+birimli(p));
  if(sayi(k)>1)a.push("Koli içi "+birimli(k));
  return a.join(" · ");
}
/* sayfalardaki satırları listeye göre işaretle (sayfalar çevrildikçe yeniden bağlanır). Fiyatlı düzende satırın sonundaki sepet
   düğmesi (.se-b) aynı işareti taşır: görünüşü sepet.css'te (.sp-secili .se-b), adı burada */
var isaretT=0,SE_AD="Listeye ekle",SE_AD_VAR="Listede, miktarı değiştir";
function seAdi(e,var_){var b=e.querySelector(".se-b");if(b)b.setAttribute("aria-label",var_?SE_AD_VAR:SE_AD)}
function isaretle(){
  isaretT=0;
  var var_={};L.forEach(function(x){var_[x.k]=1;if(x.sk)var_[x.sk]=1});
  var eski=d.querySelectorAll(".sp-secili");
  for(var i=0;i<eski.length;i++){eski[i].classList.remove("sp-secili");seAdi(eski[i],false)}
  if(!L.length)return;
  var aday=d.querySelectorAll(".k-yuva table.lt tbody tr:not(.sg), .k-yuva .fam--s, #l-icerik table.lt tbody tr:not(.sg), #l-icerik article.fm--s");
  for(var j=0;j<aday.length;j++){
    var e=aday[j];
    if(e.tagName==="TR"&&matrisMi(e.closest("table"))){
      var hs=e.querySelectorAll(".mc a");
      for(var h=0;h<hs.length;h++){var om=ogeBul(hs[h]);if(om&&var_[om.k]){om.isaret.classList.add("sp-secili");eslestir(om)}}
      continue;
    }
    var o=ogeBul(e.tagName==="TR"?(e.querySelector(".nm a")||e):(e.querySelector(".sxn, .fh h3 a")||e));
    if(o&&var_[o.k]){o.isaret.classList.add("sp-secili");seAdi(o.isaret,true);eslestir(o)}
  }
  if(eslesti){eslesti=false;yaz();if(panelEl&&T())panelCiz()}
}
/* varyant kimliği olmadan kaydedilmiş öğe: satırı sayfada görülünce kimliği satırdan alınır */
var eslesti=false;
function eslestir(o){if(!o.v)return;var i=bul(o.k);if(i>=0&&!L[i].v){L[i].v=o.v;eslesti=true}}
function isaretPlanla(){if(!isaretT)isaretT=setTimeout(isaretle,120)}

/* ---- giriş düğmesi: kitapta üst çubukta; liste görünümünde geniş ekranda üst çubukta, dar ekranda alttaki çubukta (liste.html) ---- */
var IKON_LISTE='<path d="M4 6h16M4 12h16M4 18h9M18 15v6M15 18h6"/></svg>',altBtn=null;
function girisCiz(){
  var n=L.length,ust=d.getElementById("k-ust"),lust=d.querySelector(".hd-s");
  if(!btn&&ust){
    btn=el("button","k-btn sp-btn");btn.type="button";btn.id="k-sepet";btn.title="Sipariş listesi";
    var once=d.getElementById("k-liste")||d.getElementById("k-pdf");
    if(once)ust.insertBefore(btn,once);else ust.appendChild(btn);
    btn.addEventListener("click",panelAc);
  }else if(!btn&&lust){      // liste görünümü: "Kitap görünümü" düğmesinin önünde
    btn=el("button","l-kitap sp-l");btn.type="button";btn.id="l-sepet";btn.title="Sipariş listesi";
    var lonce=d.getElementById("l-kitap");
    if(lonce)lust.insertBefore(btn,lonce);else lust.appendChild(btn);
    btn.addEventListener("click",panelAc);
    altBtn=d.getElementById("l-alt-sepet");if(altBtn)altBtn.addEventListener("click",panelAc);
  }
  var say=n?'<b class="sp-say">'+n+"</b>":"",ad="Sipariş listesi"+(n?", "+n+" ürün":"");
  if(btn){
    btn.setAttribute("aria-label",ad);
    btn.innerHTML=(btn.id==="l-sepet"?'<svg viewBox="0 0 24 24" aria-hidden="true">'+IKON_LISTE+"<span>Sipariş listesi</span>":
      '<svg class="k-i" viewBox="0 0 24 24" aria-hidden="true">'+IKON_LISTE+'<span class="k-etiket" aria-hidden="true">Sipariş listesi</span>')+say;
  }
  if(altBtn){altBtn.setAttribute("aria-label",ad);altBtn.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+IKON_LISTE+"<span>Sipariş listesi</span>"+say}
}
function degisti(){yaz();girisCiz();isaretle()}

/* ---- kart ve panel ---- */
function adetKutusu(n){return'<div class="sp-adet"><button type="button" data-adet="-1" aria-label="Azalt">−</button><output aria-live="polite">'+n+'</output><button type="button" data-adet="1" aria-label="Artır">+</button></div>'}
function kapat(){
  [kartEl,panelEl,perde].forEach(function(e){if(e&&e.parentNode)e.parentNode.removeChild(e)});
  kartEl=panelEl=perde=null;acik=null;kart=null;
  if(katman){katman.bitti();katman=null}
  d.documentElement.classList.remove("sp-modal");
  var a=d.querySelectorAll(".sp-acik");for(var i=0;i<a.length;i++)a[i].classList.remove("sp-acik");
  O.odakla(sonOdak);sonOdak=null;
}
/* Perdeye dokunmak kartı kapatır. Kart dokunuşla açıldıysa ve hemen ardından (330 ms içinde) aynı yere ikinci dokunuş geldiyse
   bu bir çift dokunuştur: kart kapanır, "alacam-cift-dokunus" olayı yayılır; kitap görünümü orayı yakınlaştırır (site/kitap.js). */
var acilis=0,sonTur="";
function perdeTik(e){
  var cift=!!kartEl&&sonTur!=="mouse"&&Date.now()-acilis<330&&Math.abs(e.clientX-ax)<24&&Math.abs(e.clientY-ay)<24;
  kapat();
  if(cift){try{d.dispatchEvent(new CustomEvent("alacam-cift-dokunus",{detail:{x:e.clientX,y:e.clientY}}))}catch(x){}}
}
var ax=0,ay=0;
function perdeAc(){perde=el("div","sp-perde");perde.addEventListener("click",perdeTik);d.body.appendChild(perde);d.documentElement.classList.add("sp-modal");katman=O.katman(kapat)}   // Geri düğmesi kartı / paneli kapatır
/* kart ve panel "modal" katmandır: Tab içinde döner; açıkken sayfanın kendi tuşları (sayfa çevirme, arama) çalışmaz */
function tus(e){
  var kap=kartEl||panelEl;if(!kap)return;
  if(e.key==="Escape"||e.key==="Esc"){e.preventDefault();e.stopPropagation();kapat();return}
  if(e.key==="Tab"){O.sekme(e,kap);return}
  if(e.key==="Enter"&&e.target.closest&&e.target.closest(".sp-adet--t")&&T()){e.preventDefault();adetUygula(e.target,e.target.value,true)}   // yazılan miktar Enter'la da oturur
  if(!e.metaKey&&!e.ctrlKey&&!e.altKey)e.stopPropagation();   // sayfanın tuş dinleyicilerine (kitap.js: sayfa çevirme) ulaşmasın; düğmelerin kendi Enter/Boşluk davranışı sürer
}
function kartAc(o){
  o.paket=paketBilgisi(o);
  if(T())return kartAcT(o);
  kapat();sonOdak=d.activeElement;acik=o;
  var i=bul(o.k),var_=i>=0,n=var_?L[i].adet:1;
  if(o.isaret)o.isaret.classList.add("sp-acik");
  perdeAc();
  kartEl=el("div","sp-kart");kartEl.setAttribute("role","dialog");kartEl.setAttribute("aria-modal","true");kartEl.setAttribute("aria-label","Ürünü listeye ekle");
  kartEl.innerHTML=(o.img?'<img src="'+esc(o.img)+'" alt="">':'<span class="sp-gorselsiz" aria-hidden="true"></span>')+
    '<div class="sp-ad">'+(o.aile?"<small>"+esc(o.aile)+"</small>":"")+"<strong>"+esc(o.ad)+"</strong>"+(o.kod?'<span>Stok kodu '+esc(o.kod)+"</span>":"")+(o.paket?'<span class="sp-paket">'+esc(o.paket)+"</span>":"")+"</div>"+
    '<div class="sp-alt">'+adetKutusu(n)+'<button type="button" class="sp-ekle">'+(var_?"Miktarı güncelle":"Listeye ekle")+"</button></div>"+
    '<p class="sp-not" role="status"></p>'+
    '<div class="sp-ek">'+(o.url?'<a href="'+esc(o.url)+'" target="_blank" rel="noopener">Mağazada gör</a>':"")+(var_?'<button type="button" class="sp-cikar">Listeden çıkar</button>':"")+
    '<button type="button" class="sp-vazgec">Kapat</button></div>';
  d.body.appendChild(kartEl);
  O.odakla(kartEl.querySelector(".sp-ekle"));
}
function panelAc(){
  kapat();sonOdak=d.activeElement;
  perdeAc();
  panelEl=el("aside","sp-panel");panelEl.setAttribute("role","dialog");panelEl.setAttribute("aria-modal","true");panelEl.setAttribute("aria-label","Sipariş listesi");
  panelEl.addEventListener("change",yazildi);panelEl.addEventListener("input",yaziliyor);
  if(G.adim==="ozet"&&!G.mesgul)G.adim="liste";
  if(G.adim==="liste"&&T()){var tk=talepOku();if(tk&&tk.belirsiz)G.adim="belirsiz"}
  d.body.appendChild(panelEl);panelCiz();
  O.odakla(panelEl.querySelector(".sp-kapat"));
}
function waAdres(){
  var a=d.querySelector('#k-iletisim a[href*="wa.me/"], #l-iletisim a[href*="wa.me/"]');if(!a)return"";
  var m=/wa\.me\/(\d{8,15})/.exec(a.getAttribute("href")||"");return m?"https://wa.me/"+m[1]:"";
}
function epAdres(){
  var a=d.querySelector('#k-iletisim a[href^="mailto:"], #l-iletisim a[href^="mailto:"]');if(!a)return"";
  var m=/^mailto:([^?\s]+@[^?\s]+)/.exec(a.getAttribute("href")||"");return m?m[1]:"";
}
function waBag(){var w=waAdres();return w?w+"?text="+encodeURIComponent(mesaj()):""}
function epBag(){var e=epAdres();return e?"mailto:"+e+"?subject="+encodeURIComponent("Katalogdan teklif isteği")+"&body="+encodeURIComponent(mesaj()):""}
function mesaj(){
  if(!L.length)return"";
  return"Merhaba, katalogdan şu ürünler için teklif almak istiyorum:\n"+L.map(function(x,i){
    return(i+1)+". "+[x.aile,x.ad].filter(Boolean).join(" · ")+(x.kod?" ("+x.kod+")":"")+" × "+x.adet;
  }).join("\n")+"\n\nKatalog: "+location.origin+"/";
}
function panelCiz(){
  if(!panelEl)return;
  if(T())return panelCizT();
  var n=L.length,wa=waBag(),ep=epBag(),at=W.AlacamToptan,tp=!!(at&&at.talepAcik&&at.talepAcik());
  panelEl.innerHTML="<header><h2>Sipariş listesi</h2><span>"+(n?n+" ürün":"")+'</span><button type="button" class="sp-kapat">Kapat</button></header>'+
    (n?"<ul>"+L.map(function(x,i){
      return'<li data-i="'+i+'">'+(x.img?'<img src="'+esc(x.img)+'" alt="" loading="lazy">':'<span class="sp-gorselsiz" aria-hidden="true"></span>')+"<strong>"+esc(x.ad)+"</strong><small>"+
        esc([x.aile,x.kod].filter(Boolean).join(" · "))+"</small>"+adetKutusu(x.adet)+'<button type="button" class="sp-sil" aria-label="'+esc(x.ad)+' listeden çıkar">×</button></li>';
    }).join("")+"</ul>":'<p class="sp-bos">Listeniz boş. Katalogda bir ürün satırına dokunun, açılan karttan listeye ekleyin.</p>')+
    "<footer>"+(n&&tp?'<button type="button" class="sp-ana sp-talep">Siparişi gönder</button>':"")+(n&&wa?'<a class="sp-wa" href="'+esc(wa)+'" target="_blank" rel="noopener">WhatsApp ile gönder</a>':"")+
    (n&&ep?'<a class="sp-ep" href="'+esc(ep)+'">E-postayla gönder</a>':"")+
    (n?'<button type="button" class="sp-kop">Listeyi kopyala</button><button type="button" class="sp-temizle">Listeyi temizle</button>':"")+
    "<p>"+(n&&tp?"Siparişi gönder: firma bilgilerinizi yazarsınız, listeniz sipariş talebi olarak bize ulaşır. ":"")+"Fiyat ve stok bilgisi yanıtla birlikte gelir. Liste yalnız bu cihazda tutulur; siz gönderene kadar kimse görmez.</p></footer>";
}
function kopyala(dugme){
  var m=mesaj(),tamam=function(){dugme.textContent="Kopyalandı";duyur("Liste panoya kopyalandı");setTimeout(function(){if(d.contains(dugme))dugme.textContent="Listeyi kopyala"},1800)};
  var eski=function(){
    var t=el("textarea");t.value=m;t.setAttribute("readonly","");t.style.cssText="position:fixed;left:-999px;top:0";d.body.appendChild(t);t.select();
    try{if(d.execCommand("copy"))tamam()}catch(e){}
    d.body.removeChild(t);
  };
  if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(m).then(tamam,eski);else eski();
}
function adetDegis(kap,fark){
  var c=kap.querySelector("output"),n=Math.max(1,Math.min(9999,(parseInt(c.textContent,10)||1)+fark));
  c.textContent=n;return n;
}
function dolu(){   // liste sınırda: kart açık kalır, nedeni yazılır
  var p=kartEl&&kartEl.querySelector(".sp-not"),m="Liste dolu: en çok "+SINIR+" ürün eklenebilir. Eklemek için listeden bir ürün çıkarın.";
  if(p)p.textContent=m;else duyur(m);
}
function icTik(e){
  var t=e.target;if(!t.closest)return;
  if(T()&&icTikT(e))return;
  var ad=t.closest("[data-adet]");
  if(ad){
    var n=adetDegis(ad.parentNode,parseInt(ad.getAttribute("data-adet"),10));
    var li=ad.closest("li[data-i]");
    if(li){var x=L[parseInt(li.getAttribute("data-i"),10)];if(x){x.adet=n;yaz();var wa=panelEl.querySelector(".sp-wa"),ep=panelEl.querySelector(".sp-ep");if(wa)wa.href=waBag();if(ep)ep.href=epBag()}}
    return;
  }
  if(t.closest(".sp-ekle")&&acik){
    var adet=parseInt(kartEl.querySelector("output").textContent,10)||1,i=bul(acik.k);
    if(i<0&&L.length>=SINIR){dolu();return}
    if(i>=0)L[i].adet=adet;
    else L.push({k:acik.k,ad:acik.ad,aile:acik.aile,kod:acik.kod,url:acik.url,img:acik.img,adet:adet,v:acik.v||""});
    duyur(acik.ad+" listede, miktar "+adet);kapat();degisti();return;
  }
  if(t.closest(".sp-cikar")&&acik){var j=bul(acik.k);if(j>=0)L.splice(j,1);duyur(acik.ad+" listeden çıkarıldı");kapat();degisti();return}
  if(t.closest(".sp-vazgec")||t.closest(".sp-kapat")){kapat();return}
  if(t.closest(".sp-talep")){var at=W.AlacamToptan,don=sonOdak;kapat();if(at&&at.talepAc)at.talepAc(don);return}   // girişsiz sipariş talebi: form toptan.js'te
  var sil=t.closest(".sp-sil");
  if(sil){
    var si=parseInt(sil.parentNode.getAttribute("data-i"),10),sad=L[si]?L[si].ad:"";
    L.splice(si,1);degisti();panelCiz();if(sad)duyur(sad+" listeden çıkarıldı");
    // panel yeniden çizildi: odak sıradaki satırın (yoksa öncekinin) silme düğmesine, liste boşaldıysa "Kapat"a geçer
    var sl=panelEl.querySelectorAll(".sp-sil");O.odakla(sl[Math.min(si,sl.length-1)]||panelEl.querySelector(".sp-kapat"));
    return;
  }
  if(t.closest(".sp-temizle")){L=[];degisti();panelCiz();duyur("Liste temizlendi");O.odakla(panelEl.querySelector(".sp-kapat"));return}
  var kop=t.closest(".sp-kop");if(kop)kopyala(kop);
}

/* ---- firma girişi (toptan): kartta fiyat ve seçenekler, panelde tutarlar, taslak sipariş ----
   Yalnız T() doluyken çalışır. Fiyatlar AlacamToptan'ın belleğinden gelir; burada hiçbir yere yazılmaz. */
var GECMIS="alacam-toptan-gecmis",TALEP="alacam-toptan-talep",GECMIS_SINIR=10,KALEM_SINIR=50,kart=null;
var G={adim:"liste",uyari:null,degisen:{},haric:{},mesgul:false,bekle:0,bekleZ:0,ozet:null,gidecek:null,son:null,not:"",ad:"",ileti:""};
function oturumluk(){try{return W.sessionStorage}catch(e){return null}}
function talepOku(){var s=oturumluk();try{var v=JSON.parse(s&&s.getItem(TALEP)||"null");return v&&typeof v.talep==="string"?v:null}catch(e){return null}}
function talepYaz(v){var s=oturumluk();try{if(s){if(v)s.setItem(TALEP,JSON.stringify(v));else s.removeItem(TALEP)}}catch(e){}}
function gecmisOku(){try{var v=JSON.parse(W.localStorage.getItem(GECMIS)||"[]");return Array.isArray(v)?v.filter(function(x){return x&&Array.isArray(x.kalemler)}).slice(0,GECMIS_SINIR):[]}catch(e){return[]}}
function gecmisYaz(a){try{W.localStorage.setItem(GECMIS,JSON.stringify(a.slice(0,GECMIS_SINIR)))}catch(e){}}
/* miktar kutusu (toptan): yazılabilir; ± kuralın artışıyla, en az / en çok sınırında durur */
function adetKutusuT(n,f,ad){
  var r=T().kural(f,1);
  return'<div class="sp-adet sp-adet--t"><button type="button" data-adet="-1" aria-label="Azalt"'+(n<=r.min?" disabled":"")+'>−</button>'+
    '<input type="text" inputmode="numeric" pattern="[0-9]*" autocomplete="off" enterkeyhint="done" aria-label="'+esc(ad?ad+", miktar":"Miktar")+'" value="'+n+'">'+
    '<button type="button" data-adet="1" aria-label="Artır"'+(n>=r.ust?" disabled":"")+">+</button></div>";
}
function sinirYaz(kap,f,n){   // ± düğmeleri: en azda azalt, en çokta artır kapalı
  var r=T().kural(f,1),a=kap.querySelector('[data-adet="-1"]'),b=kap.querySelector('[data-adet="1"]');
  if(a)a.disabled=!(n>r.min);if(b)b.disabled=!(n<r.ust);
}
function linkYaz(){if(!panelEl)return;var wa=panelEl.querySelector(".sp-wa"),ep=panelEl.querySelector(".sp-ep");if(wa)wa.href=waBag();if(ep)ep.href=epBag()}

/* -- kart -- */
function kartAnahtar(){return kart.sec&&kart.o.v&&kart.sec!==kart.o.v?kart.o.k+"#"+kart.sec:kart.o.k}
function secenekBul(v){var s=kart&&kart.secenekler;if(s)for(var i=0;i<s.length;i++)if(s[i].v===v)return s[i];return null}
function kartAcT(o){
  kapat();sonOdak=d.activeElement;acik=o;
  var t=T(),i=bul(o.k);
  kart={o:o,sec:o.v||"",secenekler:null};
  if(i<0)for(var j=0;j<L.length;j++)if(L[j].sk===o.k){kart.sec=L[j].v;i=j;break}   // listede bu satırın başka seçeneği (koli) var
  var f=kart.sec?t.fiyat(kart.sec):undefined,n=i>=0?L[i].adet:t.kural(f,1).min;
  if(o.isaret)o.isaret.classList.add("sp-acik");
  perdeAc();
  kartEl=el("div","sp-kart sp-kart--t");kartEl.setAttribute("role","dialog");kartEl.setAttribute("aria-modal","true");kartEl.setAttribute("aria-label","Ürünü listeye ekle");
  kartEl.innerHTML=(o.img?'<img src="'+esc(o.img)+'" alt="">':'<span class="sp-gorselsiz" aria-hidden="true"></span>')+
    '<div class="sp-ad">'+(o.aile?"<small>"+esc(o.aile)+"</small>":"")+"<strong>"+esc(o.ad)+"</strong>"+(o.kod?'<span>Stok kodu '+esc(o.kod)+"</span>":"")+(o.paket?'<span class="sp-paket">'+esc(o.paket)+"</span>":"")+"</div>"+
    '<div class="sp-fiyat"></div>'+
    '<fieldset class="sp-sec" hidden><legend>Seçenek</legend><div class="sp-sec-ic"></div></fieldset>'+
    '<div class="sp-alt">'+adetKutusuT(n,f)+'<button type="button" class="sp-ekle">'+(i>=0?"Miktarı güncelle":"Listeye ekle")+"</button></div>"+
    '<p class="sp-tutar"></p><p class="sp-not" aria-live="polite"></p>'+
    '<div class="sp-ek"></div>';
  d.body.appendChild(kartEl);
  kartEl.addEventListener("change",yazildi);kartEl.addEventListener("input",yaziliyor);
  kartEkCiz();kartFiyatCiz();
  O.odakla(kartEl.querySelector(".sp-ekle"));
  if(kart.sec)t.fiyatIste([kart.sec]);
  if(o.v)t.urun(o.v).then(function(s){if(kart&&kart.o===o)secenekCiz(s)});
}
function kartEkCiz(){   // "Listeden çıkar" ve düğme yazısı seçili seçeneğe göre
  var i=bul(kartAnahtar()),o=kart.o;
  kartEl.querySelector(".sp-ekle").textContent=i>=0?"Miktarı güncelle":"Listeye ekle";
  kartEl.querySelector(".sp-ek").innerHTML=(o.url?'<a href="'+esc(o.url)+'" target="_blank" rel="noopener">Mağazada gör</a>':"")+(i>=0?'<button type="button" class="sp-cikar">Listeden çıkar</button>':"")+
    '<button type="button" class="sp-vazgec">Kapat</button>';
}
function kartFiyatCiz(){
  if(!kartEl||!kart)return;var t=T();if(!t)return;
  var f=kart.sec?t.fiyat(kart.sec):null,h="",pb=kartEl.querySelector(".sp-paket");
  if(pb)pb.hidden=!!(kart.sec&&kart.o.v&&kart.sec!==kart.o.v);   // bilgi satırın kendi seçeneği (paket) içindir; koli seçiliyken gösterilmez
  if(!kart.sec)h='<p class="sp-yok">Bu satırın fiyatı katalogda tanımlı değil.</p>';
  else if(f===null)h='<p class="sp-yok">Bu ürün toptan kataloğunuzda yok.</p>';
  else if(f){
    h='<p class="sp-birim"><b>'+t.bicim(f.k)+"</b>"+(typeof f.e==="number"&&f.e>f.k?'<s><span class="vh">Önceki fiyat </span>'+t.bicim(f.e)+"</s>":"")+"<span>birim fiyat</span></p>";
    var km=t.kademeMetni(f),kr=t.kuralMetni(f);
    if(km)h+='<p class="sp-kd">'+esc(km)+"</p>";
    if(kr)h+='<p class="sp-kural">'+esc(kr)+"</p>";
  }else h=t.fiyatHata([kart.sec])?'<p class="sp-yok">Fiyat şu an alınamadı. <button type="button" class="sp-fiyat-iste">Yeniden dene</button></p>':'<p class="sp-yok">Fiyat yükleniyor…</p>';
  var kutu=kartEl.querySelector(".sp-fiyat");if(kutu.innerHTML!==h)kutu.innerHTML=h;
  var inp=kartEl.querySelector(".sp-adet input");
  if(f&&inp&&d.activeElement!==inp){var r=t.kural(f,inp.value);if(r.degisti)inp.value=r.adet}   // fiyat sonradan geldiyse miktar kurala uyar
  kartTutarYaz();
}
function kartTutarYaz(){
  var t=T(),inp=kartEl.querySelector(".sp-adet input"),p=kartEl.querySelector(".sp-tutar");
  var f=kart.sec?t.fiyat(kart.sec):null,n=parseInt(inp.value,10);
  sinirYaz(inp.parentNode,f,n);
  if(!f||!(n>=1)){p.innerHTML="";return}
  var b=t.birim(f,n);
  p.innerHTML="<span>Tutar · "+n+" × "+t.bicim(b)+"</span><b>"+t.bicim(b*n)+"</b>";
}
function secenekCiz(s){
  if(!kartEl||!s||s.length<2)return;
  var t=T();
  kart.secenekler=s;if(!secenekBul(kart.sec))kart.sec=s[0].v;
  var fs=kartEl.querySelector(".sp-sec");
  fs.querySelector(".sp-sec-ic").innerHTML=s.map(function(x){
    var f=t.fiyat(x.v);
    return'<label class="sp-sec-s"><input type="radio" name="sp-sec" value="'+esc(x.v)+'"'+(x.v===kart.sec?" checked":"")+"><span>"+esc(x.ad||x.sku||"Seçenek")+"</span><b>"+(f?t.bicim(f.k):f===null?"—":"")+"</b></label>";
  }).join("");
  fs.hidden=false;
  kartEkCiz();kartFiyatCiz();
}
function secenekSec(v){
  var t=T();kart.sec=v;
  var i=bul(kartAnahtar()),f=t.fiyat(v),inp=kartEl.querySelector(".sp-adet input");
  inp.value=i>=0?L[i].adet:t.kural(f,1).min;
  kartEl.querySelector(".sp-not").textContent="";
  kartEkCiz();kartFiyatCiz();
}
function kartEkle(){
  var t=T(),o=kart.o,inp=kartEl.querySelector(".sp-adet input"),f=kart.sec?t.fiyat(kart.sec):undefined;
  var adet=t.kural(f,inp.value).adet,k=kartAnahtar(),i=bul(k),sec=secenekBul(kart.sec),ozel=!!(sec&&o.v&&kart.sec!==o.v);
  if(i<0&&L.length>=SINIR){dolu();return}
  if(i>=0){L[i].adet=adet;if(kart.sec)L[i].v=kart.sec}
  else{
    var x={k:k,ad:ozel?o.ad+" · "+(sec.ad||sec.sku):o.ad,aile:o.aile,kod:ozel?(sec.sku||o.kod):o.kod,url:o.url,img:o.img,adet:adet,v:kart.sec||""};
    if(ozel)x.sk=o.k;
    L.push(x);
  }
  var ad=ozel?o.ad+" · "+(sec.ad||sec.sku):o.ad;
  duyur(ad+" listede, miktar "+adet);kapat();degisti();
}

/* -- miktar: ± ve yazılan değer (kart ve panel) -- */
function satirFiyati(kap){   // miktar kutusunun ait olduğu varyantın fiyatı
  var li=kap.closest("li[data-i]");
  if(li){var x=L[+li.getAttribute("data-i")];return x&&x.v?T().fiyat(x.v):undefined}
  return kart&&kart.sec?T().fiyat(kart.sec):undefined;
}
function adetUygula(inp,n,yazdi){
  var t=T(),kap=inp.parentNode,f=satirFiyati(kap),r=t.kural(f,n),li=kap.closest("li[data-i]");
  inp.value=r.adet;
  var not=r.degisti&&yazdi?"Miktar kurala göre "+r.adet+" yapıldı"+(t.kuralMetni(f)?" ("+t.kuralMetni(f).toLowerCase()+").":"."):"";
  if(li){
    var x=L[+li.getAttribute("data-i")];if(!x)return;
    x.adet=r.adet;yaz();
    var p=li.querySelector(".sp-satir-not");if(p&&(not||!G.degisen[x.v]))p.textContent=not;
    panelFiyatYaz();linkYaz();
  }else if(kartEl){kartEl.querySelector(".sp-not").textContent=not;kartTutarYaz()}
  if(not)duyur(not);
}
function adetAdimT(b){
  var t=T(),inp=b.parentNode.querySelector("input"),f=satirFiyati(b.parentNode),r=t.kural(f,inp.value);
  adetUygula(inp,r.adet+(parseInt(b.getAttribute("data-adet"),10)>0?r.art:-r.art),false);
  if(b.disabled){var o=b.parentNode.querySelector("button:not([disabled])");try{(o||inp).focus()}catch(e){}}
}
function yazildi(e){   // change: yazılan miktar en yakın geçerli miktara oturur; seçenek değişti
  var x=e.target;if(!T()||!x.closest)return;
  if(x.name==="sp-sec"&&x.checked){secenekSec(x.value);return}
  if(x.closest(".sp-adet--t"))adetUygula(x,x.value,true);
}
function yaziliyor(e){
  var x=e.target;if(!T()||!x.closest)return;
  if(x.id==="sp-not"){G.not=x.value.slice(0,500);var c=panelEl&&panelEl.querySelector(".sp-sayac");if(c)c.textContent=G.not.length+" / 500";return}
  if(x.closest(".sp-adet--t")){
    var v=x.value.replace(/\D/g,"").slice(0,5);if(v!==x.value)x.value=v;
    if(kartEl&&kartEl.contains(x))kartTutarYaz();
  }
}

/* -- panel -- */
function gidecek(){   // gönderilecek kalemler (aynı varyant birleşir) ve dışarıda kalan satırlar (nedeniyle)
  var t=T(),k=[],h=[],yer={};
  L.forEach(function(x){
    var f=x.v?t.fiyat(x.v):undefined,neden="";
    if(!x.v)neden="fiyat için ürünü katalogdan yeniden seçin";
    else if(f===null)neden="kataloğunuzda yok";
    else if(G.haric[x.v])neden="tükendi";
    else if(!f)neden="fiyat alınamadı";
    if(neden){h.push({x:x,neden:neden});return}
    if(x.v in yer){var a=k[yer[x.v]];a.adet+=x.adet;a.k=t.birim(f,a.adet);return}
    yer[x.v]=k.length;k.push({v:x.v,adet:x.adet,k:t.birim(f,x.adet)});
  });
  return{k:k,h:h};
}
function panelCizT(){
  var n=L.length,h="<header><h2>Sipariş listesi</h2><span>"+(n?n+" ürün":"")+'</span><button type="button" class="sp-kapat">Kapat</button></header>';
  if(G.adim==="ozet")h+=ozetHtml();
  else if(G.adim==="tamam")h+=sonucHtml("Talebiniz alındı"+(G.ad?" · "+esc(G.ad):""),"<p>Talebiniz bize ulaştı; onaylandığında sizinle iletişime geçeceğiz.</p>",
    '<button type="button" class="sp-ana sp-son-temizle">Listeyi temizle</button><button type="button" class="sp-ikinci sp-son-koru">Listeyi koru</button>');
  else if(G.adim==="belirsiz")h+=sonucHtml("Talebin sonucu henüz belli değil","<p>"+esc(G.ileti||"Talebiniz iletildi ama sonucu alınamadı.")+"</p><p>Yeniden göndermeyin: birkaç dakika sonra durumunu sorun. Aynı talep ikinci kez oluşturulmaz.</p>",
    '<button type="button" class="sp-ana sp-sor">Durumu sor</button><p class="sp-durum" role="status"></p><button type="button" class="sp-bag sp-geri">Listeye dön</button>');
  else h+=listeHtmlT();
  panelEl.innerHTML=h;
  if(G.adim==="liste"){T().fiyatIste(L.map(function(x){return x.v}).filter(Boolean));panelFiyatYaz()}
  if(G.adim==="ozet")ozetTutarYaz();
}
function sonucHtml(baslik,govde,alt){
  return'<div class="sp-govde"><section class="sp-sonuc"><h3 tabindex="-1">'+baslik+"</h3>"+govde+"</section></div><footer>"+alt+"</footer>";
}
function listeHtmlT(){
  var t=T(),n=L.length,wa=waBag(),ep=epBag();
  return(G.uyari&&n?'<div class="sp-uyari" role="alert"><p><b>'+esc(G.uyari)+"</b> Değişen satırlar işaretlendi; kontrol edip yeniden gönderin.</p>"+
      '<button type="button" class="sp-ana sp-yeniden-gonder">Güncel haliyle gönder</button></div>':"")+
    '<div class="sp-govde">'+
    (n?"<ul>"+L.map(function(x,i){
      var f=x.v?t.fiyat(x.v):undefined,dg=x.v&&G.degisen[x.v];
      return'<li data-i="'+i+'"'+(dg?' class="sp-degisti"':"")+">"+(x.img?'<img src="'+esc(x.img)+'" alt="" loading="lazy">':'<span class="sp-gorselsiz" aria-hidden="true"></span>')+"<strong>"+esc(x.ad)+"</strong><small>"+
        esc([x.aile,x.kod].filter(Boolean).join(" · "))+"</small>"+adetKutusuT(x.adet,f,x.ad)+'<button type="button" class="sp-sil" aria-label="'+esc(x.ad)+' listeden çıkar">×</button>'+
        '<p class="sp-satir"><span></span><b></b></p><p class="sp-satir-not">'+(dg?esc(dg):"")+"</p></li>";
    }).join("")+"</ul>":'<p class="sp-bos">Listeniz boş. Katalogda bir ürün satırına dokunun, açılan karttan listeye ekleyin.</p>')+
    // WhatsApp, e-posta ve kopyalama eskisi gibi; panelin altı yalnız ara toplam ve gönderim düğmesi (dar ekranda liste görünür kalsın)
    (n?'<div class="sp-diger"><p>Ya da listeyi mesajla iletin:</p>'+(wa?'<a class="sp-wa" href="'+esc(wa)+'" target="_blank" rel="noopener">WhatsApp ile gönder</a>':"")+
      (ep?'<a class="sp-ep" href="'+esc(ep)+'">E-postayla gönder</a>':"")+
      '<button type="button" class="sp-kop">Listeyi kopyala</button><button type="button" class="sp-temizle">Listeyi temizle</button></div>':"")+
    gecmisHtml()+"</div>"+
    "<footer>"+(n?'<p class="sp-ara"><span>Ara toplam</span><b></b></p><p class="sp-ara-not"></p><button type="button" class="sp-ana sp-gonder">Siparişi gönder</button>':"")+
    "<p>Gönderdiğinizde şirketiniz adına taslak sipariş oluşur; onaylandığında sizinle iletişime geçeriz. Liste bu cihazda tutulur.</p></footer>";
}
function panelFiyatYaz(){
  if(!panelEl||G.adim!=="liste")return;var t=T();if(!t)return;
  var top=0,haric=0,bekleyen=0,duzeldi=false;
  [].forEach.call(panelEl.querySelectorAll("li[data-i]"),function(li){
    var x=L[+li.getAttribute("data-i")];if(!x)return;
    var f=x.v?t.fiyat(x.v):undefined,a="",b="",inp=li.querySelector(".sp-adet input");
    if(!x.v){a="Fiyat için ürünü katalogdan yeniden seçin";haric++}
    else if(f===undefined)bekleyen++;
    else if(f===null){a="Kataloğunuzda yok";b="—";haric++}
    else if(G.haric[x.v]){a="Tükendi, gönderime katılmaz";b="—";haric++}
    else{
      var r=t.kural(f,x.adet);
      if(r.degisti){x.adet=r.adet;duzeldi=true;if(inp)inp.value=r.adet;var p=li.querySelector(".sp-satir-not");if(p&&!G.degisen[x.v])p.textContent="Miktar kurala göre "+r.adet+" yapıldı."}
      var u=t.birim(f,x.adet);a=x.adet+" × "+t.bicim(u);b=t.bicim(u*x.adet);top+=u*x.adet;
    }
    var s=li.querySelector(".sp-satir");
    if(s){s.firstChild.textContent=a;s.lastChild.textContent=b}
    li.classList.toggle("sp-haric",!!(a&&b==="—"||!x.v));
    if(inp&&d.activeElement!==inp)sinirYaz(inp.parentNode,f,x.adet);
  });
  if(duzeldi){yaz();linkYaz()}
  var ara=panelEl.querySelector(".sp-ara b"),not=panelEl.querySelector(".sp-ara-not"),gon=panelEl.querySelector(".sp-gonder, footer .sp-fiyat-iste");
  if(ara)ara.textContent=bekleyen&&!top?"":t.bicim(top);
  var gs=L.length-haric-bekleyen;
  if(not)not.textContent=[t.kdvMetni(),haric?haric+" satır gönderime katılmaz.":"",gs>KALEM_SINIR?"Bir talepte en çok "+KALEM_SINIR+" ürün gönderilebilir.":""].filter(Boolean).join(" ");
  var hatali=bekleyen>0&&t.fiyatHata(L.map(function(x){return x.v}));
  if(not&&hatali)not.textContent="Fiyatlar şu an alınamadı; kendiliğinden yeniden denenecek. Listeniz saklı.";
  if(gon){
    gon.disabled=G.mesgul||(!hatali&&(bekleyen>0||gs<1||gs>KALEM_SINIR));
    gon.classList.toggle("sp-fiyat-iste",hatali);gon.classList.toggle("sp-gonder",!hatali);
    gon.textContent=hatali?"Fiyatları yeniden iste":bekleyen?"Fiyatlar yükleniyor…":"Siparişi gönder";
  }
}
function gecmisHtml(){
  var a=gecmisOku();if(!a.length)return"";
  return'<details class="sp-gecmis"><summary>Önceki talepler <span>'+a.length+"</span></summary><ul>"+a.map(function(g,i){
    var tr="";try{tr=new Date(g.t).toLocaleDateString("tr-TR",{day:"numeric",month:"long",year:"numeric"})}catch(e){}
    return'<li data-g="'+i+'"><div><b>'+esc(g.ad||"Talep")+"</b><small>"+esc([tr,g.kalemler.length+" ürün"].filter(Boolean).join(" · "))+'</small></div><button type="button" class="sp-yeniden" data-g="'+i+'">Listeye yeniden ekle</button></li>';
  }).join("")+"</ul></details>";
}
function gecmistenEkle(i){
  var g=gecmisOku()[i];if(!g)return;var n=0,disari=0;
  g.kalemler.forEach(function(x){
    if(!x||typeof x.k!=="string"||typeof x.ad!=="string")return;
    var j=bul(x.k),adet=Math.max(1,parseInt(x.adet,10)||1);
    if(j>=0){L[j].adet=adet;n++}
    else if(L.length<SINIR){var y={k:x.k,ad:x.ad,aile:String(x.aile||""),kod:String(x.kod||""),url:String(x.url||""),img:String(x.img||""),adet:adet,v:String(x.v||"")};if(x.sk)y.sk=String(x.sk);L.push(y);n++}
    else disari++;
  });
  degisti();panelCiz();
  var gm=n+" ürün listeye eklendi"+(disari?"; liste dolu (en çok "+SINIR+"), "+disari+" ürün eklenemedi":"");
  if(disari&&T())T().bildir(gm);else duyur(gm);
  if(panelEl)O.odakla(panelEl.querySelector(".sp-gonder"));
}
/* -- özet ve gönderim -- */
function ozetHtml(){
  var g=G.gidecek||{k:[],h:[]};
  return'<div class="sp-govde"><section class="sp-ozet"><h3 tabindex="-1">Sipariş özeti</h3><p class="sp-ince">'+g.k.length+" kalem. Tutarları Shopify hesaplar; sipariş henüz oluşmadı.</p>"+
    '<div class="sp-ozet-tutar" aria-live="polite"></div>'+
    (g.h.length?'<div class="sp-haric-not"><p>Şu satırlar bu talebe katılmaz:</p><ul>'+g.h.map(function(y){return"<li>"+esc(y.x.ad)+" <small>("+esc(y.neden)+")</small></li>"}).join("")+"</ul></div>":"")+
    '<label class="sp-not-l" for="sp-not">Not <small>(isteğe bağlı)</small></label><textarea id="sp-not" maxlength="500" rows="3">'+esc(G.not)+'</textarea><small class="sp-sayac">'+G.not.length+" / 500</small>"+
    "</section></div>"+
    '<footer><button type="button" class="sp-ana sp-onay" disabled>Onayla ve gönder</button><p class="sp-durum" role="status"></p><button type="button" class="sp-bag sp-geri">Listeye dön</button></footer>';
}
function ozetTutarYaz(){
  if(!panelEl||G.adim!=="ozet")return;
  var t=T(),k=panelEl.querySelector(".sp-ozet-tutar"),b=panelEl.querySelector(".sp-onay"),o=G.ozet;
  if(!k)return;
  if(!o)k.innerHTML='<p class="sp-ince">'+(G.ileti?esc(G.ileti):"Tutarlar hesaplanıyor…")+"</p>";
  else k.innerHTML="<dl><div><dt>Ara toplam</dt><dd>"+t.bicim(o.ara)+"</dd></div>"+(typeof o.kdv==="number"?"<div><dt>KDV</dt><dd>"+t.bicim(o.kdv)+"</dd></div>":"")+
    '<div class="sp-toplam"><dt>Toplam</dt><dd>'+t.bicim(o.toplam)+"</dd></div></dl>"+
    (Array.isArray(o.uyari)&&o.uyari.length?'<ul class="sp-uyarilar">'+o.uyari.map(function(u){return"<li>"+esc(u)+"</li>"}).join("")+"</ul>":"");
  bekleYaz();
  if(b)b.disabled=!o||G.mesgul||Date.now()<G.bekle;
}
function bekleYaz(){   // 429 / 503: "bekle" saniyesi dolana dek düğme kapalı, kalan süre yazılı
  clearTimeout(G.bekleZ);if(!panelEl)return;
  var p=panelEl.querySelector(".sp-durum"),b=panelEl.querySelector(".sp-onay, .sp-sor"),kalan=Math.ceil((G.bekle-Date.now())/1000);
  if(kalan>0){
    if(p)p.textContent=(G.beklemeIleti||"Şu an yoğunluk var.")+" "+kalan+" sn sonra yeniden deneyin.";
    if(b)b.disabled=true;
    G.bekleZ=setTimeout(bekleYaz,1000);
  }else if(G.bekle){G.bekle=0;if(p)p.textContent="";if(b)b.disabled=G.mesgul||(b.classList.contains("sp-onay")&&!G.ozet)}
}
function ozetAc(){
  if(G.mesgul)return;
  var g=gidecek();if(!g.k.length||g.k.length>KALEM_SINIR)return;
  G.adim="ozet";G.ozet=null;G.ileti="";G.gidecek=g;G.uyari=null;
  panelCiz();
  O.odakla(panelEl.querySelector(".sp-ozet h3"));
  G.mesgul=true;
  T().istek("ozet",{kalemler:g.k.map(function(x){return{v:x.v,adet:x.adet}})}).then(function(y){
    if(y.kod===200&&typeof y.v.toplam==="number"&&typeof y.v.ara==="number")G.ozet=y.v;
    else{
      G.ileti=(y.v&&y.v.ileti)||"Tutarlar şu an hesaplanamadı. Biraz sonra yeniden deneyin.";
      if((y.kod===429||y.kod===503)&&y.v.bekle>0){G.bekle=Date.now()+Math.min(600,y.v.bekle)*1000;G.beklemeIleti=y.v.ileti}
      if(y.kod===401||y.kod===403)oturumKapandi(T());
    }
  },function(){G.ileti="Bağlantı kurulamadı. Bağlantınızı kontrol edip yeniden deneyin."}).then(function(){G.mesgul=false;ozetTutarYaz()});
}
/* oturum düştü: panel az sonra ziyaretçi haline döner; ileti ondan bağımsız kısa bildirimde kalır */
function oturumKapandi(t){if(t&&t.bildir)t.bildir("Oturumunuz kapanmış. Yeniden giriş yapın; listeniz saklı.");var a=W.AlacamToptan;if(a&&a.yenile)a.yenile()}
/* yeniden: sonucu belirsiz talebi aynı kodla sor. Fiyatlar bir kez istenir (iste); gelmezse beklenmez, soru fiyatsız (k: 0) gider: talep
   oluşmuşsa sunucu adını döndürür, oluşmamışsa fiyat uymadığı için hiçbir şey oluşturmaz ve güncel değerleri bildirir. */
function gonder(yeniden,istendi){
  var t=T();if(!t||G.mesgul||Date.now()<G.bekle)return;
  var kayit=talepOku(),g;
  if(yeniden){
    if(!kayit)return;
    g={kalemler:kayit.kalemler.map(function(x){var f=t.fiyat(x.v);return{v:x.v,adet:x.adet,k:f?t.birim(f,x.adet):0}}),not:kayit.not||""};
    if(!istendi&&g.kalemler.some(function(x){return t.fiyat(x.v)===undefined})){t.fiyatIste(g.kalemler.map(function(x){return x.v})).then(function(){gonder(true,true)});return}
  }else{
    var oz={};((G.ozet&&G.ozet.kalemler)||[]).forEach(function(x){if(x&&typeof x.k==="number")oz[x.v]=x.k});
    g={kalemler:G.gidecek.k.map(function(x){return{v:x.v,adet:x.adet,k:x.v in oz?oz[x.v]:x.k}}),not:G.not.trim().slice(0,500)};
  }
  var imza=JSON.stringify([g.kalemler.map(function(x){return[x.v,x.adet]}),g.not]);
  var talep=kayit&&kayit.imza===imza?kayit.talep:t.uuid();   // aynı içerik: aynı talep kodu (ikinci taslak oluşmaz)
  talepYaz({talep:talep,imza:imza,kalemler:g.kalemler.map(function(x){return{v:x.v,adet:x.adet}}),not:g.not,belirsiz:!!(kayit&&kayit.belirsiz&&kayit.talep===talep)});
  G.mesgul=true;
  var b=panelEl&&panelEl.querySelector(".sp-onay, .sp-sor"),p=panelEl&&panelEl.querySelector(".sp-durum");
  if(b)b.disabled=true;if(p)p.textContent=yeniden?"Soruluyor…":"Gönderiliyor…";
  t.istek("siparis",{talep:talep,kalemler:g.kalemler,not:g.not}).then(function(y){
    var v=y.v||{};G.mesgul=false;
    if((y.kod===201||y.kod===200)&&v.durum==="olustu"){
      gecmisEkle(v.ad||"",g.kalemler);talepYaz(null);
      G.adim="tamam";G.ad=v.ad||"";G.not="";G.uyari=null;G.degisen={};G.haric={};G.ozet=null;
      sonucGoster();duyur("Talebiniz alındı"+(G.ad?", "+G.ad:""));return;
    }
    if(y.kod===409&&v.kod==="sonuc_belirsiz"){
      var k2=talepOku();if(k2){k2.belirsiz=true;talepYaz(k2)}
      G.adim="belirsiz";G.ileti=v.ileti||"";sonucGoster();return;
    }
    if(y.kod===409&&Array.isArray(v.kalemler)){
      talepYaz(null);   // içerik değişecek: yeniden gönderim yeni talep koduyla
      var etiket={fiyat_degisti:"Fiyat güncellendi.",miktar:"Miktar kuralı değişti.",katalogda_yok:"Kataloğunuzda yok.",tukendi:"Tükendi, gönderime katılmaz."}[v.kod]||"Güncellendi.";
      v.kalemler.forEach(function(x){
        if(!x||!x.v)return;var vv=String(x.v);
        if(v.kod==="tukendi")G.haric[vv]=1;
        else t.guncelle(vv,v.kod==="katalogda_yok"?{kod:"katalogda_yok"}:x);
        G.degisen[vv]=etiket;
      });
      G.adim="liste";G.uyari=v.ileti||"Bazı satırlar değişti.";panelCiz();
      if(panelEl)O.odakla(panelEl.querySelector(".sp-uyari button"));
      return;
    }
    if((y.kod===429||y.kod===503)){G.bekle=Date.now()+Math.min(600,Math.max(1,parseInt(v.bekle,10)||5))*1000;G.beklemeIleti=v.ileti;bekleYaz();return}
    if(y.kod===401||y.kod===403){oturumKapandi(t);return}
    if(b)b.disabled=false;if(p)p.textContent=v.ileti||"Talep gönderilemedi. Biraz sonra yeniden deneyin.";
  },function(){
    // bağlantı koptu: talep sunucuya ulaşmış olabilir; yeniden gönderilmez, aynı kodla sorulur
    G.mesgul=false;var k3=talepOku();if(k3){k3.belirsiz=true;talepYaz(k3)}
    G.adim="belirsiz";G.ileti="Bağlantı kesildi; talebinizin bize ulaşıp ulaşmadığı belli değil.";sonucGoster();
  });
}
function sonucGoster(){
  if(!panelEl)return;panelCiz();
  O.odakla(panelEl.querySelector(".sp-sonuc h3"));
}
function gecmisEkle(ad,kalemler){
  var vs={};kalemler.forEach(function(x){vs[x.v]=1});
  var k=L.filter(function(x){return x.v&&vs[x.v]}).map(function(x){var y={k:x.k,v:x.v,ad:x.ad,aile:x.aile,kod:x.kod,adet:x.adet,url:x.url,img:x.img};if(x.sk)y.sk=x.sk;return y});
  var a=gecmisOku();a.unshift({ad:ad,t:new Date().toISOString(),kalemler:k});gecmisYaz(a);
}
function icTikT(e){
  var t=e.target,ad=t.closest("[data-adet]");
  if(ad&&ad.closest(".sp-adet--t")){adetAdimT(ad);return true}
  if(t.closest(".sp-ekle")&&kart){kartEkle();return true}
  if(t.closest(".sp-fiyat-iste")){T().fiyatYeniden();if(kart)kartFiyatCiz();panelFiyatYaz();return true}
  if(t.closest(".sp-gonder")||t.closest(".sp-yeniden-gonder")){ozetAc();return true}
  if(t.closest(".sp-onay")){gonder(false);return true}
  if(t.closest(".sp-sor")){gonder(true);return true}
  if(t.closest(".sp-geri")){G.adim="liste";G.ileti="";panelCiz();O.odakla(panelEl.querySelector(".sp-gonder")||panelEl.querySelector(".sp-kapat"));return true}
  if(t.closest(".sp-son-temizle")){L=[];G.adim="liste";degisti();panelCiz();duyur("Liste temizlendi");O.odakla(panelEl.querySelector(".sp-kapat"));return true}
  if(t.closest(".sp-son-koru")){G.adim="liste";panelCiz();O.odakla(panelEl.querySelector(".sp-gonder")||panelEl.querySelector(".sp-kapat"));return true}
  var yg=t.closest(".sp-yeniden");if(yg){gecmistenEkle(+yg.getAttribute("data-g"));return true}
  return false;
}
/* toptan.js'ten: fiyatlar geldi (kart ve panel yerinde güncellenir), oturum değişti (panel yeniden çizilir) */
d.addEventListener("alacam-toptan",function(e){
  var tur=e.detail&&e.detail.tur;
  if(tur==="fiyat"){
    if(kartEl&&kart){kartFiyatCiz();if(kart.secenekler)[].forEach.call(kartEl.querySelectorAll(".sp-sec-s"),function(l){var v=l.querySelector("input").value,f=T()&&T().fiyat(v);l.querySelector("b").textContent=f?T().bicim(f.k):f===null?"—":""})}
    panelFiyatYaz();
  }else if(tur==="durum"){
    if(!T()){
      G.adim="liste";G.mesgul=false;
      if(kartEl&&kart)kartAc(kart.o);   // fiyatlı kart açıkken oturum bitti: aynı ürünün fiyatsız kartı
    }
    if(panelEl&&!G.mesgul)panelCiz();
  }
});

/* ---- sayfadaki dokunuş: sürüklemeden sonra gelen tıklama sayılmaz (sayfa çevirme) ---- */
var px=0,py=0,kaydi=false;
d.addEventListener("pointerdown",function(e){px=e.clientX;py=e.clientY;kaydi=false;sonTur=e.pointerType||""},true);
d.addEventListener("pointerup",function(e){if(Math.abs(e.clientX-px)>8||Math.abs(e.clientY-py)>8)kaydi=true},true);
d.addEventListener("click",function(e){
  if(kartEl&&kartEl.contains(e.target)||panelEl&&panelEl.contains(e.target)){icTik(e);return}
  if(e.defaultPrevented||e.button>0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||kaydi&&e.detail)return;   // klavyeyle tıklama (detail 0) sürükleme sayılmaz
  var o=ogeBul(e.target);if(!o)return;
  e.preventDefault();e.stopPropagation();
  kartAc(o);acilis=Date.now();ax=e.clientX;ay=e.clientY;
},true);
d.addEventListener("keydown",tus,true);
W.addEventListener("storage",function(e){if(e.key===ANAHTAR){oku();girisCiz();isaretle();panelCiz()}});

function baslat(){
  oku();girisCiz();
  ["k-sol","k-sag","l-icerik"].forEach(function(id){
    var y=d.getElementById(id);
    if(y&&W.MutationObserver)new MutationObserver(isaretPlanla).observe(y,{childList:true,subtree:true});
  });
  isaretPlanla();
}
W.AlacamSiparis={
  liste:function(){return L.map(function(x){return{k:x.k,ad:x.ad,aile:x.aile,kod:x.kod,url:x.url,adet:x.adet,v:x.v||""}})},
  ekle:function(o){if(!o||!o.k||!o.ad||bul(o.k)>=0||L.length>=SINIR)return false;L.push({k:String(o.k),ad:String(o.ad),aile:String(o.aile||""),kod:String(o.kod||""),url:String(o.url||""),img:String(o.img||""),adet:Math.max(1,parseInt(o.adet,10)||1),v:/^\d{1,24}$/.test(String(o.v||""))?String(o.v):""});degisti();return true},
  cikar:function(k){var i=bul(k);if(i<0)return false;L.splice(i,1);degisti();return true},
  temizle:function(){L=[];degisti()},mesaj:mesaj,ac:panelAc,kapat:kapat,ogeBul:ogeBul
};
if(d.readyState==="loading")d.addEventListener("DOMContentLoaded",baslat);else baslat();
})();

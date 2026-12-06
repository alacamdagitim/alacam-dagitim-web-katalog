/* Alaçam Dağıtım · sipariş listesi (kitap görünümü ve liste görünümü; stiller sepet.css)
   Okur bir ürün satırına dokunur: alttan kart açılır (görsel, aile, ad, stok kodu, miktar), "Listeye ekle" ile ürün listeye girer.
   Liste WhatsApp'a ya da e-postaya hazır mesaj olarak gider (adresler sayfadaki iletişim bölümünden) ya da panoya kopyalanır. Fiyat yok, üyelik yok, sunucuya hiçbir şey gönderilmez:
   liste yalnız bu cihazda (localStorage) durur.
   kitap.js'e ve liste.js'e bağımlı değildir; sayfaların HTML'ini okur (table.lt satırı, işaret tablosu hücresi, tek ürün satırı).
   İki görünüm aynı listeyi paylaşır (aynı anahtar): kitapta eklenen ürün liste görünümünde de işaretlidir.
   Görsele dokunmak galeriyi, satır sonundaki ok mağazayı eskisi gibi açar. Baskı kipinde (?yazdir=1) çalışmaz.
   API: AlacamSiparis.liste() · .ekle(oge) · .cikar(anahtar) · .temizle() · .mesaj() · .ac() */
(function(){
"use strict";
var W=window,d=document;
if(/[?&]yazdir=1(&|$)/.test(location.search))return;
var ANAHTAR="alacam-siparis-1",SINIR=300;
var KAPSAM=".k-yuva, #l-icerik";      // ürün satırlarının bulunduğu yerler: kitabın sayfaları, liste görünümünün içeriği
var L=[],kartEl=null,panelEl=null,perde=null,hap=null,btn=null,sonOdak=null,acik=null;
function oku(){
  try{var v=JSON.parse(W.localStorage.getItem(ANAHTAR)||"[]");
    L=Array.isArray(v)?v.filter(function(x){return x&&typeof x.k==="string"&&typeof x.ad==="string"}).slice(0,SINIR):[]}
  catch(e){L=[]}
}
function yaz(){try{W.localStorage.setItem(ANAHTAR,JSON.stringify(L))}catch(e){}}
function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function el(t,c,h){var e=d.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e}
function metin(n){return n?n.textContent.replace(/\s+/g," ").trim():""}
/* ekran okuyucu duyurusu: sayfada hazır bölge varsa (kitap: #k-duyuru) o, yoksa (liste görünümü) kendi bölgesi */
var duyuruEl=null;
function duyur(s){
  var a=d.getElementById("k-duyuru")||duyuruEl;
  if(!a&&d.body){
    a=duyuruEl=el("div");a.setAttribute("aria-live","polite");a.setAttribute("role","status");
    a.style.cssText="position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0";
    d.body.appendChild(a);
  }
  if(a)a.textContent=s;
}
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
  return o;
}
/* sayfalardaki satırları listeye göre işaretle (sayfalar çevrildikçe yeniden bağlanır) */
var isaretT=0;
function isaretle(){
  isaretT=0;
  var var_={};L.forEach(function(x){var_[x.k]=1});
  var eski=d.querySelectorAll(".sp-secili");
  for(var i=0;i<eski.length;i++)eski[i].classList.remove("sp-secili");
  if(!L.length)return;
  var aday=d.querySelectorAll(".k-yuva table.lt tbody tr:not(.sg), .k-yuva .fam--s, #l-icerik table.lt tbody tr:not(.sg), #l-icerik article.fm--s");
  for(var j=0;j<aday.length;j++){
    var e=aday[j];
    if(e.tagName==="TR"&&matrisMi(e.closest("table"))){
      var hs=e.querySelectorAll(".mc a");
      for(var h=0;h<hs.length;h++){var om=ogeBul(hs[h]);if(om&&var_[om.k])om.isaret.classList.add("sp-secili")}
      continue;
    }
    var o=ogeBul(e.tagName==="TR"?(e.querySelector(".nm a")||e):(e.querySelector(".sxn, .fh h3 a")||e));
    if(o&&var_[o.k])o.isaret.classList.add("sp-secili");
  }
}
function isaretPlanla(){if(!isaretT)isaretT=setTimeout(isaretle,120)}

/* ---- giriş: geniş ekranda araç çubuğu düğmesi, dar ekranda (liste doluysa) sağ altta düğme ---- */
function girisCiz(){
  var n=L.length,ust=d.getElementById("k-ust"),lust=d.querySelector(".hd-s");
  if(!btn&&ust){
    btn=el("button","k-btn sp-btn");btn.type="button";btn.id="k-sepet";btn.title="Sipariş listesi";
    var once=d.getElementById("k-liste")||d.getElementById("k-pdf");
    if(once)ust.insertBefore(btn,once);else ust.appendChild(btn);
    btn.addEventListener("click",panelAc);
  }else if(!btn&&lust){      // liste görünümü: üst çubukta, "Kitap görünümü" düğmesinin önünde
    btn=el("button","l-kitap sp-l");btn.type="button";btn.id="l-sepet";btn.title="Sipariş listesi";
    var lonce=d.getElementById("l-kitap");
    if(lonce)lust.insertBefore(btn,lonce);else lust.appendChild(btn);
    btn.addEventListener("click",panelAc);
    d.documentElement.classList.add("sp-liste");
  }
  if(btn){
    btn.setAttribute("aria-label","Sipariş listesi"+(n?", "+n+" ürün":""));
    btn.innerHTML=(btn.id==="l-sepet"?'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h9M18 15v6M15 18h6"/></svg><span>Sipariş listesi</span>':
      '<svg class="k-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h9M18 15v6M15 18h6"/></svg><span class="k-etiket" aria-hidden="true">Sipariş listesi</span>')+(n?'<b class="sp-say">'+n+"</b>":"");
  }
  if(n&&!hap){hap=el("button","sp-hap");hap.type="button";hap.addEventListener("click",panelAc);d.body.appendChild(hap)}
  d.documentElement.classList.toggle("sp-dolu",n>0);   // liste doluyken sağ alttaki düğme sayfanın sonunu örtmesin (sepet.css)
  if(hap){if(n){hap.hidden=false;hap.innerHTML='Sipariş listesi <b class="sp-say">'+n+"</b>";hap.setAttribute("aria-label","Sipariş listesi, "+n+" ürün")}else hap.hidden=true}
}
function degisti(){yaz();girisCiz();isaretle()}

/* ---- kart ve panel ---- */
function adetKutusu(n){return'<div class="sp-adet"><button type="button" data-adet="-1" aria-label="Azalt">−</button><output aria-live="polite">'+n+'</output><button type="button" data-adet="1" aria-label="Artır">+</button></div>'}
function kapat(){
  [kartEl,panelEl,perde].forEach(function(e){if(e&&e.parentNode)e.parentNode.removeChild(e)});
  kartEl=panelEl=perde=null;acik=null;
  d.documentElement.classList.remove("sp-modal");
  var a=d.querySelectorAll(".sp-acik");for(var i=0;i<a.length;i++)a[i].classList.remove("sp-acik");
  if(sonOdak&&sonOdak.focus&&d.contains(sonOdak)){try{sonOdak.focus({preventScroll:true})}catch(e){}}
  sonOdak=null;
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
function perdeAc(){perde=el("div","sp-perde");perde.addEventListener("click",perdeTik);d.body.appendChild(perde);d.documentElement.classList.add("sp-modal")}
/* kart ve panel "modal" katmandır: Tab içinde döner; açıkken sayfanın kendi tuşları (sayfa çevirme, arama) çalışmaz */
function odaklanir(kap){
  return [].filter.call(kap.querySelectorAll('a[href],button:not([disabled]),input,[tabindex]:not([tabindex="-1"])'),function(x){return x.offsetParent!==null||x.getClientRects().length});
}
function tus(e){
  var kap=kartEl||panelEl;if(!kap)return;
  if(e.key==="Escape"||e.key==="Esc"){e.preventDefault();e.stopPropagation();kapat();return}
  if(e.key==="Tab"){
    var o=odaklanir(kap);if(!o.length){e.preventDefault();return}
    var ilk=o[0],son=o[o.length-1],simdi=d.activeElement;
    if(!kap.contains(simdi)){e.preventDefault();(e.shiftKey?son:ilk).focus()}
    else if(e.shiftKey&&simdi===ilk){e.preventDefault();son.focus()}
    else if(!e.shiftKey&&simdi===son){e.preventDefault();ilk.focus()}
    return;
  }
  if(!e.metaKey&&!e.ctrlKey&&!e.altKey)e.stopPropagation();   // sayfanın tuş dinleyicilerine (kitap.js: sayfa çevirme) ulaşmasın; düğmelerin kendi Enter/Boşluk davranışı sürer
}
function kartAc(o){
  kapat();sonOdak=d.activeElement;acik=o;
  var i=bul(o.k),var_=i>=0,n=var_?L[i].adet:1;
  if(o.isaret)o.isaret.classList.add("sp-acik");
  perdeAc();
  kartEl=el("div","sp-kart");kartEl.setAttribute("role","dialog");kartEl.setAttribute("aria-modal","true");kartEl.setAttribute("aria-label","Ürünü listeye ekle");
  kartEl.innerHTML=(o.img?'<img src="'+esc(o.img)+'" alt="">':'<span class="sp-gorselsiz" aria-hidden="true"></span>')+
    '<div class="sp-ad">'+(o.aile?"<small>"+esc(o.aile)+"</small>":"")+"<strong>"+esc(o.ad)+"</strong>"+(o.kod?'<span>Stok kodu '+esc(o.kod)+"</span>":"")+"</div>"+
    '<div class="sp-alt">'+adetKutusu(n)+'<button type="button" class="sp-ekle">'+(var_?"Miktarı güncelle":"Listeye ekle")+"</button></div>"+
    '<div class="sp-ek">'+(o.url?'<a href="'+esc(o.url)+'" target="_blank" rel="noopener">Mağazada gör</a>':"")+(var_?'<button type="button" class="sp-cikar">Listeden çıkar</button>':"")+
    '<button type="button" class="sp-vazgec">Kapat</button></div>';
  d.body.appendChild(kartEl);
  var b=kartEl.querySelector(".sp-ekle");try{b.focus({preventScroll:true})}catch(e){}
}
function panelAc(){
  kapat();sonOdak=d.activeElement;
  perdeAc();
  panelEl=el("aside","sp-panel");panelEl.setAttribute("role","dialog");panelEl.setAttribute("aria-modal","true");panelEl.setAttribute("aria-label","Sipariş listesi");
  d.body.appendChild(panelEl);panelCiz();
  var k=panelEl.querySelector(".sp-kapat");try{k.focus({preventScroll:true})}catch(e){}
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
  var n=L.length,wa=waBag(),ep=epBag();
  panelEl.innerHTML="<header><h2>Sipariş listesi</h2><span>"+(n?n+" ürün":"")+'</span><button type="button" class="sp-kapat">Kapat</button></header>'+
    (n?"<ul>"+L.map(function(x,i){
      return'<li data-i="'+i+'">'+(x.img?'<img src="'+esc(x.img)+'" alt="" loading="lazy">':'<span class="sp-gorselsiz" aria-hidden="true"></span>')+"<strong>"+esc(x.ad)+"</strong><small>"+
        esc([x.aile,x.kod].filter(Boolean).join(" · "))+"</small>"+adetKutusu(x.adet)+'<button type="button" class="sp-sil" aria-label="'+esc(x.ad)+' listeden çıkar">×</button></li>';
    }).join("")+"</ul>":'<p class="sp-bos">Listeniz boş. Katalogda bir ürün satırına dokunun, açılan karttan listeye ekleyin.</p>')+
    "<footer>"+(n&&wa?'<a class="sp-wa" href="'+esc(wa)+'" target="_blank" rel="noopener">WhatsApp ile gönder</a>':"")+
    (n&&ep?'<a class="sp-ep" href="'+esc(ep)+'">E-postayla gönder</a>':"")+
    (n?'<button type="button" class="sp-kop">Listeyi kopyala</button><button type="button" class="sp-temizle">Listeyi temizle</button>':"")+
    "<p>Fiyat ve stok bilgisi yanıtla birlikte gelir. Liste yalnız bu cihazda tutulur; siz gönderene kadar kimse görmez.</p></footer>";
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
function icTik(e){
  var t=e.target;if(!t.closest)return;
  var ad=t.closest("[data-adet]");
  if(ad){
    var n=adetDegis(ad.parentNode,parseInt(ad.getAttribute("data-adet"),10));
    var li=ad.closest("li[data-i]");
    if(li){var x=L[parseInt(li.getAttribute("data-i"),10)];if(x){x.adet=n;yaz();var wa=panelEl.querySelector(".sp-wa"),ep=panelEl.querySelector(".sp-ep");if(wa)wa.href=waBag();if(ep)ep.href=epBag()}}
    return;
  }
  if(t.closest(".sp-ekle")&&acik){
    var adet=parseInt(kartEl.querySelector("output").textContent,10)||1,i=bul(acik.k);
    if(i>=0)L[i].adet=adet;
    else if(L.length<SINIR)L.push({k:acik.k,ad:acik.ad,aile:acik.aile,kod:acik.kod,url:acik.url,img:acik.img,adet:adet});
    duyur(acik.ad+" listede, miktar "+adet);kapat();degisti();return;
  }
  if(t.closest(".sp-cikar")&&acik){var j=bul(acik.k);if(j>=0)L.splice(j,1);duyur(acik.ad+" listeden çıkarıldı");kapat();degisti();return}
  if(t.closest(".sp-vazgec")||t.closest(".sp-kapat")){kapat();return}
  var sil=t.closest(".sp-sil");
  if(sil){
    var si=parseInt(sil.parentNode.getAttribute("data-i"),10),sad=L[si]?L[si].ad:"";
    L.splice(si,1);degisti();panelCiz();if(sad)duyur(sad+" listeden çıkarıldı");
    // panel yeniden çizildi: odak sıradaki satırın (yoksa öncekinin) silme düğmesine, liste boşaldıysa "Kapat"a geçer
    var sl=panelEl.querySelectorAll(".sp-sil"),so=sl[Math.min(si,sl.length-1)]||panelEl.querySelector(".sp-kapat");
    if(so){try{so.focus({preventScroll:true})}catch(x){}}
    return;
  }
  if(t.closest(".sp-temizle")){L=[];degisti();panelCiz();duyur("Liste temizlendi");var sk=panelEl.querySelector(".sp-kapat");if(sk){try{sk.focus({preventScroll:true})}catch(x){}}return}
  var kop=t.closest(".sp-kop");if(kop)kopyala(kop);
}

/* ---- sayfadaki dokunuş: sürüklemeden sonra gelen tıklama sayılmaz (sayfa çevirme) ---- */
var px=0,py=0,kaydi=false;
d.addEventListener("pointerdown",function(e){px=e.clientX;py=e.clientY;kaydi=false;sonTur=e.pointerType||""},true);
d.addEventListener("pointerup",function(e){if(Math.abs(e.clientX-px)>8||Math.abs(e.clientY-py)>8)kaydi=true},true);
d.addEventListener("click",function(e){
  if(kartEl&&kartEl.contains(e.target)||panelEl&&panelEl.contains(e.target)){icTik(e);return}
  if(e.defaultPrevented||e.button>0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||kaydi)return;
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
  liste:function(){return L.map(function(x){return{k:x.k,ad:x.ad,aile:x.aile,kod:x.kod,url:x.url,adet:x.adet}})},
  ekle:function(o){if(!o||!o.k||!o.ad||bul(o.k)>=0||L.length>=SINIR)return false;L.push({k:String(o.k),ad:String(o.ad),aile:String(o.aile||""),kod:String(o.kod||""),url:String(o.url||""),img:String(o.img||""),adet:Math.max(1,parseInt(o.adet,10)||1)});degisti();return true},
  cikar:function(k){var i=bul(k);if(i<0)return false;L.splice(i,1);degisti();return true},
  temizle:function(){L=[];degisti()},mesaj:mesaj,ac:panelAc,kapat:kapat,ogeBul:ogeBul
};
if(d.readyState==="loading")d.addEventListener("DOMContentLoaded",baslat);else baslat();
})();

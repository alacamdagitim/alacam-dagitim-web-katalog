/* Alaçam Dağıtım · firma girişi ve toptan fiyatlar (kitap görünümü ve liste görünümü; stiller toptan.css)
   Sunucu ile sözleşme: canli/toptan/SOZLESME.md. Herkese açık katalog fiyatsızdır; fiyatlar yalnız "toptan" girişten sonra, bu sayfanın
   belleğinde durur (localStorage, sessionStorage ya da önbelleğe yazılmaz).
   - Üst çubukta "Firma girişi": giriş Shopify'ın müşteri girişiyle yapılır (sunucu yönlendirir), dönüşte adres #toptan=… taşır.
   - Durum "toptan": sayfadaki boş fiyat hücreleri (.fy[data-v], f=1 düzeni) ekrana yaklaştıkça doldurulur; sipariş kartı ve listesi
     (sepet.js) fiyatları ve taslak siparişi bu dosyanın API'siyle kullanır. "tanimsiz": başvuru formu. "bekliyor": inceleme notu.
   - i=ben "hazir: false" derse ya da bu dosya yüklenmezse hiçbir şey çizilmez, katalog eskisi gibi çalışır.
   Fiyatlı düzen (f=1) kararı sayfa başındaki betikte verilir (alacam_t çerezi: window.__fiyatli); oturum toptan değilse bu dosya
   herkese açık düzene döndürür ("alacam-toptan" olayı, tur "duzen": kitap.js ve liste.js yerinde yeniler).
   Baskıda (?yazdir=1) çalışmaz. Gömülü kipte (?gomulu=1: katalog başka bir sitenin sayfasındaki çerçevede) tarayıcılar çerezi
   göndermez; oturum orada çerezle değil istek başlığıyla (X-Alacam-Oturum) taşınır: değer bellekte ve sekmenin oturum deposunda
   (sessionStorage) durur, sekme kapanınca silinir. İçinde fiyat yoktur. Fiyatlı düzen işareti de aynı depodadır (alacam-toptan-f).
   API: AlacamToptan.acik() · .durum() · .fiyat(v) · .fiyatIste([v]) · .fiyatHata([v]) · .fiyatYeniden() · .bicim(kuruş) · .birim(f,adet) · .kural(f,adet) · .kuralMetni(f) ·
        .kademeMetni(f) · .urun(v) · .istek(i,gövde) · .uuid() · .guncelle(v,değerler) · .kdvMetni() · .girisAc() · .basvuruAc() · .bildir(metin) ·
        .talepAcik() · .talepAc(odak dönüşü): girişsiz sipariş talebi (firma bilgisi formu; sunucu ?i=talep, yanıtta fiyat yok)
   Olay: document > "alacam-toptan" (detail.tur: "durum" | "fiyat" | "duzen") */
(function(){
"use strict";
var W=window,d=document,de=d.documentElement,q=location.search;
if(/[?&]yazdir=1(&|$)/.test(q))return;
var GM=/[?&]gomulu=1(&|$)/.test(q);
var API="/api/toptan",IPUCU="alacam-toptan-hazir",DON="alacam-toptan-don",TASLAK="alacam-toptan-basvuru";
var OT_BASLIK="X-Alacam-Oturum",OT_DEPO="alacam-toptan-oturum",F_DEPO="alacam-toptan-f",jeton=null;
var D={hazir:false,giris:false},F={},URUN={},hataZ={},HATA_SN=15;   // HATA_SN: düşen kimlik, okur istemeden bu süre içinde yeniden sorulmaz

/* ---- yardımcılar ---- */
var O=W.AlacamOrtak,esc=O.esc,el=O.el,duyur=O.duyur;
function yerel(){try{return W.localStorage}catch(e){return null}}
function oturumluk(){try{return W.sessionStorage}catch(e){return null}}
/* fiyatlı düzen işareti: kendi adresinde alacam_t çerezi (sunucu yazar), gömülü kipte sekmenin oturum deposu (bu dosya yazar) */
function cerezVar(){
  if(GM){var s=oturumluk();try{return!!(s&&s.getItem(F_DEPO)==="1")}catch(e){return false}}
  return/(?:^|;\s*)alacam_t=1(?:;|$)/.test(d.cookie);
}
function isaretSil(){
  if(GM){var s=oturumluk();try{if(s)s.removeItem(F_DEPO)}catch(e){}return}
  try{d.cookie="alacam_t=; Max-Age=0; Path=/; SameSite=Lax"}catch(e){}
}
function isaretYaz(){if(!GM)return;var s=oturumluk();try{if(s)s.setItem(F_DEPO,"1")}catch(e){}}
/* gömülü kip: oturum değeri (sunucunun imzaladığı metin). Depo kapalıysa (gizli sekme, engelli depo) yalnız bellekte kalır. */
function jetonOku(){
  if(jeton===null){var s=oturumluk();try{jeton=(s&&s.getItem(OT_DEPO))||""}catch(e){jeton=""}if(!/^[A-Za-z0-9_.-]{20,3000}$/.test(jeton))jeton=""}
  return jeton;
}
function jetonYaz(v){
  jeton=/^[A-Za-z0-9_.-]{20,3000}$/.test(v||"")?v:"";
  var s=oturumluk();try{if(s){if(jeton)s.setItem(OT_DEPO,jeton);else s.removeItem(OT_DEPO)}}catch(e){}
}
function yay(tur){try{d.dispatchEvent(new CustomEvent("alacam-toptan",{detail:{tur:tur}}))}catch(e){}}
function uuid(){
  var c=W.crypto;
  if(c&&c.randomUUID)return c.randomUUID();
  var b=new Uint8Array(16);
  if(c&&c.getRandomValues)c.getRandomValues(b);else for(var i=0;i<16;i++)b[i]=Math.floor(Math.random()*256);
  b[6]=b[6]&15|64;b[8]=b[8]&63|128;
  var h=[].map.call(b,function(x){return(x+256).toString(16).slice(1)}).join("");
  return h.slice(0,8)+"-"+h.slice(8,12)+"-"+h.slice(12,16)+"-"+h.slice(16,20)+"-"+h.slice(20);
}
var SVG_KISI='<svg class="t-i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3.6"/><path d="M4.5 20c1.2-3.6 4-5.6 7.5-5.6s6.3 2 7.5 5.6"/></svg>';

/* ---- sunucu ---- */
/* ISTEK_SN: yanıtsız kalan istek bırakılır (sunucunun kendi sınırı 30 sn); çağıran bunu bağlantı kopması gibi görür */
var ISTEK_SN=40;
function istek(i,govde,ek){
  var o={credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json"}},ctl=W.AbortController?new AbortController():null,zm;
  if(ctl){o.signal=ctl.signal;zm=setTimeout(function(){ctl.abort()},ISTEK_SN*1000)}
  if(GM)o.headers[OT_BASLIK]=jetonOku()||"0";   // gömülü kip: oturum başlıkta; başlık geldiyse sunucu çerezi okumaz ve yazmaz
  if(govde!==undefined){o.method="POST";o.headers["Content-Type"]="application/json";o.body=JSON.stringify(govde)}
  return fetch(API+"?i="+encodeURIComponent(i)+(ek||""),o).then(function(r){
    if(GM){var y=r.headers.get(OT_BASLIK);if(y!==null)jetonYaz(y)}   // yeni ya da yenilenmiş oturum; çıkışta "0"
    return r.text().then(function(m){var v=null;try{v=m?JSON.parse(m):null}catch(e){}return{kod:r.status,v:v&&typeof v==="object"?v:{}}});
  }).then(function(y){clearTimeout(zm);return y},function(e){clearTimeout(zm);throw e});
}

/* ---- para ve miktar kuralları (kuruş; 125000 = 1.250,00 ₺) ---- */
function bicim(k){
  if(typeof k!=="number"||!isFinite(k))return"—";
  var n=Math.round(Math.abs(k)),l=String(Math.floor(n/100)).replace(/\B(?=(\d{3})+(?!\d))/g,"."),kr=("0"+n%100).slice(-2);
  return(k<0?"-":"")+l+","+kr+" ₺";
}
function tamsayi(x,y){x=parseInt(x,10);return x>=1?x:y}
function kademeler(f){
  return(f&&Array.isArray(f.kd)?f.kd:[]).filter(function(x){return Array.isArray(x)&&tamsayi(x[0],0)>0&&typeof x[1]==="number"}).sort(function(a,b){return a[0]-b[0]});
}
function birim(f,adet){   // o miktarda geçerli birim fiyat (kademeler uygulanmış)
  if(!f||typeof f.k!=="number")return null;
  var k=f.k;kademeler(f).forEach(function(x){if(adet>=x[0])k=x[1]});
  return k;
}
function kural(f,n){      // geçerli en yakın miktar: en az min, art'ın katlarıyla, en çok mak
  var mn=tamsayi(f&&f.min,1),ar=tamsayi(f&&f.art,1),mk=tamsayi(f&&f.mak,0);
  var ust=mk?(mk<mn?mn:mn+Math.floor((mk-mn)/ar)*ar):mn+Math.floor((99999-mn)/ar)*ar;
  var g=parseInt(n,10),s;
  if(!(g>=1))s=mn;else if(g<=mn)s=mn;else s=mn+Math.round((g-mn)/ar)*ar;
  if(s>ust)s=ust;
  return{adet:s,min:mn,art:ar,mak:mk,ust:ust,degisti:s!==g};
}
function kuralMetni(f){
  var r=kural(f,1),a=[];
  if(r.min>1)a.push("en az "+r.min+" adet");
  if(r.art>1)a.push(r.art+" adet artışla");
  if(r.mak)a.push("en çok "+r.mak+" adet");
  if(!a.length)return"";
  var m=a.join(" · ");return m.charAt(0).toUpperCase()+m.slice(1);
}
function kademeMetni(f){return kademeler(f).map(function(x){return x[0]+"+ adet "+bicim(x[1])}).join(" · ")}
function gecerli(f){return!!f&&typeof f==="object"&&typeof f.k==="number"&&isFinite(f.k)&&f.k>=0}
function kdvMetni(){return D.kdv_dahil===true?"Fiyatlar KDV dahildir.":D.kdv_dahil===false?"Fiyatlar KDV hariçtir.":""}
function acik(){return!!(D.giris&&D.durum==="toptan")}

/* ---- fiyatlar: en çok 120 kimlik bir istekte, aynı anda en çok iki istek; yanıtlar yalnız bellekte ---- */
var kuyruk=[],kuyrukta={},istekte=0,bekleyenler=[];
function fiyatIste(vs){
  vs=(vs||[]).map(String);
  if(acik()){
    var simdi=Date.now();
    vs.forEach(function(v){
      if(!/^\d{1,24}$/.test(v)||v in F||kuyrukta[v]||(hataZ[v]&&simdi-hataZ[v].t<HATA_SN*1000))return;
      kuyrukta[v]=1;kuyruk.push(v);
    });
    akit();
  }
  return new Promise(function(ok){
    var kontrol=function(){return!vs.some(function(v){return kuyrukta[v]})};
    if(kontrol())ok();else bekleyenler.push({k:kontrol,ok:ok});
  });
}
function akit(){
  while(istekte<2&&kuyruk.length){
    var parca=kuyruk.splice(0,120);istekte++;
    (function(p){
      istek("fiyat",{v:p}).then(function(y){
        if(y.kod===200&&y.v.f&&typeof y.v.f==="object"){
          p.forEach(function(v){var x=y.v.f[v];F[v]=gecerli(x)?x:null;delete hataZ[v]});yenidenN=0;
          if("kdv_dahil" in y.v&&y.v.kdv_dahil!==D.kdv_dahil){D.kdv_dahil=y.v.kdv_dahil;kdvYaz()}
        }else{
          fiyatDustu(p);
          if(y.kod===401||y.kod===403)ben();   // oturum kapanmış ya da toptan değil: durumu yeniden sor
        }
      },function(){fiyatDustu(p)}).then(function(){
        p.forEach(function(v){delete kuyrukta[v]});istekte--;
        doldur();yay("fiyat");
        bekleyenler=bekleyenler.filter(function(b){if(b.k()){b.ok();return false}return true});
        akit();
      });
    })(parca);
  }
}
/* düşen fiyat isteği: hâlâ gereken kimlikler (sayfada, listede ya da açık kartta) artan aralıklarla kendiliğinden yeniden istenir;
   bu arada kart ve panel "alınamadı" der (fiyatHata), okur düğmeyle hemen isteyebilir (fiyatYeniden) */
var YENIDEN_SN=[4,12,30,60],yenidenN=0,yenidenZ=0;
function yenidenPlanla(){
  if(yenidenZ||!acik())return;
  yenidenZ=setTimeout(function(){yenidenZ=0;if(d.hidden){yenidenPlanla();return}yenidenIste()},YENIDEN_SN[Math.min(yenidenN,YENIDEN_SN.length-1)]*1000);
}
function yenidenIste(){
  var gerek={},v,kart=!!d.querySelector(".sp-kart--t");
  [].forEach.call(d.querySelectorAll("#k-kitap-ic [data-v], #l-icerik [data-v]"),function(e){gerek[e.getAttribute("data-v")]=1});
  if(W.AlacamSiparis)W.AlacamSiparis.liste().forEach(function(x){if(x.v)gerek[x.v]=1});
  var vs=Object.keys(hataZ).filter(function(x){return!(x in F)&&(kart||gerek[x])});
  for(v in hataZ)delete hataZ[v];
  if(vs.length)fiyatIste(vs);
}
function fiyatHata(vs){return vs.some(function(v){return v&&hataZ[v]&&!(v in F)&&!kuyrukta[v]})}
function fiyatYeniden(){clearTimeout(yenidenZ);yenidenZ=0;yenidenIste()}
function fiyatDustu(p){var t=Date.now();p.forEach(function(v){hataZ[v]={t:t}});yenidenN++;yenidenPlanla()}
/* sayfadaki fiyat hücreleri: bellekteki yanıtla; bilinmeyen boş kalır (yükleniyor), katalogda olmayan "—" */
function doldur(kok){
  if(!acik())return;
  var h=(kok||d).querySelectorAll(".fy[data-v]");
  for(var i=0;i<h.length;i++){
    var c=h[i],v=c.getAttribute("data-v");if(!(v in F))continue;
    var m=F[v]?bicim(F[v].k):"—";
    if(c.textContent!==m)c.textContent=m;
  }
}
/* hangi kimlikler istenir: kitapta bağlı sayfalar (görünen yayı ve komşuları; görünenler önce), liste görünümünde ekrana yaklaşan aileler */
var taramaZ=0,io=null;
function taraPlanla(){if(!taramaZ)taramaZ=setTimeout(tara,60)}
function kimlikler(kok){
  var a=[];if(kok.hasAttribute&&kok.hasAttribute("data-v"))a.push(kok.getAttribute("data-v"));
  [].forEach.call(kok.querySelectorAll("[data-v]"),function(e){a.push(e.getAttribute("data-v"))});
  return a;
}
function tara(){
  taramaZ=0;if(!acik())return;
  var kitap=d.getElementById("k-kitap-ic"),liste=d.getElementById("l-icerik");
  if(kitap){
    doldur(kitap);
    var on=[],arka=[];
    [].forEach.call(kitap.querySelectorAll("[data-v]"),function(e){(e.closest(".k-yuva,.k-yaprak")?on:arka).push(e.getAttribute("data-v"))});
    fiyatIste(on.concat(arka));
  }
  if(liste){
    doldur(liste);
    if(!W.IntersectionObserver){fiyatIste(kimlikler(liste));return}
    if(!io)io=new IntersectionObserver(function(es){
      var vs=[];es.forEach(function(e){if(e.isIntersecting)vs=vs.concat(kimlikler(e.target))});
      if(vs.length)fiyatIste(vs);
    },{rootMargin:"700px 0px"});
    [].forEach.call(liste.querySelectorAll("[data-v]"),function(e){
      var k=e.closest("article")||e.closest("section")||e;
      if(!k.__tIzle){k.__tIzle=1;io.observe(k)}
    });
  }
}
var izleyici=null;
function taramaKur(){
  if(izleyici||!W.MutationObserver)return tara();
  izleyici=new MutationObserver(function(ms){
    for(var i=0;i<ms.length;i++){var t=ms[i].target;if(!(t.classList&&t.classList.contains("fy"))){taraPlanla();return}}
  });
  ["k-kitap-ic","l-icerik"].forEach(function(id){var y=d.getElementById(id);if(y)izleyici.observe(y,{childList:true,subtree:true})});
  tara();
}
function urun(v){   // satırın seçenekleri (paket, koli): her biri kendi fiyatıyla; yanıtlar bellekte
  v=String(v||"");
  if(!acik()||!/^\d{1,24}$/.test(v))return Promise.resolve(null);
  if(!URUN[v])URUN[v]=istek("urun",undefined,"&v="+encodeURIComponent(v)).then(function(y){
    var s=y.kod===200&&Array.isArray(y.v.secenekler)?y.v.secenekler.filter(function(x){return x&&/^\d{1,24}$/.test(String(x.v))}):null;
    if(!s||!s.length){delete URUN[v];return null}
    s.forEach(function(x){x.v=String(x.v);F[x.v]=gecerli(x)?{k:x.k,e:x.e,min:x.min,art:x.art,mak:x.mak,kd:x.kd}:null});
    return s;
  },function(){delete URUN[v];return null});
  return URUN[v];
}
function guncelle(v,o){   // sipariş yanıtındaki güncel değerler (409): bellekteki fiyatı değiştir, hücreleri yeniden yaz
  v=String(v);var f=F[v];
  if(o&&o.kod==="katalogda_yok"){F[v]=null}
  else if(o){
    f=f?Object.assign({},f):{k:null,e:null,min:1,art:1,mak:null,kd:[]};
    ["k","min","art","mak"].forEach(function(a){if(a in o)f[a]=o[a]});
    if("k" in o)f.kd=[];   // fiyat değiştiyse eski kademeler geçersiz
    F[v]=gecerli(f)?f:null;
  }
  Object.keys(URUN).forEach(function(k){delete URUN[k]});
  doldur();yay("fiyat");
}

/* ---- modal kutular: Tab içeride döner, Esc kapatır, odak açanına döner ---- */
var acikKutu=null;
function kutuKapat(zorla){
  var k=acikKutu;if(!k)return;
  if(k.kilitli&&zorla!==true){k.kilitli();return}   // gönderim sürüyor: kutu, sonucu gösterene kadar kapanmaz
  acikKutu=null;k.katman.bitti();
  [k.el,k.perde].forEach(function(e){if(e&&e.parentNode)e.parentNode.removeChild(e)});
  if(!k.modalVardi)de.classList.remove("sp-modal");
  de.classList.remove("t-modal");
  d.removeEventListener("keydown",kutuTus,true);
  if(k.kapaninca)k.kapaninca();
  O.odakla(k.donus);
}
function kutuTus(e){
  var k=acikKutu;if(!k)return;
  if(e.key==="Escape"||e.key==="Esc"){e.preventDefault();e.stopPropagation();kutuKapat();return}
  if(e.key==="Tab"){O.sekme(e,k.el);return}
  if(!e.metaKey&&!e.ctrlKey&&!e.altKey)e.stopPropagation();   // sayfanın tuşları (kitapta sayfa çevirme) kutu açıkken çalışmaz
}
function kutuAc(sinif,baslikId,html,secenek){
  kutuKapat(true);secenek=secenek||{};
  var ae=d.activeElement;if(!ae||ae===d.body)ae=dugme;   // kendiliğinden açılan kutu (girişten dönüş): odak kapanınca giriş düğmesine
  var k={donus:secenek.donus||ae,modalVardi:de.classList.contains("sp-modal"),kapaninca:secenek.kapaninca};
  k.perde=el("div","t-perde"+(secenek.saydam?" t-perde--saydam":""));
  k.perde.addEventListener("click",function(){kutuKapat()});
  k.el=el("div","t-kutu "+sinif,html);
  k.el.setAttribute("role","dialog");k.el.setAttribute("aria-modal","true");
  if(baslikId)k.el.setAttribute("aria-labelledby",baslikId);else if(secenek.etiket)k.el.setAttribute("aria-label",secenek.etiket);
  d.body.appendChild(k.perde);d.body.appendChild(k.el);
  de.classList.add("sp-modal","t-modal");
  acikKutu=k;k.katman=O.katman(kutuKapat);   // Geri düğmesi kutuyu kapatır
  d.addEventListener("keydown",kutuTus,true);
  k.el.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-t-kapat]");if(b){e.preventDefault();kutuKapat()}});
  O.odakla(secenek.odak?k.el.querySelector(secenek.odak):O.odaklanir(k.el)[0]);
  return k.el;
}

/* ---- kısa bildirim (görsel; ekran okuyucuya duyur ile) ---- */
var bildirimEl=null,bildirimZ=0;
function bildir(m){
  duyur(m);
  if(!d.body)return;
  if(!bildirimEl){bildirimEl=el("div","t-bildirim");bildirimEl.setAttribute("aria-hidden","true");d.body.appendChild(bildirimEl)}
  bildirimEl.textContent=m;bildirimEl.hidden=false;
  clearTimeout(bildirimZ);bildirimZ=setTimeout(function(){bildirimEl.hidden=true},4200);
}

function bildirimGizle(){if(bildirimEl)bildirimEl.hidden=true}

/* ---- üst çubuktaki giriş düğmesi ---- */
var dugme=null;
function etiket(){return D.giris?(D.firma||D.eposta||"Firma hesabı"):"Firma girişi"}
function kontrolCiz(){
  if(!D.hazir){if(dugme&&dugme.parentNode)dugme.parentNode.removeChild(dugme);dugme=null;de.classList.remove("t-var");return}
  if(!dugme){
    var ust=d.getElementById("k-ust"),lust=d.querySelector(".hd-s");
    if(ust){       // kitap: boşluğun hemen sağı (sağdaki düğmeler yerinden oynamaz)
      dugme=el("button","k-btn t-giris");var bos=ust.querySelector(".k-bos");
      if(bos&&bos.nextSibling)ust.insertBefore(dugme,bos.nextSibling);else ust.appendChild(dugme);
    }else if(lust){  // liste görünümü: arama kutusunun hemen sağı (kutu daralır, düğmeler yerinde kalır)
      dugme=el("button","t-giris t-giris--l");var sr=lust.querySelector(".sr");
      if(sr&&sr.nextSibling)lust.insertBefore(dugme,sr.nextSibling);else lust.appendChild(dugme);
    }else return;
    dugme.type="button";dugme.id="t-giris";dugme.setAttribute("aria-haspopup","dialog");
    dugme.addEventListener("click",function(){if(D.giris)menuAc();else girisAc()});
  }
  var e=etiket();
  dugme.classList.toggle("t-girildi",!!D.giris);
  dugme.title=D.giris?e:"Firma girişi";
  dugme.setAttribute("aria-label",D.giris?"Firma hesabı: "+e:"Firma girişi");
  dugme.innerHTML=SVG_KISI+'<span class="t-etiket" aria-hidden="true">'+esc(e)+"</span>";
  de.classList.add("t-var");
}
function kdvYaz(){
  var m=acik()?kdvMetni():"";
  [["k-ck-alt",".k-ck-alt"],["l-ft",".ft-k"]].forEach(function(x){
    var yer=d.querySelector(x[1]);if(!yer)return;
    var p=d.getElementById("t-kdv-"+x[0]);
    if(!m){if(p)p.parentNode.removeChild(p);return}
    if(!p){p=el("p","t-kdv");p.id="t-kdv-"+x[0];if(x[0]==="k-ck-alt")yer.appendChild(p);else yer.parentNode.insertBefore(p,yer.nextSibling)}
    p.textContent=m;
  });
}

/* ---- giriş kutusu ---- */
/* Yalnız e-postayla giriş (i=ben kip "eposta"; sahibin kararı): e-posta POST gövdesinde gider, adrese yazılmaz. Sunucu o
   e-postanın firmasına toptan katalog atanmış mı diye Shopify'a bakar; atanmışsa fiyatlar yerinde açılır. */
function epostaGirisAc(){
  var f=kutuAc("t-giris-kutu","t-g-bas",
    '<h2 id="t-g-bas">Firma girişi</h2>'+
    '<p>Toptan fiyatlarınızı görmek için firma e-posta adresinizi yazın.</p>'+
    '<form class="t-form" novalidate><label class="t-alan"><span>E-posta</span>'+
    '<input type="email" name="eposta" autocomplete="email" inputmode="email" spellcheck="false" maxlength="254" required aria-describedby="t-g-h"></label>'+
    '<p class="t-genel-hata" id="t-g-h" role="alert"></p>'+
    '<div class="t-dugmeler"><button type="submit" class="t-ana">Fiyatları göster</button><button type="button" class="t-ikinci" data-t-kapat>Vazgeç</button></div></form>');
  var form=f.querySelector("form"),hata=f.querySelector("#t-g-h"),gon=form.querySelector(".t-ana"),mesgul=false;
  form.addEventListener("submit",function(e){
    e.preventDefault();if(mesgul)return;
    var ep=form.eposta.value.trim();hata.textContent="";
    if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(ep)){hata.textContent="Geçerli bir e-posta adresi yazın.";try{form.eposta.focus()}catch(x){}return}
    mesgul=true;gon.disabled=true;gon.textContent="Bakılıyor…";
    istek("eposta",{eposta:ep}).then(function(y){
      if(y.kod===200&&y.v.giris===true){
        kutuKapat();
        donus=String(y.v.durum||"");return ben();   // tepki() oturum bilgisi gelince (ben)
      }
      hata.textContent=y.kod===400?((y.v&&y.v.ileti)||"Geçerli bir e-posta adresi yazın."):
        y.kod===429?"Çok fazla deneme yapıldı. Biraz sonra yeniden deneyin.":"Giriş şu anda yapılamadı. Biraz sonra yeniden deneyin.";
    },function(){hata.textContent="Bağlantı kurulamadı. Yeniden deneyin."}).then(function(){
      mesgul=false;if(d.contains(gon)){gon.disabled=false;gon.textContent="Fiyatları göster"}
    });
  });
  form.eposta.addEventListener("input",function(){hata.textContent=""});
}
var kipBekle=false;
function girisAc(){
  if(D.kip===undefined){     // giriş kipi henüz bilinmiyor (i=ben yanıtı gelmedi): yanıtı bekle
    if(kipBekle)return;kipBekle=true;
    ben().then(function(){
      kipBekle=false;if(D.hazir&&!D.giris&&D.kip!==undefined)girisAc();
      else if(benHata)bildir("Bağlantı kurulamadı. Biraz sonra yeniden deneyin.");
    });return;
  }
  if(D.kip==="eposta"){epostaGirisAc();return}
  var f=kutuAc("t-giris-kutu","t-g-bas",
    '<h2 id="t-g-bas">Firma girişi</h2>'+
    '<p>Toptan fiyatlarınızı görün, sipariş listenizi doğrudan gönderin.</p>'+
    '<p class="t-ince">Giriş, e-postanıza gelen tek kullanımlık kodla yapılır; şifre gerekmez.</p>'+
    '<form class="t-form" novalidate><label class="t-alan"><span>E-posta <small>(isteğe bağlı)</small></span>'+
    '<input type="email" name="eposta" autocomplete="email" inputmode="email" spellcheck="false" maxlength="200"></label>'+
    '<div class="t-dugmeler"><button type="submit" class="t-ana">Devam et</button><button type="button" class="t-ikinci" data-t-kapat>Vazgeç</button></div></form>');
  var form=f.querySelector("form"),gitti=false;
  form.addEventListener("submit",function(e){
    e.preventDefault();if(gitti)return;
    var ep=form.eposta.value.trim();
    if(ep&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(ep)){form.eposta.setCustomValidity("Geçerli bir e-posta adresi yazın ya da boş bırakın.");form.eposta.reportValidity();return}
    gitti=true;form.querySelector(".t-ana").disabled=true;
    var s=oturumluk();try{if(s){var h=location.hash;if(h&&!/^#toptan=/.test(h))s.setItem(DON,h);else s.removeItem(DON)}}catch(x){}
    location.href=API+"?i=giris&don="+encodeURIComponent(location.pathname+location.search)+(ep?"&eposta="+encodeURIComponent(ep):"");
  });
  form.eposta.addEventListener("input",function(){form.eposta.setCustomValidity("")});
}
function bilgiAc(baslik,metin,dugmeler){
  var f=kutuAc("t-bilgi","t-b-bas",'<h2 id="t-b-bas">'+esc(baslik)+"</h2><p>"+esc(metin)+'</p><div class="t-dugmeler">'+(dugmeler||'<button type="button" class="t-ana" data-t-kapat>Tamam</button>')+"</div>");
  return f;
}
/* ---- hesap menüsü ---- */
function menuAc(){
  var dr=D.durum,satir=dr==="toptan"?"Toptan fiyatlar açık"+(kdvMetni()?" · "+(D.kdv_dahil?"KDV dahil":"KDV hariç"):""):dr==="bekliyor"?"Toptan fiyatlar henüz açık değil":dr==="tanimsiz"?"Başvuru formunu doldurun":"Hesap bilgisi alınamadı, yeniden deneniyor";
  var f=kutuAc("t-menu",null,
    '<p class="t-m-ad">'+esc(D.firma||D.ad||D.eposta||"")+"</p>"+(D.eposta&&(D.firma||D.ad)?'<p class="t-m-ep">'+esc(D.eposta)+"</p>":"")+
    '<p class="t-m-durum">'+esc(satir)+(D.deneme?" · deneme":"")+"</p>"+
    (dr==="tanimsiz"?'<button type="button" class="t-m-dugme t-m-basvuru">Başvuru formu</button>':"")+
    '<button type="button" class="t-m-dugme t-m-cikis">Çıkış</button>',{saydam:true,etiket:"Firma hesabı",donus:dugme});
  if(dugme){
    var r=dugme.getBoundingClientRect(),vw=de.clientWidth;
    f.style.top=Math.round(r.bottom+4)+"px";
    var g=f.offsetWidth;f.style.left=Math.max(8,Math.min(vw-g-8,Math.round(r.right-g)))+"px";   // düğmenin sağ kenarına hizalı, ekrandan taşmaz
  }
  dugme&&dugme.setAttribute("aria-expanded","true");
  acikKutu.kapaninca=function(){if(dugme)dugme.setAttribute("aria-expanded","false")};
  var b=f.querySelector(".t-m-basvuru");if(b)b.addEventListener("click",function(){kutuKapat();basvuruAc()});
  f.querySelector(".t-m-cikis").addEventListener("click",function(){cikis(this)});
}
function cikis(b){
  if(b.disabled)return;b.disabled=true;b.textContent="Çıkış yapılıyor…";
  istek("cikis",{}).then(function(y){
    if(y.kod!==200)throw new Error(String(y.kod));
    isaretSil();if(GM)jetonYaz("");
    var s=oturumluk();if(s){try{s.removeItem(TASLAK);s.removeItem("alacam-toptan-talep")}catch(e){}}
    location.reload();   // fiyatlar yalnız bellekteydi; sayfa herkese açık düzenle yeniden açılır
  }).catch(function(){b.disabled=false;b.textContent="Çıkış";bildir("Çıkış yapılamadı. Bağlantınızı kontrol edip yeniden deneyin.")});
}

/* ---- başvuru formu (durum "tanimsiz") ----
   İL: 81 ilin sabit listesi (plaka sırası; formda A–Z). TUR: işletme türleri (sabit liste).
   ULKE: telefonun ülke kodu (sabit liste; ilk sıra Türkiye, ötekiler A–Z). Sunucu numarayı +<kod><numara> biçimine çevirir;
   listede olmayan ülke için "Diğer" seçilir ve numara + ile başlayarak yazılır. */
var IL=["Adana","Adıyaman","Afyonkarahisar","Ağrı","Amasya","Ankara","Antalya","Artvin","Aydın","Balıkesir","Bilecik","Bingöl","Bitlis","Bolu","Burdur","Bursa",
  "Çanakkale","Çankırı","Çorum","Denizli","Diyarbakır","Edirne","Elazığ","Erzincan","Erzurum","Eskişehir","Gaziantep","Giresun","Gümüşhane","Hakkâri","Hatay",
  "Isparta","Mersin","İstanbul","İzmir","Kars","Kastamonu","Kayseri","Kırklareli","Kırşehir","Kocaeli","Konya","Kütahya","Malatya","Manisa","Kahramanmaraş",
  "Mardin","Muğla","Muş","Nevşehir","Niğde","Ordu","Rize","Sakarya","Samsun","Siirt","Sinop","Sivas","Tekirdağ","Tokat","Trabzon","Tunceli","Şanlıurfa","Uşak",
  "Van","Yozgat","Zonguldak","Aksaray","Bayburt","Karaman","Kırıkkale","Batman","Şırnak","Bartın","Ardahan","Iğdır","Yalova","Karabük","Kilis","Osmaniye","Düzce"];
var TUR=["Kafe","Restoran","Otel","Pastane / Fırın","Bar","Market","Catering","Bayi / Toptancı","Diğer"];
var ULKE=[["90","Türkiye"],["1","ABD / Kanada"],["49","Almanya"],["43","Avusturya"],["994","Azerbaycan"],["971","BAE"],["32","Belçika"],
  ["44","Birleşik Krallık"],["359","Bulgaristan"],["33","Fransa"],["995","Gürcistan"],["31","Hollanda"],["964","Irak"],["98","İran"],
  ["34","İspanya"],["41","İsviçre"],["39","İtalya"],["974","Katar"],["965","Kuveyt"],["218","Libya"],["961","Lübnan"],["20","Mısır"],
  ["998","Özbekistan"],["40","Romanya"],["7","Rusya / Kazakistan"],["966","Suudi Arabistan"],["993","Türkmenistan"],["380","Ukrayna"],
  ["962","Ürdün"],["30","Yunanistan"]];
var ALANLAR=[   // ad, etiket, zorunlu, tür, ek öznitelikler, geniş
  ["firma","Firma adı",1,"text",'autocomplete="organization" maxlength="200"',1],
  ["ad","Ad",1,"text",'autocomplete="given-name" maxlength="100"'],
  ["soyad","Soyad",1,"text",'autocomplete="family-name" maxlength="100"'],
  ["telefon","Telefon",1,"tel",'autocomplete="tel" inputmode="tel" maxlength="20" pattern="[0-9 +\\(\\)\\-]{6,20}"'],
  ["isletme_turu","İşletme türü",0,"select"],
  ["vergi_dairesi","Vergi dairesi",0,"text",'maxlength="100"'],
  ["vergi_no","Vergi no / TCKN",1,"text",'inputmode="numeric" maxlength="11" pattern="[0-9]{10,11}" title="10 haneli vergi numarası ya da 11 haneli TCKN"'],
  ["il","İl",1,"select"],
  ["ilce","İlçe",0,"text",'maxlength="100"'],
  ["adres","Adres",1,"textarea",'autocomplete="street-address" maxlength="500" rows="2"',1],
  ["posta_kodu","Posta kodu",0,"text",'autocomplete="postal-code" inputmode="numeric" maxlength="5" pattern="[0-9]{5}" title="5 haneli posta kodu"'],
  ["not","Not",0,"textarea",'maxlength="500" rows="2"',1]
];
function listeOzeti(){
  var L=W.AlacamSiparis&&W.AlacamSiparis.liste?W.AlacamSiparis.liste():[];
  return L.slice(0,50).map(function(x){return{ad:[x.aile,x.ad].filter(Boolean).join(" · ").slice(0,200),kod:String(x.kod||"").slice(0,60),adet:x.adet}});
}
/* Girişsiz sipariş talebi: listedeki ürünler. Varyant kimliği olanlar (v) kalem olur (aynı varyant birleşir), kimliksiz eski
   kayıtlar ad / kod / adet olarak gider (sunucu taslağa 0 TL'lik özel satır yazar). Fiyat yoktur. */
var TALEP_TASLAK="alacam-talep-taslak",TALEP_SINIR=50,TALEP_ACIK=false;
function talepKalemleri(){
  var L=W.AlacamSiparis&&W.AlacamSiparis.liste?W.AlacamSiparis.liste():[],k=[],yer={},l=[];
  L.forEach(function(x){
    var adet=Math.max(1,parseInt(x.adet,10)||1),v=/^[1-9]\d{0,19}$/.test(String(x.v||""))?String(x.v):"";
    if(!v){l.push({ad:[x.aile,x.ad].filter(Boolean).join(" · ").slice(0,200),kod:String(x.kod||"").slice(0,60),adet:adet});return}
    if(v in yer){k[yer[v]].adet+=adet;return}
    yer[v]=k.length;k.push({v:v,adet:adet});
  });
  return{k:k,l:l,n:L.length};
}
function talepAc(donus){   // sipariş listesi panelinden (site/sepet.js): firma bilgileri + liste -> Shopify'da taslak sipariş
  if(!TALEP_ACIK)return;
  var g=talepKalemleri();
  if(!g.n){bildir("Sipariş listeniz boş.");return}
  if(g.k.length>TALEP_SINIR||g.l.length>TALEP_SINIR){bildir("Bir talepte en çok "+TALEP_SINIR+" ürün gönderilebilir. Listenizi azaltıp yeniden deneyin.");return}
  formAc(true,donus);
}
function basvuruAc(){
  if(!D.giris)return girisAc();
  formAc(false);
}
/* KOPMA_SN: yarıda kopan talebin yeniden gönderilebileceği süre (sunucunun belirsiz sonuç süresiyle aynı). KVKK: bilgilendirme satırı (iki formda da, gönderme düğmesinin üstünde; onay kutusu değildir) */
var KOPMA_SN=75;
var KVKK='<p class="t-kvkk">Bilgileriniz yalnızca talebinizi yanıtlamak ve sipariş kaydı açmak için kullanılır. Kişisel verilerin korunması: '+
  '<a href="https://alacamdagitim.com/policies/privacy-policy" target="_blank" rel="noopener">Gizlilik Politikası</a></p>';
function formAc(tp,donus){   // tp: girişsiz sipariş talebi; değilse toptan başvurusu (alanlar ortak, talepte e-posta da yazılır)
  var DEPO=tp?TALEP_TASLAK:TASLAK,UC=tp?"talep":"basvuru",GONDER=tp?"Siparişi gönder":"Onaya gönder";
  function oku(){var s=oturumluk();try{var v=JSON.parse(s&&s.getItem(DEPO)||"{}");return v&&typeof v==="object"?v:{}}catch(e){return{}}}
  function yaz(v){var s=oturumluk();try{if(s)s.setItem(DEPO,JSON.stringify(v))}catch(e){}}
  var t=oku(),liste=tp?[]:listeOzeti(),kal=tp?talepKalemleri():null;
  if(!t.talep){t.talep=uuid();yaz(t)}
  if(tp&&!t.eposta&&D.giris&&D.eposta)t.eposta=D.eposta;
  var alanlar=tp?ALANLAR.slice(0,3).concat([["eposta","E-posta",1,"email",'autocomplete="email" inputmode="email" spellcheck="false" maxlength="254"']],ALANLAR.slice(3)):ALANLAR;
  var sirali=IL.slice().sort(function(a,b){return a.localeCompare(b,"tr")});
  var h=alanlar.map(function(a){
    var ad=a[0],id="t-f-"+ad,v=t[ad]||"",zor=a[2]?' required aria-required="true"':"",ek=a[4]||"",g;
    if(a[3]==="select"){
      var s=ad==="il"?sirali:TUR;
      g='<select id="'+id+'" name="'+ad+'"'+zor+' aria-describedby="'+id+'-h"><option value="">Seçin</option>'+s.map(function(x){return'<option'+(x===v?" selected":"")+">"+esc(x)+"</option>"}).join("")+"</select>";
    }else if(a[3]==="textarea")g='<textarea id="'+id+'" name="'+ad+'"'+zor+" "+ek+' aria-describedby="'+id+'-h">'+esc(v)+"</textarea>";
    else g='<input id="'+id+'" name="'+ad+'" type="'+a[3]+'" value="'+esc(v)+'"'+zor+" "+ek+' aria-describedby="'+id+'-h">';
    if(ad==="telefon"){   // ülke kodu + numara: müşteri kaydına +90… biçiminde tam geçsin
      var uk=t.telefon_ulke==null?"90":String(t.telefon_ulke);
      g='<div class="t-tel"><select id="t-f-telefon_ulke" name="telefon_ulke" aria-label="Ülke kodu">'+ULKE.map(function(x){return'<option value="'+x[0]+'"'+(x[0]===uk?" selected":"")+">+"+x[0]+" "+esc(x[1])+"</option>"}).join("")+
        '<option value=""'+(uk===""?" selected":"")+">Diğer (numarayı + ile yazın)</option></select>"+g+"</div>";
    }
    return'<div class="t-alan'+(a[5]?" t-alan--genis":"")+'"><label for="'+id+'">'+esc(a[1])+(a[2]?'<span class="t-zor" aria-hidden="true">*</span>':"")+"</label>"+g+'<p class="t-alan-hata" id="'+id+'-h"></p></div>';
  }).join("");
  var f=kutuAc("t-basvuru","t-f-bas",
    '<header class="t-b-ust"><h2 id="t-f-bas">'+(tp?"Sipariş talebi":"Firma başvurusu")+'</h2><button type="button" class="t-kapat" data-t-kapat>Kapat</button></header>'+
    '<form class="t-form t-b-form"><div class="t-b-ic">'+
    (tp?'<p class="t-ince">Firma bilgilerinizi yazın; listeniz sipariş talebi olarak bize ulaşır. Fiyat ve stok bilgisiyle size döneriz.</p>'+
        '<p class="t-eposta"><span>Sipariş listesi</span><b>'+kal.n+" ürün</b></p>"
       :'<p class="t-ince">Bilgileriniz onaylandığında toptan fiyatlarınız bu e-postayla açılır.</p>'+
        '<p class="t-eposta"><span>E-posta</span><b>'+esc(D.eposta||"")+"</b></p>")+
    '<div class="t-b-alanlar">'+h+"</div>"+
    '<div class="t-tuzak" aria-hidden="true"><label for="t-f-web">Web sitesi</label><input id="t-f-web" name="web" type="text" tabindex="-1" autocomplete="off"></div>'+
    (liste.length?'<label class="t-kutucuk"><input type="checkbox" name="liste"'+(t.liste_yok?"":" checked")+"><span>Sipariş listemi de ilet ("+liste.length+" ürün)</span></label>":"")+
    '<p class="t-ince t-zor-not"><span aria-hidden="true">*</span> Zorunlu alan</p>'+
    "</div>"+
    '<div class="t-b-alt"><p class="t-genel-hata" role="alert"></p>'+KVKK+'<button type="submit" class="t-ana">'+GONDER+"</button></div></form>",{odak:"#t-f-firma",donus:donus});
  var form=f.querySelector("form"),genel=f.querySelector(".t-genel-hata"),gon=f.querySelector(".t-ana"),mesgul=false;
  /* Bekleme: sunucu "bekle" dediyse (yoğunluk, belirsiz sonuç) ya da bağlantı yarıda koptuysa düğme o süre kapalıdır, sonra AYNI talep koduyla
     gönderilir. Erken yineleme, sunucunun başka bir kopyasında ikinci taslak oluşturabilir. Süre taslakta durur: form kapanıp açılsa da sürer. */
  function beklet(sn){var x=oku();x.son=Date.now()+Math.min(600,Math.max(1,sn))*1000;yaz(x);say()}
  function say(){
    if(!d.contains(gon)||mesgul)return;
    var x=oku(),kalan=Math.ceil(((x.son||0)-Date.now())/1000);
    if(kalan>0){gon.disabled=true;gon.textContent="Yeniden gönder ("+kalan+" sn)";setTimeout(say,1000)}
    else{gon.disabled=false;gon.textContent=x.son?"Yeniden gönder":GONDER}
  }
  /* yineleme hakkı bitti, sonuç hâlâ belirsiz: yeniden gönderme önerilmez, kod firmaya iletilir */
  function takil(kod){
    var a=d.querySelector('#k-iletisim a[href*="wa.me/"], #l-iletisim a[href*="wa.me/"]'),m=a&&/wa\.me\/(\d{8,15})/.exec(a.getAttribute("href")||"");
    f.querySelector(".t-b-ic").innerHTML='<div class="t-tamam" tabindex="-1"><h3>Talebinizin sonucu belli değil</h3><p>Yeniden göndermeyin; talebiniz bize ulaşmış olabilir. '+
      'Aşağıdaki kodu bize iletin, sipariş kaydınızı kontrol edelim. Listeniz bu cihazda duruyor.</p><p class="t-eposta"><span>Talep kodu</span><b>'+esc(kod)+"</b></p></div>";
    f.querySelector(".t-b-alt").innerHTML=(m?'<a class="t-ana t-ana--bag" href="https://wa.me/'+m[1]+"?text="+encodeURIComponent("Merhaba, katalogdan gönderdiğim sipariş talebinin sonucu belli olmadı. Talep kodu: "+kod)+'" target="_blank" rel="noopener">WhatsApp ile ilet</a>':"")+
      '<button type="button" class="t-ikinci" data-t-kapat>Kapat</button>';
    O.odakla(f.querySelector(".t-tamam"));
  }
  function imzala(kl,ep){return JSON.stringify([kl.k,kl.l,String(ep||"").trim().toLowerCase()])}
  if(tp&&t.takili&&t.takili===t.talep&&t.imza===imzala(kal,t.eposta)){takil(t.takili);return}
  if(t.son>Date.now())say();
  form.addEventListener("input",function(e){
    var x=oku();
    alanlar.forEach(function(a){x[a[0]]=form.elements[a[0]].value});
    x.telefon_ulke=form.elements.telefon_ulke.value;
    if(form.elements.liste)x.liste_yok=!form.elements.liste.checked;
    yaz(x);
    var t2=e.target;if(t2&&t2.getAttribute("aria-invalid")==="true"){t2.removeAttribute("aria-invalid");var p=d.getElementById(t2.id+"-h");if(p)p.textContent=""}
  });
  form.addEventListener("submit",function(e){
    e.preventDefault();if(mesgul)return;
    genel.textContent="";
    [].forEach.call(form.querySelectorAll(".t-alan-hata"),function(p){p.textContent=""});
    [].forEach.call(form.querySelectorAll('[aria-invalid="true"]'),function(x){x.removeAttribute("aria-invalid")});
    if(!form.checkValidity()){form.reportValidity();return}
    var k=oku(),g={};
    alanlar.forEach(function(a){g[a[0]]=form.elements[a[0]].value.trim()});
    g.vergi_no=g.vergi_no.replace(/\D/g,"");
    g.telefon_ulke=form.elements.telefon_ulke.value;
    g.web=form.elements.web.value;
    if(tp){
      var kl=talepKalemleri();
      if(!kl.n){genel.textContent="Sipariş listeniz boş.";return}
      g.kalemler=kl.k;g.liste=kl.l;
      // aynı içerik aynı talep koduyla gider (bağlantı koparsa yeniden gönderim ikinci taslak oluşturmaz); içerik değiştiyse yeni kod
      var imza=imzala(kl,g.eposta);
      if(k.imza!==imza||!k.talep){k.talep=uuid();k.imza=imza;delete k.takili;yaz(k)}
    }else if(form.elements.liste&&form.elements.liste.checked)g.liste=listeOzeti();
    g.talep=k.talep||uuid();
    mesgul=true;gon.disabled=true;gon.textContent="Gönderiliyor…";
    var sonra=0,kutu=acikKutu;if(kutu)kutu.kilitli=function(){bildir(tp?"Siparişiniz gönderiliyor, sonuç birazdan burada.":"Başvurunuz gönderiliyor, sonuç birazdan burada.")};
    istek(UC,g).then(function(y){
      var v=y.v||{};if(kutu)kutu.kilitli=null;
      bildirimGizle();
      if(y.kod===201||y.kod===200){
        if(!d.contains(f)){   // kutu bu arada yok oldu: sonuç bildirimde; talep kodu durur (aynı liste yeniden gönderilirse ikinci taslak oluşmaz)
          bildir(tp?"Sipariş talebiniz bize ulaştı"+(v.ad?" · "+v.ad:""):"Başvurunuz bize ulaştı");if(!tp)ben();return;
        }
        if(tp){var x=oku();delete x.talep;delete x.imza;delete x.son;yaz(x)}   // firma bilgileri sekme açıkken kalır (yeni talepte yeniden yazılmaz)
        else{var s=oturumluk();try{if(s)s.removeItem(TASLAK)}catch(x2){}}
        f.querySelector(".t-b-ic").innerHTML=tp
          ?'<div class="t-tamam" tabindex="-1"><h3>Sipariş talebiniz bize ulaştı'+(v.ad?" · "+esc(v.ad):"")+".</h3><p>Fiyat ve stok bilgisiyle size döneceğiz.</p></div>"
          :'<div class="t-tamam" tabindex="-1"><h3>Başvurunuz bize ulaştı.</h3><p>Onaylandığında bu e-postayla giriş yaptığınızda fiyatlarınız açılır.</p></div>';
        f.querySelector(".t-b-alt").innerHTML=tp
          ?'<button type="button" class="t-ana t-liste-temizle">Listeyi temizle</button><button type="button" class="t-ikinci" data-t-kapat>Listeyi koru</button>'
          :'<button type="button" class="t-ana" data-t-kapat>Kapat</button>';
        var lt=f.querySelector(".t-liste-temizle");
        if(lt)lt.addEventListener("click",function(){if(W.AlacamSiparis&&W.AlacamSiparis.temizle)W.AlacamSiparis.temizle();kutuKapat()});
        O.odakla(f.querySelector(".t-tamam"));
        duyur(tp?"Sipariş talebiniz bize ulaştı":"Başvurunuz bize ulaştı");
        if(!tp)ben();
        return;
      }
      var a=v.alanlar,ilk=null;
      if(a&&typeof a==="object")Object.keys(a).forEach(function(k2){
        var x=form.elements[k2],p=d.getElementById("t-f-"+k2+"-h");
        if(x&&p){x.setAttribute("aria-invalid","true");p.textContent=String(a[k2]);if(!ilk)ilk=x}
      });
      if(!tp&&y.kod===401){genel.textContent="Oturumunuz kapanmış. Yeniden giriş yapın; yazdıklarınız saklı.";return}
      if(tp&&y.kod===409&&v.kod==="sonuc_belirsiz"&&!(v.bekle>0)){
        var tk=oku();tk.takili=tk.talep=String(v.talep||g.talep);yaz(tk);takil(tk.takili);return;
      }
      if(v.bekle>0&&(y.kod===409||y.kod===429||y.kod===503))sonra=v.bekle;
      genel.textContent=v.ileti||(tp?"Sipariş gönderilemedi. Biraz sonra yeniden deneyin.":"Başvuru gönderilemedi. Biraz sonra yeniden deneyin.");
      if(ilk){try{ilk.focus()}catch(x4){}}
    },function(){
      if(kutu)kutu.kilitli=null;
      bildirimGizle();
      if(tp&&navigator.onLine!==false)sonra=KOPMA_SN;   // istek sunucuya ulaşmış olabilir: hemen yinelenmez
      genel.textContent=tp?(sonra?"Bağlantı kesildi; talebiniz bize ulaşmış olabilir. Yazdıklarınız saklı. Süre dolunca yeniden gönderin; aynı talep ikinci kez oluşturulmaz.":
        "Bağlantı yok. Yazdıklarınız saklı; bağlantınız gelince yeniden gönderin."):"Bağlantı kurulamadı. Yazdıklarınız saklı; yeniden deneyin.";
    }).then(function(){
      mesgul=false;
      if(sonra)beklet(sonra);
      else if(d.contains(gon)){gon.disabled=false;gon.textContent=GONDER}
    });
  });
}

/* ---- dönüş: #toptan=… (sayfa başındaki betik adresten siler; o yoksa burada) ---- */
var donus=W.__toptanDonus||null;
if(!donus){
  var m=/^#toptan=(toptan|bekliyor|tanimsiz|hata)$/.exec(location.hash);
  if(m){
    donus=m[1];var s0=oturumluk(),h0="";
    try{if(s0){h0=s0.getItem(DON)||"";s0.removeItem(DON)}}catch(e){}
    if(!/^#[\w\/.%-]*$/.test(h0))h0="";
    try{history.replaceState(null,"",location.pathname+location.search+h0)}catch(e){}
  }
}
function tepki(){
  var t=donus;donus=null;W.__toptanDonus=null;if(!t)return;
  if(t==="hata"){
    var f=bilgiAc("Giriş tamamlanamadı","Bağlantının süresi dolmuş ya da giriş yarıda kalmış olabilir. Yeniden deneyin.",
      '<button type="button" class="t-ana t-yeniden">Yeniden dene</button><button type="button" class="t-ikinci" data-t-kapat>Kapat</button>');
    f.querySelector(".t-yeniden").addEventListener("click",function(){kutuKapat();girisAc()});
    return;
  }
  if(!D.giris)return;
  if(D.durum==="toptan")bildir("Toptan fiyatlar açıldı");
  else if(D.durum==="tanimsiz")basvuruAc();
  else if(D.durum==="bekliyor")bilgiAc("Toptan fiyatlar henüz açık değil","Firmanıza toptan kataloğu tanımlandığında bu e-postayla fiyatlarınız açılır.");
}

/* ---- oturum ---- */
function duzenAyarla(){   // istenen düzen (f=1 ya da herkese açık) oturuma uymuyorsa düzelt: kitap.js ve liste.js yerinde yeniler
  var ister=acik();
  if(!!W.__fiyatli===ister)return;
  W.__fiyatli=ister;de.classList.toggle("t-fiyatli",ister);
  if(ister)isaretYaz();else{isaretSil();fiyatSil()}
  yay("duzen");
}
function fiyatSil(){   // oturum toptan değilken fiyat ne bellekte ne ekranda kalır (düzen değişimi okur meşgulken gecikebilir; hücreler hemen boşalır)
  F={};URUN={};
  var h=d.querySelectorAll(".fy[data-v]");
  for(var i=0;i<h.length;i++)if(h[i].textContent)h[i].textContent="";
}
/* Yalnız 200 yanıtı oturumu değiştirir. 503 ya da kopan bağlantı "giriş yok" demek değildir: durum, düzen işareti ve düğme olduğu gibi
   kalır, soru artan aralıklarla yinelenir. */
var BEN_SN=[2,8,30],benN=0,benZ=0,benHata=false;
function ben(){
  clearTimeout(benZ);benZ=0;
  return istek("ben").then(function(y){
    if(y.kod!==200)throw new Error(String(y.kod));
    var v=y.v;benHata=false;benN=0;
    TALEP_ACIK=v.talep===true;   // girişsiz sipariş talebi: giriş kurulu olmasa da açık olabilir
    if(v.hazir!==true){D={hazir:false,giris:false}}
    else if(v.giris!==true){D={hazir:true,giris:false,kip:v.kip}}
    else{D=v;D.hazir=true;D.giris=true}
    if(GM&&D.hazir&&D.kip!=="eposta")D={hazir:false,giris:false};   // çerçevede yalnız e-postayla giriş çalışır (Shopify'ın giriş sayfası çerçevede açılmaz)
    var ls=yerel();try{if(ls){if(D.hazir)ls.setItem(IPUCU,"1");else ls.removeItem(IPUCU)}}catch(e){}
    if(!D.hazir)de.classList.remove("t-yer");
    kontrolCiz();kdvYaz();duzenAyarla();
    if(acik())taramaKur();
    yay("durum");
    tepki();
    return D;
  }).catch(function(){
    benHata=true;
    if(benN<BEN_SN.length)benZ=setTimeout(ben,BEN_SN[benN++]*1000);
    return D;
  });
}
W.addEventListener("online",function(){if(benHata){benN=0;ben()}});

W.AlacamToptan={
  acik:acik,
  durum:function(){var o={};for(var k in D)if(Object.prototype.hasOwnProperty.call(D,k))o[k]=D[k];return o},
  fiyat:function(v){v=String(v||"");return v in F?F[v]:undefined},
  fiyatIste:fiyatIste,fiyatHata:fiyatHata,fiyatYeniden:fiyatYeniden,bicim:bicim,birim:birim,kural:kural,kuralMetni:kuralMetni,kademeMetni:kademeMetni,
  urun:urun,istek:istek,uuid:uuid,guncelle:guncelle,kdvMetni:kdvMetni,
  girisAc:girisAc,basvuruAc:basvuruAc,bildir:bildir,duyur:duyur,yenile:function(){return ben()},
  talepAcik:function(){return TALEP_ACIK},talepAc:talepAc
};
function baslat(){
  // çubukta yer: giriş kurulu biliniyorsa (önceki ziyaret) ya da oturum çerezi varsa düğme i=ben yanıtını beklemeden çizilir
  if(de.classList.contains("t-yer")||cerezVar()){D={hazir:true,giris:cerezVar()};kontrolCiz()}
  ben();
}
if(d.readyState==="loading")d.addEventListener("DOMContentLoaded",baslat);else baslat();
})();

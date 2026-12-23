/* Alaçam katalog · liste görünümü kabuğu.
   Katalog Shopify ürün türüne (bölüm) ve markaya (grup) göre dizilir; türler baş harflerine göre 8 harf bandındadır.
   Parçaları /api/katalog?p=ana ve ?p=bant-N adreslerinden alır (JSON {html, css?} ya da text/html);
   geçiş sayfa yenilemeden: #/ (ana), #/b3 (bant), #/b3/t-kapak (banttaki bir tür), #/b3/aile-kimligi (bir aile),
   #/t/kapak (türün bandı kendiliğinden bulunur), #/f/t=…&m=…&e=… (süzgeç: tür, marka, etiket). İlk yüklemede ?bant=3 ve ?tur=kapak da olur. */
(function(){
"use strict";
var d=document,W=window,O=W.AlacamOrtak,qs=O.qs,GM=O.gomulu;
var API=d.documentElement.getAttribute("data-api")||"/api/katalog";
var esc=O.esc,tq=O.tq,sorgu=O.sorgu,coz=O.coz;
var icerik,parcaBellek={},simdiki=null,TUR_BANT=null;
var BANT_AD={1:"A–B",2:"C–J",3:"K",4:"L–P",5:"R–S",6:"Ş",7:"T–Z",8:"Türü girilmemiş"};

function fold(s){return O.katla(s).replace(/ +/g," ").trim()}

/* ---------- yönlendirme ---------- */
function rota(){
  var h=location.hash||"",m;
  if((m=/^#\/b(\d)(?:\/(.+))?$/.exec(h)))return{bant:+m[1],kimlik:m[2]?coz(m[2]):null};
  if((m=/^#\/t\/([a-z0-9-]+)$/.exec(h)))return{tur:m[1]};
  if((m=/^#\/f(?:\/(.*))?$/.exec(h)))return{suz:suzCoz(coz(m[1]||""))};
  if(/^#\/(\d\d)?(\/.*)?$/.test(h))return{bant:null,kimlik:null};   // eski bölüm bağlantısı (#/03): ana sayfa
  if(h.length>1&&simdiki)return{bant:simdiki.bant,kimlik:coz(h.slice(1)),yerel:true};
  if(!h||h==="#"){
    var qb=parseInt(qs.get("bant")||"",10),qt=qs.get("tur");
    if(qb>=1&&qb<=8)return{bant:qb,kimlik:qt?"t-"+qt:null};
    if(qt)return{tur:qt};
  }
  return{bant:null,kimlik:h.length>1?coz(h.slice(1)):null};
}
function rotaAdresi(bant,kimlik){return bant?"#/b"+bant+(kimlik?"/"+encodeURIComponent(kimlik):""):"#/"+(kimlik?encodeURIComponent(kimlik):"")}
function bantDosyasi(href){var m=/(?:^|\/)bant-(\d)\.html(?:#(.*))?$/.exec(href);return m?{bant:+m[1],kimlik:m[2]||null}:null}
/* tür anahtarı -> bant: ana sayfadaki tür bağlantılarından (data-tur, data-bant) */
function turBandi(tur){
  if(TUR_BANT)return Promise.resolve(TUR_BANT[tur]||null);
  return parcaGetir("ana").then(function(p){
    var t=d.createElement("template");t.innerHTML=p.html;TUR_BANT={};
    [].forEach.call(t.content.querySelectorAll("a[data-tur][data-bant]"),function(a){TUR_BANT[a.getAttribute("data-tur")]=+a.getAttribute("data-bant")});
    return TUR_BANT[tur]||null;
  });
}

/* ---------- parça yükleme ---------- */
/* ekrandaki verinin sürümü, kaynağı ve eşitleme zamanı: son inen parçanın başlıklarından (gövde 304 ile önbellekten gelmiş olabilir) */
var TAZE={surum:"",kaynak:"",zaman:""};
function parcaGetir(p){
  if(parcaBellek[p])return parcaBellek[p];
  var bellek=parcaBellek;   // yenilemede bellek değişir: eski istek yenisine yazmaz
  return(bellek[p]=fetch(API+"?p="+encodeURIComponent(p)+tq(),{credentials:"same-origin",headers:{"Accept":"application/json, text/html;q=0.9"}}).then(function(r){
    if(!r.ok)throw new Error("Sunucu yanıtı: "+r.status);
    var t=(r.headers.get("content-type")||"").toLowerCase(),b=O.basliklar(r);
    if(b.surum&&bellek===parcaBellek){
      if(TAZE.surum&&TAZE.surum!==b.surum){Object.keys(bellek).forEach(function(k){if(k!==p)delete bellek[k]});dizinleriBosalt()}   // veri bu arada yenilenmiş: eski sürümün parçaları kullanılmaz
      TAZE=b;
    }
    return r.text().then(function(m){
      if(t.indexOf("json")>=0||/^\s*\{/.test(m)){try{var j=JSON.parse(m);return{html:j.html||"",css:j.css||"",surum:b.surum}}catch(e){}}
      return{html:m,css:"",surum:b.surum};
    });
  }).catch(function(e){delete bellek[p];throw e}));
}
function dizinleriBosalt(){IDX=yuk=null;suzYuk=null;TUR_BANT=null}   // SUZ, ekrandaki süzgeç yenisiyle çizilene kadar durur
function parcaHazirla(p){
  var t=d.createElement("template");t.innerHTML=p.html;
  var f=t.content;
  [].forEach.call(f.querySelectorAll("script,link,meta,title,header.hd,footer.ft,.pb,.skip"),function(x){x.remove()});
  var css=p.css||"";
  [].forEach.call(f.querySelectorAll("style"),function(s){css+="\n"+s.textContent;s.remove()});
  var main=f.querySelector("main");
  var kap=d.createElement("div");
  if(main){while(main.firstChild)kap.appendChild(main.firstChild)}else kap.appendChild(f);
  // bağlantıları kabuğa uyarla
  [].forEach.call(kap.querySelectorAll("a[href]"),function(a){
    var h=a.getAttribute("href")||"";
    var b=bantDosyasi(h);
    if(b){a.setAttribute("href",rotaAdresi(b.bant,b.kimlik));return}
    if(/^(\.\/)?index\.html(#.*)?$/.test(h)){a.setAttribute("href","#/");return}
    if(/\.pdf(\?|#|$)/i.test(h)&&!/^https?:/i.test(h)){O.pdfBagla(a);return}
    if(/^https?:/i.test(h)){a.target="_blank";if(!/noopener/.test(a.rel||""))a.rel=((a.rel||"")+" noopener").trim()}
  });
  [].forEach.call(kap.querySelectorAll("img"),function(im){if(!im.hasAttribute("loading"))im.setAttribute("loading","lazy")});
  return{dugum:kap,css:css};
}
/* liste CSS'i sunucudan (?p=css); gelmezse yerel kopya (liste-temel.css) kalır */
var cssHazir=null;
function cssYukle(){
  if(!cssHazir)cssHazir=fetch(API+"?p=css"+tq(),{credentials:"same-origin"}).then(function(r){
    if(!r.ok||!/css/i.test(r.headers.get("content-type")||""))return;
    return r.text().then(function(css){
      if(!/\{/.test(css))return;
      d.getElementById("l-sunucu-css").textContent=css;
      var t=d.getElementById("l-temel");if(t)t.disabled=true;
    });
  }).catch(function(){});
  return cssHazir;
}
function yukleniyor(){icerik.innerHTML='<div class="w l-yuk" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div><p class="vh" role="status">Yükleniyor…</p>'}
function hata(e,yeniden){
  icerik.innerHTML='<div class="w l-hata" role="alert"><h2>Bu sayfa şu an yüklenemedi</h2><p>Bağlantınızı kontrol edip yeniden deneyin. Ürünlerin tamamı mağazamızda da yer alıyor.</p><button type="button">Tekrar dene</button> <a class="mg" href="https://alacamdagitim.com/?utm_source=katalog&amp;utm_medium=web" target="_blank" rel="noopener">Mağazaya git <svg class="ik" viewBox="0 0 10 10" aria-hidden="true"><path d="M2.6 7.4 7.2 2.8M3.4 2.6h4v4"/></svg></a><p class="sr-say">'+esc(e&&e.message||"")+'</p></div>';
  icerik.querySelector("button").addEventListener("click",yeniden);
}
/* ---------- kaydırma konumu ----------
   Yenilemede ve geri/ileri gidişte okur kaldığı yere döner: konum her geçmiş kaydına yazılır (history.state.y), içerik geldikten sonra
   geri yüklenir. Yeni bir bağlantıya gidişte kayıt yoktur: hedefe (ya da sayfanın başına) gidilir.
   Yazı tipleri içerikten sonra gelip satırları uzatabildiği için konum, okur dokunmadıysa yazı tipleri yüklenince bir kez daha uygulanır. */
try{if("scrollRestoration" in history)history.scrollRestoration="manual"}catch(e){}
var konumZ=0,konumAdres="",dokundu=0;
function konumYaz(){
  if(konumAdres!==location.href)return;   // bu arada başka kayda geçildi: eski konum yeni kayda yazılmasın
  try{var st=history.state||{},y=Math.round(W.scrollY);if(st.y!==y)history.replaceState(Object.assign({},st,{y:y}),"")}catch(e){}
}
W.addEventListener("scroll",function(){clearTimeout(konumZ);konumAdres=location.href;konumZ=setTimeout(konumYaz,250)},{passive:true});
W.addEventListener("pagehide",function(){clearTimeout(konumZ);konumAdres=location.href;konumYaz()});
["wheel","touchstart","keydown","pointerdown"].forEach(function(t){W.addEventListener(t,function(){dokundu++},{passive:true,capture:true})});
function kayitliKonum(){var st=history.state;return st&&typeof st.y==="number"&&st.y>=0?st.y:null}
function sabitle(uygula){
  var n=dokundu;uygula();
  if(d.fonts&&d.fonts.ready)d.fonts.ready.then(function(){if(dokundu===n){tablolariOlc();uygula()}});
}

/* ---------- geniş tablolar ----------
   Kutusuna sığmayan tablo önce sıkışır (hücre arası boşluk azalır: "tw--siki"); yine sığmıyorsa yana kayar ("tw--kayar") ve kayacak yer
   olan kenarı solarak biter ("tw--sol", "tw--sag"): okur sağda sütun kaldığını görür. Karar tablonun kendi genişliğiyle verilir. */
function kenarYaz(tw){
  var sabit=!!tw.querySelector(".mx");   // ilk sütunu yapışık tabloda sol kenar solmaz (ürün adı okunur kalsın)
  tw.classList.toggle("tw--sol",!sabit&&tw.scrollLeft>2);
  tw.classList.toggle("tw--sag",tw.scrollLeft+tw.clientWidth<tw.scrollWidth-2);
}
function tasiyor(tw){return tw.scrollWidth>tw.clientWidth+1}
function tablolariOlc(){
  if(!icerik)return;
  var hepsi=[].slice.call(icerik.querySelectorAll(".tw"));
  hepsi.forEach(function(tw){tw.classList.remove("tw--siki","tw--kayar","tw--sol","tw--sag")});
  var a=hepsi.filter(tasiyor);                      // 1. ölçüm
  a.forEach(function(tw){tw.classList.add("tw--siki")});
  var b=a.filter(tasiyor);                          // 2. ölçüm (sıkışınca sığanlar elenir)
  b.forEach(function(tw){
    tw.classList.add("tw--kayar");
    if(!tw.__kenar){tw.__kenar=1;tw.addEventListener("scroll",function(){kenarYaz(tw)},{passive:true})}
    tw.setAttribute("tabindex","0");tw.setAttribute("role","region");tw.setAttribute("aria-label","Tablo, yana kaydırılır");
  });
  hepsi.forEach(function(tw){if(b.indexOf(tw)<0&&tw.getAttribute("role")==="region"){tw.removeAttribute("tabindex");tw.removeAttribute("role");tw.removeAttribute("aria-label")}});
  b.forEach(kenarYaz);
}
var tabloZ=0,sonGenislik=0;
W.addEventListener("resize",function(){
  if(W.innerWidth===sonGenislik)return;   // telefonda adres çubuğunun gizlenmesi yalnız yüksekliği değiştirir
  sonGenislik=W.innerWidth;clearTimeout(tabloZ);tabloZ=setTimeout(tablolariOlc,150);
});

function parcaCss(css){
  var st=d.getElementById("l-parca-css");
  if(css){if(!st){st=d.createElement("style");st.id="l-parca-css";d.head.appendChild(st)}st.textContent=css}else if(st)st.textContent="";
}
/* sira: her gidişte artar. Geç gelen (yavaş bağlantı) ya da düşen parça, okur bu arada başka yere gittiyse ekrana yazmaz. İskelet ya da hata
   çizilince simdiki boşalır: aynı bölüme dönüş yeniden çizer. sessiz: yerinde yenileme (içerik zaten hazır, iskelet yok). */
var sira=0;
function goster(r,ilk,sessiz){
  var kayit=kayitliKonum(),no=++sira;clearTimeout(konumZ);
  function guncel(){return no===sira}
  function duser(e){if(guncel()){simdiki=null;hata(e,function(){goster(rota(),ilk)})}}
  if(r.suz)return suzGoster(r.suz,ilk,kayit,guncel,sessiz);
  if(r.tur){   // tür bağlantısı: bandını bul, o bandın sayfasında türün başlığına git
    return turBandi(r.tur).then(function(b){
      if(!guncel())return;
      var hedef=b?rotaAdresi(b,"t-"+r.tur):"#/";
      try{history.replaceState(null,"",location.pathname+location.search+hedef)}catch(e){}
      return goster(b?{bant:b,kimlik:"t-"+r.tur}:{bant:null,kimlik:null},ilk);
    },duser);
  }
  var p=r.bant?"bant-"+r.bant:"ana";
  if(simdiki&&simdiki.p===p&&!sessiz){if(kayit!=null)W.scrollTo(0,kayit);else kimligeGit(r.kimlik,!ilk);return Promise.resolve()}
  if(!parcaBellek[p]&&!sessiz){simdiki=null;yukleniyor()}
  return Promise.all([parcaGetir(p),cssYukle()]).then(function(x){
    if(!guncel())return;
    var h=parcaHazirla(x[0]);
    parcaCss(h.css);
    icerik.innerHTML="";icerik.appendChild(h.dugum);if(W.AlacamZemin)W.AlacamZemin.uygula(h.dugum);
    simdiki={p:p,bant:r.bant};
    d.body.className=r.bant?"p-sec":"p-ix";
    yilUygula();
    d.title=(r.bant?(BANT_AD[r.bant]||"")+" · ":"")+"Alaçam Ürün Kataloğu"+(YIL?" "+YIL:"");
    $kitap();
    navKur();
    sonGenislik=W.innerWidth;tablolariOlc();
    if(sessiz)return;                                                  // konumu çağıran geri koyar
    if(kayit!=null)sabitle(function(){W.scrollTo(0,kayit)});          // yenileme, geri/ileri: kalınan yer
    else if(r.kimlik)sabitle(function(){kimligeGit(r.kimlik,false)});  // hedefli bağlantı
    else{W.scrollTo(0,0);if(!ilk)anaOdak()}
  }).catch(duser);
}
function anaOdak(){O.odakla(d.getElementById("main"))}

/* ---------- açık sekme taze kalır ----------
   Kitaptaki düzenle aynı: yalnız başlıklar sorulur (HEAD); veri eskiyse 15, 45, 120 sn sonra, değilse 10 dakikada bir, bir de sekmeye
   dönünce. Sürüm değiştiyse yeni parçalar önce arkada iner, sonra ekrandaki bölüm yerinde yeniden çizilir: okurun baktığı aile aynı yerde
   kalır. Okur bir kutu, galeri ya da arama açtıysa veya yazıyorsa beklenir. Yeni parça inmezse eskisi ekranda kalır. */
var TAZE_ARA=[15,45,120],TAZE_UZUN=600,tazeZ=0,tazeN=0,tazeSuruyor=false,tazeSon=0;
function tazelePlanla(){clearTimeout(tazeZ);tazeZ=setTimeout(tazele,(O.eskiMi(TAZE.kaynak,TAZE.zaman)&&tazeN<TAZE_ARA.length?TAZE_ARA[tazeN]:TAZE_UZUN)*1000)}
function okurMesgul(){
  var ae=d.activeElement;
  return d.documentElement.classList.contains("sp-modal")||!!d.querySelector("dialog[open]")||!pan.hidden||(ae&&ae!==inp&&icerik.contains(ae));
}
function tazele(){
  if(tazeSuruyor)return Promise.resolve(false);
  if(d.hidden){tazeZ=0;return Promise.resolve(false)}   // görünür olunca (visibilitychange) sorulur
  tazeSuruyor=true;tazeSon=Date.now();
  return O.surumSor(API+"?p=ana"+tq()).then(function(b){
    if(!b.surum||!TAZE.surum||(b.kaynak==="yedek"&&TAZE.kaynak!=="yedek"))return false;   // canlı veriden acil durum kopyasına dönülmez
    if(b.surum===TAZE.surum){TAZE=b;return false}
    return yeniSurum();
  }).catch(function(){return false}).then(function(x){tazeSuruyor=false;tazeN++;tazelePlanla();return x});
}
function yeniSurum(){
  if(okurMesgul())return new Promise(function(ol){setTimeout(function(){ol(yeniSurum())},8000)});
  if(!simdiki)return false;
  var eski=parcaBellek,eskiTaze=TAZE,no=sira,gerek=simdiki.p==="suz"?Object.keys(eski).filter(function(k){return/^bant-/.test(k)}):[simdiki.p];
  parcaBellek={};TAZE={surum:"",kaynak:"",zaman:""};cssHazir=null;dizinleriBosalt();
  return Promise.all(gerek.map(parcaGetir)).then(function(){
    if(no!==sira||!simdiki||okurMesgul()){return no===sira&&simdiki?yeniSurumCiz():true}   // okur başka bölüme geçtiyse orası zaten yeni bellekten çizilir
    return yeniSurumCiz();
  },function(){
    if(no===sira){parcaBellek=eski;TAZE=eskiTaze}
    return false;
  });
}
function yeniSurumCiz(){
  if(okurMesgul())return new Promise(function(ol){setTimeout(function(){ol(simdiki?yeniSurumCiz():true)},8000)});
  // okurun baktığı yer: görünen ilk aile ya da tür başlığı
  var ust=parseFloat(W.getComputedStyle(d.documentElement).scrollPaddingTop)||0,y=W.scrollY,capa=null,nv=d.getElementById("nv"),nvAcik=nv&&nv.open;
  if(y>0)capa=[].filter.call(icerik.querySelectorAll(".fm[id], .tu[id]"),function(x){return x.getBoundingClientRect().bottom>ust})[0];
  var kim=capa&&capa.id,yer=capa&&capa.getBoundingClientRect().top;
  var r=simdiki.p==="suz"?{suz:suzSec}:{bant:simdiki.bant,kimlik:null};
  if(simdiki.p==="suz")simdiki=null;
  return goster(r,true,true).then(function(){
    var n=kim&&d.getElementById(kim),nv2=d.getElementById("nv");
    if(nv2&&nvAcik!=null)nv2.open=nvAcik;
    W.scrollTo(0,n?W.scrollY+n.getBoundingClientRect().top-yer:y);
    return true;
  });
}
function tazeleKur(){
  if(qs.get("test"))return;
  d.addEventListener("visibilitychange",function(){if(!d.hidden&&(tazeZ===0||Date.now()-tazeSon>60000)){tazeZ=0;tazele()}});
  tazelePlanla();
}
/* katalog yılı: parçanın data-katalog-yili özniteliğinden (sunucu: tasarim.json > katalog_yili); sayfadaki "Ürün Kataloğu YYYY" yazıları */
var YIL=(/\b\d{4}\b/.exec(d.title)||[""])[0];
function yilUygula(){
  var x=icerik.querySelector("[data-katalog-yili]"),y=x&&x.getAttribute("data-katalog-yili");
  if(y&&/^\d{4}$/.test(y))YIL=y;
  if(!YIL)return;
  [].forEach.call(d.querySelectorAll(".ft-k, .hd-t"),function(p){var t=p.firstChild;if(t&&t.nodeType===3)t.nodeValue=t.nodeValue.replace(/Ürün Kataloğu \d{4}/,"Ürün Kataloğu "+YIL)});
}
function kimligeGit(k,yumusak){
  if(!k){W.scrollTo({top:0,behavior:yumusak?"smooth":"auto"});return}
  var el=d.getElementById(k);
  if(!el)return;
  O.kaydir(el,yumusak);
  if(el.classList.contains("fm")){
    d.querySelectorAll(".fm.hit").forEach(function(x){x.classList.remove("hit")});
    el.classList.add("hit");setTimeout(function(){el.classList.remove("hit")},2600);
  }
}
/* bölüm gezinmesi: masaüstünde açık, telefonda katlanır (web/katalog.js ile aynı) */
var mq=matchMedia("(min-width:1000px)");
function navKur(){
  var nv=d.getElementById("nv");if(!nv)return;
  nv.open=mq.matches;
  nv.addEventListener("click",function(ev){if(ev.target.closest("a")&&!mq.matches)nv.open=false});
}
mq.addEventListener?mq.addEventListener("change",function(){var nv=d.getElementById("nv");if(nv)nv.open=mq.matches}):0;

/* kitap görünümü bağlantısı: bulunulan bandın açılışına (#bant-3) */
function $kitap(){
  var a=d.getElementById("l-kitap");
  a.href="index.html"+sorgu()+(simdiki&&simdiki.bant?"#bant-"+simdiki.bant:"");
}

/* ---------- yapışık üst çubuk ----------
   Logo satırı yukarı kayar, arama satırı üstte kalır (liste.css: .hd{top:-(--hd-ust)}). --hd-ust: yapışıkken görünmeyen bölümün boyu,
   --hd-h: görünen bölümün boyu; bağlantıyla gidilen başlıklar (scroll-padding-top) ve soldaki bölüm listesi buna göre yer bırakır. */
function basOlc(){
  var hd=d.querySelector(".hd"),s=hd&&hd.querySelector(".hd-s"),k=d.documentElement.style;if(!s)return;
  var ust=mq.matches?0:Math.max(0,Math.round(s.getBoundingClientRect().top-hd.getBoundingClientRect().top)),h=hd.offsetHeight-ust;
  if(h>0){k.setProperty("--hd-ust",ust+"px");k.setProperty("--hd-h",h+"px")}
}
function basKur(){
  basOlc();
  if(W.ResizeObserver)new ResizeObserver(basOlc).observe(d.querySelector(".hd"));else W.addEventListener("resize",basOlc);
}

/* ---------- arama (web/katalog.js uyarlaması; bütün sonuçlar gösterilebilir) ---------- */
var IDX=null,yuk=null,inp,pan,res=[],act=-1,MAX=30,tumu=false;
function getIdx(){
  if(!yuk)yuk=fetch(API+"?p=arama",{credentials:"same-origin"}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json()}).then(function(j){
    IDX=W.AlacamArama.dizin(j);if(!IDX)throw new Error("arama dizini boş");
    return IDX;
  }).catch(function(e){yuk=null;throw e});
  return yuk;
}
function href(r){var s=IDX.s[r.f.s];return rotaAdresi(+s[3]||null,r.f.id)}
var cizilen=null,araKatman=null;   // cizilen: ekrandaki sonuçların sorgusu
function render(q){
  if(!IDX)return;
  if(!fold(q)){close();return}
  var s=W.AlacamArama.ara(IDX,q),all=s.urun,top=tumu?all:all.slice(0,MAX),turler=W.AlacamArama.turler(IDX,q);
  res=[];act=-1;cizilen=q;
  var g={},sirali=[],h="";
  // tür başlıkları, en iyi sonucu en üstte olan türden başlayarak (sıra arama-ek.js'te)
  top.forEach(function(x){var i=x.r.f.s;if(!g[i]){g[i]=[];sirali.push(i)}g[i].push(x.r)});
  if(s.not&&all.length)h+='<p class="sr-say sr-not">'+esc(s.not)+'</p>';
  if(tumu&&all.length>MAX)h+='<p class="sr-say">'+all.length+' sonucun tamamı</p>';
  if(turler.length){
    h+='<div class="sr-h" role="presentation"><span>Ürün türleri</span></div>';
    turler.forEach(function(x){
      var n=res.length;res.push(x);
      h+='<a class="sr-o" role="option" id="so-'+n+'" href="'+esc(rotaAdresi(x.bant,"t-"+x.no))+'"><b>'+esc(x.ad)+'</b></a>';
    });
  }
  sirali.forEach(function(i){
    h+='<div class="sr-h" role="presentation"><span>'+esc(IDX.s[i][1])+'</span><span>'+g[i].length+'</span></div>';
    g[i].forEach(function(r){
      var n=res.length;res.push(r);
      var lab=r.a||r.f.t,meta=[r.f.t,r.sku,r.bc].filter(Boolean);
      if(!r.a)meta.shift();
      h+='<a class="sr-o" role="option" id="so-'+n+'" href="'+esc(href(r))+'"><b>'+esc(lab)+'</b>'+(r.b?' <span>'+esc(r.b)+'</span>':"")+
        '<small>'+esc(meta.join(" · "))+'</small></a>';
    });
  });
  if(!all.length&&!turler.length)h='<p class="sr-e">Sonuç yok. Ürün adı, marka, stok kodu ya da barkod deneyin.</p>';
  else if(!tumu&&all.length>MAX)h+='<button type="button" class="sr-tumu" id="sr-tumu">Tümünü göster ('+all.length+' sonuç)</button>';
  pan.innerHTML=h;pan.hidden=false;inp.setAttribute("aria-expanded","true");inp.removeAttribute("aria-activedescendant");
  if(!araKatman&&!mq.matches)araKatman=O.katman(close);   // dar ekranda sonuçlar sayfayı örter: Geri düğmesi kapatır
  panelBoyu();
}
/* sonuç paneli görünen alana sığar: telefonda klavye açılınca panelin sonu (ve "Tümünü göster") klavyenin altında kalmasın. Yalnız küçültür. */
function panelBoyu(){
  if(!pan||pan.hidden)return;
  pan.style.maxHeight="";
  var vv=W.visualViewport;if(!vv)return;
  var ust=pan.getBoundingClientRect().top-vv.offsetTop,yer=vv.height-ust-8,css=parseFloat(W.getComputedStyle(pan).maxHeight)||0;
  if(ust>=0&&yer<css)pan.style.maxHeight=Math.max(140,Math.round(yer))+"px";
}
function close(){
  if(!pan)return;
  pan.hidden=true;inp.setAttribute("aria-expanded","false");inp.removeAttribute("aria-activedescendant");act=-1;cizilen=null;res=[];
  if(araKatman){araKatman.bitti();araKatman=null}
}
function move(k){
  if(!res.length)return;
  var o=pan.querySelector(".sr-o.on");if(o)o.classList.remove("on");
  act=(act+k+res.length)%res.length;
  var el=d.getElementById("so-"+act);el.classList.add("on");inp.setAttribute("aria-activedescendant",el.id);O.gorunur(pan,el);
}
function go(a){
  close();
  var h=a.getAttribute("href");
  if(h===location.hash){var r=rota();goster(r)}else location.hash=h;
}
function initSearch(){
  inp=d.getElementById("q");pan=d.getElementById("sr-p");
  function hataGoster(){pan.innerHTML='<p class="sr-e">Arama dizini yüklenemedi. Biraz sonra yeniden deneyin.</p>';pan.hidden=false}
  inp.addEventListener("focus",function(){getIdx().then(function(){if(inp.value)render(inp.value)},function(){})});
  inp.addEventListener("input",function(){tumu=false;var v=inp.value;getIdx().then(function(){if(inp.value===v)render(v)},hataGoster)});
  inp.addEventListener("keydown",function(ev){
    if(ev.key==="ArrowDown"){ev.preventDefault();if(pan.hidden&&inp.value)render(inp.value);move(1)}
    else if(ev.key==="ArrowUp"){ev.preventDefault();move(-1)}
    else if(ev.key==="Enter"){   // dizin henüz inmediyse ya da kutudaki yazı değiştiyse önce o yazı aranır, sonra ilk sonuca gidilir
      ev.preventDefault();var v=inp.value;if(!fold(v))return;
      getIdx().then(function(){
        if(inp.value!==v)return;
        if(cizilen!==v)render(v);
        var a=d.getElementById("so-"+(act<0?0:act));if(a){go(a);inp.select()}
      },hataGoster);
    }
    else if(ev.key==="Escape"){if(!pan.hidden){ev.preventDefault();close()}else if(inp.value){inp.value=""}}
  });
  pan.addEventListener("click",function(ev){
    if(ev.target.closest("#sr-tumu")){tumu=true;var st=pan.scrollTop;render(inp.value);pan.scrollTop=st;return}
    var a=ev.target.closest(".sr-o");if(a){ev.preventDefault();go(a)}
  });
  d.addEventListener("click",function(ev){
    if(!ev.target.isConnected)return;   // tıklanan öğe bu tıklamada yeniden çizildi ("Tümünü göster"): dışarı tıklama değil
    if(!ev.target.closest(".sr"))close();
  });
  if(W.visualViewport)W.visualViewport.addEventListener("resize",panelBoyu);
  var q=qs.get("q");
  if(q){inp.value=q;getIdx().then(function(){render(q)},hataGoster)}
}

/* ---------- süzgeç: tür, marka, etiket (#/f/t=…&m=…&e=…) ----------
   Dizin /api/katalog?p=suz (scripts/web_uret.py > filter_index): seçeneklerin hepsi veriden gelir (Shopify ürün türü, marka, ürün
   etiketleri). Birim = bir ailedeki bir ürün; sayfadaki satır öğeleri data-u ile birimine bağlıdır. Aynı başlık altında seçilenler
   "ya da", başlıklar arası "ve" sayılır. Sonuç, bantların kendi parçalarından kurulur: eşleşmeyen aileler ve satırlar çıkarılır,
   kalan her şey (tablolar, görseller, fiyat yeri, sepet düğmesi) parçadaki gibidir. Seçim adrestedir: bağlantı paylaşılabilir. */
var SUZ=null,suzUyumsuz="",suzYuk=null,suzSira=0,suzSec={t:[],m:[],e:[]},suzSay={t:{},m:{},e:{}},SUZ_AD={t:"Tür",m:"Marka",e:"Etiket"},SUZ_ARA=12;
var CARPI='<svg viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 1.5l7 7M8.5 1.5l-7 7"/></svg>';
function sayi(n){try{return Number(n).toLocaleString("tr-TR")}catch(e){return String(n)}}
function suzCoz(s){
  var o={t:[],m:[],e:[]};
  String(s||"").split("&").forEach(function(p){
    var m=/^([tme])=([a-z0-9,-]+)$/.exec(p);
    if(m)m[2].split(",").forEach(function(k){if(k&&o[m[1]].indexOf(k)<0)o[m[1]].push(k)});
  });
  return o;
}
function suzAdres(o){
  var a=[];["t","m","e"].forEach(function(k){if(o[k].length)a.push(k+"="+o[k].join(","))});
  return"#/f"+(a.length?"/"+a.join("&"):"");
}
function suzGetir(){
  var surum="";
  if(!suzYuk)suzYuk=fetch(API+"?p=suz",{credentials:"same-origin"}).then(function(r){if(!r.ok)throw new Error("Sunucu yanıtı: "+r.status);surum=O.basliklar(r).surum;return r.json()}).then(function(j){
    if(!j||!Array.isArray(j.u)||!j.u.length||!Array.isArray(j.f)||!Array.isArray(j.t))throw new Error("Filtre dizini boş");
    j.surum=surum;
    j.m=j.m||[];j.e=j.e||[];j.kisa={t:{},m:{},e:{}};
    ["t","m","e"].forEach(function(k){j[k].forEach(function(x,i){j.kisa[k][x[0]]=i})});
    SUZ=j;return j;
  }).catch(function(e){suzYuk=null;throw e});
  return suzYuk;
}
/* seçim -> başlık başına seçili sıralar (bilinmeyen kısa adlar atlanır); seçim yoksa null */
function suzKume(o){
  var r={};
  ["t","m","e"].forEach(function(k){var s={},n=0;o[k].forEach(function(x){var i=SUZ.kisa[k][x];if(i!==undefined){s[i]=1;n++}});r[k]=n?s:null});
  return r;
}
function suzUyar(u,K,atla){   // atla: o başlığın seçimi sayılmaz (seçenek sayıları öbür başlıklara göre hesaplanır)
  if(K.t&&atla!=="t"&&!K.t[SUZ.f[u[0]][0]])return false;
  if(K.m&&atla!=="m"&&!K.m[u[1]])return false;
  if(K.e&&atla!=="e"){for(var i=0;i<u[2].length;i++)if(K.e[u[2][i]])return true;return false}
  return true;
}
function suzIskelet(){
  var h='<div class="bolum fl-kok"><div class="w lay"><nav class="nv fl-nv" aria-label="Filtre seçenekleri"><details id="nv"><summary><span>Filtrele<span id="fl-sn"></span></span></summary><div class="fl-k">';
  ["t","m","e"].forEach(function(k){
    var L=SUZ[k];if(!L.length)return;
    h+='<fieldset class="fl-g" data-a="'+k+'"><legend>'+SUZ_AD[k]+'</legend>'+
      (L.length>SUZ_ARA?'<input class="fl-q" type="search" placeholder="'+SUZ_AD[k]+' ara" aria-label="'+SUZ_AD[k]+' seçeneklerinde ara" autocomplete="off" spellcheck="false">':"")+
      '<ul class="fl-l">'+L.map(function(x){return'<li><label><input type="checkbox" value="'+esc(x[0])+'"><span>'+esc(x[1])+'</span><i></i></label></li>'}).join("")+'</ul></fieldset>';
  });
  return h+'<button type="button" class="fl-gor" id="fl-gor"></button></div></details></nav><div class="ct"><header class="fl-h"><h1>Filtre</h1>'+
    '<p class="fl-o" id="fl-o" role="status"></p><ul class="fl-s" id="fl-s"></ul></header><div id="fl-sonuc"></div></div></div></div>';
}
function suzGoster(sec,ilk,kayit,guncel,sessiz){
  var acik=!!(simdiki&&simdiki.p==="suz"&&d.getElementById("fl-sonuc"));
  if(!acik){simdiki=null;if(!sessiz)yukleniyor()}
  return Promise.all([suzGetir(),cssYukle()]).then(function(){
    if(!guncel())return;
    suzSec=sec;
    if(!acik){
      icerik.innerHTML=suzIskelet();
      simdiki={p:"suz",bant:null};
      d.body.className="p-sec p-suz";
      d.title="Filtre · Alaçam Ürün Kataloğu"+(YIL?" "+YIL:"");
      yilUygula();$kitap();navKur();suzBagla();
      var K=suzKume(sec),nv=d.getElementById("nv");
      if(nv&&!(K.t||K.m||K.e))nv.open=true;   // seçim yokken telefonda da seçenekler açık gelir
    }
    return suzCiz().then(function(){
      if(!guncel()||sessiz)return;
      if(kayit!=null)sabitle(function(){W.scrollTo(0,kayit)});
      else{W.scrollTo(0,0);if(!ilk)anaOdak()}
    });
  }).catch(function(e){if(!guncel())return;simdiki=null;hata(e,function(){goster(rota(),ilk)})});
}
function suzDegistir(o){
  suzSec=o;
  try{history.replaceState(null,"",location.pathname+location.search+suzAdres(o))}catch(e){}
  return suzCiz();
}
function suzBagla(){
  var kok=icerik.querySelector(".fl-kok");if(!kok)return;
  kok.addEventListener("change",function(e){
    var inp=e.target;if(!inp.matches||!inp.matches('.fl-g input[type="checkbox"]'))return;
    var k=inp.closest(".fl-g").getAttribute("data-a"),a=suzSec[k].slice(),i=a.indexOf(inp.value);
    if(inp.checked&&i<0)a.push(inp.value);else if(!inp.checked&&i>=0)a.splice(i,1);
    var o={t:suzSec.t,m:suzSec.m,e:suzSec.e};o[k]=a;suzDegistir(o);
  });
  kok.addEventListener("input",function(e){if(e.target.classList&&e.target.classList.contains("fl-q"))suzSecenekCiz()});
  kok.addEventListener("click",function(e){
    var c=e.target.closest(".fl-c");
    if(c){
      var k=c.getAttribute("data-a"),o={t:suzSec.t,m:suzSec.m,e:suzSec.e};
      o[k]=suzSec[k].filter(function(x){return x!==c.getAttribute("data-k")});
      suzDegistir(o);anaOdak();
      return;
    }
    if(e.target.closest("#fl-tem")){suzDegistir({t:[],m:[],e:[]});anaOdak();return}
    if(e.target.closest("#fl-gor")){
      var nv=d.getElementById("nv");if(nv&&!mq.matches)nv.open=false;
      var b=icerik.querySelector(".fl-h");if(b)O.kaydir(b);
    }
  });
}
/* seçenekler: sayı = o seçenek eklenirse (öbür başlıkların seçimiyle) kalan ürün; ürünü kalmayan seçenek, seçili değilse gizlenir */
function suzSecenekCiz(){
  [].forEach.call(icerik.querySelectorAll(".fl-g"),function(g){
    var k=g.getAttribute("data-a"),q=g.querySelector(".fl-q"),ara=q?fold(q.value):"",kalan=0;
    [].forEach.call(g.querySelectorAll("li"),function(li,i){
      var inp=li.querySelector("input"),n=suzSay[k][i]||0,sec=suzSec[k].indexOf(inp.value)>=0;
      inp.checked=sec;li.querySelector("i").textContent=n?sayi(n):"";
      if(n||sec)kalan++;
      li.classList.toggle("fl-sec",sec);   // seçili seçenek listenin başında durur (CSS: order)
      li.classList.toggle("fl-yok",(!n&&!sec)||(!!ara&&!sec&&(" "+fold(SUZ[k][i][1])).indexOf(" "+ara)<0));
    });
    if(q)q.classList.toggle("fl-yok",kalan<=SUZ_ARA&&!q.value);   // az seçenek kaldıysa arama kutusu gereksiz
    g.classList.toggle("fl-yok",!kalan);
  });
}
function suzCiz(){
  var K=suzKume(suzSec),dolu=!!(K.t||K.m||K.e),gor={t:{},m:{},e:{}};
  suzSay={t:{},m:{},e:{}};
  function ekle(k,i,p){var g=gor[k][i]||(gor[k][i]={});if(!g[p]){g[p]=1;suzSay[k][i]=(suzSay[k][i]||0)+1}}
  var es=[],urun={},kalem=0;
  SUZ.u.forEach(function(u,n){
    var ti=SUZ.f[u[0]][0],ut=suzUyar(u,K,"t");
    if(ut)ekle("t",ti,u[4]);
    if(u[1]>=0&&suzUyar(u,K,"m"))ekle("m",u[1],u[4]);
    if(suzUyar(u,K,"e"))u[2].forEach(function(i){ekle("e",i,u[4])});
    if(dolu&&ut&&(!K.t||K.t[ti])){es.push(n);urun[u[4]]=1;kalem+=u[3]}
  });
  suzSecenekCiz();
  var nUrun=Object.keys(urun).length,cip="",nSec=0;
  ["t","m","e"].forEach(function(k){suzSec[k].forEach(function(x){
    var i=SUZ.kisa[k][x];if(i===undefined)return;nSec++;
    var ad=SUZ_AD[k]+": "+SUZ[k][i][1];
    cip+='<li><button type="button" class="fl-c" data-a="'+k+'" data-k="'+esc(x)+'" aria-label="'+esc(ad)+' filtresini kaldır"><span>'+esc(ad)+'</span>'+CARPI+'</button></li>';
  })});
  if(nSec>1)cip+='<li><button type="button" class="fl-t" id="fl-tem">Tümünü temizle</button></li>';
  d.getElementById("fl-s").innerHTML=cip;
  d.getElementById("fl-sn").textContent=nSec?" · "+nSec+" seçim":"";
  d.getElementById("fl-o").textContent=dolu?(nUrun?sayi(nUrun)+" ürün · "+sayi(kalem)+" kalem":"Bu seçimle eşleşen ürün yok."):"";
  d.getElementById("fl-gor").textContent=dolu&&nUrun?sayi(nUrun)+" ürünü göster":"Kapat";
  var kutu=d.getElementById("fl-sonuc"),sira=++suzSira;
  if(!dolu||!es.length){
    kutu.classList.remove("fl-bekle");parcaCss("");
    kutu.innerHTML=dolu?"":'<p class="fl-bos">Tür, marka ya da etiket seçin; eşleşen ürünler burada listelenir.</p>';
    return Promise.resolve();
  }
  var bantlar=[],fam={},birim={},tur={};
  es.forEach(function(n){
    var u=SUZ.u[n],f=SUZ.f[u[0]],b=SUZ.t[f[0]][2];
    if(!fam[b]){fam[b]={};bantlar.push(b)}
    birim[n]=1;
    var x=fam[b][f[1]]||(fam[b][f[1]]={u:{},k:0});x.u[u[4]]=1;x.k+=u[3];
    var t=tur[f[0]]||(tur[f[0]]={u:{},k:0,m:{}});t.u[u[4]]=1;t.k+=u[3];if(u[1]>=0)t.m[u[1]]=1;
  });
  bantlar.sort(function(a,b){return a-b});
  kutu.classList.add("fl-bekle");
  return Promise.all(bantlar.map(function(b){return parcaGetir("bant-"+b)})).then(function(ps){
    if(sira!==suzSira)return;
    // satırlar dizine sıra numarasıyla bağlı: dizin ile parçalar ayrı sürümdense (veri bu arada yenilendi) dizin yeniden alınır, bir kez
    if(SUZ.surum&&suzUyumsuz!==SUZ.surum&&ps.some(function(p){return p.surum&&p.surum!==SUZ.surum})){suzUyumsuz=SUZ.surum;suzYuk=null;simdiki=null;return goster(rota(),true,true)}
    var kap=d.createDocumentFragment(),css="";
    ps.forEach(function(p,i){
      var h=parcaHazirla(p),b=bantlar[i],bolum=h.dugum.querySelector(".bolum"),g=d.createElement("div");
      if(h.css&&css.indexOf(h.css)<0)css+=h.css;
      g.className="fl-b";if(bolum&&bolum.getAttribute("style"))g.setAttribute("style",bolum.getAttribute("style"));
      [].forEach.call(h.dugum.querySelectorAll(".tsec"),function(ts){
        var kalan=0;
        [].forEach.call(ts.querySelectorAll(".lf"),function(lf){
          var lu={},n=0;
          [].forEach.call(lf.querySelectorAll(".fm"),function(fm){
            var x=fam[b][fm.id];if(!x){fm.remove();return}
            n++;suzBuda(fm,birim);for(var pk in x.u)lu[pk]=1;
          });
          if(!n){lf.remove();return}
          kalan+=n;
          var sp=lf.querySelector(".lh .lhk-m, .lh > span:last-child");   // marka başlığındaki "Tür · N ürün"
          if(sp)sp.textContent=sp.textContent.replace(/[\d.]+ ürün/,sayi(Object.keys(lu).length)+" ürün");
        });
        if(!kalan)return;
        var bas=ts.querySelector(".tu"),t=bas&&tur[SUZ.kisa.t[bas.id.replace(/^t-/,"")]];
        if(bas&&t){
          var s1=bas.querySelector(".tu-s"),s2=bas.querySelector(".tu-m"),ft=bas.querySelector(".tu-f");
          var ms=Object.keys(t.m).map(Number).sort(function(a,c){return a-c}).map(function(mi){return SUZ.m[mi][1]});
          if(s1)s1.textContent=sayi(Object.keys(t.u).length)+" ürün · "+sayi(t.k)+" kalem";
          if(s2)s2.textContent=(ms.length===1?"Marka: ":"")+ms.join(" · ");
          if(ft){ft.remove();bas.classList.remove("tu--f")}   // tür görsel şeridi süzülmemiş türün ürünlerini gösterir
        }
        g.appendChild(ts);
      });
      if(g.firstChild)kap.appendChild(g);
    });
    kutu.innerHTML="";kutu.appendChild(kap);kutu.classList.remove("fl-bekle");
    parcaCss(css);if(W.AlacamZemin)W.AlacamZemin.uygula(kutu);
    sonGenislik=W.innerWidth;tablolariOlc();
  },function(e){
    if(sira!==suzSira)return;
    kutu.classList.remove("fl-bekle");
    kutu.innerHTML='<div class="l-hata" role="alert"><h2>Ürünler şu an yüklenemedi</h2><p>Bağlantınızı kontrol edip yeniden deneyin.</p><button type="button">Tekrar dene</button><p class="sr-say">'+esc(e&&e.message||"")+'</p></div>';
    kutu.querySelector("button").addEventListener("click",function(){suzCiz()});
  });
}
/* bir ailede eşleşmeyen satırları çıkarır (aile içindeki ürünlerin etiketi farklı olabilir). Satır öğeleri: tablo satırı, işaret
   tablosu hücresi, iki sütunlu liste ve vitrin öğesi. Boş kalan tablo ya da liste, başlığıyla birlikte gizlenir. */
function onBaslikGizle(el){
  var o=el.previousElementSibling;
  while(o&&o.matches("p.l2h, h4.tt, h4.sgh")){o.classList.add("fl-yok");if(o.matches("h4.sgh"))break;o=o.previousElementSibling}
}
function suzBuda(fm,birim){
  var us=fm.querySelectorAll("[data-u]"),eksik=false,i;
  for(i=0;i<us.length;i++)if(!birim[us[i].getAttribute("data-u")]){eksik=true;break}
  if(!eksik)return;
  [].forEach.call(fm.querySelectorAll("table"),function(t){
    var mx=t.classList.contains("mx");
    [].forEach.call(t.tBodies,function(tb){
      var rows=[].slice.call(tb.rows);
      var tut=rows.map(function(tr){
        if(tr.classList.contains("sg"))return null;
        if(mx){
          var var_=false;
          [].forEach.call(tr.querySelectorAll("td[data-u]"),function(td){if(birim[td.getAttribute("data-u")])var_=true;else td.classList.add("fl-sil")});
          return var_;
        }
        var u=tr.getAttribute("data-u");return u===null?true:!!birim[u];
      });
      // birkaç satırı kaplayan görsel hücresi: kümenin görünen ilk satırına taşınır, boyu görünen satır sayısı olur
      for(var r=0;r<rows.length;r++){
        var im=rows[r].querySelector("td.im[rowspan]");if(!im)continue;
        var n=Math.max(1,+im.getAttribute("rowspan")||1),g=[];
        for(var k=r;k<Math.min(rows.length,r+n);k++)if(tut[k])g.push(rows[k]);
        if(g.length){
          if(g[0]!==rows[r]){g[0].insertBefore(im,g[0].firstChild);g[0].classList.add("ri")}
          if(g.length>1)im.setAttribute("rowspan",g.length);else im.removeAttribute("rowspan");
        }
        r+=n-1;
      }
      // alt küme başlığı altında satır kalmadıysa gizlenir; zebra görünen satırlara göre yeniden sayılır
      var zebra=!!tb.querySelector("tr.z"),zi=0,sg=null,sgDolu=false;
      rows.forEach(function(tr,k){
        if(tut[k]===null){if(sg&&!sgDolu)sg.classList.add("fl-yok");sg=tr;sgDolu=false;zi=0;return}
        if(!tut[k]){tr.classList.add("fl-yok");return}
        sgDolu=true;zi++;
        if(zebra)tr.classList.toggle("z",zi%2===0);
      });
      if(sg&&!sgDolu)sg.classList.add("fl-yok");
    });
    if(!t.querySelector("tbody tr:not(.sg):not(.fl-yok)")){var tw=t.closest(".tw")||t;tw.classList.add("fl-yok");onBaslikGizle(tw)}
  });
  [].forEach.call(fm.querySelectorAll("ul.l2, ul.vg"),function(ul){
    var n=0,zebra=!!ul.querySelector("li.z");
    [].forEach.call(ul.children,function(li){
      var u=li.getAttribute("data-u");
      if(u!==null&&!birim[u]){li.classList.add("fl-yok");return}
      if(zebra)li.classList.toggle("z",n%2===1);
      n++;
    });
    if(!n){ul.classList.add("fl-yok");onBaslikGizle(ul)}
  });
}

/* ---------- galeri ---------- */
function cekirdek(u){try{var x=new URL(u,location.href);return x.hostname+x.pathname}catch(e){return u}}
function galeriBilgisi(img){
  var f=img.closest(".foto[data-galeri]");
  if(f)return W.AlacamGaleri.ogeden(f);
  var fm=img.closest("article.fm, .fm")||img.parentElement;
  var gorsel=[],gor={};
  [].forEach.call(fm.querySelectorAll("img"),function(x){
    var u=x.currentSrc||x.src;if(!u)return;var c=cekirdek(u);if(gor[c])return;gor[c]=1;gorsel.push(u);
  });
  var c0=cekirdek(img.currentSrc||img.src),bas=0;gorsel.forEach(function(u,k){if(cekirdek(u)===c0)bas=k});
  var satir=img.closest("tr, .vc, li, .sx");
  var ad=satir&&satir.querySelector("th.nm a, .vn, h3");
  var h3=fm.querySelector("h3");
  var baslik=(ad?ad.textContent.trim():"")||(h3?h3.textContent.trim():"");
  if(ad&&h3&&ad!==h3&&ad.textContent.trim()!==h3.textContent.trim())baslik=h3.textContent.trim()+" · "+ad.textContent.trim();
  var lnk=(img.closest('a[href*="/products/"]'))||(satir&&satir.querySelector('a[href*="/products/"]'))||fm.querySelector('a.mg[href], a[href*="/products/"]');
  return{gorseller:gorsel,baslik:baslik,url:lnk?lnk.href:"",baslangic:bas};
}

/* ---------- tıklamalar ---------- */
function tik(e){
  if(e.defaultPrevented||e.button>0||e.metaKey||e.ctrlKey||e.shiftKey)return;
  var img=e.target.closest(".foto[data-galeri]")||(e.target.tagName==="IMG"&&e.target.closest("#l-icerik")&&!e.target.closest(".op, .ft")?e.target:null);
  if(img&&W.AlacamGaleri){
    var o=galeriBilgisi(img);
    if(o.gorseller.length){e.preventDefault();W.AlacamGaleri.ac(o);return}
  }
  var a=e.target.closest("a[href]");if(!a)return;
  if(a.id==="l-suz"&&simdiki&&simdiki.p==="suz"){   // süzgeç sayfasındayken "Filtrele": seçim silinmez, seçenekler açılır
    e.preventDefault();var nv=d.getElementById("nv");if(nv)nv.open=true;W.scrollTo(0,0);return;
  }
  if(a.classList.contains("skip")){   // "İçeriğe geç": odak içeriğe geçer, adres değişmez
    e.preventDefault();var ana=d.getElementById("main");O.odakla(ana);O.kaydir(ana);return;
  }
  var h=a.getAttribute("href")||"";
  if(h[0]==="#"&&h[1]!=="/"&&h.length>1){   // sayfa içi çapa: rotayı koru
    e.preventDefault();
    var k=coz(h.slice(1));
    try{history.replaceState(null,"",location.pathname+location.search+rotaAdresi(simdiki&&simdiki.bant,k))}catch(x){}
    kimligeGit(k,true);
  }
}

/* iletişim bloğu: sunucudan (?p=iletisim, kaynağı veri/kaynak/iletisim.json); gelmezse sayfadaki kopya kalır */
function iletisimYukle(){
  fetch(API+"?p=iletisim",{credentials:"same-origin"}).then(function(r){return r.ok?r.text():""}).then(function(h){
    if(h&&/<dl/.test(h)){var k=d.getElementById("l-iletisim");if(k)k.innerHTML=h}
  }).catch(function(){});
}
function pdfKur(){O.pdfBagla(d.getElementById("l-pdf"));O.pdfBagla(d.getElementById("l-pb"))}

/* ---------- başlat ---------- */
function init(){
  icerik=d.getElementById("l-icerik");
  d.addEventListener("click",tik);
  basKur();initSearch();pdfKur();iletisimYukle();
  W.addEventListener("hashchange",function(){goster(rota())});
  // firma girişi (toptan.js): oturum istenen düzene uymuyorsa (f=1 ya da herkese açık) parçalar ve CSS yeniden istenir, okur yerinde kalır
  d.addEventListener("alacam-toptan",function(e){
    if(!e.detail||e.detail.tur!=="duzen")return;
    parcaBellek={};cssHazir=null;simdiki=null;TAZE={surum:"",kaynak:"",zaman:""};
    try{history.replaceState(Object.assign({},history.state,{y:Math.round(W.scrollY)}),"")}catch(x){}
    goster(rota());
  });
  W.AlacamListe={tazele:tazele};
  goster(rota(),true).then(function(){
    tazeleKur();
    if(qs.get("test")==="etkilesim")O.deneme("liste",{icerik:icerik,inp:inp,pan:pan,simdiki:function(){return simdiki},sonuclar:function(){return res},dizin:getIdx,
      ciz:function(q){tumu=false;render(q)},go:go,suzGetir:suzGetir,SUZ:function(){return SUZ}});
  });
}

d.readyState==="loading"?d.addEventListener("DOMContentLoaded",init):init();
})();

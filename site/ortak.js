/* Alaçam Dağıtım · iki görünümün ortak yardımcıları (kitap.js, liste.js, sepet.js, toptan.js, galeri.js, arama-ek.js kullanır).
   Sayfada bütün öteki betiklerden ÖNCE yüklenir. Kendi başına hiçbir şey çizmez; katalog verisine dokunmaz.
   API (window.AlacamOrtak):
     adres     : qs · gomulu · tpar() · tq() · sorgu(ek) · pdfBagla(a) · coz(metin): bozuk % koduna dayanıklı decodeURIComponent
     metin     : esc(s) · katla(s): Türkçe sade yazım (uzunluğu korur)
     öğe       : el(etiket, sınıf, html) · duyur(metin) · odakla(öğe) · odaklanir(kap) · sekme(olay, kap): Tab kap içinde döner
     kaydırma  : kaydir(öğe, yumuşak) · gorunur(kap, öğe)
     geçmiş    : katman(kapat) -> {bitti()} · yeniKayit(adres)
     tazelik   : surumSor(adres) -> {surum, kaynak, zaman} · eskiMi(kaynak, zaman) · basliklar(yanıt)
     deneme(görünüm, iç işlevler): ?test=… denemeleri (deneme.js yalnız o zaman iner) */
(function(){
"use strict";
var W=window,d=document,de=d.documentElement,qs=new URLSearchParams(location.search);
var GM=qs.get("gomulu")==="1",YAZDIR=qs.get("yazdir")==="1";

/* ---------- adres ve tasarım parametreleri ----------
   tasarım (?tema=…&kapak=…&renk=…) sunucuya iletilir; verilmezse sunucunun varsayılanı (veri/kaynak/tasarim.json) */
function tp(k){return(qs.get(k)||"").toLowerCase().replace(/[^a-z]/g,"").slice(0,20)}
var TASARIM=["tema","kapak","renk"].map(function(k){return[k,tp(k)]}).filter(function(x){return x[1]}).map(function(x){return x.join("=")});
function tpar(){return TASARIM.slice()}
/* katalog isteklerinin ek parametreleri: tasarım, bayi girişliyse fiyat sütunlu düzen (f=1; karar sayfa başındaki betikte ve toptan.js'te, baskıda hiç) */
function tq(){var a=tpar();if(W.__fiyatli&&!YAZDIR)a.push("f=1");return a.length?"&"+a.join("&"):""}
function sorgu(ek){var a=[];if(GM)a.push("gomulu=1");a=a.concat(tpar());if(ek)a.push(ek);return a.length?"?"+a.join("&"):""}
function coz(s){try{return decodeURIComponent(s)}catch(e){return String(s)}}
/* PDF düğmesi. Varsayılan tasarım: doğrudan hazır dosya (/katalog.pdf; GitHub Actions veri ya da kod değişince üretir, vercel.json yönlendirir);
   gömülü kipte yeni sekmede (iframe indirmeyi engellemesin). ?tema= / ?kapak= / ?renk= verilmişse o tasarımın baskı sayfası. */
var PDF_DOSYA="/katalog.pdf",PDF_AD="alacam-dagitim-katalog.pdf";
function pdfBagla(a){
  if(!a)return;
  if(TASARIM.length){a.setAttribute("href","index.html?yazdir=1&"+TASARIM.join("&"));a.removeAttribute("download");a.target="_blank";a.rel="noopener";return}
  a.setAttribute("href",PDF_DOSYA);a.setAttribute("download",PDF_AD);
  if(GM){a.target="_blank";a.rel="noopener"}else{a.removeAttribute("target");a.removeAttribute("rel")}
}

/* ---------- metin ---------- */
function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
/* Türkçe katlama: küçük harf, aksansız; harf ve rakam dışı boşluk olur. Uzunluğu korur (dizin konumları ham metinle aynı kalır). */
var KAT={"ç":"c","Ç":"c","ğ":"g","Ğ":"g","ı":"i","I":"i","İ":"i","ö":"o","Ö":"o","ş":"s","Ş":"s","ü":"u","Ü":"u","â":"a","Â":"a","î":"i","Î":"i","û":"u","Û":"u"};
var katBellek={};
function katla(s){
  s=String(s||"");var o="";
  for(var i=0;i<s.length;i++){
    var c=s[i],m=KAT[c];
    if(m===undefined){
      m=katBellek[c];
      if(m===undefined){
        var l=c.toLowerCase();if(l.length!==1)l=c;
        var n=l.normalize("NFD")[0]||" ";
        m=/[a-z0-9]/.test(n)?n:" ";katBellek[c]=m;
      }
    }
    o+=m;
  }
  return o;
}

/* ---------- öğe, odak, duyuru ---------- */
function el(t,c,h){var e=d.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e}
/* ekran okuyucu duyurusu: sayfada hazır bölge varsa (kitap: #k-duyuru) o, yoksa (liste görünümü) kendi bölgesi */
var duyuruEl=null;
function duyur(s){
  var a=d.getElementById("k-duyuru")||duyuruEl;
  if(!a&&d.body){
    a=duyuruEl=el("div");a.setAttribute("aria-live","polite");a.setAttribute("role","status");
    a.style.cssText="position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0";
    d.body.appendChild(a);
  }
  if(a){a.textContent="";setTimeout(function(){a.textContent=s},30)}
}
function odakla(e){if(e&&e.focus&&d.contains(e)){try{e.focus({preventScroll:true})}catch(x){}}}
function odaklanir(kap){
  return[].filter.call(kap.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]):not([type="hidden"]):not([tabindex="-1"]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'),
    function(x){return x.offsetParent!==null||x.getClientRects().length});
}
function sekme(e,kap){
  var o=odaklanir(kap);if(!o.length){e.preventDefault();return}
  var ilk=o[0],son=o[o.length-1],s=d.activeElement;
  if(!kap.contains(s)){e.preventDefault();(e.shiftKey?son:ilk).focus()}
  else if(e.shiftKey&&s===ilk){e.preventDefault();son.focus()}
  else if(!e.shiftKey&&s===son){e.preventDefault();ilk.focus()}
}

/* ---------- kaydırma ----------
   scrollIntoView kullanılmaz: katalog başka bir sayfadaki çerçevede açıkken tarayıcı üst sayfayı da kaydırır (mağazanın yapışık başlığı
   açılan bölümün adını örter). Burada yalnız bu pencere ya da verilen kutu kayar; scroll-padding-top ve scroll-margin-top sayılır. */
function kaydir(e,yumusak){
  if(!e)return;
  var pay=(parseFloat(W.getComputedStyle(de).scrollPaddingTop)||0)+(parseFloat(W.getComputedStyle(e).scrollMarginTop)||0);
  var az=W.matchMedia&&W.matchMedia("(prefers-reduced-motion: reduce)").matches;
  W.scrollTo({top:Math.max(0,Math.round(e.getBoundingClientRect().top+W.scrollY-pay)),behavior:yumusak&&!az?"smooth":"auto"});
}
function gorunur(kap,e){   // öğe, kayan kutusunun içinde görünür olana kadar en az kaydırma (iki yönde)
  if(!kap||!e)return;
  var k=kap.getBoundingClientRect(),r=e.getBoundingClientRect(),ust=k.top+kap.clientTop,sol=k.left+kap.clientLeft;
  if(r.top<ust)kap.scrollTop+=r.top-ust;else if(r.bottom>ust+kap.clientHeight)kap.scrollTop+=Math.min(r.top-ust,r.bottom-ust-kap.clientHeight);
  if(r.left<sol)kap.scrollLeft+=r.left-sol;else if(r.right>sol+kap.clientWidth)kap.scrollLeft+=Math.min(r.left-sol,r.right-sol-kap.clientWidth);
}

/* kaydırma çubuğunun genişliği (--cubuk): bir kutu açılıp sayfa kilitlenince çubuk kaybolur, sayfa o kadar içeride kalır (sepet.css, galeri.css) */
if(W.ResizeObserver)new ResizeObserver(function(){
  if(!de.classList.contains("sp-modal")&&!de.classList.contains("g-kilit"))de.style.setProperty("--cubuk",Math.max(0,W.innerWidth-de.clientWidth)+"px");
}).observe(de);

/* ---------- geçmiş: "Geri" önce açık katmanı kapatır ----------
   Açık her katman (sipariş kartı, liste paneli, form, galeri, içindekiler …) için geçmişte bir kayıt durur; kaydın state'indeki k, o anda
   açık katman sayısıdır. Geri tuşu kaydı geri alır ve en üstteki katmanı kapatır; katman düğmesiyle kapanırsa kaydı biz geri alırız.
   Eşitleme bir sonraki görevde yapılır: biri kapanıp öteki açılırken (panelden forma geçiş) geçmişe hiç dokunulmaz. Kaydı olmayan durumda
   hiçbir şey engellenmez: okur Geri ile her zaman sayfadan çıkabilir. Kayıtlar yalnız bu belgeye aittir; çerçevede üst sayfa etkilenmez. */
var yigin=[],donuyor=0,planZ=0;
function derin(){var s=history.state;return s&&s.k>0?s.k:0}
function kayit(yontem,k,adres){
  var s=Object.assign({},history.state);if(k)s.k=k;else delete s.k;
  if(adres)delete s.y;   // yeni yer: eski kaydırma konumu taşınmaz
  try{history[yontem](s,"",adres||location.href);return true}catch(e){return false}
}
function dengele(){
  planZ=0;if(donuyor)return;
  var n=yigin.length,m=derin();
  while(m<n&&kayit("pushState",m+1))m++;
  if(m>n){   // yanıt gelmezse (geçmişte üst sayfanın kaydı araya girmiş olabilir) kayıt yerinde sıfırlanır, ısrar edilmez
    donuyor=setTimeout(function(){donuyor=0;if(derin()>yigin.length)kayit("replaceState",yigin.length)},700);
    history.go(n-m);
  }
}
function planla(){if(!planZ&&!YAZDIR)planZ=setTimeout(dengele,0)}
function katman(kapat){
  var k={kapat:kapat,bitti:function(){var i=yigin.indexOf(k);if(i>=0){yigin.splice(i,1);planla()}}};
  yigin.push(k);planla();
  return k;
}
W.addEventListener("popstate",function(){
  if(donuyor){clearTimeout(donuyor);donuyor=0;planla();return}
  var m=derin();
  while(yigin.length>m){
    var k=yigin[yigin.length-1];k.kapat();
    if(yigin.indexOf(k)>=0)break;   // katman kapanmadı (gönderim sürüyor): kaydı yeniden konur
  }
  planla();
});
/* okurun atladığı yeni yer (içindekiler, arama sonucu, iç bağlantı): Geri eski yere döner. Az önce kapanan katmanın kaydı varsa o kullanılır. */
function yeniKayit(adres){kayit(derin()>yigin.length?"replaceState":"pushState",yigin.length,adres)}
if(derin())kayit("replaceState",0);   // katman açıkken yenilenen sayfa: katman artık yok

/* ---------- tazelik ----------
   Yalnız başlıklar sorulur (HEAD): veri sürümü, kaynağı, eşitleme zamanı. */
var TAZE_SN=300;
function basliklar(r){return{surum:r.headers.get("x-katalog-surum")||"",kaynak:r.headers.get("x-katalog-kaynak")||"",zaman:r.headers.get("x-katalog-zaman")||""}}
function surumSor(adres){
  return fetch(adres,{method:"HEAD",credentials:"same-origin",cache:"no-store"}).then(function(r){if(!r.ok)throw new Error("Sunucu yanıtı: "+r.status);return basliklar(r)});
}
function eskiMi(kaynak,z){   // acil durum kopyası ya da TAZE_SN'den eski eşitleme: sunucu yenisini hazırlıyor olabilir
  if(kaynak==="yedek")return true;
  var t=typeof z==="number"?(z<1e12?z*1000:z):Date.parse(z||"");
  return isFinite(t)&&Date.now()-t>TAZE_SN*1000;
}

/* denemeler (?test=etkilesim …): yalnız istendiğinde yüklenen dosya; ic: görünümün iç işlevleri */
function deneme(gorunum,ic){
  var s=d.createElement("script");s.src="deneme.js";
  s.onload=function(){W.AlacamDeneme[gorunum](ic)};d.head.appendChild(s);
}

W.AlacamOrtak={qs:qs,gomulu:GM,yazdir:YAZDIR,tp:tp,tpar:tpar,tq:tq,sorgu:sorgu,coz:coz,pdfBagla:pdfBagla,
  esc:esc,katla:katla,el:el,duyur:duyur,odakla:odakla,odaklanir:odaklanir,sekme:sekme,kaydir:kaydir,gorunur:gorunur,
  katman:katman,yeniKayit:yeniKayit,basliklar:basliklar,surumSor:surumSor,eskiMi:eskiMi,deneme:deneme};
})();

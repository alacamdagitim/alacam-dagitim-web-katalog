/* Alaçam Dağıtım · ürün görseli zemini (atmosfer v3; sahibin 4 Aralık isteği: "her görselin zemini beyaz değil, iki kez çerçeve olmasın")
   Üretici (scripts/katalog_uret.py, scripts/web_uret.py) zemini örneklenecek ürün görsellerine data-zm ve crossorigin="anonymous" yazar.
   Görsel yüklenince küçük bir tuvale (48 × 48) çizilir, kenar halkasının pikselleri okunur:
     a) kenar beyaz (bütün kanallar ≥ 250, tekdüze; ya da halkanın en az yarısı beyaz: kenara değen ürün) -> olduğu gibi
     b) kenar tekdüze ama beyaz değil (gri stüdyo)   -> kutunun zemini tam o renk (görsel ve kutu tek alan)
     c) kenar tekdüze değil (ortam / dokulu fotoğraf) -> object-fit: cover, görsel kutuyu tamamen doldurur
   Kararlar görsel adresine göre bellekte ve sessionStorage'da tutulur (sayfa çevrilirken yeniden örneklenmez); iş boşta yapılır
   (requestIdleCallback), sayfa çevirmeyi beklemez. CORS / kirli tuval hatasında görsel olduğu gibi kalır (x).
   API: AlacamZemin.uygula(kok)  ·  AlacamZemin.hepsi(kok, {yuklenmeyen:false}) -> Promise  ·  AlacamZemin.sayac */
(function(){
"use strict";
var W=window,d=document;
var N=48,KALIN=2;                 // tuval kenarı ve halka kalınlığı (piksel)
var TOL=15,ORAN=0.8,BEYAZ=245,SAF=250;    // halka pikseli ortancaya |Δr|+|Δg|+|Δb| ≤ TOL ise "aynı"; ≥ %80 aynıysa tekdüze
var BEYAZ_ORAN=0.5;                // tekdüze değil ama halkanın yarısı beyaz: beyaz zeminde kenara değen ürün (a; kaplama ürünü kırpardı)
var ANAHTAR="alacam-zemin-2";
var sayac={a:0,b:0,c:0,x:0,onbellek:0,ornek:0,ms:0};
var bellek={};
try{var s=W.sessionStorage&&W.sessionStorage.getItem(ANAHTAR);if(s)bellek=JSON.parse(s)||{}}catch(e){bellek={}}
var yazT=0;
function yaz(){
  if(yazT)return;
  yazT=setTimeout(function(){yazT=0;try{W.sessionStorage.setItem(ANAHTAR,JSON.stringify(bellek))}catch(e){}},800);
}
/* aynı görselin farklı genişlikleri aynı karar */
function anahtar(u){
  return String(u||"").replace(/^https?:\/\/cdn\.shopify\.com\/s\/files\//,"").replace(/([?&])(width|height|format|crop)=[^&]*/g,"$1")
    .replace(/[?&]+$/,"").replace(/\?&+/,"?").replace(/&&+/g,"&");
}
var tuval=null,cx=null;
function baglam(){
  if(!cx){
    tuval=d.createElement("canvas");tuval.width=tuval.height=N;
    cx=tuval.getContext("2d",{willReadFrequently:true});
  }
  return cx;
}
function hex(r,g,b){return"#"+[r,g,b].map(function(v){v=Math.max(0,Math.min(255,Math.round(v)));return(v<16?"0":"")+v.toString(16)}).join("")}
function ortanca(a){a.sort(function(x,y){return x-y});return a[a.length>>1]}
/* karar: "a", "b:#rrggbb", "c" ya da "x" (okunamadı) */
function ornekle(im){
  var t0=W.performance?performance.now():0;
  var k="x";
  try{
    var c=baglam();
    c.fillStyle="#fff";c.fillRect(0,0,N,N);           // saydam PNG beyaz sayfada durur
    c.drawImage(im,0,0,N,N);
    var px=c.getImageData(0,0,N,N).data;              // kirli tuvalde SecurityError
    var R=[],G=[],B=[];
    for(var y=0;y<N;y++)for(var x=0;x<N;x++){
      if(x>=KALIN&&y>=KALIN&&x<N-KALIN&&y<N-KALIN)continue;
      var i=(y*N+x)*4;R.push(px[i]);G.push(px[i+1]);B.push(px[i+2]);
    }
    var n=R.length,mr=ortanca(R.slice()),mg=ortanca(G.slice()),mb=ortanca(B.slice());
    var es=0,sr=0,sg=0,sb=0,bz=0;
    for(var j=0;j<n;j++){
      if(R[j]>=BEYAZ&&G[j]>=BEYAZ&&B[j]>=BEYAZ)bz++;
      if(Math.abs(R[j]-mr)+Math.abs(G[j]-mg)+Math.abs(B[j]-mb)<=TOL){es++;sr+=R[j];sg+=G[j];sb+=B[j]}
    }
    if(es/n>=ORAN){
      var ar=sr/es,ag=sg/es,ab=sb/es;
      k=(ar>=SAF&&ag>=SAF&&ab>=SAF)?"a":"b:"+hex(ar,ag,ab);   // 245–249 kırık beyaz da alan olur: sayfada soluk kare kalmasın
    }else k=bz/n>=BEYAZ_ORAN?"a":"c";
  }catch(e){k="x"}
  sayac.ornek++;if(t0)sayac.ms+=performance.now()-t0;
  return k;
}
function kutusu(im){var p=im.parentElement;return p&&p.matches(".kare, .tu-k")?p:im}
function uygulaKarar(im,k){
  im.setAttribute("data-zemin",k);
  var kutu=kutusu(im),t=k.charAt(0);
  if(t==="b")kutu.style.backgroundColor=k.slice(2);
  else if(t==="c"){
    im.style.objectFit="cover";
    if(kutu!==im){stil();kutu.classList.add("zm-kapla")}
  }
}
/* kaplama: görsel kutunun tamamını doldurur (ızgara kutusunda % yükseklik belirsiz kalmasın diye mutlak konum) */
var stilVar=false;
function stil(){
  if(stilVar)return;stilVar=true;
  var st=d.createElement("style");
  st.textContent=".zm-kapla{position:relative;overflow:hidden;padding:0!important}"+
    ".zm-kapla>img[data-zm]{position:absolute!important;inset:0!important;margin:0!important;width:100%!important;height:100%!important;"+
    "max-width:none!important;max-height:none!important;object-fit:cover!important;transform:none!important}";
  (d.head||d.documentElement).appendChild(st);
}
function karar(im){
  var a=anahtar(im.getAttribute("src")),k=bellek[a];
  if(k){sayac.onbellek++}
  else{
    k=ornekle(im);
    if(k!=="x"){bellek[a]=k;yaz()}
  }
  sayac[k.charAt(0)]++;
  uygulaKarar(im,k);
  return k;
}
/* boşta işlenecek kuyruk */
var kuyruk=[],planli=false;
var bosta=W.requestIdleCallback?function(f){W.requestIdleCallback(f,{timeout:1500})}:function(f){setTimeout(function(){f({timeRemaining:function(){return 8}})},40)};
function isle(son){
  planli=false;
  var n=0;   // zaman aşımıyla çağrıldıysa (meşgul sayfa: timeRemaining 0) yine de birkaç görsel; iş hiç ilerlemeden kalmasın
  while(kuyruk.length&&(n++<4||son.timeRemaining()>1.5)){
    var im=kuyruk.shift();
    if(!im.hasAttribute("data-zemin")&&im.complete&&im.naturalWidth)karar(im);
  }
  if(kuyruk.length)planla();
}
function planla(){if(!planli){planli=true;bosta(isle)}}
function sirala(im){kuyruk.push(im);planla()}
/* CORS yanıtı gelmezse (kirli tuval yerine yükleme hatası): crossorigin'siz yeniden yükle, olduğu gibi bırak */
function hata(im){
  if(im.hasAttribute("crossorigin")){
    im.removeAttribute("crossorigin");im.setAttribute("data-zemin","x");sayac.x++;
    var s=im.getAttribute("src");im.removeAttribute("src");im.setAttribute("src",s);
  }
}
function bagla(im){
  if(im.__zm)return;im.__zm=1;
  if(im.hasAttribute("data-zemin"))return;
  var k=bellek[anahtar(im.getAttribute("src"))];
  if(k){sayac.onbellek++;sayac[k.charAt(0)]++;uygulaKarar(im,k);return}   // önbellekte: çizimden önce, titreme yok
  if(im.complete&&im.naturalWidth){sirala(im);return}
  if(im.complete&&im.getAttribute("src")&&!im.naturalWidth&&im.hasAttribute("crossorigin")){hata(im);return}
  im.addEventListener("load",function(){if(!im.hasAttribute("data-zemin"))sirala(im)},{once:true});
  im.addEventListener("error",function(){hata(im)},{once:true});
}
function uygula(kok){
  if(!kok||!kok.querySelectorAll)return;
  var l=kok.querySelectorAll("img[data-zm]");
  for(var i=0;i<l.length;i++)bagla(l[i]);
}
/* hepsi: kökteki bütün görseller karar alana dek (baskı, denetim). yuklenmeyen:false -> yalnız yüklenmiş olanlar */
function hepsi(kok,o){
  o=o||{};
  uygula(kok);
  var l=[].slice.call(kok.querySelectorAll("img[data-zm]"));
  var bekle=l.map(function(im){
    if(im.complete||o.yuklenmeyen===false)return Promise.resolve();
    return new Promise(function(ok){im.addEventListener("load",ok,{once:true});im.addEventListener("error",ok,{once:true})});
  });
  return Promise.all(bekle).then(function(){
    return new Promise(function(ok){
      var i=0;
      (function dilim(){
        var t=Date.now();
        while(i<l.length&&Date.now()-t<30){
          var im=l[i++];
          if(!im.hasAttribute("data-zemin")&&im.complete&&im.naturalWidth)karar(im);
        }
        if(i<l.length)setTimeout(dilim,0);else ok(sayac);
      })();
    });
  });
}
W.AlacamZemin={uygula:uygula,hepsi:hepsi,sayac:sayac,ornekle:ornekle,anahtar:anahtar};
})();

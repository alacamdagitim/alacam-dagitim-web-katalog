/* Alaçam Dağıtım · kamerayla barkod okutma (kitap görünümü)
   Arama kutusunun yanına "Barkod okut" düğmesi koyar; okunan barkod arama kutusuna yazılır, arama kendiliğinden çalışır.
   Tarayıcının yerleşik barkod okuyucusunu kullanır (BarcodeDetector): yoksa (ör. iPhone Safari) düğme hiç çizilmez.
   Görüntü cihazdan çıkmaz; hiçbir yere gönderilmez. Baskı kipinde ve kameraya izin verilmeyen gömülü çerçevede çalışmaz. */
(function(){
"use strict";
var W=window,d=document;
if(/[?&]yazdir=1(&|$)/.test(location.search))return;
if(!("BarcodeDetector" in W)||!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia)return;
/* Gömülü sayfada (iframe) kamera izni çerçevenin "allow" özniteliğine bağlıdır: izin yoksa düğme çizilmez (açılamayacak bir şeyi önermeyelim). */
try{
  var izin=d.permissionsPolicy||d.featurePolicy;
  if(izin&&izin.allowsFeature&&!izin.allowsFeature("camera"))return;
}catch(e){}
var ISTENEN=["ean_13","ean_8","upc_a","upc_e","code_128","itf"];
var O=W.AlacamOrtak,el=O.el,kap=null,video=null,akis=null,zaman=0,okuyucu=null,sonOdak=null,katman=null;
function kapat(){
  clearTimeout(zaman);zaman=0;
  if(akis){akis.getTracks().forEach(function(t){t.stop()});akis=null}
  if(kap&&kap.parentNode)kap.parentNode.removeChild(kap);
  if(kap)d.documentElement.classList.remove("sp-modal");
  kap=video=null;
  if(katman){katman.bitti();katman=null}
  O.odakla(sonOdak);sonOdak=null;
}
function bulundu(kod){
  kapat();
  var q=d.getElementById("k-q");if(!q)return;
  if(W.AlacamKitap&&W.AlacamKitap.aramaAc)W.AlacamKitap.aramaAc();   // dar ekranda arama kutusu üst çubukta açılır
  q.value=kod;q.focus();
  q.dispatchEvent(new Event("input",{bubbles:true}));
}
function don(){
  if(!video||!okuyucu)return;
  var sonra=function(){if(kap)zaman=setTimeout(don,220)};
  if(video.readyState<2){sonra();return}
  okuyucu.detect(video).then(function(b){
    for(var i=0;i<b.length;i++){var v=String(b[i].rawValue||"").replace(/\s+/g,"");if(/^[0-9A-Za-z.\-]{6,32}$/.test(v)){bulundu(v);return}}
    sonra();
  },sonra);
}
function ac(){
  if(kap)return;
  sonOdak=d.activeElement;
  kap=el("div","tr-kap");kap.setAttribute("role","dialog");kap.setAttribute("aria-modal","true");kap.setAttribute("aria-label","Barkod okut");
  kap.innerHTML='<div class="tr-ic"><video playsinline muted></video><i aria-hidden="true"></i></div><p class="tr-not" role="status">Barkodu çerçevenin içine getirin.</p><button type="button" class="tr-kapat">Vazgeç</button>';
  d.body.appendChild(kap);
  d.documentElement.classList.add("sp-modal");katman=O.katman(kapat);   // sayfanın tuşları durur, Geri düğmesi kapatır
  video=kap.querySelector("video");
  var dugme=kap.querySelector(".tr-kapat"),not=kap.querySelector(".tr-not");
  dugme.addEventListener("click",kapat);try{dugme.focus()}catch(e){}
  W.BarcodeDetector.getSupportedFormats().then(function(f){
    var bicim=ISTENEN.filter(function(x){return f.indexOf(x)>=0});
    okuyucu=new W.BarcodeDetector(bicim.length?{formats:bicim}:undefined);
    return navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:"environment"}}});
  }).then(function(s){
    if(!kap){s.getTracks().forEach(function(t){t.stop()});return}
    akis=s;video.srcObject=s;
    var p=video.play();if(p&&p.catch)p.catch(function(){});
    don();
  }).catch(function(){
    if(not)not.textContent="Kamera açılamadı. Tarayıcı ayarlarından kamera iznini verin ya da barkodu arama kutusuna yazın.";
  });
}
function kur(){
  var ara=d.querySelector(".k-ara"),ust=d.getElementById("k-ust");if(!ara||!ust)return;
  var b=el("button","k-btn tr-btn");b.type="button";b.id="k-tara";b.setAttribute("aria-label","Barkod okut");b.title="Kamerayla barkod okut";
  b.innerHTML='<svg class="k-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8V5h3M20 8V5h-3M4 16v3h3M20 16v3h-3M8 9v6M11 9v6M14 9v6M17 9v6"/></svg>';
  b.addEventListener("click",ac);
  ara.parentNode.insertBefore(b,ara.nextSibling);
  ust.classList.add("tr-var");     // dar ekranda düğme açık arama çubuğunun içinde durur (kitap.css)
  d.addEventListener("keydown",function(e){
    if(!kap)return;
    if(e.key==="Escape"||e.key==="Esc"){e.stopPropagation();kapat()}else if(e.key==="Tab")O.sekme(e,kap);
  },true);
  d.addEventListener("visibilitychange",function(){if(d.hidden)kapat()});
}
if(d.readyState==="loading")d.addEventListener("DOMContentLoaded",kur);else kur();
})();

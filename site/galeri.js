/* Alaçam katalog · ürün görsel galerisi (kitap ve liste görünümü ortak).
   window.AlacamGaleri.ac({gorseller:[url…], baslik, url, baslangic})
   window.AlacamGaleri.ogeden(el): .foto[data-galeri] (ya da yalnız <img>) öğesinden seçenekler */
(function(){
"use strict";
var d=document,de=d.documentElement;
var IKON={
  kapa:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19"/></svg>',
  geri:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 4l-8 8 8 8"/></svg>',
  ileri:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4l8 8-8 8"/></svg>',
  ok:'<svg class="g-ok-i" viewBox="0 0 10 10" aria-hidden="true"><path d="M2.6 7.4 7.2 2.8M3.4 2.6h4v4"/></svg>'
};
var dlg,sahne,img,baslikEl,sayEl,magaza,seritler,okG,okI,ipucu;
var liste=[],i=0,donus=null,acikti=false;
var z=1,tx=0,ty=0;

function boyut(u,w){
  try{
    var x=new URL(u,location.href);
    if(/(^|\.)cdn\.shopify\.com$/.test(x.hostname)||/\/cdn\/shop\//.test(x.pathname)){x.searchParams.set("width",String(w));return x.href}
  }catch(e){}
  return u;
}
function cekirdek(u){try{var x=new URL(u,location.href);return x.hostname+x.pathname}catch(e){return u}}

function kur(){
  if(dlg)return;
  dlg=d.createElement("dialog");dlg.className="g-kutu";dlg.setAttribute("aria-labelledby","g-baslik");
  dlg.innerHTML='<div class="g-bas"><h2 id="g-baslik"></h2><span class="g-say" aria-live="polite"></span>'+
    '<a class="g-magaza" target="_blank" rel="noopener">Mağazada gör '+IKON.ok+'</a>'+
    '<button type="button" class="g-btn g-kapa" aria-label="Galeriyi kapat" title="Kapat (Esc)">'+IKON.kapa+'</button></div>'+
    '<div class="g-sahne"><img alt="" draggable="false"><button type="button" class="g-ok g-ok--geri" aria-label="Önceki görsel">'+IKON.geri+
    '</button><button type="button" class="g-ok g-ok--ileri" aria-label="Sonraki görsel">'+IKON.ileri+'</button><p class="g-ipucu"></p></div>'+
    '<div class="g-seritler" role="list" aria-label="Görseller"></div>';
  d.body.appendChild(dlg);
  sahne=dlg.querySelector(".g-sahne");img=sahne.querySelector("img");baslikEl=dlg.querySelector("h2");sayEl=dlg.querySelector(".g-say");
  magaza=dlg.querySelector(".g-magaza");seritler=dlg.querySelector(".g-seritler");okG=dlg.querySelector(".g-ok--geri");okI=dlg.querySelector(".g-ok--ileri");
  ipucu=dlg.querySelector(".g-ipucu");
  dlg.querySelector(".g-kapa").addEventListener("click",kapat);
  okG.addEventListener("click",function(){git(i-1)});
  okI.addEventListener("click",function(){git(i+1)});
  seritler.addEventListener("click",function(e){var b=e.target.closest(".g-k");if(b)git(+b.getAttribute("data-i"))});
  dlg.addEventListener("close",kapandi);
  dlg.addEventListener("keydown",function(e){
    if(e.key==="ArrowRight"){e.preventDefault();git(i+1)}
    else if(e.key==="ArrowLeft"){e.preventDefault();git(i-1)}
    else if(e.key==="Tab"){tuzak(e)}
  });
  img.addEventListener("load",function(){img.classList.remove("yukleniyor")});
  img.addEventListener("error",function(){img.classList.remove("yukleniyor")});
  dokunma();
}
/* odak tuzağı (dialog.showModal zaten dışarıyı etkisizleştirir; döngü sayfa içinde kalsın) */
function tuzak(e){
  var f=[].filter.call(dlg.querySelectorAll("a[href],button"),function(x){return!x.hidden&&x.offsetParent!==null});
  if(!f.length)return;
  var ilk=f[0],son=f[f.length-1];
  if(e.shiftKey&&d.activeElement===ilk){e.preventDefault();son.focus()}
  else if(!e.shiftKey&&d.activeElement===son){e.preventDefault();ilk.focus()}
}

function ac(o){
  kur();
  liste=(o.gorseller||[]).filter(Boolean);
  if(!liste.length)return;
  i=Math.max(0,Math.min(liste.length-1,o.baslangic||0));
  donus=d.activeElement;
  baslikEl.textContent=o.baslik||"Ürün görselleri";
  if(o.url){magaza.href=o.url;magaza.hidden=false}else{magaza.hidden=true;magaza.removeAttribute("href")}
  var h="";
  if(liste.length>1)liste.forEach(function(u,k){
    h+='<button type="button" class="g-k" role="listitem" data-i="'+k+'" aria-label="Görsel '+(k+1)+'"><img src="'+esc(boyut(u,160))+'" alt="" loading="lazy" draggable="false"></button>';
  });
  seritler.innerHTML=h;seritler.hidden=liste.length<2;
  okG.hidden=okI.hidden=liste.length<2;
  de.classList.add("g-kilit");acikti=true;
  if(!dlg.open){try{dlg.showModal()}catch(e){dlg.setAttribute("open","")}}
  goster();
  dlg.querySelector(".g-kapa").focus();
}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function kapat(){if(dlg&&dlg.open)dlg.close();kapandi()}
function kapandi(){
  if(!acikti)return;acikti=false;
  de.classList.remove("g-kilit");sifirla();
  if(donus&&donus.focus&&d.contains(donus)){try{donus.focus({preventScroll:true})}catch(e){}}
  donus=null;
  if(typeof window.AlacamGaleri.kapaninca==="function")window.AlacamGaleri.kapaninca();
}
function git(k){
  if(liste.length<2)return;
  i=(k+liste.length)%liste.length;goster();
}
function goster(){
  sifirla();
  var u=boyut(liste[i],1600);
  if(img.getAttribute("src")!==u){img.classList.add("yukleniyor");img.src=u}
  sayEl.textContent=liste.length>1?(i+1)+" / "+liste.length:"";
  [].forEach.call(seritler.children,function(b,k){b.setAttribute("aria-current",k===i?"true":"false");if(k===i&&b.scrollIntoView)b.scrollIntoView({block:"nearest",inline:"nearest"})});
  ipucu.textContent=matchMedia("(pointer:coarse)").matches?"Yakınlaştırmak için iki kez dokunun":"Yakınlaştırmak için çift tıklayın";
  // komşuları önceden yükle
  [i+1,i-1].forEach(function(k){if(liste.length>1){var p=new Image();p.src=boyut(liste[(k+liste.length)%liste.length],1600)}});
}

/* yakınlaştırma, kaydırma, kaydırarak geçiş */
function uygula(){img.style.transform=z===1?"":"translate("+tx+"px,"+ty+"px) scale("+z+")";sahne.classList.toggle("yakin",z>1)}
function sinirla(){
  var W=sahne.clientWidth,H=sahne.clientHeight;
  tx=Math.min(0,Math.max(W*(1-z),tx));ty=Math.min(0,Math.max(H*(1-z),ty));
}
function sifirla(){z=1;tx=ty=0;if(img)uygula()}
function yakinlas(px,py,yeni){
  var z0=z;yeni=Math.max(1,Math.min(4,yeni));
  tx=px-(px-tx)*(yeni/z0);ty=py-(py-ty)*(yeni/z0);z=yeni;
  if(z===1){tx=ty=0}
  sinirla();uygula();
}
function dokunma(){
  var p={},bas=null,son=0,sonX=0,sonY=0,iki=null;
  function yer(e){var r=sahne.getBoundingClientRect();return{x:e.clientX-r.left,y:e.clientY-r.top}}
  sahne.addEventListener("dblclick",function(e){if(e.target!==img)return;var q=yer(e);yakinlas(q.x,q.y,z>1?1:2.5)});
  sahne.addEventListener("pointerdown",function(e){
    if(e.target.closest(".g-ok"))return;
    p[e.pointerId]=yer(e);
    try{sahne.setPointerCapture(e.pointerId)}catch(x){}
    var ids=Object.keys(p);
    if(ids.length===2){
      var a=p[ids[0]],b=p[ids[1]];
      iki={dist:Math.hypot(a.x-b.x,a.y-b.y)||1,z:z,tx:tx,ty:ty,cx:(a.x+b.x)/2,cy:(a.y+b.y)/2};bas=null;
    }else{bas={x:p[e.pointerId].x,y:p[e.pointerId].y,tx:tx,ty:ty,t:Date.now()}}
  });
  sahne.addEventListener("pointermove",function(e){
    if(!p[e.pointerId])return;
    p[e.pointerId]=yer(e);
    var ids=Object.keys(p);
    if(iki&&ids.length===2){
      var a=p[ids[0]],b=p[ids[1]],dist=Math.hypot(a.x-b.x,a.y-b.y);
      var yeni=Math.max(1,Math.min(4,iki.z*dist/iki.dist));
      z=yeni;tx=iki.cx-(iki.cx-iki.tx)*(yeni/iki.z);ty=iki.cy-(iki.cy-iki.ty)*(yeni/iki.z);
      if(z===1)tx=ty=0;sinirla();uygula();
    }else if(bas&&z>1){
      tx=bas.tx+(p[e.pointerId].x-bas.x);ty=bas.ty+(p[e.pointerId].y-bas.y);sinirla();uygula();sahne.classList.add("surukle");
    }
  });
  function birak(e){
    if(!p[e.pointerId])return;
    var q=p[e.pointerId];delete p[e.pointerId];sahne.classList.remove("surukle");
    if(iki){if(Object.keys(p).length<2)iki=null;bas=null;return}
    if(!bas)return;
    var dx=q.x-bas.x,dy=q.y-bas.y,dt=Date.now()-bas.t;
    if(z===1&&Math.abs(dx)>50&&Math.abs(dx)>Math.abs(dy)*1.4&&dt<800){git(i+(dx<0?1:-1));bas=null;return}
    if(e.pointerType!=="mouse"&&Math.abs(dx)<10&&Math.abs(dy)<10){
      var t=Date.now();
      if(t-son<320&&Math.hypot(q.x-sonX,q.y-sonY)<30){yakinlas(q.x,q.y,z>1?1:2.5);son=0}
      else{son=t;sonX=q.x;sonY=q.y}
    }
    bas=null;
  }
  sahne.addEventListener("pointerup",birak);
  sahne.addEventListener("pointercancel",birak);
  sahne.addEventListener("wheel",function(e){
    if(!e.ctrlKey&&z===1)return;
    e.preventDefault();var q=yer(e);yakinlas(q.x,q.y,z*(e.deltaY<0?1.15:1/1.15));
  },{passive:false});
}

/* .foto öğesinden galeri bilgisi; bugünkü işaretlemede (yalnız <img>) yakın başlık ve bağlantıdan */
function yakin(el,sec){
  for(var a=el,k=0;a&&k<7;a=a.parentElement,k++){var x=a.querySelector&&a.querySelector(sec);if(x)return x}
  return null;
}
function ogeden(el){
  var f=el.closest(".foto[data-galeri]")||el;
  var im=f.tagName==="IMG"?f:f.querySelector("img");
  var g=(f.getAttribute("data-galeri")||"").split("|").map(function(s){return s.trim()}).filter(Boolean);
  var src=im?(im.currentSrc||im.src):"";
  if(!g.length&&src)g=[src];
  var bas=0;
  if(src){var c=cekirdek(src);g.forEach(function(u,k){if(cekirdek(u)===c)bas=k})}
  var baslik=f.getAttribute("data-baslik");
  if(!baslik){var b=yakin(f,".vn, h3, th.nm a, .fh h3");baslik=b?b.textContent.trim():""}
  var url=f.getAttribute("data-url");
  if(!url){var a=f.closest('a[href*="/products/"]')||yakin(f,'a[href*="/products/"]');url=a?a.href:""}
  return{gorseller:g,baslik:baslik,url:url,baslangic:bas};
}

window.AlacamGaleri={ac:ac,kapat:kapat,ogeden:ogeden,boyut:boyut,acik:function(){return!!(dlg&&dlg.open)},
  durum:function(){return{acik:!!(dlg&&dlg.open),sira:i,adet:liste.length,src:img?img.getAttribute("src"):null}},git:git};
})();

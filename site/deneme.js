/* Alaçam Dağıtım · etkileşim denemeleri (yalnız ?test=… ile yüklenir: ortak.js > deneme; ziyaretçiye inmez)
   kitap : ?test=cekmece|ara|galeri|onizleme|yakin|cevirirken|etkilesim   (index.html)
   liste : ?test=etkilesim                                               (liste.html)
   etkilesim sonucu sayfaya <pre id="test-sonuc"> olarak JSON yazar: {adimlar:[{ad, ok, ek}], hatalar, basarili}.
   Görünümler iç işlevlerini "ic" nesnesiyle verir. */
(function(){
"use strict";
var W=window,d=document,de=d.documentElement,qs=W.AlacamOrtak.qs;
function kitap(ic){
  var S=ic.S,E=ic.E,SURE=ic.SURE,SINIR=ic.SINIR,t=ic.TEST,sure=ic.sure,sonuclar=ic.sonuclar,gorunenler=ic.gorunenler,ileri=ic.ileri,geri=ic.geri,git=ic.git,
    aramaYap=ic.aramaYap,sonucSec=ic.sonucSec,cekmeceAc=ic.cekmeceAc,zoomAyarla=ic.zoomAyarla,onizlemeGizle=ic.onizlemeGizle,bekle=ic.bekle;
  function $(id){return d.getElementById(id)}
  setTimeout(function(){
    if(t==="cekmece")cekmeceAc();
    else if(t==="ara"){var q=qs.get("q")||"monin";E.q.value=q;E.araSil.hidden=false;if(W.innerWidth<640)E.ust.classList.add("ara-acik");aramaYap(q)}
    else if(t==="galeri"){
      var f=null;gorunenler().some(function(n){var k=S.tutucu[n];var c=k&&[].filter.call(k.querySelectorAll(".foto[data-galeri]"),function(x){return x.getAttribute("data-galeri").split("|").length>1});f=c&&c[0];return!!f});
      if(!f)gorunenler().some(function(n){var k=S.tutucu[n];f=k&&k.querySelector(".foto[data-galeri], img.ph");return!!f});
      if(f)W.AlacamGaleri.ac(W.AlacamGaleri.ogeden(f));
    }
    else if(t==="onizleme"){
      var g=null;gorunenler().some(function(n){var k=S.tutucu[n];g=k&&k.querySelector(".vc .foto[data-galeri], .foto[data-galeri]");return!!g});
      if(g){var r=g.getBoundingClientRect();onizlemeGizle();g.dispatchEvent(new MouseEvent("mouseover",{bubbles:true,clientX:r.left+r.width/2,clientY:r.top+r.height/2}))}
    }
    else if(t==="yakin")zoomAyarla(2);
    else if(t==="cevirirken"){var oran=parseFloat(qs.get("oran")||".35");sure(600000);S.zorla=true;if(qs.get("yon")==="geri")geri();else ileri();S.anim&&S.anim.animler.forEach(function(a){a.pause();a.currentTime=(a.effect.getTiming().duration)*oran})}
    else if(t==="etkilesim")etkilesimTesti();
  },parseInt(qs.get("gecikme")||"",10)||(t==="cevirirken"?1500:150));
function etkilesimTesti(){
  var r={adimlar:[],hatalar:W.__hatalar||[]};
  function not(ad,ok,ek){r.adimlar.push({ad:ad,ok:!!ok,ek:ek});}
  function gor(){return gorunenler().join("-")}
  function bagli(){return d.querySelectorAll(".k-kitap .k-sayfa").length}
  var adim=Promise.resolve();
  function sira(f,ms){adim=adim.then(function(){return f()}).then(function(){return bekle(ms==null?SURE+250:ms)})}
  sira(function(){not("başlangıç",S.N>0,{N:S.N,ikili:S.ikili,gorunen:gor(),bagli:bagli(),olcek:+S.olcek.toFixed(3)})},50);
  sira(function(){ileri()});
  sira(function(){not("ileri 1",gor()==="2-3"||gor()==="2",{gorunen:gor(),hash:location.hash})},10);
  sira(function(){ileri()});sira(function(){ileri()});
  sira(function(){not("ileri 3",S.cur===3,{gorunen:gor(),bagli:bagli()})},10);
  sira(function(){geri()});
  sira(function(){not("geri 1",S.cur===2,{gorunen:gor(),hash:location.hash})},10);
  sira(function(){d.dispatchEvent(new KeyboardEvent("keydown",{key:"ArrowRight",bubbles:true}))});
  sira(function(){not("klavye sağ ok",S.cur===3,{gorunen:gor()})},10);
  sira(function(){d.dispatchEvent(new KeyboardEvent("keydown",{key:"End",bubbles:true}))});
  sira(function(){not("End",gorunenler().indexOf(S.N)>=0,{gorunen:gor(),bagli:bagli()})},10);
  sira(function(){d.dispatchEvent(new KeyboardEvent("keydown",{key:"Home",bubbles:true}))});
  sira(function(){not("Home",S.cur===0,{gorunen:gor()})},10);
  sira(function(){var k=E.sahneKap,r=k.getBoundingClientRect();k.dispatchEvent(new WheelEvent("wheel",{deltaX:80,deltaY:0,bubbles:true,cancelable:true,clientX:r.left+200,clientY:r.top+200}))});
  sira(function(){not("yatay tekerlek",S.cur===1,{gorunen:gor()})},10);
  sira(function(){
    var k=E.sahneKap,r=k.getBoundingClientRect(),y=r.top+300,o={bubbles:true,cancelable:true,pointerId:7,pointerType:"touch",isPrimary:true};
    k.dispatchEvent(new PointerEvent("pointerdown",Object.assign({clientX:r.left+600,clientY:y},o)));
    k.dispatchEvent(new PointerEvent("pointermove",Object.assign({clientX:r.left+450,clientY:y},o)));
    k.dispatchEvent(new PointerEvent("pointerup",Object.assign({clientX:r.left+380,clientY:y+4},o)));
  });
  sira(function(){not("dokunmatik kaydırma",S.cur===2,{gorunen:gor()})},10);
  sira(function(){git(26)});
  sira(function(){not("derin bağlantı 26",gorunenler().indexOf(26)>=0&&/#s2[67]$/.test(location.hash),{gorunen:gor(),hash:location.hash,bagli:bagli()})},10);
  sira(function(){location.hash="#s60"},300);
  sira(function(){not("hashchange #s60",gorunenler().indexOf(60)>=0,{gorunen:gor()})},10);
  sira(function(){git(2)});
  sira(function(){
    var l=S.tutucu[2]?[].slice.call(S.tutucu[2].querySelectorAll('a[href^="#s"]')):[];
    var a=l.sort(function(x,y){return+y.getAttribute("href").slice(2)-+x.getAttribute("href").slice(2)})[0];
    var h=a&&a.getAttribute("href");r.icBag=h;
    if(a)a.click();
  });
  sira(function(){var n=r.icBag?+r.icBag.replace(/\D/g,""):0;not("iç bağlantı",n&&gorunenler().indexOf(n)>=0,{href:r.icBag,gorunen:gor()})},10);
  sira(function(){git(25)});
  sira(function(){
    var f=null;gorunenler().some(function(n){var k=S.tutucu[n];f=k&&[].filter.call(k.querySelectorAll(".foto[data-galeri]"),function(x){return x.getAttribute("data-galeri").indexOf("|")>0})[0];return!!f});
    if(!f)gorunenler().some(function(n){var k=S.tutucu[n];f=k&&k.querySelector(".foto[data-galeri]");return!!f});
    r.galeriOge=!!f;if(f)f.click();
  },300);
  sira(function(){var g=W.AlacamGaleri.durum();not("galeri açıldı",g.acik,g);
    var dlg=d.querySelector("dialog.g-kutu");dlg&&dlg.dispatchEvent(new KeyboardEvent("keydown",{key:"ArrowRight",bubbles:true}))},300);
  sira(function(){var g=W.AlacamGaleri.durum();not("galeri sonraki",g.adet<2||g.sira===1,g);W.AlacamGaleri.kapat()},200);
  sira(function(){not("galeri kapandı",!W.AlacamGaleri.acik()&&!de.classList.contains("g-kilit"),{})},10);
  sira(function(){E.q.value="monin";return aramaYap("monin").then(function(){not("arama monin",sonuclar().length>0,{sonuc:sonuclar().length,metin:E.sonuc.textContent.slice(0,80)})})},10);
  sira(function(){var b=$("k-hepsi");if(b)b.click()},400);
  sira(function(){not("tümünü göster",!$("k-hepsi")&&sonuclar().length>SINIR,{sonuc:sonuclar().length})},10);
  sira(function(){sonucSec(0)});
  sira(function(){not("sonuca git",gorunenler().length>0,{gorunen:gor(),isabet:d.querySelectorAll(".k-isabet").length})},10);
  sira(function(){for(var i=0;i<12;i++)ileri()},SURE*2);
  sira(function(){not("hızlı çevirme sonrası bağlı sayfa",bagli()<=10,{bagli:bagli(),gorunen:gor(),yaprak:d.querySelectorAll(".k-yaprak").length})},10);
  sira(function(){cekmeceAc()},200);
  sira(function(){not("çekmece",E.cekmece.open&&E.dz.querySelectorAll("a").length>20,{bag:E.dz.querySelectorAll("a").length});E.cekmece.close()},10);
  adim.then(function(){
    r.hatalar=W.__hatalar||[];
    r.basarili=r.adimlar.every(function(a){return a.ok});
    var pre=d.createElement("pre");pre.id="test-sonuc";pre.textContent=JSON.stringify(r);d.body.appendChild(pre);
  }).catch(function(e){var pre=d.createElement("pre");pre.id="test-sonuc";pre.textContent=JSON.stringify({istisna:String(e&&e.stack||e),r:r});d.body.appendChild(pre)});
}
}
function liste(ic){
  var icerik=ic.icerik,inp=ic.inp,pan=ic.pan,simdiki=ic.simdiki,sonuclar=ic.sonuclar,dizin=ic.dizin,ciz=ic.ciz,go=ic.go,suzGetir=ic.suzGetir,SUZ=ic.SUZ;
  var r={adimlar:[],hatalar:W.__hatalar};
  function not(ad,ok,ek){r.adimlar.push({ad:ad,ok:!!ok,ek:ek})}
  function bekle(ms){return new Promise(function(ok){setTimeout(ok,ms)})}
  /* koşul gerçekleşene kadar (en çok 20 sn; yavaş bağlantıda parça geç iner), sonra kaydırma otursun diye 900 ms */
  function olana(k){var son=Date.now()+20000;return new Promise(function(ok){(function bak(){if(k()||Date.now()>son)setTimeout(ok,900);else setTimeout(bak,100)})()})}
  not("ana",!!icerik.querySelector(".bl"),{bant:icerik.querySelectorAll(".bx-h").length,tur:icerik.querySelectorAll("a[data-tur]").length});
  var a=icerik.querySelector('.bx-h[href^="#/b"]');
  if(a)a.click();
  olana(function(){return icerik.querySelector(".fm")}).then(function(){
    not("bant 1",simdiki()&&simdiki().bant===1&&!!icerik.querySelector(".fm")&&!!icerik.querySelector(".tu"),{aile:icerik.querySelectorAll(".fm").length,tur:icerik.querySelectorAll(".tu").length,hash:location.hash});
    location.hash="#/t/kapak";return olana(function(){return d.getElementById("t-kapak")});
  }).then(function(){
    var t=d.getElementById("t-kapak");
    not("tür bağlantısı #/t/kapak",simdiki()&&simdiki().bant===3&&!!t&&t.getBoundingClientRect().top>=0&&t.getBoundingClientRect().top<60+(parseFloat(getComputedStyle(de).scrollPaddingTop)||0),{hash:location.hash,baslik:d.title,top:t&&Math.round(t.getBoundingClientRect().top)});
    inp.value="bardak";return dizin().then(function(){ciz("bardak")});
  }).then(function(){
    var b=d.getElementById("sr-tumu");var ilk=sonuclar().length;if(b)b.click();
    not("arama tümü",!!b&&sonuclar().length>ilk&&!pan.hidden,{once:ilk,sonra:sonuclar().length,acik:!pan.hidden});
    var o=d.getElementById("so-5");if(o)go(o);return olana(function(){return d.querySelector(".fm.hit")});
  }).then(function(){
    not("sonuca git",/^#\/b\d\/.+/.test(location.hash)&&d.querySelectorAll(".fm.hit").length>0,{hash:location.hash,hit:d.querySelectorAll(".fm.hit").length});
    var im=icerik.querySelector(".fm img");if(im)im.click();return bekle(300);
  }).then(function(){
    var g=W.AlacamGaleri.durum();not("galeri",g.acik,g);W.AlacamGaleri.kapat();
    return suzGetir().then(function(){location.hash="#/f/m="+SUZ().m[0][0];return olana(function(){return icerik.querySelector("#fl-sonuc .fm")})});
  }).then(function(){
    var say=function(){return{aile:icerik.querySelectorAll("#fl-sonuc .fm").length,satir:icerik.querySelectorAll("#fl-sonuc [data-u]:not(.fl-yok):not(.fl-sil)").length,ozet:(d.getElementById("fl-o")||{}).textContent}};
    var a=say(),yabanci=[].filter.call(icerik.querySelectorAll("#fl-sonuc [data-u]:not(.fl-yok):not(.fl-sil)"),function(x){return SUZ().u[+x.getAttribute("data-u")][1]!==0}).length;
    not("süzgeç: marka",simdiki()&&simdiki().p==="suz"&&a.aile>0&&a.satir>0&&yabanci===0&&/ürün/.test(a.ozet||""),{say:a,yabanci:yabanci,hash:location.hash});
    var kutu=icerik.querySelector('.fl-g[data-a="e"] li:not(.fl-yok) input');
    if(kutu)kutu.click();
    return bekle(1500).then(function(){
      var b=say(),ei=kutu?SUZ().kisa.e[kutu.value]:-1;
      var disi=[].filter.call(icerik.querySelectorAll("#fl-sonuc [data-u]:not(.fl-yok):not(.fl-sil)"),function(x){var u=SUZ().u[+x.getAttribute("data-u")];return u[1]!==0||u[2].indexOf(ei)<0}).length;
      not("süzgeç: etiket ekle",!kutu||(b.aile>0&&b.satir>0&&b.satir<=a.satir&&disi===0&&/&e=/.test(location.hash)),{once:a,sonra:b,disi:disi,hash:location.hash});
      var tem=d.getElementById("fl-tem");if(tem)tem.click();
      return bekle(400);
    });
  }).then(function(){
    not("süzgeç: temizle",location.hash==="#/f"&&!icerik.querySelector("#fl-sonuc .fm")&&!!icerik.querySelector(".fl-bos"),{hash:location.hash});
    r.basarili=r.adimlar.every(function(x){return x.ok});
    var pre=d.createElement("pre");pre.id="test-sonuc";pre.textContent=JSON.stringify(r);d.body.appendChild(pre);
  });
}
W.AlacamDeneme={kitap:kitap,liste:liste};
})();

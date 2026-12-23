/* Alaçam Dağıtım · arama ekleri (kitap görünümü ve liste görünümü ortak kullanır; kitap.js ve liste.js'ten önce yüklenir)
   Ürün dizininde (?p=arama) eşleştirme: sözcük başı ve kök eşleşmesine (eski davranış) üç şey ekler:
     1. Eş anlam: "kamış" yazan pipeti, "strawberry" yazan çileği bulur. ESANLAM aşağıdaki SABİT LİSTEDİR; yeni sözcük buraya eklenir.
        Eş anlamlı sözcük tam sözcük olarak aranır (çoğul ve -li ekleriyle): "straw" "strawberry"yi, "nar" "nargile"yi getirmez.
     2. Hacim: "12 oz" yazan 350 ml'yi, "350 ml" yazan 12 oz'u da bulur. Karşılık önce kataloğun kendi adlarından öğrenilir
        (aynı adda geçen "14 oz - 400 ml" gibi çiftler), yoksa 1 oz = 29,57 ml ile %8 payla hesaplanır. ml = cc; l ve cl çevrilir.
     3. Yazım hatası: hiç sonuç yoksa en yakın sözcüklerle yeniden arar (bir harf; 8+ harfte iki harf; komşu harf yer değiştirmesi tek).
   Sıra (ürüne özel kural yoktur): 1. yazılanla eşleşenler, sonra eş anlamlısıyla gelenler. 2. Tam sözcük, sözcük başı ve kök eşleşmesinden
   önce ("bardak" yazınca "bardaklık" arkada kalır; çoğul ve iyelik ekli yazım tam sözcük sayılır). 3. Bütün sözcükler ürün türünün adında
   geçiyorsa en üst; sonra aile adı, sonra satır. Türkçe tamlamada asıl ad sondadır: "bardak" için "Karton Bardak" "Bardak Standı"ndan önce gelir.
   4. Aynı hacim yakın hacimden önce. Dizin ve satırlar değişmez; ürün eklenmez, çıkmaz.
   API: AlacamArama.dizin(yanıt): /api/katalog?p=arama yanıtından arama dizini {s: türler, f: aileler, r: satırlar}
        AlacamArama.ara(dizin, sorgu, {yazim: false ise yazım düzeltme yapılmaz, kabul: satır süzgeci}) -> {urun: [{r, p, es}], not: "" | açıklama}
        AlacamArama.turler(dizin, sorgu) -> adı sorguyla eşleşen ürün türleri [{i, no, ad, bant}], en uygunu önce */
(function(){
"use strict";
var W=window,katla=W.AlacamOrtak.katla;
/* sözcüğün kökü: çoğul ve iyelik eki atılır, sondaki yumuşama geri alınır (bardağı > bardak); kısa sözcükte ve sayıda yok */
function kok(w){
  if(w.length<5||/^\d/.test(w))return null;
  var s=w.replace(/(lari|leri|lar|ler|si|su|i|u|a|e)$/,"");
  if(s===w||s.length<3)return null;
  return s.replace(/g$/,"k").replace(/b$/,"p").replace(/d$/,"t");
}
/* dizin satırları: f = [tür sırası, aile kimliği, başlık, marka, ek ad], r = [aile sırası, ad, ek, stok kodu, barkod]. Aranan metinler sade yazımla,
   başında ve sonunda boşlukla durur: tk tür adı, k aile başlığı + marka (satırda kendi metni), x ek ad + tür adı */
function dizin(j){
  if(!j||!j.s||!j.f||!j.r)return null;
  var T=j.s.map(function(s,i){return{i:i,no:s[0],ad:s[1],bant:+s[3]||0,tk:" "+katla(s[1])+" "}});
  var F=j.f.map(function(f){var t=T[f[0]]||{ad:"",tk:" "};return{s:f[0],id:f[1],t:f[2],b:f[3],l:f[4],tk:t.tk,k:" "+katla(f[2]+" "+f[3])+" ",x:" "+katla(f[4]+" "+t.ad)+" "}});
  return{s:j.s,tur:T,f:F,r:j.r.map(function(r,i){
    var c=(r[3]||"").replace(/[^0-9A-Za-z]/g,"");
    return{f:F[r[0]],a:r[1],b:r[2],sku:r[3],bc:r[4],o:i,k:" "+katla([r[1],r[2],r[3],r[4],c].join(" "))+" "};
  }).filter(function(r){return r.f})};
}
/* eş anlam grupları. Bir gruptaki her sözcük ötekileri de arar. Eşleştirme sade yazımla yapılır (ç > c, ş > s …), açıklamada buradaki yazım görünür. */
var ESANLAM=[
  "pipet kamış straw","poşet torba bag","karton kağıt paper","bardak cup","kupa mug","kapak lid","tabak plate","kaşık spoon","çatal fork",
  "bıçak knife","kase bowl","şişe bottle","kutu box","folyo foil","mendil peçete napkin","tepsi tray","sürahi pitcher","kürdan toothpick",
  "karıştırıcı stirrer","streç stretch","sabun soap","baharat spice","buz ice",
  "şurup syrup","sos sauce","kahve coffee","çay tea","süt milk","krema cream","şeker sugar","tuz salt","kakao cocoa",
  "şeffaf berrak clear transparent","siyah black","beyaz white","yeşil green","kırmızı red","mavi blue","sarı yellow","pembe pink","mor purple",
  "kahverengi brown","lacivert navy",
  "çilek strawberry","vanilya vanilla","karamel caramel","çikolata chocolate","fındık hazelnut","badem almond","fıstık pistachio","ceviz walnut",
  "nane mint","limon lemon","şeftali peach","elma apple","muz banana","böğürtlen blackberry","frambuaz ahududu raspberry","yaban+mersini blueberry",
  "kiraz vişne cherry","portakal orange","mandalina mandarin tangerine","karpuz watermelon","kavun melon","çarkıfelek passion",
  "tarçın cinnamon","zencefil ginger","bal honey","nar pomegranate","ananas pineapple","kivi kiwi","üzüm grape","hindistan coconut",
  "lavanta lavender","gül rose","yasemin jasmine","ıhlamur linden","kuşburnu rosehip","hibiskus hibiscus"
];
var SADE={"ç":"c","ğ":"g","ı":"i","ö":"o","ş":"s","ü":"u"},YAZIM={};
ESANLAM=ESANLAM.map(function(g){return g.split(" ").map(function(w){
  var k=w.split("+").pop().replace(/[çğıöşü]/g,function(c){return SADE[c]});YAZIM[k]=w.replace("+"," ");return k;   // "yaban+mersini": "mersini" aranır, "yaban mersini" yazılır
})});
var ESANLAM_YER={};
ESANLAM.forEach(function(g,i){g.forEach(function(w){ESANLAM_YER[w]=i})});
function esanlam(x){
  var i=ESANLAM_YER[x];
  if(i===undefined){var s=kok(x);if(s)i=ESANLAM_YER[s]}
  if(i===undefined)return[];
  return ESANLAM[i].filter(function(w){return w!==x});
}
/* tam sözcük aranışı: çoğul, iyelik ve -li ekleriyle; sondaki k/p/t yumuşamasıyla (bardak > bardağı) */
var DESEN={};
function esDesen(w){
  if(DESEN[w])return DESEN[w];
  var yum={k:"g",p:"b",t:"d"}[w.slice(-1)];
  return(DESEN[w]=new RegExp(" (?:"+w+"(?:lar|ler)?(?:i|u|si|su|li|lu|in|un)?"+(yum?"|"+w.slice(0,-1)+yum+"[iu]":"")+") "));
}

/* ---- hacim ---- */
var HACIM=/(\d+(?:[.,]\d+)?)\+?\s*(oz|ml|cc|cl|lt|l)(?![a-zçğıöşü0-9])/gi,OZ=29.5735;
function hacimler(metin){
  var out=[],m;HACIM.lastIndex=0;
  while((m=HACIM.exec(String(metin||"")))){
    var n=/^\d{1,3}\.\d{3}$/.test(m[1])?parseFloat(m[1].replace(".","")):parseFloat(m[1].replace(",",".")),u=m[2].toLowerCase();
    if(!(n>0))continue;
    if(u==="lt")u="l";
    out.push({n:n,u:u,oz:u==="oz",ml:u==="oz"?n*OZ:u==="l"?n*1000:u==="cl"?n*10:n,ham:m[0]});
  }
  return out;
}
function hazirla(ix){
  if(ix.__ek)return ix.__ek;
  var ogren={},soz={};
  function cift(metin){
    var h=hacimler(metin),o=h.filter(function(v){return v.oz}),k=h.filter(function(v){return!v.oz});
    if(o.length===1&&k.length===1)ogren[o[0].n+"|"+Math.round(k[0].ml)]=1;
  }
  function sozcuk(k){k.split(" ").forEach(function(w){if(w.length>=3&&!/^\d+$/.test(w))soz[w]=1})}
  ix.f.forEach(function(f){cift(f.t);sozcuk(f.k)});
  ix.r.forEach(function(r){
    var kendi=hacimler((r.a||"")+" "+(r.b||""));
    cift((r.a||"")+" "+(r.b||""));
    r.__h=kendi.length?kendi:hacimler(r.f.t);
    sozcuk(r.k);
  });
  return(ix.__ek={ogren:ogren,soz:Object.keys(soz)});
}
/* sorgudaki hacim ile satırdaki hacimlerin en iyi uyumu: 3 aynı yazım · 2 aynı miktar (ml/cc/cl/l) · 1,5 katalogdaki karşılığı ·
   1'e yakın: yaklaşık (fark büyüdükçe düşer) · 0 yok */
var PAY=0.08;
function hacimPuan(Q,H,ogren){
  var en=0;
  for(var i=0;i<H.length;i++){
    var v=H[i],p=0;
    if(v.u===Q.u&&v.n===Q.n)p=3;
    else if(v.oz===Q.oz){if(Math.abs(v.ml-Q.ml)<=Q.ml*0.006)p=2}
    else{
      var o=Q.oz?Q:v,k=Q.oz?v:Q;
      if(ogren[o.n+"|"+Math.round(k.ml)])p=1.5;
      else{var fark=Math.abs(v.ml-Q.ml)/Q.ml;if(fark<=PAY)p=1-fark}
    }
    if(p>en)en=p;
  }
  return en;
}

/* ---- yazım hatası ---- */
function uzaklik(a,b,sinir){
  var n=a.length,m=b.length;if(Math.abs(n-m)>sinir)return sinir+1;
  var o=[],c=[],i,j;
  for(j=0;j<=m;j++)c[j]=j;
  for(i=1;i<=n;i++){
    var y=[i],en=i;
    for(j=1;j<=m;j++){
      var v=Math.min(c[j]+1,y[j-1]+1,c[j-1]+(a[i-1]===b[j-1]?0:1));
      if(i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])v=Math.min(v,o[j-2]+1);
      y[j]=v;if(v<en)en=v;
    }
    if(en>sinir)return sinir+1;
    o=c;c=y;
  }
  return c[m];
}
function yakinlar(soz,x){
  if(x.length<4||/^\d+$/.test(x))return[];
  var sinir=x.length>=8?2:1,bul=[];
  for(var i=0;i<soz.length;i++){
    var w=soz[i];
    if(w.indexOf(x)===0)return[];
    var dd=uzaklik(x,w.length>x.length+1?w.slice(0,x.length+1):w,sinir);
    if(dd>sinir&&w.length>x.length)dd=uzaklik(x,w.slice(0,x.length),sinir);
    if(dd<=sinir)bul.push([dd,w]);
  }
  bul.sort(function(a,b){return a[0]-b[0]||a[1].length-b[1].length});
  return bul.slice(0,4).map(function(v){return v[1]});
}

/* ---- eşleşme ve puan ---- */
function secenekKur(a){return a.map(function(o){   // [sözcük, eş anlamlı mı]
  var s=!o[1]?kok(o[0]):null;
  return{w:o[0],es:o[1],bas:" "+o[0],kok:s?" "+s:null,tam:esDesen(o[0]),tamKok:s?esDesen(s):null};
})}
/* 2 tam sözcük (ekli yazım dahil) · 1 sözcük başı ya da kök · 0 yok; eş anlamlı yalnız tam sözcük olarak aranır */
function duzey(txt,o){
  if(o.es)return o.tam.test(txt)?2:0;
  var bas=txt.indexOf(o.bas)>=0||(o.kok!==null&&txt.indexOf(o.kok)>=0);
  if(!bas&&!(o.w.length>2&&o.tam.test(txt)))return 0;
  return o.tam.test(txt)||(o.tamKok&&o.tamKok.test(txt))?2:1;
}
function sozcukler(t){return t.split(" ").filter(Boolean)}
/* tür adının sorguyla uyumu (tam sözcüklerle): 200+ bütün sorgu tür adında · 140+ tür adının tamamı sorguda ("siyah karton bardak") · 0.
   Adın ne kadarı yazılmış ve sondaki asıl ad yazılmış mı, sırayı ince ayarlar. */
function turPuani(tk,S){
  var ad=sozcukler(tk),n=0,son=false,gecen=0;
  if(!ad.length||!S.length)return 0;
  S.forEach(function(sec){if(sec.some(function(o){return duzey(tk,o)===2}))n++});
  if(!n)return 0;
  ad.forEach(function(w,i){if(S.some(function(sec){return sec.some(function(o){return duzey(" "+w+" ",o)===2})})){gecen++;if(i===ad.length-1)son=true}});
  var p=n===S.length?200:gecen===ad.length?140:0;
  return p?p+(son?30:0)+Math.round(20*gecen/ad.length):0;
}
function ara(ix,q,ayar){
  ayar=ayar||{};
  var ek=hazirla(ix),Q=hacimler(q);
  Q.forEach(function(v){v.t=sozcukler(katla(v.ham)).map(function(x){return" "+x+" "})});
  HACIM.lastIndex=0;
  var t=sozcukler(katla(String(q||"").replace(HACIM," ")));
  if(!t.length&&!Q.length)return{urun:[],not:""};
  /* secenek[i]: i. terimin kabul edilen yazımları; yazılan (ya da düzeltilmişi) önce, eş anlamlılar sonra. Aile düzeyindeki
     sonuçlar aile başına bir kez hesaplanır, satırlarda yeniden kullanılır. */
  function esle(secenek){
    var S=secenek.map(secenekKur),turP={},aile=new Map(),out=[];
    function aileP(f){
      var a=aile.get(f);if(a)return a;
      if(!(f.s in turP))turP[f.s]=turPuani(f.tk,S);
      a={tur:turP[f.s],p:S.map(function(sec){return sec.map(function(o){
        var x=duzey(f.tk,o),y=duzey(f.k,o),z=duzey(f.x,o);
        return Math.max(x===2?40:x*4,y===2?30:y*3,z===2?10:z);
      })})};
      a.hepsi=S.length&&S.every(function(sec){return sec.some(function(o){return duzey(f.k,o)===2})})?100:0;
      aile.set(f,a);return a;
    }
    ix.r.forEach(function(r){
      if(ayar.kabul&&!ayar.kabul(r))return;
      var A=aileP(r.f),p=Math.max(A.tur,A.hepsi),es=[],yaklasik=false;
      for(var i=0;i<S.length;i++){
        var en=0;
        for(var k=0;k<S[i].length&&!en;k++){
          var x=duzey(r.k,S[i][k]);en=Math.max(A.p[i][k],x===2?20:x*2);
          if(en&&S[i][k].es)es.push(S[i][k].w);
        }
        if(!en)return;
        p+=en;
      }
      for(var h=0;h<Q.length;h++){
        var hp=hacimPuan(Q[h],r.__h||[],ek.ogren);
        if(!hp){   // "8-9-12 oz kapak" gibi: sayı ve birim ayrı sözcükler olarak geçiyorsa satır yine gelir, en altta
          var hepsi=Q[h].t.every(function(x){return r.k.indexOf(x)>=0||r.f.k.indexOf(x)>=0||r.f.x.indexOf(x)>=0});
          if(!hepsi)return;
          hp=0.5;
        }
        else if(hp<2)yaklasik=true;
        p+=hp*10;
      }
      out.push({r:r,p:p,es:es,yaklasik:yaklasik});
    });
    return out.sort(function(a,b){return a.es.length-b.es.length||b.p-a.p||a.r.o-b.r.o});
  }
  function acik(x){return[[x,false]].concat(esanlam(x).map(function(w){return[w,true]}))}
  var urun=esle(t.map(acik)),not=[];
  if(!urun.length&&!Q.length&&!ayar.birimli){   // birimsiz sayı ("bardak 300") hiçbir yerde geçmiyorsa hacim sayılır: 50 ve üstü ml, 32 ve altı oz
    var bm=/^(.*\S\s+)(\d{1,4})\s*$/.exec(String(q||"")),bn=bm?+bm[2]:0,bu=bn>=50?"ml":bn>=1&&bn<=32?"oz":"";
    if(bu){
      var by=ara(ix,bm[1]+bn+" "+bu,{kabul:ayar.kabul,yazim:false,birimli:true});
      if(by.urun.length){by.not=["“"+bn+"” "+bn+" "+bu+" olarak arandı",by.not].filter(Boolean).join(" · ");return by}
    }
  }
  if(!urun.length&&t.length&&ayar.yazim!==false){
    var yakin=t.map(function(x){return esanlam(x).length?[]:yakinlar(ek.soz,x)});
    if(yakin.some(function(a){return a.length})){
      urun=esle(t.map(function(x,i){
        return yakin[i].length?yakin[i].map(function(w){return[w,false]}).concat(esanlam(yakin[i][0]).map(function(w){return[w,true]})):acik(x);
      }));
      if(urun.length)not.push("“"+String(q).trim()+"” bulunamadı. Benzer yazım için sonuçlar: "+t.map(function(x,i){return yakin[i].length?yakin[i][0]:x}).join(" "));
    }
  }
  if(urun.length){
    var kullanilan={};urun.forEach(function(x){x.es.forEach(function(w){kullanilan[w]=1})});
    kullanilan=Object.keys(kullanilan).slice(0,4).map(function(w){return YAZIM[w]||w}).join(", ");
    // en üstteki bile eş anlamlısıyla geldiyse yazılan sözcük katalogda yok demektir
    if(kullanilan)not.push((urun[0].es.length?"Eş anlamlısıyla arandı: ":"Eş anlamlıları da gösteriliyor: ")+kullanilan);
    if(Q.length&&urun.some(function(x){return x.yaklasik})){
      not.push(Q.map(function(v){
        return v.oz?sayi(v.n)+" oz ≈ "+Math.round(v.ml)+" ml":sayi(v.n)+" "+v.u+" ≈ "+sayi(Math.round(v.ml/OZ*10)/10)+" oz";
      }).join(", ")+": yakın hacimli ürünler de gösteriliyor");
    }
  }
  return{urun:urun,not:not.join(" · ")};
}
function sayi(n){return String(n).replace(".",",")}
/* adı sorguyla eşleşen ürün türleri: bütün sözcükler tür adında geçer (tam sözcük, sonra yazılmakta olan sözcük başı, sonra eş anlamlı); en çok 4 */
var TUR_SINIR=4;
function turler(ix,q){
  var t=sozcukler(katla(q));if(!t.length||!ix||!ix.tur||t.join("").length<2)return[];
  var S=t.map(function(x){return secenekKur([[x,false]])}),SE=t.map(function(x){return secenekKur([[x,false]].concat(esanlam(x).map(function(w){return[w,true]})))}),var_={},out=[];
  ix.r.forEach(function(r){var_[r.f.s]=1});
  ix.tur.forEach(function(x){
    if(!x.no||!x.bant||!var_[x.i])return;
    var p=turPuani(x.tk,S);if(p<200)p=0;
    if(!p&&S.every(function(sec){return duzey(x.tk,sec[0])>0}))p=100;
    if(!p){p=turPuani(x.tk,SE);p=p>=200?p-190:0}
    if(p)out.push({t:x,p:p});
  });
  return out.sort(function(a,b){return b.p-a.p||a.t.i-b.t.i}).slice(0,TUR_SINIR).map(function(x){return x.t});
}
W.AlacamArama={dizin:dizin,ara:ara,turler:turler,kok:kok,esanlam:esanlam,hacimler:hacimler,hacimPuan:hacimPuan,yakinlar:yakinlar};
})();

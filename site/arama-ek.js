/* Alaçam Dağıtım · arama ekleri (kitap görünümü ve liste görünümü ortak kullanır; kitap.js ve liste.js'ten önce yüklenir)
   Ürün dizininde (?p=arama) eşleştirme: sözcük başı ve kök eşleşmesine (eski davranış) üç şey ekler:
     1. Eş anlam: "kamış" yazan pipeti, "strawberry" yazan çileği bulur. ESANLAM aşağıdaki SABİT LİSTEDİR; yeni sözcük buraya eklenir.
        Eş anlamlı sözcük tam sözcük olarak aranır (çoğul ve -li ekleriyle): "straw" "strawberry"yi, "nar" "nargile"yi getirmez.
     2. Hacim: "12 oz" yazan 350 ml'yi, "350 ml" yazan 12 oz'u da bulur. Karşılık önce kataloğun kendi adlarından öğrenilir
        (aynı adda geçen "14 oz - 400 ml" gibi çiftler), yoksa 1 oz = 29,57 ml ile %8 payla hesaplanır. ml = cc; l ve cl çevrilir.
     3. Yazım hatası: hiç sonuç yoksa en yakın sözcüklerle yeniden arar (bir harf; 8+ harfte iki harf; komşu harf yer değiştirmesi tek).
   Sıra: yazılanla eşleşenler her zaman üstte; eş anlamlısıyla ve yakın hacimle gelenler altta. Dizin ve satırlar değişmez; ürün eklenmez, çıkmaz.
   API: AlacamArama.ara(dizin, sorgu, katla, kok, {yazim: false ise yazım düzeltme yapılmaz, kabul: satır süzgeci}) -> {urun: [{r, p}], not: "" | açıklama} */
(function(){
"use strict";
var W=window;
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
function esanlam(x,kok){
  var i=ESANLAM_YER[x];
  if(i===undefined&&kok){var s=kok(x);if(s)i=ESANLAM_YER[s]}
  if(i===undefined)return[];
  return ESANLAM[i].filter(function(w){return w!==x});
}
/* eş anlamlı sözcüğün aranışı: tam sözcük; çoğul, iyelik ve -li ekleriyle; sondaki k/p/t yumuşamasıyla (bardak > bardağı) */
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

function ara(ix,q,katla,kok,ayar){
  ayar=ayar||{};
  var ek=hazirla(ix),Q=hacimler(q);
  Q.forEach(function(v){v.t=katla(v.ham).split(" ").filter(Boolean).map(function(x){return" "+x+" "})});
  HACIM.lastIndex=0;
  var t=katla(String(q||"").replace(HACIM," ")).split(" ").filter(Boolean);
  if(!t.length&&!Q.length)return{urun:[],not:""};
  /* secenek[i]: i. terimin kabul edilen yazımları [sözcük, eş anlamlı mı]; yazılan (ya da düzeltilmişi) önce, eş anlamlılar sonra */
  function esle(secenek){
    var S=secenek.map(function(a){return a.map(function(o){
      var s=!o[1]&&kok?kok(o[0]):null;
      return{w:o[0],es:o[1],bas:" "+o[0],kok:s?" "+s:null,re:o[1]?esDesen(o[0]):null};
    })});
    function tut(txt,o){return o.es?o.re.test(txt):txt.indexOf(o.bas)>=0||(o.kok!==null&&txt.indexOf(o.kok)>=0)}
    var out=[];
    ix.r.forEach(function(r){
      if(ayar.kabul&&!ayar.kabul(r))return;
      var p=0,es=[],yaklasik=false,metin=[r.k,r.f.k,r.f.x];
      for(var i=0;i<S.length;i++){
        var bulundu=false;
        for(var k=0;k<S[i].length&&!bulundu;k++)for(var j=0;j<3;j++)if(tut(metin[j],S[i][k])){
          p+=3-j;if(S[i][k].es)es.push(S[i][k].w);bulundu=true;break;
        }
        if(!bulundu)return;
      }
      for(var h=0;h<Q.length;h++){
        var hp=hacimPuan(Q[h],r.__h||[],ek.ogren);
        if(!hp){   // "8-9-12 oz kapak" gibi: sayı ve birim ayrı sözcükler olarak geçiyorsa satır yine gelir, en altta
          var hepsi=Q[h].t.every(function(x){return r.k.indexOf(x)>=0||r.f.k.indexOf(x)>=0||r.f.x.indexOf(x)>=0});
          if(!hepsi)return;
          hp=0.5;
        }
        else if(hp<2)yaklasik=true;
        p+=hp;
      }
      out.push({r:r,p:p,es:es,yaklasik:yaklasik});
    });
    return out.sort(function(a,b){return a.es.length-b.es.length||b.p-a.p||a.r.o-b.r.o});
  }
  function acik(x){return[[x,false]].concat(esanlam(x,kok).map(function(w){return[w,true]}))}
  var urun=esle(t.map(acik)),not=[];
  if(!urun.length&&t.length&&ayar.yazim!==false){
    var yakin=t.map(function(x){return esanlam(x,kok).length?[]:yakinlar(ek.soz,x)});
    if(yakin.some(function(a){return a.length})){
      urun=esle(t.map(function(x,i){
        return yakin[i].length?yakin[i].map(function(w){return[w,false]}).concat(esanlam(yakin[i][0],kok).map(function(w){return[w,true]})):acik(x);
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
W.AlacamArama={ara:ara,esanlam:esanlam,hacimler:hacimler,hacimPuan:hacimPuan,yakinlar:yakinlar};
})();

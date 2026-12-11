/* Alaçam Dağıtım · katalog görüntüleyici (kitap görünümü)
   Sunucudan hazır A4 sayfaları alır (/api/katalog?p=kitap), sayfa çevirmeli kitap olarak gösterir.
   Bağımlılık yok. Ayrıntı: GOMME.md ve CANLI-MIMARI.md (iş C). */
(function(){
"use strict";
var d=document,de=d.documentElement,W=window;
var qs=new URLSearchParams(location.search);
var GM=qs.get("gomulu")==="1",YAZDIR=qs.get("yazdir")==="1",TEST=qs.get("test")||"";
/* tasarım (?tema=secki|canli|klasik|vitrin|gorsel, ?kapak=sade|serit|kartlar, ?renk=sakin|gecis|marka|canli): sunucuya iletilir;
   verilmezse sunucunun varsayılanı (veri/kaynak/tasarim.json) */
function tp(k){return(qs.get(k)||"").toLowerCase().replace(/[^a-z]/g,"").slice(0,20)}
var TEMA=tp("tema"),KAPAK=tp("kapak"),RENK=tp("renk");
/* tasarım parametreleri sırayla (tema, kapak, renk); boş olanlar yazılmaz */
function tpar(){var a=[];if(TEMA)a.push("tema="+TEMA);if(KAPAK)a.push("kapak="+KAPAK);if(RENK)a.push("renk="+RENK);return a}
/* kitap isteklerinin ek parametreleri: tasarım, bayi girişliyse fiyat sütunlu düzen (f=1; karar sayfa başındaki betikte ve toptan.js'te, baskıda hiç) */
function tq(){var a=tpar();if(W.__fiyatli&&!YAZDIR)a.push("f=1");return a.length?"&"+a.join("&"):""}
function sorgu(ek){var a=[];if(GM)a.push("gomulu=1");a=a.concat(tpar());if(ek)a.push(ek);return a.length?"?"+a.join("&"):""}
var IKON_OK='<svg class="k-ok-i" viewBox="0 0 10 10" aria-hidden="true"><path d="M2.6 7.4 7.2 2.8M3.4 2.6h4v4"/></svg>';
var API=de.getAttribute("data-api")||"/api/katalog";
/* hazır PDF (GitHub Actions veri ya da kod değişince üretir, 5 dakikada bir yoklar; vercel.json /katalog.pdf'i GitHub sürüm dosyasına yönlendirir). Yalnız varsayılan tasarımın dosyası var. */
var PDF_DOSYA="/katalog.pdf",PDF_AD="alacam-dagitim-katalog.pdf";
var MM=96/25.4,PW=210*MM,PH=297*MM;
var SURE=520;
/* Harf bantları (etiketler scripts/bant.py ile aynı): katalog Shopify ürün türüne göre bölümlenir, türler baş harfine göre bantlanır.
   renk yalnız yedek: asıl renk yanıttaki bantlar / sayfa verisinden gelir; yedek, varsayılan "uclu" paletin --b-koyu değerleridir
   (katalog_uret.PALETLER["uclu"]["renk"]: sarı ailesi #16181D, petrol #1D5C63, kiremit #9A4A2A, nötr #4A4F59). */
var BANT={1:{etiket:"A–B",renk:"#16181D"},2:{etiket:"C–J",renk:"#1D5C63"},3:{etiket:"K",renk:"#9A4A2A"},4:{etiket:"L–P",renk:"#16181D"},
  5:{etiket:"R–S",renk:"#1D5C63"},6:{etiket:"Ş",renk:"#9A4A2A"},7:{etiket:"T–Z",renk:"#16181D"},8:{etiket:"Türü girilmemiş",renk:"#4A4F59"}};
/* özel sayfalar: data-bolum "_" ile başlar (tür anahtarları yalnız a-z, 0-9 ve - içerir) */
var OZEL={_kapak:"Kapak",_icindekiler:"İçindekiler",_nasil:"Bu katalog nasıl okunur",_markalar:"Marka dizini",_siparis:"Nasıl sipariş verilir"};
function turSayfasi(p){return!!(p&&p.bolum&&p.bolum.charAt(0)!=="_")}
var hareketsiz=W.matchMedia("(prefers-reduced-motion: reduce)");
var fareli=W.matchMedia("(hover: hover) and (pointer: fine)");

function $(id){return d.getElementById(id)}
function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function bekle(ms){return new Promise(function(r){setTimeout(r,ms)})}

/* ---------- durum ---------- */
var S={
  sayfalar:[],      // {no, el(şablon), bolum (tür anahtarı ya da _özel), bant (1–8), renk}
  N:0,dizin:[],bantlar:[],aileler:{},kaynak:"",zaman:null,
  ikili:true,yayilar:[],sayfaYayi:[],cur:0,
  olcek:1,zoom:1,tutucu:{},anim:null,hazir:false,
  metin:null,arama:null,sonDokunus:0
};
var E={};

/* ---------- Türkçe katlama (uzunluğu korur: dizin konumları ham metinle aynı kalır) ---------- */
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

/* ---------- sayfa CSS'ini görüntüleyici kökü (.kk) altına kapsamla ---------- */
function kapsamla(css,K){
  css=String(css||"").replace(/\/\*[\s\S]*?\*\//g,"");
  var n=css.length;
  function dizgiAtla(j){var q=css[j];j++;while(j<n&&css[j]!==q){if(css[j]==="\\")j++;j++}return j}
  function blokSonu(j){var dz=0;for(;j<n;j++){var c=css[j];if(c==='"'||c==="'"){j=dizgiAtla(j);continue}if(c==="{")dz++;else if(c==="}"){dz--;if(!dz)return j}}return n}
  function bol(list){
    var o=[],dz=0,b=0;
    for(var j=0;j<list.length;j++){var c=list[j];if(c==="("||c==="[")dz++;else if(c===")"||c==="]")dz--;else if(c===","&&!dz){o.push(list.slice(b,j));b=j+1}}
    o.push(list.slice(b));return o;
  }
  function secici(list){
    return bol(list).map(function(s){
      s=s.trim();if(!s)return"";
      var m=s.match(/^(html|:root|body)((?:[.#:\[][^\s>+~]*)?)\s*([>+~]?)\s*([\s\S]*)$/i);
      if(m){
        var kok=m[1].toLowerCase();
        if(m[2]&&m[2]!==":root")return"";          // html.solo …: belge durumuna bağlı kural, atla
        var kalan=m[4];
        if(/^body\b/i.test(kalan)){if(/^body[.#:\[]/i.test(kalan))return"";kalan=kalan.replace(/^body\s*/i,"");kok="body"}
        if(!kalan)return kok==="body"?"":K;
        return K+" "+kalan;
      }
      return K+" "+s;
    }).filter(Boolean).join(",");
  }
  function isle(bas,son){
    var o="",j=bas;
    while(j<son){
      var k,dz=0,ac=-1,nokta=-1;
      for(k=j;k<son;k++){
        var c=css[k];
        if(c==='"'||c==="'"){k=dizgiAtla(k);continue}
        if(c==="(")dz++;else if(c===")")dz--;
        else if(!dz&&c==="{"){ac=k;break}
        else if(!dz&&c===";"){nokta=k;break}
        else if(!dz&&c==="}"){nokta=k;break}
      }
      if(ac<0){
        var st=css.slice(j,nokta<0?son:nokta).trim();
        if(st&&st[0]==="@"&&!/^@import/i.test(st))o+=st+";";
        j=nokta<0?son:nokta+1;continue;
      }
      var pre=css.slice(j,ac).trim(),e=blokSonu(ac),govde=css.slice(ac+1,e);
      j=e+1;
      if(pre[0]==="@"){
        var ad=pre.slice(1).split(/[\s({]/)[0].toLowerCase();
        if(ad==="media"||ad==="supports"||ad==="container"||ad==="layer"){var ic=isle(ac+1,e);if(ic)o+=pre+"{"+ic+"}"}
        else if(ad==="page"){}
        else if(ad==="font-face"){if(!/font-family\s*:\s*["']?(Poppins|Instrument Sans)/i.test(govde))o+=pre+"{"+govde+"}"}
        else o+=pre+"{"+govde+"}";
      }else{
        var sc=secici(pre);if(sc)o+=sc+"{"+govde+"}";
      }
    }
    return o;
  }
  return isle(0,n);
}

/* ---------- yanıtı çözümle: JSON {html, css, …} ya da düz HTML ---------- */
function cozumle(veri){
  var o=(typeof veri==="string")?{html:veri}:(veri||{});
  var html=o.html;
  if(typeof html!=="string")html=Array.isArray(o.sayfalar)?o.sayfalar.join("\n"):"";
  var css=typeof o.css==="string"?o.css:"";
  var t=d.createElement("template");t.innerHTML=html;
  var f=t.content;
  [].forEach.call(f.querySelectorAll("style"),function(s){css+="\n"+s.textContent;s.remove()});
  [].forEach.call(f.querySelectorAll("script,link,meta,title"),function(s){s.remove()});
  var adaylar=[].slice.call(f.querySelectorAll("section.sayfa, div.sayfa, section.pg"));
  adaylar=adaylar.filter(function(el){var p=el.parentElement;return!p||!p.closest("section.sayfa, div.sayfa, section.pg")});
  var sayfalar=adaylar.map(function(el,k){
    var no=parseInt(el.getAttribute("data-no"),10);
    if(!(no>0))no=k+1;
    var bolum=el.getAttribute("data-bolum")||"";
    var bant=parseInt(el.getAttribute("data-bant"),10)||0;
    var renk=(el.style&&el.style.getPropertyValue("--bolum")||"").trim();
    return{no:no,el:el,bolum:bolum,bant:bant,renk:renk};
  });
  sayfalar.sort(function(a,b){return a.no-b.no});
  sayfalar.forEach(function(p,k){p.no=k+1});   // sıra numarası = gösterilen numara
  var ail={};
  if(o.aileler&&typeof o.aileler==="object")Object.keys(o.aileler).forEach(function(k){
    var v=o.aileler[k];if(Array.isArray(v))v=v[0];v=parseInt(v,10);if(v>0)ail[k]=v;
  });
  var meta=o.meta&&typeof o.meta==="object"?o.meta:{};
  return{sayfalar:sayfalar,css:css,dizin:Array.isArray(o.dizin)?o.dizin:[],bantlar:Array.isArray(o.bantlar)?o.bantlar:[],aileler:ail,
    kaynak:meta.kaynak||o.kaynak||"",zaman:meta.zaman||o.zaman||null,iletisim:o.iletisim&&typeof o.iletisim==="object"?o.iletisim:null,
    tema:o.tema||meta.tema||"",ozel:o.ozel&&typeof o.ozel==="object"?o.ozel:{},meta:meta,boyut:Array.isArray(o.sayfa_boyu)&&o.sayfa_boyu.length===2&&o.sayfa_boyu[0]>0&&o.sayfa_boyu[1]>0?o.sayfa_boyu:null};
}

/* bölüm (tür) ve bant bilgilerini tamamla: eksikse sayfaların kendi işaretlemesinden türet */
function bolumleriTamamla(){
  var dz=S.dizin=S.dizin.filter(function(b){return b&&(parseInt(b.sayfa,10)>0)}).map(function(b){
    var bn=parseInt(b.bant,10)||0;
    return{no:String(b.no==null?"":b.no),ad:b.ad||String(b.no||""),sayfa:parseInt(b.sayfa,10),son:parseInt(b.son,10)||0,bant:bn,
      renk:b.renk||(BANT[bn]||BANT[8]).renk,gruplar:Array.isArray(b.gruplar)?b.gruplar:[]};
  }).sort(function(a,b){return a.sayfa-b.sayfa});
  if(!dz.length){   // dizin gelmediyse sayfalardaki tür başlıklarından (.tu#t-…)
    S.sayfalar.forEach(function(p){
      [].forEach.call(p.el.querySelectorAll('.tu[id^="t-"]'),function(t){
        var h=t.querySelector("h2");
        dz.push({no:t.id.slice(2),ad:h?h.textContent.trim():t.id.slice(2),sayfa:p.no,son:0,bant:p.bant,renk:p.renk||(BANT[p.bant]||BANT[8]).renk,gruplar:[]});
      });
    });
  }
  S.sayfalar.forEach(function(p){
    if(!p.bant){var b=dz.filter(function(x){return x.no===p.bolum})[0];if(b)p.bant=b.bant}
    if(!p.renk)p.renk=p.bant?(BANT[p.bant]||BANT[8]).renk:"#111111";
  });
  dz.forEach(function(b,k){
    if(!b.son){var son=0;S.sayfalar.forEach(function(p){if(p.bolum===b.no)son=p.no});b.son=Math.max(b.sayfa,son||(dz[k+1]?dz[k+1].sayfa:b.sayfa))}
  });
  // bantlar: yanıttan; yoksa bant açılış sayfalarından ve türlerden
  var bt=(S.bantlar||[]).filter(function(b){return b&&parseInt(b.sayfa,10)>0}).map(function(b){
    var n=parseInt(b.no,10)||8;return{no:n,etiket:b.etiket||(BANT[n]||BANT[8]).etiket,renk:b.renk||(BANT[n]||BANT[8]).renk,sayfa:parseInt(b.sayfa,10),son:parseInt(b.son,10)||0};
  });
  if(!bt.length){
    var g={};
    S.sayfalar.forEach(function(p){
      if(!p.bant)return;
      if(!g[p.bant]){g[p.bant]={no:p.bant,etiket:(BANT[p.bant]||BANT[8]).etiket,renk:(BANT[p.bant]||BANT[8]).renk,sayfa:p.no,son:p.no};bt.push(g[p.bant])}
      g[p.bant].son=p.no;
    });
  }
  bt.forEach(function(b){
    b.turler=dz.filter(function(x){return x.bant===b.no});
    if(!b.son){var son=b.sayfa;S.sayfalar.forEach(function(p){if(p.bant===b.no)son=p.no});b.son=son}
  });
  S.bantlar=bt.sort(function(a,b){return a.sayfa-b.sayfa});
  S.renk={};bt.forEach(function(b){if(/^#[0-9a-f]{6}$/i.test(b.renk||""))S.renk[b.no]=b.renk});   // temanın bant renkleri
  if(!Object.keys(S.aileler).length){   // aile-sayfa eşlemesi gelmediyse işaretlemeden
    S.sayfalar.forEach(function(p){
      [].forEach.call(p.el.querySelectorAll("[data-aile]"),function(x){var k=x.getAttribute("data-aile");if(k&&!S.aileler[k])S.aileler[k]=p.no});
    });
  }
}
function bantRenk(n){return(S.renk&&S.renk[n])||(BANT[n]||BANT[8]).renk}
function bantEtiketi(n){var b=BANT[n];return b?(n===8?"Türü girilmemiş":b.etiket):""}
function bolumAdi(p){
  if(!p)return"";
  if(turSayfasi(p)){
    var b=S.dizin.filter(function(x){return x.no===p.bolum})[0];
    return(p.bant?bantEtiketi(p.bant)+" · ":"")+(b?b.ad:p.bolum);
  }
  if(p.bolum==="_bant"&&p.bant)return bantEtiketi(p.bant)+" · açılış";
  return OZEL[p.bolum]||"";
}

/* ---------- yayılar (iki sayfa / tek sayfa) ---------- */
function yayilariKur(){
  var y=[],N=S.N;
  if(S.ikili){
    y.push([0,1]);
    for(var p=2;p<=N;p+=2)y.push([p,p+1<=N?p+1:0]);
  }else for(var q=1;q<=N;q++)y.push([0,q]);
  S.yayilar=y;S.sayfaYayi=[];
  y.forEach(function(s,k){if(s[0])S.sayfaYayi[s[0]-1]=k;if(s[1])S.sayfaYayi[s[1]-1]=k});
}
function yayiSayfalari(k){var s=S.yayilar[k];return s?s.filter(Boolean):[]}

/* ---------- sayfa tutucuları (yalnız yakındakiler DOM'da) ---------- */
var qrYuk=null;
function qrHazir(){
  if(!qrYuk)qrYuk=new Promise(function(ok){
    if(W.QRCode)return ok(true);
    var s=d.createElement("script");s.src="qrcode.min.js";s.onload=function(){ok(true)};s.onerror=function(){ok(false)};d.head.appendChild(s);
  });
  return qrYuk;
}
var qrBellek={},qrNesne=null;
function qrSvg(text){
  if(qrBellek[text])return qrBellek[text];
  if(!qrNesne){
    var tmp=d.createElement("div");
    qrNesne=new W.QRCode(tmp,{width:64,height:64,correctLevel:W.QRCode.CorrectLevel.M});
    qrNesne._oDrawing={draw:function(){},clear:function(){}};qrNesne.makeImage=function(){};
  }
  qrNesne.makeCode(text);
  var m=qrNesne._oQRCode,n=m.getModuleCount();
  return(qrBellek[text]=qrYol(n,function(r,c){return m.isDark(r,c)}));
}
/* QR SVG'si: yan yana koyu kareler tek dikdörtgen (sunucudaki katalog_uret.qr_svg ile aynı çıktı), 1 karelik sessiz bölge */
function qrYol(n,koyu){
  var p="";
  for(var r=0;r<n;r++)for(var c=0;c<n;c++){
    if(!koyu(r,c))continue;
    var c0=c;while(c+1<n&&koyu(r,c+1))c++;
    p+="M"+c0+" "+r+"h"+(c-c0+1)+"v1h-"+(c-c0+1)+"z";
  }
  return'<svg viewBox="-1 -1 '+(n+2)+" "+(n+2)+'" shape-rendering="crispEdges" aria-hidden="true"><rect x="-1" y="-1" width="'+(n+2)+'" height="'+(n+2)+'" fill="#fff"/><path fill="#111" d="'+p+'"/></svg>';
}
/* sunucunun hesapladığı matris (data-qrm="n:base64", katalog_uret.qr_bit): satır satır, her baytta soldan sağa 8 kare */
function qrMatris(v){
  if(qrBellek[v])return qrBellek[v];
  var i=v.indexOf(":"),n=parseInt(v.slice(0,i),10),b=atob(v.slice(i+1));
  if(!(n>=21&&n<=177)||b.length<Math.ceil(n*n/8))return"";
  return(qrBellek[v]=qrYol(n,function(r,c){var k=r*n+c;return(b.charCodeAt(k>>3)>>(7-(k&7)))&1}));
}
function qrCiz(kap){   // önce sunucunun matrisi (kitaplık gerekmez); matris yoksa QR kitaplığı adresten üretir
  var bos=[].filter.call(kap.querySelectorAll(".qrc[data-qr]"),function(q){
    if(q.firstElementChild)return false;
    var m=q.getAttribute("data-qrm"),s="";
    if(m){try{s=qrMatris(m)}catch(e){s=""}}
    if(s){q.innerHTML=s;return false}
    return true;
  });
  if(!bos.length)return Promise.resolve();
  return qrHazir().then(function(ok){
    if(!ok||!W.QRCode)return;
    bos.forEach(function(q){try{q.innerHTML=qrSvg(q.getAttribute("data-qr"))}catch(e){}});
  });
}
function sayfaKopyasi(no,baski){
  var p=S.sayfalar[no-1];
  var el=d.importNode(p.el,true);
  // görüntüleyicide kopya kimliksiz (yinelenen id olmasın); baskıda tek kopya kimliğini taşır: #sN bağlantıları PDF'te iç bağlantı olur
  if(el.id){el.setAttribute("data-kimlik",el.id);if(!baski)el.removeAttribute("id")}
  [].forEach.call(el.querySelectorAll("img"),function(im){
    im.setAttribute("loading",baski?"eager":"lazy");im.setAttribute("decoding","async");im.setAttribute("draggable","false");
  });
  [].forEach.call(el.querySelectorAll("a[href]"),function(a){
    var h=a.getAttribute("href")||"";
    if(/^https?:/i.test(h)){
      // sayfaların HTML'i PDF ile ortaktır (utm_medium=pdf); kitap görünümünde tıklanan bağlantı mağaza istatistiğinde "kitap" görünsün. Baskıda (PDF) dokunulmaz.
      if(!baski&&h.indexOf("utm_medium=pdf")>=0)a.setAttribute("href",h.replace("utm_medium=pdf","utm_medium=kitap"));
      a.target="_blank";var rel=(a.getAttribute("rel")||"").split(/\s+/);if(rel.indexOf("noopener")<0)rel.push("noopener");a.setAttribute("rel",rel.join(" ").trim())
    }
  });
  qrCiz(el);
  if(W.AlacamZemin)W.AlacamZemin.uygula(el);   // görsel zemini: önbellekteki karar hemen, yenisi boşta (zemin.js)
  return el;
}
function tutucu(no){
  if(!no)return null;
  var t=S.tutucu[no];
  if(t)return t;
  t=d.createElement("div");t.className="k-sayfa";t.setAttribute("data-s",no);
  var o=d.createElement("div");o.className="k-olcek";
  o.appendChild(sayfaKopyasi(no,false));
  t.appendChild(o);
  E.park.appendChild(t);
  S.tutucu[no]=t;
  return t;
}
function bagla(){   // yakın yayıların sayfalarını hazırla, uzaktakileri sök
  var gerek={},k;
  for(k=S.cur-2;k<=S.cur+2;k++)yayiSayfalari(k).forEach(function(n){gerek[n]=1});
  if(S.anim)S.anim.sayfalar.forEach(function(n){gerek[n]=1});
  Object.keys(S.tutucu).forEach(function(n){
    if(!gerek[n]){var t=S.tutucu[n];if(t.parentNode)t.parentNode.removeChild(t);delete S.tutucu[n]}
  });
  Object.keys(gerek).forEach(function(n){tutucu(+n)});
}
function park(t){if(t&&t.parentNode!==E.park)E.park.appendChild(t)}
function yuvaya(yuva,no){
  var t=no?tutucu(no):null;
  [].slice.call(yuva.children).forEach(function(c){if(c!==t)park(c)});
  if(t&&t.parentNode!==yuva)yuva.appendChild(t);
}
function yerlestir(){
  var y=S.yayilar[S.cur]||[0,0];
  yuvaya(E.sol,S.ikili?y[0]:0);
  yuvaya(E.sag,y[1]||(S.ikili?0:y[0]));
  kaydirmaAyarla();
  bagla();
}
function kaydirmaAyarla(){
  var y=S.yayilar[S.cur]||[0,0],x=0;
  if(S.ikili){if(!y[0]&&y[1])x=-S.pw/2;else if(y[0]&&!y[1])x=S.pw/2}
  E.ic.style.transform=x?"translateX("+x+"px)":"";
}

/* sayfa boyu (mm): dikey A4 210 × 297, yatay tema 297 × 210; ölçek, yayılar ve baskı buna göre */
function sayfaBoyu(b){
  if(!b)return;
  PW=b[0]*MM;PH=b[1]*MM;
  de.style.setProperty("--sw",b[0]+"mm");de.style.setProperty("--sh",b[1]+"mm");
  de.classList.toggle("k-yatay",b[0]>b[1]);
  var st=$("k-sayfa-boyu")||d.head.appendChild(Object.assign(d.createElement("style"),{id:"k-sayfa-boyu"}));
  st.textContent=b[0]>b[1]?"@page{size:A4 landscape;margin:0}":"";
  S.boyut="";
}
/* ---------- ölçek ve yerleşim ---------- */
function olc(){
  var w=E.sahneKap.clientWidth,h=E.sahneKap.clientHeight;
  if(!w||!h)return;
  S.boyut=w+"x"+h;
  var dar=w<640;
  var yatay=PW>PH;   // yatay sayfa: iki sayfa yan yana ancak geniş ekranda
  var ikili=qs.get("tek")==="1"?false:(qs.get("cift")==="1"?true:(yatay?(w>=h*1.7&&w>=900):(w>=h*1.02&&w>=600)));
  var padX=dar?(GM?6:8):(ikili?72:64),padY=dar?10:(GM?14:22);
  if(ikili!==S.ikili||!S.yayilar.length){
    var simdiki=S.yayilar.length?(yayiSayfalari(S.cur)[0]||1):S.baslangic||1;
    animBitir();
    S.ikili=ikili;yayilariKur();S.cur=S.sayfaYayi[simdiki-1]||0;
    E.kitap.classList.toggle("tek",!ikili);
  }
  var cols=S.ikili?2:1;
  var s=Math.min((w-2*padX)/(cols*PW),(h-2*padY)/PH);
  s=Math.max(.1,s);
  S.olcekTemel=s;
  var sz=s*S.zoom;
  S.olcek=sz;S.pw=PW*sz;S.ph=PH*sz;
  var bw=S.pw*cols,bh=S.ph;
  var tw=Math.max(w,bw+2*padX),th=Math.max(h,bh+2*padY);
  E.tuval.style.width=tw+"px";E.tuval.style.height=th+"px";
  E.kitap.style.width=bw+"px";E.kitap.style.height=bh+"px";
  E.kitap.style.left=Math.round((tw-bw)/2)+"px";E.kitap.style.top=Math.round((th-bh)/2)+"px";
  E.kitap.style.setProperty("--pw",S.pw+"px");E.kitap.style.setProperty("--ph",S.ph+"px");E.kitap.style.setProperty("--s",sz);
  E.ic.style.perspective=Math.round(S.pw*(S.ikili?4.2:3.2))+"px";
  E.sahneKap.classList.toggle("yakin",S.zoom>1);
  E.kitap.classList.add("aninda");
  kaydirmaAyarla();
  void E.kitap.offsetWidth;
  E.kitap.classList.remove("aninda");
}

/* ---------- sayfa çevirme ---------- */
function animBitir(){
  var a=S.anim;if(!a)return;
  S.anim=null;
  a.animler.forEach(function(x){try{x.cancel()}catch(e){}});
  if(a.yaprak&&a.yaprak.parentNode)a.yaprak.parentNode.removeChild(a.yaprak);
  if(a.altGolge&&a.altGolge.parentNode)a.altGolge.parentNode.removeChild(a.altGolge);
  yerlestir();
  if(a.sonra)a.sonra();
}
function cevir(hedef,secenek){
  secenek=secenek||{};
  if(!S.hazir||!S.yayilar.length)return;
  hedef=Math.max(0,Math.min(S.yayilar.length-1,hedef));
  animBitir();
  var sonra=function(){vurgula(secenek.vurgu);guncelle()};
  if(hedef===S.cur){yerlestir();sonra();return}
  var once=S.cur,A=S.yayilar[once],B=S.yayilar[hedef],ileri=hedef>once;
  S.cur=hedef;
  onizlemeGizle();
  var anisiz=hareketsiz.matches||secenek.aninda||(d.hidden&&!S.zorla);
  if(anisiz){yerlestir();sonra();return}
  var animler=[],yaprak=d.createElement("div"),on=d.createElement("div"),arka=d.createElement("div");
  on.className="k-yuz k-yuz--on";arka.className="k-yuz k-yuz--arka";
  var gOn=d.createElement("i"),gArka=d.createElement("i");gOn.className=gArka.className="k-golge";
  var opt={duration:SURE,easing:"cubic-bezier(.42,.02,.3,1)",fill:"forwards"};
  var altGolge=d.createElement("i");altGolge.className="k-alt-golge";
  if(S.ikili){
    var onNo,arkaNo,altYuva,altNo,ustYuva,ustNo;
    if(ileri){onNo=A[1];arkaNo=B[0];ustYuva=E.sol;ustNo=A[0];altYuva=E.sag;altNo=B[1]}
    else{onNo=A[0];arkaNo=B[1];ustYuva=E.sag;ustNo=A[1];altYuva=E.sol;altNo=B[0]}
    S.anim={sayfalar:[A[0],A[1],B[0],B[1]].filter(Boolean),animler:animler,yaprak:yaprak,altGolge:altGolge,sonra:sonra};
    yuvaya(ustYuva,ustNo);yuvaya(altYuva,altNo);
    var tOn=tutucu(onNo),tArka=tutucu(arkaNo);
    if(tOn)on.appendChild(tOn);if(tArka)arka.appendChild(tArka);
    on.appendChild(gOn);arka.appendChild(gArka);
    yaprak.className="k-yaprak "+(ileri?"k-yaprak--sag":"k-yaprak--sol");
    yaprak.style.left=ileri?S.pw+"px":"0px";
    yaprak.style.transformOrigin=ileri?"0 50%":"100% 50%";
    yaprak.appendChild(on);yaprak.appendChild(arka);
    E.ic.appendChild(yaprak);
    if(altYuva.firstChild)altYuva.firstChild.appendChild(altGolge);
    animler.push(yaprak.animate([{transform:"rotateY(0deg)"},{transform:"rotateY("+(ileri?-180:180)+"deg)"}],opt));
    animler.push(gOn.animate([{opacity:0},{opacity:.9,offset:.5},{opacity:.9}],opt));
    animler.push(gArka.animate([{opacity:.9},{opacity:.9,offset:.5},{opacity:0}],opt));
    animler.push(altGolge.animate([{opacity:.9},{opacity:0}],opt));
    kaydirmaAyarla();
  }else{
    var a=A[1],b=B[1];
    S.anim={sayfalar:[a,b],animler:animler,yaprak:yaprak,altGolge:altGolge,sonra:sonra};
    yaprak.className="k-yaprak k-yaprak--sag";yaprak.style.left="0px";yaprak.style.transformOrigin="0 50%";
    if(ileri){
      yuvaya(E.sag,b);on.appendChild(tutucu(a));
      animler.push(yaprak.animate([{transform:"rotateY(0deg)"},{transform:"rotateY(-90deg)"}],{duration:SURE*.8,easing:"cubic-bezier(.5,0,.75,.4)",fill:"forwards"}));
      animler.push(gOn.animate([{opacity:0},{opacity:1}],{duration:SURE*.8,fill:"forwards"}));
    }else{
      yuvaya(E.sag,a);on.appendChild(tutucu(b));
      animler.push(yaprak.animate([{transform:"rotateY(-90deg)"},{transform:"rotateY(0deg)"}],{duration:SURE*.8,easing:"cubic-bezier(.25,.6,.5,1)",fill:"forwards"}));
      animler.push(gOn.animate([{opacity:1},{opacity:0}],{duration:SURE*.8,fill:"forwards"}));
    }
    on.appendChild(gOn);yaprak.appendChild(on);E.ic.appendChild(yaprak);
    if(E.sag.firstChild)E.sag.firstChild.appendChild(altGolge);
    animler.push(altGolge.animate([{opacity:ileri?.9:0},{opacity:ileri?0:.9}],{duration:SURE*.8,fill:"forwards"}));
  }
  var buAnim=S.anim;
  bagla();
  guncelle(true);
  animler[0].onfinish=function(){if(S.anim===buAnim)animBitir()};
  // yedek: sekme arka plandaysa ya da animasyon saati durursa da bitir
  setTimeout(function(){if(S.anim===buAnim)animBitir()},SURE+150);
}
function ileri(){if(S.cur<S.yayilar.length-1)cevir(S.cur+1)}
function geri(){if(S.cur>0)cevir(S.cur-1)}
function git(no,secenek){
  no=parseInt(no,10);if(!(no>=1))return;no=Math.min(S.N,no);
  cevir(S.sayfaYayi[no-1],secenek);
}

/* ---------- arayüz durumu ---------- */
function gorunenler(){return yayiSayfalari(S.cur)}
function guncelle(animasyonda){
  var g=gorunenler(),ilk=g[0]||1;
  var etiket=g.length>1?g[0]+"–"+g[1]:String(ilk);
  if(d.activeElement!==E.no)E.no.value=etiket;
  E.kaydir.value=String(ilk);
  E.ileriBolum.style.left=(S.N>1?((ilk-1+(g.length-1))/(S.N-1))*100:100)+"%";
  E.geriBtn.hidden=S.cur<=0;E.ileriBtn.hidden=S.cur>=S.yayilar.length-1;
  if(animasyonda)return;
  E.duyuru.textContent="Sayfa "+etiket+" / "+S.N;
  try{
    var u=new URL(location.href);u.searchParams.delete("s");u.hash="s"+ilk;
    if(u.href!==location.href)history.replaceState(history.state,"",u.href);
  }catch(e){}
  var p=S.sayfalar[ilk-1];
  E.liste.href="liste.html"+sorgu(GM?"g=liste":"")+(p&&p.bant?"#/b"+p.bant+(turSayfasi(p)?"/t-"+encodeURIComponent(p.bolum):""):"");
  if(E.cekmece.open)dizinIsaretle();
}

/* ---------- iç bağlantılar, galeriler ---------- */
function hedefSayfa(h){
  var m=/^#(?:s|p-|sayfa-?)(\d+)$/.exec(h);
  if(m)return{no:+m[1]};
  var b=/^#bant-?(\d)$/.exec(h);
  if(b){var x=S.bantlar.filter(function(y){return y.no===+b[1]})[0];if(x)return{no:x.sayfa}}
  var t=/^#t-([a-z0-9-]+)$/.exec(h);
  if(t){var y=S.dizin.filter(function(z){return z.no===t[1]})[0];if(y)return{no:y.sayfa,vurgu:{kimlik:"t-"+t[1]}}}
  var id=decodeURIComponent(h.slice(1));
  var no=S.aileler[id]||S.aileler[id.replace(/^f-/,"")];
  if(no)return{no:no,vurgu:{aile:id.replace(/^f-/,"")}};
  for(var i=0;i<S.N;i++){if(S.sayfalar[i].el.querySelector('[id="'+id.replace(/"/g,"")+'"]'))return{no:i+1,vurgu:{kimlik:id}}}
  return null;
}
function sahneTik(e){
  if(e.defaultPrevented||e.button>0)return;
  if(S.surukledi){e.preventDefault();e.stopPropagation();S.surukledi=false;return}
  var f=e.target.closest(".foto[data-galeri]")||e.target.closest(".kk img.ph");
  if(f&&W.AlacamGaleri){
    var o=W.AlacamGaleri.ogeden(f);
    if(o.gorseller.length){e.preventDefault();onizlemeGizle();W.AlacamGaleri.ac(o);return}
  }
  var a=e.target.closest("a[href]");
  if(!a)return;
  var h=a.getAttribute("href")||"";
  if(h[0]==="#"){
    e.preventDefault();
    var t=hedefSayfa(h);if(t)git(t.no,{vurgu:t.vurgu});
  }
}
function vurgula(v){
  if(!v)return;
  var no=v.sayfa||null,t=null;
  var kaplar=gorunenler().map(function(n){return S.tutucu[n]}).filter(Boolean);
  if(no)kaplar=kaplar.filter(function(k){return+k.getAttribute("data-s")===no}).concat(kaplar);
  kaplar.some(function(k){
    if(v.aile)t=k.querySelector('[data-aile="'+v.aile+'"]')||k.querySelector('[id="f-'+v.aile+'"]')||k.querySelector('[id="'+v.aile+'"]');
    else if(v.kimlik)t=k.querySelector('[id="'+v.kimlik+'"]');
    else if(v.terimler)t=metinBul(k,v.terimler);
    return!!t;
  });
  if(!t)return;
  t.classList.remove("k-isabet");void t.offsetWidth;t.classList.add("k-isabet");
  setTimeout(function(){t.classList.remove("k-isabet")},3000);
}
function metinBul(kap,terimler){
  var w=d.createTreeWalker(kap,NodeFilter.SHOW_TEXT),n,ilk=terimler[0];
  while((n=w.nextNode())){
    var k=" "+katla(n.nodeValue);
    if(k.indexOf(" "+ilk)>=0){
      var el=n.parentElement;
      // satır ya da kart düzeyine çık
      var ust=el.closest("tr, .vc, li, .fh, h3, p")||el;
      return ust;
    }
  }
  return null;
}

/* ---------- arama ---------- */
function metinDizini(){
  if(S.metin)return S.metin;
  S.metin=S.sayfalar.map(function(p){
    var w=d.createTreeWalker(p.el,NodeFilter.SHOW_TEXT),n,parca=[];
    while((n=w.nextNode())){var v=n.nodeValue;if(v&&/\S/.test(v))parca.push(v)}
    var ham=parca.join(" ").replace(/\s+/g," ").trim();
    return{ham:ham,kat:" "+katla(ham)+" "};
  });
  return S.metin;
}
var aramaYuk=null;
function aramaDizini(){
  if(!aramaYuk)aramaYuk=fetch(API+"?p=arama",{credentials:"same-origin"}).then(function(r){
    if(!r.ok)throw new Error("arama "+r.status);return r.json();
  }).then(function(j){
    if(!j||!j.f||!j.r)return null;
    var F=j.f.map(function(f){return{s:f[0],id:f[1],t:f[2],b:f[3],l:f[4],k:" "+katla(f[2]+" "+f[3])+" ",x:" "+katla(f[4]+" "+((j.s[f[0]]||[])[1]||""))+" "}});
    return{f:F,r:j.r.map(function(r,i){
      var c=(r[3]||"").replace(/[^0-9A-Za-z]/g,"");
      return{f:F[r[0]],a:r[1],b:r[2],sku:r[3],bc:r[4],o:i,k:" "+katla([r[1],r[2],r[3],r[4],c].join(" "))+" "};
    }).filter(function(r){return r.f})};
  }).catch(function(){return null});
  return aramaYuk;
}
function kok(w){
  if(w.length<5||/^\d/.test(w))return null;
  var s=w.replace(/(lari|leri|lar|ler|si|su|i|u|a|e)$/,"");
  if(s===w||s.length<3)return null;
  return s.replace(/g$/,"k").replace(/b$/,"p").replace(/d$/,"t");
}
function terimle(q){return katla(q).split(" ").filter(Boolean)}
/* ürün dizininde eşleştirme arama-ek.js'tedir (eş anlam, oz–ml karşılığı, yazım hatası payı); o yüklenmemişse yalın eşleştirme */
function ara(q){
  var t=terimle(q);if(!t.length)return Promise.resolve({urun:[],sayfa:[],terimler:[]});
  var md=metinDizini();
  var sayfa=[];
  md.forEach(function(m,i){
    for(var k=0;k<t.length;k++)if(m.kat.indexOf(" "+t[k])<0)return;
    // en seyrek terimin ilk geçtiği yerden bir parça; bütün terimler işaretlenir
    var en=t[0],az=Infinity;
    t.forEach(function(x){var c=m.kat.split(" "+x).length-1;if(c<az){az=c;en=x}});
    var at=m.kat.indexOf(" "+en);   // kat başında bir boşluk var: at, ham metindeki konumdur
    var bas=Math.max(0,at-40),son=Math.min(m.ham.length,at+90);
    var kat=m.kat.slice(bas+1,son+1),isaret=[];
    t.forEach(function(x){var j=-1;while((j=(" "+kat).indexOf(" "+x,j+1))>=0)isaret.push([j,j+x.length])});
    isaret.sort(function(a,b){return a[0]-b[0]});
    var h="",o=0,ham=m.ham.slice(bas,son);
    isaret.forEach(function(r){if(r[0]<o)return;h+=esc(ham.slice(o,r[0]))+"<mark>"+esc(ham.slice(r[0],r[1]))+"</mark>";o=r[1]});
    h+=esc(ham.slice(o));
    var cr=S.sayfalar[i].el.querySelector(".crumb");
    sayfa.push({no:i+1,baslik:cr?cr.textContent.replace(/\s*›\s*/g," › ").trim():"",parca:(bas>0?"…":"")+h+(son<m.ham.length?"…":"")});
  });
  return aramaDizini().then(function(ix){
    var urun=[],notu="";
    function sayfasi(r){return S.aileler[r.f.id]||S.aileler["f-"+r.f.id]}
    if(ix&&W.AlacamArama){
      // yazım düzeltmesi yalnız hiçbir şey bulunamadığında (sayfa metninde de yoksa) denenir
      var s=W.AlacamArama.ara(ix,q,katla,kok,{yazim:!sayfa.length,kabul:sayfasi});
      urun=s.urun.map(function(x){return{r:x.r,no:sayfasi(x.r),p:x.p}});notu=s.not;
    }else if(ix){
      var tw=t.map(function(x){return" "+x}),ts=t.map(function(x){var k=kok(x);return k?" "+k:null});
      var sk=function(txt,i){return txt.indexOf(tw[i])>=0||(ts[i]!==null&&txt.indexOf(ts[i])>=0)};
      ix.r.forEach(function(r){
        var no=sayfasi(r);if(!no)return;
        var p=0;
        for(var i=0;i<t.length;i++){if(sk(r.k,i))p+=3;else if(sk(r.f.k,i))p+=2;else if(sk(r.f.x,i))p+=1;else return}
        urun.push({r:r,no:no,p:p});
      });
      urun.sort(function(a,b){return b.p-a.p||a.r.o-b.r.o});
    }
    return{urun:urun,sayfa:sayfa,terimler:t,not:notu};
  });
}
var SINIR=30,sonuclar=[],secili=-1,sonSorgu="",tumu=false;
function sonucCiz(q,s){
  sonuclar=[];secili=-1;
  var h="",say=0,toplam=s.urun.length+s.sayfa.length;
  var sinir=tumu?Infinity:SINIR;
  function oge(lab,alt,no,veri){
    var n=sonuclar.length;sonuclar.push(veri);
    return'<button type="button" class="k-so" role="option" id="k-so-'+n+'" data-i="'+n+'"><b>'+lab+'</b><i>'+no+'</i>'+(alt?'<small>'+alt+'</small>':"")+'</button>';
  }
  if(s.urun.length){
    h+='<div class="k-sonuc-h" role="presentation"><span>Ürünler</span><span>'+s.urun.length+'</span></div>';
    s.urun.forEach(function(x){
      if(say>=sinir)return;say++;
      var r=x.r,lab=esc(r.a||r.f.t),alt=[r.a?r.f.t:"",r.b,r.sku].filter(Boolean).map(esc).join(" · ");
      h+=oge(lab,alt,x.no,{no:x.no,vurgu:{aile:r.f.id,sayfa:x.no}});
    });
  }
  if(s.sayfa.length&&say<sinir){
    h+='<div class="k-sonuc-h" role="presentation"><span>Sayfalarda geçen</span><span>'+s.sayfa.length+'</span></div>';
    s.sayfa.forEach(function(x){
      if(say>=sinir)return;say++;
      var p=S.sayfalar[x.no-1];
      h+=oge(esc(x.baslik||bolumAdi(p)||"Sayfa "+x.no),x.parca,x.no,{no:x.no,vurgu:{terimler:s.terimler,sayfa:x.no}});
    });
  }
  if(s.not&&s.urun.length)h='<p class="k-sonuc-not">'+esc(s.not)+'</p>'+h;
  if(!toplam)h='<p class="k-sonuc-not">Sonuç yok. Ürün adı, marka, stok kodu ya da barkod deneyin.</p>';
  else if(toplam>say)h+='<button type="button" class="k-hepsi" id="k-hepsi">Tümünü göster ('+toplam+' sonuç)</button>';
  E.sonuc.innerHTML=h;E.sonuc.hidden=false;E.q.setAttribute("aria-expanded","true");E.q.removeAttribute("aria-activedescendant");
  sonucKonum();
}
/* sonuç paneli arama kutusunun altında başlar (sağa taşarsa çubuğun içine çekilir); dar ekranda tam genişliktir (kitap.css) */
function sonucKonum(){
  if(E.sonuc.hidden)return;
  var kutu=E.q.parentNode,sol="";
  if(W.innerWidth>640&&kutu)sol=Math.max(0,Math.min(kutu.offsetLeft,E.ust.clientWidth-E.sonuc.offsetWidth))+"px";
  E.sonuc.style.left=sol;
}
function aramaYap(q){
  sonSorgu=q;
  if(!katla(q).trim()){aramaKapat();return Promise.resolve()}
  return ara(q).then(function(s){if(sonSorgu===q)sonucCiz(q,s)});
}
function aramaKapat(){E.sonuc.hidden=true;E.q.setAttribute("aria-expanded","false");E.q.removeAttribute("aria-activedescendant");secili=-1}
function sonucSec(i){
  var v=sonuclar[i];if(!v)return;
  aramaKapat();
  if(W.innerWidth<640){E.ust.classList.remove("ara-acik")}
  git(v.no,{vurgu:v.vurgu});
  if(S.yayilar.length&&S.sayfaYayi[v.no-1]===S.cur)vurgula(v.vurgu);
}
function aramaKur(){
  var tm;
  E.q.addEventListener("focus",function(){aramaDizini();if(E.q.value)aramaYap(E.q.value)});
  E.q.addEventListener("input",function(){
    tumu=false;E.araSil.hidden=!E.q.value;clearTimeout(tm);
    var v=E.q.value;tm=setTimeout(function(){aramaYap(v)},120);
  });
  E.q.addEventListener("keydown",function(e){
    if(e.key==="ArrowDown"||e.key==="ArrowUp"){
      e.preventDefault();if(!sonuclar.length)return;
      var o=E.sonuc.querySelector(".k-so.on");if(o)o.classList.remove("on");
      secili=(secili+(e.key==="ArrowDown"?1:-1)+sonuclar.length)%sonuclar.length;
      var el=$("k-so-"+secili);el.classList.add("on");E.q.setAttribute("aria-activedescendant",el.id);el.scrollIntoView({block:"nearest"});
    }else if(e.key==="Enter"){e.preventDefault();sonucSec(secili<0?0:secili)}
    else if(e.key==="Escape"){e.preventDefault();if(!E.sonuc.hidden)aramaKapat();else{E.q.value="";E.araSil.hidden=true;E.q.blur();E.ust.classList.remove("ara-acik")}}
  });
  E.sonuc.addEventListener("click",function(e){
    if(e.target.closest("#k-hepsi")){tumu=true;aramaYap(E.q.value);return}
    var b=e.target.closest(".k-so");if(b)sonucSec(+b.getAttribute("data-i"));
  });
  E.araSil.addEventListener("click",function(){E.q.value="";E.araSil.hidden=true;aramaKapat();E.q.focus()});
  E.araSil.addEventListener("keydown",function(e){if(e.key==="Escape"&&!E.sonuc.hidden){e.preventDefault();aramaKapat()}});   // odak düğmede kalır (kutuya dönerse arama yeniden açılır)
  W.addEventListener("resize",sonucKonum);
  $("k-ara-ac").addEventListener("click",function(){E.ust.classList.add("ara-acik");E.q.focus()});
  $("k-ara-kapa").addEventListener("click",function(){E.ust.classList.remove("ara-acik");aramaKapat()});
  d.addEventListener("pointerdown",function(e){if(!E.sonuc.hidden&&!e.target.closest(".k-sonuc, .k-ara"))aramaKapat()});
}

/* ---------- içindekiler çekmecesi ---------- */
function goreli(z){
  if(z==null||z==="")return"";
  var t=typeof z==="number"?(z<1e12?z*1000:z):Date.parse(z);
  if(!isFinite(t))return"";
  var fark=(t-Date.now())/1000,a=Math.abs(fark);
  var rtf=W.Intl&&Intl.RelativeTimeFormat?new Intl.RelativeTimeFormat("tr",{numeric:"auto"}):null;
  if(!rtf)return new Date(t).toLocaleString("tr-TR");
  if(a<45)return"az önce";
  if(a<3600)return rtf.format(Math.round(fark/60),"minute");
  if(a<86400)return rtf.format(Math.round(fark/3600),"hour");
  if(a<86400*30)return rtf.format(Math.round(fark/86400),"day");
  return new Date(t).toLocaleDateString("tr-TR",{day:"numeric",month:"long",year:"numeric"});
}
function dizinCiz(){
  var h="";
  function ozel(bolum,ad){
    var p=S.sayfalar.filter(function(x){return x.bolum===bolum})[0];
    if(p)h+='<li class="k-dz-d"><a href="#s'+p.no+'" data-s="'+p.no+'"><span>'+esc(ad)+'</span><i>'+p.no+'</i></a></li>';
  }
  ozel("_kapak","Kapak");ozel("_icindekiler","İçindekiler");ozel("_nasil","Bu katalog nasıl okunur");
  S.bantlar.forEach(function(b,k){
    var gr="";
    b.turler.forEach(function(t){
      var y="";
      if(t.gruplar.length>1)t.gruplar.forEach(function(g){if(g&&g.sayfa)y+='<li><a href="#s'+g.sayfa+'" data-s="'+g.sayfa+'"><span>'+esc(g.ad)+'</span><i>'+g.sayfa+'</i></a></li>'});
      gr+='<li><a href="#s'+t.sayfa+'" data-s="'+t.sayfa+'" data-tur="'+esc(t.no)+'"><span>'+esc(t.ad)+(t.gruplar.length===1?' <small>'+esc(t.gruplar[0].ad)+'</small>':"")+'</span><i>'+t.sayfa+'</i></a>'+(y?'<ol>'+y+'</ol>':"")+'</li>';
    });
    var etk=b.no===8?"–":b.etiket,ad=b.no===8?"Türü girilmemiş ürünler":(b.turler.length+" ürün türü");
    h+='<li style="--r:'+esc(b.renk)+'" data-bant="'+b.no+'"><div class="k-dz-s"><a href="#s'+b.sayfa+'" data-s="'+b.sayfa+'"><b>'+esc(etk)+'</b><span>'+esc(ad)+'</span><i>'+b.sayfa+(b.son>b.sayfa?"–"+b.son:"")+'</i></a>'+
      (gr?'<button type="button" class="k-dz-ac" aria-expanded="false" aria-controls="k-dz-g'+k+'" aria-label="'+esc(b.etiket)+' türleri">+</button>':"")+
      '</div>'+(gr?'<ol class="k-dz-g" id="k-dz-g'+k+'" hidden>'+gr+'</ol>':"")+'</li>';
  });
  ozel("_markalar","Marka dizini");
  ozel("_siparis","Nasıl sipariş verilir · iletişim");
  E.dz.innerHTML=h;
  iletisimCiz();
  tazelikYaz();
}
function tazelikYaz(){
  var g=goreli(S.zaman);
  $("k-guncel").textContent=g?"Güncellendi: "+g:"";
  var yedek=S.kaynak==="yedek";
  $("k-yedek").hidden=!yedek;$("k-yedek-alt").hidden=!yedek;
}
/* iletişim (yanıttaki iletisim, kaynağı veri/kaynak/iletisim.json): çekmecenin altında */
function iletisimCiz(){
  var c=S.iletisim,k=$("k-iletisim");if(!k||!c)return;
  function satir(a,b){return'<div><dt>'+esc(a)+'</dt><dd>'+b+'</dd></div>'}
  var h=satir("Adres",esc(c.adres)+"<br>"+esc(c.ilce_il))+
    satir("Telefon · WhatsApp",'<a href="'+esc(c.tel)+'">'+esc(c.telefon)+'</a> · <a href="'+esc(c.wa)+'" target="_blank" rel="noopener">WhatsApp\'tan yaz</a>')+
    satir("E-posta",'<a href="'+esc(c.mailto)+'">'+esc(c.eposta)+'</a>')+
    satir("Web",'<a href="'+esc(c.web_url)+'/?utm_source=katalog&amp;utm_medium=kitap" target="_blank" rel="noopener">'+esc(c.web)+'</a>')+
    satir("Çalışma saatleri",esc(c.saatler).replace(/ · /g,"<br>"))+
    satir("Instagram",'<a href="'+esc(c.ig)+'" target="_blank" rel="noopener">'+esc(c.instagram)+'</a>');
  k.innerHTML='<h3>İletişim</h3><dl>'+h+'</dl>';
}
function dizinAc(b,ac){
  var btn=b.querySelector(".k-dz-ac"),ol=b.querySelector(".k-dz-g");if(!btn||!ol)return;
  ac=ac==null?ol.hidden:ac;ol.hidden=!ac;btn.setAttribute("aria-expanded",String(ac));btn.textContent=ac?"–":"+";
}
function dizinIsaretle(){
  var p=S.sayfalar[(gorunenler()[0]||1)-1];
  [].forEach.call(E.dz.querySelectorAll("li[data-bant]"),function(li){
    var simdi=!!(p&&p.bant&&+li.getAttribute("data-bant")===p.bant);li.classList.toggle("simdi",simdi);
  });
  [].forEach.call(E.dz.querySelectorAll("a[data-tur]"),function(a){a.classList.toggle("simdi",!!(p&&a.getAttribute("data-tur")===p.bolum))});
}
function cekmeceAc(){
  if(!E.cekmece.open){try{E.cekmece.showModal()}catch(e){E.cekmece.setAttribute("open","")}}
  dizinIsaretle();
  var s=E.dz.querySelector("li.simdi");
  if(s){dizinAc(s,true);s.scrollIntoView({block:"nearest"})}
  var odak=(s&&(s.querySelector("a.simdi")||s.querySelector("a")))||E.dz.querySelector("a");if(odak)odak.focus({preventScroll:!!s});
}
function cekmeceKur(){
  $("k-icindekiler").addEventListener("click",cekmeceAc);
  $("k-ck-kapa").addEventListener("click",function(){E.cekmece.close()});
  E.cekmece.addEventListener("click",function(e){
    if(e.target===E.cekmece){E.cekmece.close();return}   // arka plana tık
    var b=e.target.closest(".k-dz-ac");if(b){dizinAc(b.closest("li"));return}
    var a=e.target.closest("a[data-s]");
    if(a){e.preventDefault();E.cekmece.close();git(+a.getAttribute("data-s"))}
  });
}

/* ---------- kaydırıcı ---------- */
function seritCiz(){
  var h="",i=0,N=S.N;
  while(i<N){
    var p=S.sayfalar[i],j=i;
    while(j+1<N&&(S.sayfalar[j+1].bant||0)===(p.bant||0))j++;
    var r=p.bant?bantRenk(p.bant):"#111111";
    h+='<b style="width:'+((j-i+1)/N*100)+'%;background:'+esc(r)+'"></b>';
    i=j+1;
  }
  E.seritRenk.innerHTML=h+'<span class="k-serit-ileri" id="k-serit-ileri"></span>';
  E.ileriBolum=$("k-serit-ileri");
  E.kaydir.max=String(N);E.kaydir.min="1";
}
function kaydiriciKur(){
  var serit=$("k-serit");
  function sayfaX(x){var r=serit.getBoundingClientRect();return Math.max(1,Math.min(S.N,Math.ceil((x-r.left)/r.width*S.N)||1))}
  function ipucu(no,x){
    var p=S.sayfalar[no-1];if(!p)return;
    var r=serit.getBoundingClientRect(),alt=$("k-alt").getBoundingClientRect();
    E.ipucu.innerHTML=(p.bant?'<u style="background:'+esc(bantRenk(p.bant))+'"></u>':"")+"Sayfa "+no+'<i>'+esc(bolumAdi(p))+'</i>';
    E.ipucu.hidden=false;
    var w=E.ipucu.offsetWidth,lx=x-alt.left;
    lx=Math.max(w/2+4,Math.min(alt.width-w/2-4,lx));
    E.ipucu.style.left=lx+"px";
  }
  serit.addEventListener("pointermove",function(e){if(e.pointerType==="mouse"||e.buttons)ipucu(sayfaX(e.clientX),e.clientX)});
  serit.addEventListener("pointerleave",function(){E.ipucu.hidden=true});
  E.kaydir.addEventListener("input",function(){
    var no=+E.kaydir.value,r=serit.getBoundingClientRect();
    ipucu(no,r.left+(no-.5)/S.N*r.width);
  });
  E.kaydir.addEventListener("change",function(){E.ipucu.hidden=true;git(+E.kaydir.value)});
  E.kaydir.addEventListener("blur",function(){E.ipucu.hidden=true});
}

/* ---------- yakınlaştırma ---------- */
var ZOOM=[1,1.5,2,2.5,3,4],ZMAX=4,OKUMA_PX=11.5;
/* Çift dokunuşun yakınlaştırma düzeyi: tablo yazısı ekranda en az OKUMA_PX olana kadar (en az 2 kat, en çok ZMAX).
   Yazının boyu sayfadan ölçülür; geniş ekranda 2 kat yeter, telefonda sayfa küçük göründüğü için daha çok yakınlaşır. */
function ciftDuzey(){
  var px=0;
  try{var td=E.kitap.querySelector(".k-sayfa table.lt tbody td");if(td)px=parseFloat(W.getComputedStyle(td).fontSize)||0}catch(e){}
  if(!px)px=9.5;
  var gerek=OKUMA_PX/(px*(S.olcekTemel||1));
  for(var i=0;i<ZOOM.length;i++)if(ZOOM[i]>=2&&ZOOM[i]>=gerek-.01)return ZOOM[i];
  return ZMAX;
}
function zoomAyarla(z,merkez){
  z=Math.max(1,Math.min(ZMAX,z));
  if(z===S.zoom)return;
  var k=E.sahneKap,eskiW=E.tuval.offsetWidth,eskiH=E.tuval.offsetHeight;
  var mx=merkez?merkez.x:k.clientWidth/2,my=merkez?merkez.y:k.clientHeight/2;
  var fx=(k.scrollLeft+mx)/eskiW,fy=(k.scrollTop+my)/eskiH;
  S.zoom=z;olc();
  k.scrollLeft=fx*E.tuval.offsetWidth-mx;k.scrollTop=fy*E.tuval.offsetHeight-my;
  E.zoomOran.textContent="%"+Math.round(z*100);
  $("k-uzak").disabled=z<=1;$("k-yakin").disabled=z>=ZMAX;
  onizlemeGizle();
}
function zoomAdim(yon,merkez){
  var i=0;while(i<ZOOM.length-1&&ZOOM[i]<S.zoom-.01)i++;
  var z=yon>0?(ZOOM[ZOOM.indexOf(S.zoom)+1]||ZOOM[Math.min(ZOOM.length-1,i+(ZOOM[i]>S.zoom?0:1))]):(ZOOM[ZOOM.indexOf(S.zoom)-1]||ZOOM[Math.max(0,i-1)]);
  zoomAyarla(z||S.zoom,merkez);
}

/* ---------- tam ekran ---------- */
function tamEkranVar(){return!!(d.fullscreenEnabled||d.webkitFullscreenEnabled)}
function tamEkranda(){return!!(d.fullscreenElement||d.webkitFullscreenElement)}
function tamEkran(){
  if(tamEkranda()){(d.exitFullscreen||d.webkitExitFullscreen).call(d);return}
  if(tamEkranVar()){var r=(de.requestFullscreen||de.webkitRequestFullscreen).call(de);if(r&&r.catch)r.catch(function(){});return}
  // iframe allowfullscreen olmadan gömülmüşse: kitabı yeni sekmede aç
  var u=new URL(location.href);u.searchParams.delete("gomulu");W.open(u.href,"_blank","noopener");
}

/* ---------- etkileşim: tuşlar, tekerlek, kaydırma ---------- */
function yazimAlani(t){return t&&(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))}
function tuslar(e){
  if(!S.hazir||e.defaultPrevented)return;
  if(W.AlacamGaleri&&W.AlacamGaleri.acik())return;
  if(E.cekmece.open)return;
  if(d.documentElement.classList.contains("sp-modal"))return;   // sipariş kartı ya da paneli açık (site/sepet.js)
  if(yazimAlani(e.target))return;
  if(e.altKey||e.metaKey||e.ctrlKey)return;
  var k=e.key;
  if(k==="ArrowRight"||k==="PageDown"){e.preventDefault();ileri()}
  else if(k==="ArrowLeft"||k==="PageUp"){e.preventDefault();geri()}
  else if(k==="Home"){e.preventDefault();cevir(0)}
  else if(k==="End"){e.preventDefault();cevir(S.yayilar.length-1)}
  else if(k==="+"||k==="="){e.preventDefault();zoomAdim(1)}
  else if(k==="-"||k==="_"){e.preventDefault();zoomAdim(-1)}
  else if(k==="0"){e.preventDefault();zoomAyarla(1)}
  else if(k==="Escape"&&S.zoom>1){zoomAyarla(1)}
}
var teker={top:0,son:0,kilit:0,cevir:0};
function tekerlek(e){
  if(!S.hazir)return;
  var simdi=performance.now();
  if(e.ctrlKey){   // kıstırma / ctrl+tekerlek: yakınlaştırma
    e.preventDefault();
    if(simdi<teker.kilit)return;
    var r=E.sahneKap.getBoundingClientRect();
    zoomAdim(e.deltaY<0?1:-1,{x:e.clientX-r.left,y:e.clientY-r.top});teker.kilit=simdi+220;return;
  }
  if(S.zoom>1)return;   // yakınken doğal kaydırma
  var dx=e.deltaX,dy=e.deltaY;
  if(e.shiftKey&&!dx){dx=dy;dy=0}
  var yatay=Math.abs(dx)>Math.abs(dy);
  if(!yatay&&GM)return;   // gömülüyken dikey tekerlek üst sayfayı kaydırsın
  e.preventDefault();
  if(simdi<teker.kilit&&simdi-teker.cevir<1200){teker.kilit=simdi+180;return}
  if(simdi-teker.son>250)teker.top=0;
  teker.son=simdi;
  var dm=e.deltaMode===1?40:(e.deltaMode===2?800:1);
  teker.top+=(yatay?dx:dy)*dm;
  if(Math.abs(teker.top)>=40){
    if(teker.top>0)ileri();else geri();
    teker.top=0;teker.cevir=simdi;teker.kilit=simdi+SURE+120;
  }
}
function isaretci(){
  var k=E.sahneKap,bas=null;
  k.addEventListener("pointerdown",function(e){
    S.surukledi=false;
    if(e.button>0)return;
    if(S.zoom>1&&e.pointerType==="mouse"){
      if(e.target.closest("a[href], .foto, input, button"))return;
      bas={x:e.clientX,y:e.clientY,sl:k.scrollLeft,st:k.scrollTop,tur:"kaydir",id:e.pointerId};
      return;
    }
    if(e.pointerType==="mouse")return;   // farede metin seçimi serbest
    bas={x:e.clientX,y:e.clientY,t:Date.now(),tur:S.zoom>1?"dokun":"cek",id:e.pointerId};
  });
  k.addEventListener("pointermove",function(e){
    if(!bas||bas.tur!=="kaydir"||e.pointerId!==bas.id)return;
    var dx=e.clientX-bas.x,dy=e.clientY-bas.y;
    if(!S.surukledi&&Math.hypot(dx,dy)<4)return;
    if(!S.surukledi){S.surukledi=true;k.classList.add("surukle");try{k.setPointerCapture(e.pointerId)}catch(x){}}
    k.scrollLeft=bas.sl-dx;k.scrollTop=bas.st-dy;
    W.getSelection&&W.getSelection().removeAllRanges();
  });
  function bit(e){
    if(!bas||e.pointerId!==bas.id)return;
    var b=bas;bas=null;k.classList.remove("surukle");
    if(e.type==="pointerup"&&e.pointerType!=="mouse"&&Math.hypot(e.clientX-b.x,e.clientY-b.y)<12&&!e.target.closest("a[href], .foto, button, input")){
      var t=Date.now();
      if(t-S.sonDokunus<330){
        S.sonDokunus=0;var r=k.getBoundingClientRect();
        zoomAyarla(S.zoom>1?1:ciftDuzey(),{x:e.clientX-r.left,y:e.clientY-r.top});return;
      }
      S.sonDokunus=t;
    }
    if(b.tur==="cek"&&e.type==="pointerup"){
      var dx=e.clientX-b.x,dy=e.clientY-b.y;
      if(Math.abs(dx)>45&&Math.abs(dx)>Math.abs(dy)*1.3&&Date.now()-b.t<900){S.surukledi=true;if(dx<0)ileri();else geri();setTimeout(function(){S.surukledi=false},350)}
    }
    if(b.tur==="kaydir"&&S.surukledi)setTimeout(function(){S.surukledi=false},0);
  }
  k.addEventListener("pointerup",bit);
  k.addEventListener("pointercancel",bit);
  // ürün satırına çift dokunuş: ilk dokunuş sipariş kartını açar, ikincisini site/sepet.js bu olayla bildirir
  d.addEventListener("alacam-cift-dokunus",function(e){
    if(!e.detail||S.anim)return;
    var r=k.getBoundingClientRect();S.sonDokunus=0;
    zoomAyarla(S.zoom>1?1:ciftDuzey(),{x:e.detail.x-r.left,y:e.detail.y-r.top});
  });
  k.addEventListener("click",sahneTik,true);
  k.addEventListener("dragstart",function(e){if(e.target.tagName==="IMG")e.preventDefault()});
  k.addEventListener("wheel",tekerlek,{passive:false});
}

/* ---------- ürün fotoğrafı üzerine gelince önizleme (yalnız fare) ---------- */
var onz={t:null,el:null};
function onizlemeGizle(){clearTimeout(onz.t);onz.el=null;if(E.onz){E.onz.classList.remove("acik")}}
function onizlemeKonum(x,y){
  var w=280,h=E.onz.offsetHeight||300,vw=W.innerWidth,vh=W.innerHeight;
  var lx=x+22;if(lx+w>vw-8)lx=x-w-22;
  var ust=E.ust.getBoundingClientRect().bottom+8;
  var ly=Math.max(ust,Math.min(vh-h-8,y-h/2));
  E.onz.style.transform="translate("+Math.round(lx)+"px,"+Math.round(ly)+"px)";
}
function onizleme(){
  E.onz=$("k-onizleme");
  var img=E.onz.querySelector("img"),p=E.onz.querySelector("p");
  E.sahneKap.addEventListener("mouseover",function(e){
    if(!fareli.matches||S.anim||S.zoom>1)return;
    var f=e.target.closest(".foto[data-galeri], .kk img.ph");
    if(!f||f===onz.el)return;
    if(f.closest(".dek")&&!f.hasAttribute("data-galeri"))return;
    onizlemeGizle();onz.el=f;
    var x=e.clientX,y=e.clientY;
    onz.t=setTimeout(function(){
      if(onz.el!==f||!W.AlacamGaleri)return;
      var o=W.AlacamGaleri.ogeden(f);if(!o.gorseller.length)return;
      img.src=W.AlacamGaleri.boyut(o.gorseller[o.baslangic]||o.gorseller[0],640);
      p.innerHTML=esc(o.baslik||"Ürün görseli")+'<small>'+(o.gorseller.length>1?o.gorseller.length+" görsel · ":"")+"Tıklayın: galeri</small>";
      onizlemeKonum(x,y);E.onz.classList.add("acik");
    },260);
  });
  E.sahneKap.addEventListener("mousemove",function(e){if(onz.el){if(E.onz.classList.contains("acik"))onizlemeKonum(e.clientX,e.clientY)}});
  E.sahneKap.addEventListener("mouseout",function(e){
    if(!onz.el)return;
    if(e.relatedTarget&&onz.el.contains(e.relatedTarget))return;
    onizlemeGizle();
  });
}

/* ---------- PDF düğmesi ----------
   varsayılan tasarım: doğrudan hazır dosya (/katalog.pdf, indirilir); gömülü kipte yeni sekmede (iframe indirmeyi engellemesin).
   ?tema= / ?kapak= / ?renk= verilmişse o tasarımın baskı sayfası (index.html?yazdir=1&…, tarayıcıda yazdır / PDF kaydet). */
function pdfKur(){
  var a=$("k-pdf");if(!a)return;
  if(tpar().length){
    var u=new URL("index.html",location.href);u.searchParams.set("yazdir","1");if(TEMA)u.searchParams.set("tema",TEMA);if(KAPAK)u.searchParams.set("kapak",KAPAK);if(RENK)u.searchParams.set("renk",RENK);
    a.href=u.pathname+u.search;a.removeAttribute("download");a.target="_blank";a.rel="noopener";
    return;
  }
  a.href=PDF_DOSYA;a.setAttribute("download",PDF_AD);
  if(GM){a.target="_blank";a.rel="noopener"}else{a.removeAttribute("target");a.removeAttribute("rel")}
}

/* ---------- gömülü kip: tercih edilen yükseklik ---------- */
var sonGenislik=0;
function yukseklikBildir(){
  if(!GM||W.parent===W)return;
  var w=de.clientWidth;if(!w||w===sonGenislik)return;sonGenislik=w;
  var ust=E.ust.offsetHeight,alt=$("k-alt").offsetHeight;
  var ikili=PW>PH?w>=900:w>=600,dar=w<640;
  var padX=dar?6:(ikili?72:64),padY=dar?10:14;
  var s=(w-2*padX)/((ikili?2:1)*PW);
  var h=Math.round(ust+alt+PH*s+2*padY+2);
  try{W.parent.postMessage({alacamKatalog:{yukseklik:h}},"*")}catch(e){}
}

/* ---------- yükleme ---------- */
function durumGoster(tur,mesaj){
  var k=$("k-durum");
  if(tur==="yok"){k.hidden=true;return}
  k.hidden=false;
  if(tur==="hata"){
    k.innerHTML='<div class="k-hata" role="alert"><h2>Katalog şu an yüklenemedi</h2><p>Bağlantınızı kontrol edip yeniden deneyin. Sorun sürerse ürünlerin tamamı mağazamızda da yer alıyor.</p>'+
      '<button type="button" class="k-btn k-btn--koyu" id="k-tekrar">Tekrar dene</button>'+
      ' <a class="k-btn" href="https://alacamdagitim.com/?utm_source=katalog&amp;utm_medium=kitap" target="_blank" rel="noopener">Mağazaya git '+IKON_OK+'</a>'+
      '<small>'+esc(mesaj||"")+'</small></div>';
    $("k-tekrar").addEventListener("click",function(){
      k.innerHTML='<div class="k-iskelet" aria-hidden="true"><div><i></i><i></i><i></i><i class="k-blok"></i><i></i><i></i></div><div><i></i><i></i><i></i><i></i><i class="k-blok"></i><i></i></div></div><p role="status">Katalog yükleniyor…</p>';
      yukle();
    });
    $("k-tekrar").focus();
  }
}
function istek(url,ctl,taze,erken){   // erken: sayfa başında başlatılmış aynı isteğin yanıt sözü (yoksa istek burada yapılır)
  return(erken||fetch(url,{credentials:"same-origin",cache:taze?"no-store":"default",signal:ctl?ctl.signal:undefined,headers:{"Accept":"application/json, text/html;q=0.9"}})).then(function(r){
    if(!r.ok)throw new Error("Sunucu yanıtı: "+r.status);
    var t=(r.headers.get("content-type")||"").toLowerCase(),kb=r.headers.get("x-katalog-kaynak")||"";
    return r.text().then(function(m){
      var v=m;
      if(t.indexOf("json")>=0||/^\s*[{[]/.test(m)){try{v=JSON.parse(m)}catch(e){if(t.indexOf("json")>=0)throw new Error("Yanıt okunamadı")}}
      if(kb&&v&&typeof v==="object"&&!v.kaynak&&!(v.meta&&v.meta.kaynak))v.kaynak=kb;
      return v;
    });
  });
}
/* Kitap isteği sayfanın başında (canli/sablon_kitap.html) başlar: betikler inerken kitap da iner. O yanıt bir kez, yalnız aynı
   adres için kullanılır; düşerse istek olağan yoldan bir kez yinelenir. Yenileme (taze) ve tema denemeleri hep kendi isteğini yapar. */
function getir(taze){
  var url=API+"?p=kitap"+tq(),on=W.__kitapOn;W.__kitapOn=null;
  var erken=!taze&&on&&on.url===url&&on.p?on:null;
  var ctl=(erken&&erken.ctl)||(W.AbortController?new AbortController():null);
  var zm=setTimeout(function(){if(ctl)ctl.abort()},45000);
  var ilk=istek(url,ctl,taze,erken&&erken.p);
  if(erken)ilk=ilk.catch(function(e){if(e&&e.name==="AbortError")throw e;return istek(url,ctl,taze)});
  return ilk.then(function(v){
    // büyük kitap parçalı gelirse (parca_sayisi > 1) kalan parçaları sırayla ekle
    var K=v&&typeof v==="object"?parseInt(v.parca_sayisi,10):0;
    if(!(K>1)||typeof v.html!=="string")return v;
    var ps=[];for(var k=2;k<=K;k++)ps.push(istek(API+"?p=kitap&parca="+k+tq(),ctl,taze));
    return Promise.all(ps).then(function(r){r.forEach(function(x){v.html+=(x&&typeof x==="object"?x.html:x)||""});return v});
  }).then(function(v){clearTimeout(zm);return v},function(e){clearTimeout(zm);throw e});
}
function uygula(c){   // çözümlenmiş kitap yanıtını duruma yaz (ilk yükleme ve kendini yenileme aynı yoldan)
  S.sayfalar=c.sayfalar;S.N=c.sayfalar.length;S.dizin=c.dizin;S.bantlar=c.bantlar;S.aileler=c.aileler;S.kaynak=c.kaynak;S.zaman=c.zaman;S.metin=null;
  S.iletisim=c.iletisim;S.tema=c.tema;S.ozel=c.ozel;S.meta=c.meta;if(c.tema)de.setAttribute("data-tema",c.tema);
  sayfaBoyu(c.boyut);
  var st=$("k-sayfa-css")||d.head.appendChild(Object.assign(d.createElement("style"),{id:"k-sayfa-css"}));
  st.textContent=kapsamla(c.css,".kk");
  bolumleriTamamla();
}
/* ---------- iki aşamalı açılış ----------
   Yavaş bağlantıda kitabın tamamını beklemek kapağı geciktirir. Sayfa başındaki betik (canli/sablon_kitap.html) kitabın yanında
   küçük bir ilk parça da ister (?on=N: bütün dizin ve stil, yalnız ilk N sayfanın HTML'i). İlk parça önce gelirse kitap onunla
   kurulur: kalan sayfalar "yükleniyor" yer tutucusudur, sayfa sayısı, şerit ve içindekiler tamdır. Kitabın tamamı inince yer
   tutucular gerçek sayfalarla değişir; okurun baktığı sayfalar yerinde kalır. Tamamı önce gelirse ilk parça yok sayılır. */
function kismiDoldur(c,N){   // eksik sayfalar: tür ve bant bilgisi dizinden, içerik yer tutucu
  var ilk=c.sayfalar[0].el,dz=c.dizin||[];
  for(var k=c.sayfalar.length+1;k<=N;k++){
    var el=d.createElement(ilk.tagName),b=null;
    el.className="sayfa pg k-yukleniyor";el.setAttribute("data-no",k);
    el.innerHTML='<p>Sayfa yükleniyor…</p>';
    for(var i=0;i<dz.length;i++){var s=parseInt(dz[i].sayfa,10),son=parseInt(dz[i].son,10)||s;if(k>=s&&k<=son){b=dz[i];break}}
    c.sayfalar.push({no:k,el:el,bolum:b?String(b.no==null?"":b.no):"",bant:b?parseInt(b.bant,10)||0:0,renk:(b&&b.renk)||"",bos:true});
  }
}
function kismiBirak(){   // ilk parçayla kurulan kitabı sök (tamamı gelmedi): yükleme ekranına dön
  Object.keys(S.tutucu).forEach(function(n){var t=S.tutucu[n];if(t.parentNode)t.parentNode.removeChild(t)});
  S.tutucu={};S.kismi=0;S.hazir=false;de.classList.add("k-bekliyor");
}
function tamUygula(c){   // ilk parçadan sonra kitabın tamamı geldi
  if(S.anim){setTimeout(function(){tamUygula(c)},120);return}
  var K=S.kismi;S.kismi=0;
  if(!(S.meta&&c.meta&&S.meta.surum&&S.meta.surum===c.meta.surum&&c.sayfalar.length===S.N)){
    tazeBekleyen=c;degistirDene();return;   // arada veri değişmiş: bütün sayfalar yenilenir (okur meşgulse bekler)
  }
  Object.keys(S.tutucu).forEach(function(n){if(+n>K){var t=S.tutucu[n];if(t.parentNode)t.parentNode.removeChild(t);delete S.tutucu[n]}});
  uygula(c);S.arama=null;
  yerlestir();guncelle();
}
function yukle(){
  if(TEST==="iskelet")return;
  var on=W.__kitapOn,ilk=on&&on.ilk,tamam=false;
  if(on)on.ilk=null;
  if(ilk&&!YAZDIR)istek("",null,false,ilk).then(function(v){
    if(tamam||S.hazir)return;
    var N=parseInt(v&&v.sayfa_sayisi,10),c=cozumle(v);
    if(!c.sayfalar.length||!(N>c.sayfalar.length))return;
    var K=c.sayfalar.length;
    kismiDoldur(c,N);uygula(c);S.kismi=K;kitapKur();
  }).catch(function(){});
  getir().then(function(veri){
    var c=cozumle(veri);
    if(!c.sayfalar.length)throw new Error("Yanıtta sayfa bulunamadı");
    tamam=true;
    if(S.kismi){tamUygula(c);tazeleKur();return}
    uygula(c);
    if(YAZDIR)baskiKur();else{kitapKur();tazeleKur()}
  }).catch(function(e){
    tamam=true;
    if(S.kismi)kismiBirak();
    durumGoster("hata",(e&&e.name==="AbortError")?"Zaman aşımı":(e&&e.message)||"");
  });
}
/* ---------- kendini yenileme ----------
   Açık duran katalog mağazanın gerisinde kalmasın. Görüntüleyici arada bir kitabın yalnız başlıklarını sorar (HEAD: veri
   sürümü, kaynağı, eşitleme zamanı); sürüm değiştiyse kitabı indirir ve sayfaları yerinde değiştirir, okur aynı sayfada kalır.
   Açılan kitap eski veriyle kurulmuşsa (acil durum kopyası ya da TAZE_SN'den eski eşitleme: uzun süre kimse girmeyince
   önbellekte kalan kopya) sunucu yenisini o sırada hazırlar: ilk sorular sık (TAZE_ARA), sonrası seyrek (TAZE_UZUN).
   Sekme arka plandayken sorulmaz; okur sayfa çevirir, yakınlaştırır, arar ya da dizine bakarken değiştirme bekler.
   Baskı kipinde (?yazdir=1, PDF) ve test kiplerinde çalışmaz. */
var TAZE_SN=300,TAZE_ARA=[15,45,120],TAZE_UZUN=600,tazeZm=null,tazeN=0,tazeSuruyor=false,tazeBekleyen=null;
function veriEski(){
  if(S.kaynak==="yedek")return true;
  var z=S.zaman,t=typeof z==="number"?(z<1e12?z*1000:z):Date.parse(z||"");
  return isFinite(t)&&Date.now()-t>TAZE_SN*1000;
}
function tazelePlanla(){
  clearTimeout(tazeZm);
  var sn=veriEski()&&tazeN<TAZE_ARA.length?TAZE_ARA[tazeN]:TAZE_UZUN;
  tazeZm=setTimeout(tazele,sn*1000);
}
function tazeleKur(){
  if(YAZDIR||(TEST&&TEST!=="tazele"))return;
  d.addEventListener("visibilitychange",function(){if(!d.hidden&&tazeZm===0)tazele()});
  tazelePlanla();
}
function tazele(zorla){
  if(tazeSuruyor)return;
  if(d.hidden&&!zorla){tazeZm=0;return}   // görünür olunca (visibilitychange) sorulur
  tazeSuruyor=true;
  var bitti=function(){tazeSuruyor=false;tazeN++;tazelePlanla()};
  return fetch(API+"?p=kitap"+tq(),{method:"HEAD",credentials:"same-origin",cache:"no-store"}).then(function(r){
    if(!r.ok)return;
    var sur=r.headers.get("x-katalog-surum")||"",kay=r.headers.get("x-katalog-kaynak")||"",zam=r.headers.get("x-katalog-zaman")||"";
    if(kay==="yedek"&&S.kaynak!=="yedek")return;          // canlı veriden acil durum kopyasına dönülmez
    if(!zorla&&sur&&S.meta&&sur===S.meta.surum){           // ürünler aynı: yalnız kaynak / zaman etiketi
      if(kay)S.kaynak=kay;if(zam)S.zaman=zam;tazelikYaz();return;
    }
    if(!sur&&!zorla)return;
    return getir(true).then(function(v){
      var c=cozumle(v);
      if(!c.sayfalar.length||(c.kaynak==="yedek"&&S.kaynak!=="yedek"))return;
      tazeBekleyen=c;degistirDene();
    });
  }).catch(function(){}).then(bitti);
}
function okurMesgul(){
  return!!S.anim||S.zoom!==1||d.hidden||!E.sahneKap.clientWidth||E.cekmece.open||!E.sonuc.hidden||
    d.activeElement===E.q||d.activeElement===E.no||!!d.querySelector("dialog[open]");
}
function degistirDene(){
  var c=tazeBekleyen;if(!c)return;
  if(okurMesgul()){setTimeout(degistirDene,3000);return}
  tazeBekleyen=null;
  var ilk=gorunenler()[0]||1;
  Object.keys(S.tutucu).forEach(function(n){var t=S.tutucu[n];if(t.parentNode)t.parentNode.removeChild(t)});
  S.tutucu={};S.arama=null;
  uygula(c);
  S.baslangic=Math.min(ilk,S.N);
  E.toplam.textContent=String(S.N);
  S.yayilar=[];
  olc();
  seritCiz();dizinCiz();
  yerlestir();guncelle();
  S.yenilendi=(S.yenilendi||0)+1;
}

function duzenYenile(n){   // kitap kurulana (ya da süren yenileme bitene) kadar bekler; en çok n deneme
  if(!S.hazir||S.kismi||tazeSuruyor){if(n>0)setTimeout(function(){duzenYenile(n-1)},800);return}
  tazele(true);
}
function baslangicSayfasi(){
  var m=/^#(?:s|p-)(\d+)$/.exec(location.hash);
  var n=m?+m[1]:parseInt(qs.get("s")||"",10);
  if(!(n>=1)&&location.hash.length>1){var t=hedefSayfa(location.hash);if(t)n=t.no}
  return n>=1?Math.min(n,S.N):1;
}
function kitapKur(){
  S.baslangic=baslangicSayfasi();
  E.toplam.textContent=String(S.N);
  S.yayilar=[];
  olc();
  S.hazir=true;
  seritCiz();dizinCiz();
  yerlestir();guncelle();
  durumGoster("yok");
  de.classList.remove("k-bekliyor");
  var ilk=S.baslangic;
  if(location.hash&&!/^#(?:s|p-)\d+$/.test(location.hash)){var t=hedefSayfa(location.hash);if(t&&t.vurgu&&S.N)setTimeout(function(){vurgula(t.vurgu)},100)}
  yukseklikBildir();
  testler(ilk);
}

/* ---------- baskı kipi (?yazdir=1) ---------- */
function baskiKur(){
  if(qs.get("otomatik")!=="0")d.title="Yazdır · "+d.title;   // PDF üreticisinde (otomatik=0) başlık PDF'in adı olur
  var cubuk=d.createElement("div");cubuk.className="k-baski-cubuk";
  cubuk.innerHTML='<p><b>PDF olarak indirmek için</b> yazdırma penceresinde hedef olarak “PDF olarak kaydet”i seçin.</p>'+
    '<button type="button" class="k-btn k-btn--koyu" id="k-yazdir">Yazdır / PDF kaydet</button><small id="k-baski-durum" role="status">Sayfalar hazırlanıyor…</small>';
  var kap=d.createElement("div");kap.className="k-baski kk";
  var frag=d.createDocumentFragment();
  for(var i=1;i<=S.N;i++)frag.appendChild(sayfaKopyasi(i,true));
  kap.appendChild(frag);
  d.body.innerHTML="";d.body.appendChild(cubuk);d.body.appendChild(kap);
  $("k-yazdir").addEventListener("click",function(){W.print()});
  var resimler=[].slice.call(kap.querySelectorAll("img"));
  var bekleyen=resimler.map(function(im){
    if(im.complete)return Promise.resolve();
    return new Promise(function(ok){im.addEventListener("load",ok,{once:true});im.addEventListener("error",ok,{once:true})});
  });
  var hazir=Promise.all([d.fonts?d.fonts.ready:Promise.resolve(),qrCiz(kap),Promise.all(bekleyen)]).then(function(){
    // görsel zemini: bütün görsellerin kararı baskıdan önce (zemin.js)
    if(W.AlacamZemin){$("k-baski-durum").textContent="Görseller hazırlanıyor…";return W.AlacamZemin.hepsi(kap)}
  });
  Promise.race([hazir,bekle(40000)]).then(function(){
    $("k-baski-durum").textContent=S.N+" sayfa hazır.";
    de.setAttribute("data-baski-hazir","1");
    if(qs.get("otomatik")!=="0")setTimeout(function(){W.print()},150);
  });
}

/* ---------- test kancaları (?test=…) ---------- */
function testler(){
  if(!TEST)return;
  var t=TEST;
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
      if(g){var r=g.getBoundingClientRect();onz.el=null;g.dispatchEvent(new MouseEvent("mouseover",{bubbles:true,clientX:r.left+r.width/2,clientY:r.top+r.height/2}))}
    }
    else if(t==="yakin")zoomAyarla(2);
    else if(t==="cevirirken"){var oran=parseFloat(qs.get("oran")||".35");SURE=600000;S.zorla=true;if(qs.get("yon")==="geri")geri();else ileri();S.anim&&S.anim.animler.forEach(function(a){a.pause();a.currentTime=(a.effect.getTiming().duration)*oran})}
    else if(t==="etkilesim")etkilesimTesti();
  },parseInt(qs.get("gecikme")||"",10)||(t==="cevirirken"?1500:150));
}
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
  sira(function(){E.q.value="monin";return aramaYap("monin").then(function(){not("arama monin",sonuclar.length>0,{sonuc:sonuclar.length,metin:E.sonuc.textContent.slice(0,80)})})},10);
  sira(function(){var b=$("k-hepsi");if(b)b.click()},400);
  sira(function(){not("tümünü göster",!$("k-hepsi")&&sonuclar.length>SINIR,{sonuc:sonuclar.length})},10);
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

/* ---------- başlat ---------- */
function baslat(){
  E.ust=$("k-ust");E.sahneKap=$("k-sahne");E.tuval=$("k-tuval");E.kitap=$("k-kitap");E.ic=$("k-kitap-ic");E.park=$("k-park");
  E.sol=$("k-sol");E.sag=$("k-sag");E.no=$("k-no");E.toplam=$("k-toplam");E.kaydir=$("k-kaydir");E.seritRenk=$("k-serit-renk");
  E.ileriBolum=$("k-serit-ileri");E.ipucu=$("k-ipucu");E.geriBtn=$("k-geri");E.ileriBtn=$("k-ileri");E.duyuru=$("k-duyuru");
  E.cekmece=$("k-cekmece");E.dz=$("k-dz");E.q=$("k-q");E.sonuc=$("k-sonuc");E.araSil=$("k-ara-sil");E.liste=$("k-liste");E.zoomOran=$("k-zoom-oran");
  E.liste.href="liste.html"+sorgu(GM?"g=liste":"");   // gömülü kipte g=liste: liste açıkça istendi (liste.html kitaba yönlendirmez)
  pdfKur();
  if(!YAZDIR){
    E.geriBtn.addEventListener("click",geri);E.ileriBtn.addEventListener("click",ileri);
    E.no.addEventListener("focus",function(){E.no.select()});
    E.no.addEventListener("keydown",function(e){
      if(e.key==="Enter"){
        // yalnız 1..N arası tam sayı geçerli ("12abc", "3.7", "0" değil); odak kutuda kalır, geçersizse tarayıcının kendi uyarısı çıkar
        e.preventDefault();var v=E.no.value.trim(),n=/^\d+$/.test(v)?parseInt(v,10):0;
        if(n>=1&&n<=S.N){E.no.setCustomValidity("");git(n);E.no.select()}
        else{E.no.setCustomValidity("1 ile "+S.N+" arasında bir sayfa numarası yazın.");try{E.no.reportValidity()}catch(x){}E.no.select()}
      }
      else if(e.key==="Escape"){E.no.blur()}
    });
    E.no.addEventListener("input",function(){E.no.setCustomValidity("")});
    E.no.addEventListener("blur",function(){E.no.setCustomValidity("");guncelle()});
    $("k-yakin").addEventListener("click",function(){zoomAdim(1)});
    $("k-uzak").addEventListener("click",function(){zoomAdim(-1)});
    E.zoomOran.addEventListener("click",function(){zoomAyarla(1)});
    $("k-uzak").disabled=true;
    var tam=$("k-tam");
    if(!tamEkranVar()&&!GM)tam.hidden=true;
    tam.addEventListener("click",tamEkran);
    d.addEventListener("fullscreenchange",function(){var ad=tamEkranda()?"Tam ekrandan çık":"Tam ekran";tam.setAttribute("aria-label",ad);tam.title=ad});
    d.addEventListener("keydown",tuslar);
    isaretci();onizleme();aramaKur();cekmeceKur();kaydiriciKur();
    var rz=0;
    W.addEventListener("resize",function(){cancelAnimationFrame(rz);rz=requestAnimationFrame(function(){
      var b=E.sahneKap.clientWidth+"x"+E.sahneKap.clientHeight;
      if(S.hazir&&b!==S.boyut&&!S.zorla){animBitir();olc();yerlestir();guncelle()}
      yukseklikBildir();
    })});
    W.addEventListener("hashchange",function(){
      if(!S.hazir)return;
      var t=hedefSayfa(location.hash);if(t)git(t.no,{vurgu:t.vurgu});
    });
    W.addEventListener("message",function(e){   // üst sayfa isterse sayfaya git: {alacamKatalog:{sayfa:N}}
      var m=e.data&&e.data.alacamKatalog;if(m&&m.sayfa&&S.hazir)git(m.sayfa);
    });
    // firma girişi (toptan.js): oturum istenen düzene uymuyorsa (f=1 ya da herkese açık) kitap yerinde yenilenir, okur aynı sayfada kalır
    d.addEventListener("alacam-toptan",function(e){if(e.detail&&e.detail.tur==="duzen")duzenYenile(80)});
    if(TEST==="iskelet")return;
  }
  yukle();
}
W.AlacamKitap={git:function(n){git(n)},ileri:function(){ileri()},geri:function(){geri()},durum:function(){return{N:S.N,kaynak:S.kaynak,ikili:S.ikili,gorunen:gorunenler(),bagli:Object.keys(S.tutucu).length,zoom:S.zoom,zaman:S.zaman,surum:S.meta&&S.meta.surum,yenilendi:S.yenilendi||0,eski:veriEski(),kismi:S.kismi||0}},kapsamla:kapsamla,
  tazele:function(zorla){return tazele(zorla)},
  /* PDF üreticisi (scripts/pdf_uret.mjs): içindekiler ağacı ve kitap yanıtının meta'sı */
  gezinme:function(){return{N:S.N,ozel:S.ozel||{},meta:S.meta||{},
    bantlar:(S.bantlar||[]).map(function(b){return{no:b.no,etiket:b.etiket,sayfa:b.sayfa,turler:(b.turler||[]).map(function(t){return{no:t.no,ad:t.ad,sayfa:t.sayfa}})}}),
    dizin:(S.dizin||[]).map(function(t){return{no:t.no,ad:t.ad,sayfa:t.sayfa,bant:t.bant}})}}};
d.readyState==="loading"?d.addEventListener("DOMContentLoaded",baslat):baslat();
})();

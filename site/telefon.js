/* Alaçam Dağıtım · telefonda liste görünümü önerisi (kitap görünümü)
   Dar ekranda kitap ilk kez açıldığında altta bir satır: "Telefonda okumak için liste görünümü daha rahat". "Liste görünümü"ne
   geçer ya da kapatılır; seçim bu cihazda hatırlanır (localStorage), bir daha gösterilmez. Gömülü ve baskı kipinde yok.
   Küçük ekran: genişlik 640 px ve altı, ya da dokunmatik cihazda yükseklik 480 px ve altı (yatay tutulan telefon).
   Öneri açıkken <html> "k-tel-acik" sınıfını taşır ve --k-tel-ust önerinin üst kenarının alttan uzaklığını verir:
   sipariş listesi düğmesi (site/sepet.css .sp-hap) öneriyi örtmeden onun üstünde durur; sayfadaki sıraya bağlı değildir. */
(function(){
"use strict";
var W=window,d=document,q=location.search;
if(/[?&](yazdir|gomulu)=1(&|$)/.test(q)||/[?&]test=/.test(q))return;
var ANAHTAR="alacam-liste-onerisi-1";
try{if(W.localStorage.getItem(ANAHTAR))return}catch(e){}
function hatirla(){try{W.localStorage.setItem(ANAHTAR,"1")}catch(e){}}
function kucuk(){
  return W.innerWidth<=640||(W.innerHeight<=480&&W.matchMedia&&W.matchMedia("(pointer:coarse)").matches);
}
var kok=d.documentElement,cubuk=null;
function olc(){
  if(!cubuk||!cubuk.parentNode)return;
  kok.style.setProperty("--k-tel-ust",Math.max(0,Math.round(W.innerHeight-cubuk.getBoundingClientRect().top))+"px");
}
function kaldir(){
  if(cubuk&&cubuk.parentNode)cubuk.parentNode.removeChild(cubuk);
  cubuk=null;kok.classList.remove("k-tel-acik");kok.style.removeProperty("--k-tel-ust");
  W.removeEventListener("resize",olc);
}
function goster(){
  if(!kucuk()||d.getElementById("k-tel"))return;
  var b=d.createElement("div");b.id="k-tel";b.className="k-tel";b.setAttribute("role","region");b.setAttribute("aria-label","Görünüm önerisi");
  b.innerHTML='<span>Telefonda okumak için liste görünümü daha rahat.</span><a href="liste.html">Liste görünümü</a><button type="button" aria-label="Öneriyi kapat">×</button>';
  d.body.appendChild(b);cubuk=b;
  kok.classList.add("k-tel-acik");olc();W.addEventListener("resize",olc);
  b.querySelector("a").addEventListener("click",hatirla);
  b.querySelector("button").addEventListener("click",function(){hatirla();kaldir()});
}
function bekle(n){
  if(!d.documentElement.classList.contains("k-bekliyor")){setTimeout(goster,1200);return}
  if(n>0)setTimeout(function(){bekle(n-1)},500);
}
if(d.readyState==="loading")d.addEventListener("DOMContentLoaded",function(){bekle(60)});else bekle(60);
})();

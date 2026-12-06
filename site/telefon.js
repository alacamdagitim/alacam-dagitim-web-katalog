/* Alaçam Dağıtım · telefonda liste görünümü önerisi (kitap görünümü)
   Dar ekranda kitap ilk kez açıldığında altta bir satır: "Telefonda okumak için liste görünümü daha rahat". "Liste görünümü"ne
   geçer ya da kapatılır; seçim bu cihazda hatırlanır (localStorage), bir daha gösterilmez. Gömülü ve baskı kipinde yok. */
(function(){
"use strict";
var W=window,d=document,q=location.search;
if(/[?&](yazdir|gomulu)=1(&|$)/.test(q)||/[?&]test=/.test(q))return;
var ANAHTAR="alacam-liste-onerisi-1";
try{if(W.localStorage.getItem(ANAHTAR))return}catch(e){}
function hatirla(){try{W.localStorage.setItem(ANAHTAR,"1")}catch(e){}}
function goster(){
  if(W.innerWidth>640||d.getElementById("k-tel"))return;
  var b=d.createElement("div");b.id="k-tel";b.className="k-tel";b.setAttribute("role","region");b.setAttribute("aria-label","Görünüm önerisi");
  b.innerHTML='<span>Telefonda okumak için liste görünümü daha rahat.</span><a href="liste.html">Liste görünümü</a><button type="button" aria-label="Öneriyi kapat">×</button>';
  d.body.appendChild(b);
  b.querySelector("a").addEventListener("click",hatirla);
  b.querySelector("button").addEventListener("click",function(){hatirla();if(b.parentNode)b.parentNode.removeChild(b)});
}
function bekle(n){
  if(!d.documentElement.classList.contains("k-bekliyor")){setTimeout(goster,1200);return}
  if(n>0)setTimeout(function(){bekle(n-1)},500);
}
if(d.readyState==="loading")d.addEventListener("DOMContentLoaded",function(){bekle(60)});else bekle(60);
})();

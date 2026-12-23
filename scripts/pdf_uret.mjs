#!/usr/bin/env node
/* Alaçam Dağıtım · indirilebilir katalog PDF'i
   Yayındaki baskı sayfasını (index.html?yazdir=1&otomatik=0) headless Chrome'da açar, kitap.js'in "baskı hazır" işaretini
   (html[data-baski-hazir="1"]) ve bütün görsellerin, görsel zemini kararlarının (site/zemin.js), QR kodlarının ve yazı tiplerinin
   bitmesini bekler, A4 (CSS sayfa boyu) olarak yazdırır. Bağımlılık yok: Chrome DevTools Protocol, Node'un yerleşik WebSocket'i
   (Node 22+, Node 20.10+ için --experimental-websocket) ve fetch.

   Yayımlamayı reddeder (çıkış kodu ≠ 0):
     · /api/durum > urun_sayilari.esit true ve kaynak "shopify" değilse (yeni yayından sonra 8 dk'ya dek yeniden sorar),
     · görüntüleyicinin kitabı Shopify dışı (yedek) veriden kurulmuşsa,
     · basılan kitabın kendi veri sürümü (?p=kitap > meta.surum) /api/durum'un bildirdiğiyle aynı değilse: CDN'deki eski kopya ya da
       basım sırasında gelen yeni sürüm; sayfa SURUM_DENEME kez yeniden yüklenir. Rapordaki veri sürümü basılan kitabınkidir,
     · hazır işareti süresinde gelmezse (yüklenmeyen görsel, bitmeyen zemin kararı, boş QR),
     · PDF'in sayfa sayısı görüntüleyicinin bildirdiğinden (AlacamKitap.durum().N ve sayfa öğeleri) farklıysa,
     · sayfada JS hatası olduysa (Runtime.exceptionThrown ya da window.__hatalar),
     · kitabı üretirken bir parça sessizce yedeğe döndüyse (?p=kitap > meta.yedek_cizim > 0; alan yoksa 0 sayılır),
     · gezinme eklenemediyse: PDF'te yer imi (outline) yoksa ya da iç bağlantı sayısı 0 ise (scripts/pdf_gezinme.py, PyMuPDF).

   Gezinme: yazdırmadan sonra scripts/pdf_gezinme.py PDF'e kitabın kendi dizininden (AlacamKitap.gezinme(): ?p=kitap > dizin, bantlar,
   ozel) yer imleri, gerekirse iç bağlantılar ve belge bilgisini (başlık "Alaçam Dağıtım Ürün Kataloğu · <tarih>", yazar) yazar.

   Kullanım:
     node scripts/pdf_uret.mjs [--adres https://…] [--cikti cikti/katalog-ham.pdf] [--chrome yol] [--sure 600] [--python python3]
   Ayrıca yanına <cikti>.json rapor yazar (sayfa, boyut, süre, veri sürümü, görsel sayıları, gezinme sayıları). */
import { spawn, spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, existsSync, rmSync, mkdirSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const arg = (ad, vars) => { const i = process.argv.indexOf("--" + ad); return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : vars; };
const ADRES = arg("adres", process.env.KATALOG_ADRES || "https://alacam-dagitim-web-katalog.vercel.app").replace(/\/+$/, "");
const CIKTI = arg("cikti", "cikti/katalog-ham.pdf");
const SURE = +arg("sure", "600") * 1000;          // hazır işareti için en uzun bekleme
const DURUM_SURE = +arg("durum-sure", "480") * 1000;   // /api/durum eşit olana dek en uzun bekleme
const SURUM_DENEME = Math.max(1, +arg("surum-deneme", "4"));                 // basılan sürüm yayındakinden farklıysa yükleme sayısı
const SURUM_ARA = +arg("surum-ara", "30") * 1000;                             // iki yükleme arası
const BASKI = ADRES + "/index.html?yazdir=1&otomatik=0";
const PYTHON = arg("python", process.env.PYTHON || "python3");   // PyMuPDF'li Python (gezinme)
const GEZINME_PY = join(dirname(fileURLToPath(import.meta.url)), "pdf_gezinme.py");
const t0 = Date.now();
const sn = () => ((Date.now() - t0) / 1000).toFixed(1) + " sn";
const log = (...a) => console.log("[" + sn() + "]", ...a);
function dur(mesaj, kod = 2) { console.error("YAYIMLANMADI: " + mesaj); temizle(); process.exit(kod); }
const bekle = (ms) => new Promise((r) => setTimeout(r, ms));

if (typeof WebSocket === "undefined") {
  console.error("Bu Node sürümünde WebSocket yok: Node 22+ kullanın ya da `node --experimental-websocket` ile çalıştırın.");
  process.exit(3);
}

function chromeYolu() {
  const a = arg("chrome", process.env.CHROME);
  if (a) return a;
  for (const p of ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable",
                   "/usr/bin/chromium", "/usr/bin/chromium-browser"]) if (existsSync(p)) return p;
  return "google-chrome";
}

async function jsonAl(url, deneme = 4) {
  let son;
  for (let i = 0; i < deneme; i++) {
    try {
      const r = await fetch(url, { headers: { "Accept": "application/json", "Cache-Control": "no-cache" }, signal: AbortSignal.timeout(90000) });
      if (!r.ok) throw new Error("HTTP " + r.status);
      return await r.json();
    } catch (e) { son = e; await bekle(5000 * (i + 1)); }
  }
  throw son;
}

/* ---------- Chrome ---------- */
let chrome = null, profil = null;
function temizle() {
  try { if (chrome && chrome.exitCode === null) chrome.kill("SIGKILL"); } catch (e) {}
  try { if (profil) rmSync(profil, { recursive: true, force: true }); } catch (e) {}
}
process.on("exit", temizle);

async function chromeAc() {
  /* geçici Chrome profili çıktının yanında (bazı korumalı ortamlarda sistem geçici klasörüne Chrome yazamıyor) */
  mkdirSync(dirname(CIKTI) || ".", { recursive: true });
  profil = mkdtempSync(join(process.env.KATALOG_PROFIL_KOK || dirname(CIKTI) || ".", ".chrome-profil-"));
  const bayrak = ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--hide-scrollbars",
    "--disable-extensions", "--disable-background-networking", "--disable-renderer-backgrounding", "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows", "--mute-audio", "--window-size=1280,1800", "--remote-debugging-port=0",
    "--user-data-dir=" + profil, "about:blank"];
  if (process.env.CI || process.platform === "linux") bayrak.unshift("--no-sandbox");   // Ubuntu 24.04 koşucusunda ad alanı kısıtı
  chrome = spawn(chromeYolu(), bayrak, { stdio: ["ignore", "ignore", "pipe"] });
  chrome.stderr.on("data", () => {});
  const dosya = join(profil, "DevToolsActivePort");
  for (let i = 0; i < 300; i++) {
    if (existsSync(dosya)) {
      const [port, yol] = readFileSync(dosya, "utf8").trim().split("\n");
      if (port && yol) return "ws://127.0.0.1:" + port + yol;
    }
    if (chrome.exitCode !== null) break;
    await bekle(100);
  }
  dur("Chrome başlatılamadı (" + chromeYolu() + ")", 4);
}

/* ---------- DevTools Protocol (tek bağlantı, oturum kimlikli) ---------- */
function cdpBagla(ws) {
  let no = 0;
  const bekleyen = new Map(), dinleyici = [];
  ws.addEventListener("message", (ev) => {
    const m = JSON.parse(typeof ev.data === "string" ? ev.data : Buffer.from(ev.data).toString());
    if (m.id && bekleyen.has(m.id)) {
      const { ok, red } = bekleyen.get(m.id); bekleyen.delete(m.id);
      m.error ? red(new Error(m.error.message + " (" + (m.error.data || "") + ")")) : ok(m.result);
    } else if (m.method) dinleyici.forEach((f) => f(m));
  });
  ws.addEventListener("close", () => { for (const { red } of bekleyen.values()) red(new Error("CDP bağlantısı kapandı")); });
  return {
    gonder(method, params = {}, sessionId) {
      const id = ++no;
      return new Promise((ok, red) => { bekleyen.set(id, { ok, red }); ws.send(JSON.stringify({ id, method, params, sessionId })); });
    },
    dinle(f) { dinleyici.push(f); },
  };
}

/* sayfanın durumu: hazır işareti, sayfa sayıları, görseller, zemin kararları, QR, yazı tipleri, hatalar */
const DURUM = `(()=>{
  const de=document.documentElement,kap=document.querySelector(".k-baski");
  const im=kap?[...kap.querySelectorAll("img")]:[];
  const zm=im.filter(i=>i.hasAttribute("data-zm"));
  let N=null,kaynak=null;try{const k=window.AlacamKitap&&window.AlacamKitap.durum();N=k.N;kaynak=k.kaynak||null}catch(e){}
  return {
    hazir:de.getAttribute("data-baski-hazir")||"",
    N, kaynak, bolum:kap?kap.querySelectorAll(":scope > section.sayfa, :scope > .sayfa").length:0,
    durumYazi:(document.getElementById("k-baski-durum")||{}).textContent||"",
    gorsel:im.length, yuklenmeyen:im.filter(i=>!i.complete).length, bozuk:im.filter(i=>i.complete&&!i.naturalWidth).map(i=>i.currentSrc||i.src).slice(0,30),
    bozukSayi:im.filter(i=>i.complete&&!i.naturalWidth).length,
    zm:zm.length, zmBekleyen:zm.filter(i=>i.complete&&i.naturalWidth&&!i.hasAttribute("data-zemin")).length,
    zmSayac:window.AlacamZemin?Object.assign({},window.AlacamZemin.sayac):null,
    qrBos:kap?[...kap.querySelectorAll(".qrc[data-qr]")].filter(q=>!q.firstElementChild).length:0,
    qr:kap?kap.querySelectorAll(".qrc[data-qr]").length:0,
    yaziTipi:document.fonts?document.fonts.status:"loaded",
    hatalar:(window.__hatalar||[]).slice(0,20),
    hata:!!document.querySelector(".k-hata")
  };
})()`;

/* gezinme: kitabın dizini (AlacamKitap.gezinme) + baskı sayfalarındaki iç bağlantı kutuları (mm, sayfanın sol üstünden).
   Kutular yalnız Chrome iç bağlantı yazmazsa kullanılır (pdf_gezinme.py). */
const GEZINME = `(()=>{
  const K=window.AlacamKitap;if(!K||!K.gezinme)return null;
  const g=K.gezinme(),kap=document.querySelector(".k-baski"),bl=[];let hedefsiz=0;
  if(kap)[...kap.querySelectorAll(":scope > section.sayfa")].forEach((s,i)=>{
    const r=s.getBoundingClientRect(),k=210/r.width;
    s.querySelectorAll('a[href^="#s"]').forEach(a=>{
      const m=/^#s(\\d+)$/.exec(a.getAttribute("href")||"");if(!m)return;
      if(!document.getElementById("s"+m[1]))hedefsiz++;
      const q=a.getBoundingClientRect();if(!q.width||!q.height)return;
      bl.push([i+1,+m[1],+((q.left-r.left)*k).toFixed(2),+((q.top-r.top)*k).toFixed(2),+(q.width*k).toFixed(2),+(q.height*k).toFixed(2)]);
    });
  });
  g.baglantilar=bl;g.hedefsiz=hedefsiz;return g;
})()`;

function pdfSayfaSayisi(buf) {
  const s = buf.toString("latin1");
  let kok = 0;
  for (const m of s.matchAll(/<<((?:(?!<<|>>)[\s\S])*?\/Type\s*\/Pages\b[\s\S]*?)>>/g)) {
    const c = /\/Count\s+(\d+)/.exec(m[1]);
    if (c) kok = Math.max(kok, +c[1]);
  }
  const tek = (s.match(/\/Type\s*\/Page(?![a-zA-Z])/g) || []).length;
  return { kok, tek };
}

async function main() {
  log("adres:", BASKI);
  /* 1. Shopify ile katalog eşit mi. Yeni yayından hemen sonra işlev soğuk başlar ve bir süre yedek veriyle yanıt verir
        (kaynak "yedek", esit null); her /api/durum isteği eşitlemeyi ilerletir, DURUM_SURE boyunca 20 sn arayla yeniden sorulur. */
  let durum, us = {};
  const esitBekle = async () => {
    const durumSon = Date.now() + DURUM_SURE;
    while (true) {
      durum = await jsonAl(ADRES + "/api/durum").catch((e) => dur("/api/durum okunamadı: " + e.message));
      us = durum.urun_sayilari || {};
      log("durum: shopify_aktif", us.shopify_aktif, "katalog_urun", us.katalog_urun, "esit", us.esit, "sürüm", durum.surum, "kaynak", durum.kaynak);
      if (us.esit === true && durum.kaynak === "shopify") return;
      if (Date.now() > durumSon) dur("/api/durum esit: true / kaynak: shopify değil (" + JSON.stringify(us) + ", kaynak " + durum.kaynak + ")");
      await bekle(20000);
    }
  };
  const kodSurumu = (x) => (x.ortam || {}).surum_kaydi || "";
  await esitBekle();

  /* 2. Chrome ve sayfa */
  const wsUrl = await chromeAc();
  const ws = new WebSocket(wsUrl);
  await new Promise((ok, red) => { ws.addEventListener("open", ok, { once: true }); ws.addEventListener("error", () => red(new Error("WebSocket açılamadı")), { once: true }); });
  const cdp = cdpBagla(ws);
  const { targetId } = await cdp.gonder("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.gonder("Target.attachToTarget", { targetId, flatten: true });
  const S = (m, p) => cdp.gonder(m, p, sessionId);

  const jsHatalari = [], konsolHatalari = [], agHatalari = [];
  cdp.dinle((m) => {
    if (m.sessionId !== sessionId) return;
    if (m.method === "Runtime.exceptionThrown") {
      const d = m.params.exceptionDetails || {};
      jsHatalari.push(((d.exception && d.exception.description) || d.text || "?").split("\n")[0] + (d.url ? " @ " + d.url + ":" + d.lineNumber : ""));
    } else if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
      konsolHatalari.push((m.params.args || []).map((a) => a.value ?? a.description ?? "").join(" ").slice(0, 200));
    } else if (m.method === "Network.loadingFailed" && !m.params.canceled) {
      agHatalari.push((m.params.type || "") + " " + (m.params.errorText || ""));
    }
  });
  await S("Runtime.enable"); await S("Page.enable"); await S("Network.enable");
  await S("Network.setCacheDisabled", { cacheDisabled: false });
  await S("Emulation.setDeviceMetricsOverride", { width: 1280, height: 1800, deviceScaleFactor: 1, mobile: false });

  /* 3. sayfayı aç; hazır işaretini ve bütün işlerin bitmesini bekle. Sonunda basılacak kitabın sürümü yayındakiyle karşılaştırılır */
  let d = null, gez = null;
  for (let deneme = 1; ; deneme++) {
    const basKod = kodSurumu(durum);
    jsHatalari.length = konsolHatalari.length = agHatalari.length = 0;
    await S("Page.navigate", { url: "about:blank" });
    await S("Page.navigate", { url: BASKI });
    let sonYazi = "";
    const son = Date.now() + SURE;
    while (true) {
      await bekle(1500);
      try { d = (await S("Runtime.evaluate", { expression: DURUM, returnByValue: true })).result.value; } catch (e) { d = null; }
      if (d) {
        const y = `hazır=${d.hazir || "-"} sayfa=${d.bolum} görsel=${d.gorsel} yüklenmeyen=${d.yuklenmeyen} zemin bekleyen=${d.zmBekleyen}/${d.zm} qr boş=${d.qrBos}/${d.qr} yazı tipi=${d.yaziTipi}`;
        if (y !== sonYazi) { log(y); sonYazi = y; }
        if (d.hata) dur("görüntüleyici hata gösterdi (katalog yüklenemedi)");
        if (d.hazir === "1" && d.bolum > 0 && d.yuklenmeyen === 0 && d.zmBekleyen === 0 && d.qrBos === 0 && d.yaziTipi === "loaded") break;
      }
      if (Date.now() > son) dur("hazır işareti " + SURE / 1000 + " sn içinde gelmedi: " + sonYazi, 5);
    }
    /* iki çizim karesi ve kısa bir soluk: zemin kararlarının stilleri otursun */
    await S("Runtime.evaluate", { expression: "new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>setTimeout(r,800))))", awaitPromise: true });
    d = (await S("Runtime.evaluate", { expression: DURUM, returnByValue: true })).result.value;

    /* 4. sayfa sayısı ve hatalar (yazdırmadan önce) */
    const hatalar = [...new Set([...jsHatalari, ...(d.hatalar || [])])];
    if (hatalar.length) dur("sayfada JS hatası: " + hatalar.slice(0, 5).join(" | "), 6);
    if (!(d.N > 0) || d.N !== d.bolum) dur("görüntüleyicinin sayfa sayısı (" + d.N + ") ile sayfa öğeleri (" + d.bolum + ") farklı", 7);
    if (d.kaynak && d.kaynak !== "shopify") dur("görüntüleyicinin kitabı " + d.kaynak + " verisinden kurulmuş (Shopify değil)", 8);
    if (d.bozukSayi) log("UYARI: yüklenemeyen görsel", d.bozukSayi, d.bozuk.slice(0, 5).join(" "));
    gez = (await S("Runtime.evaluate", { expression: GEZINME, returnByValue: true })).result.value;
    if (!gez || !(gez.bantlar || []).length) dur("görüntüleyici kitabın dizinini vermedi (AlacamKitap.gezinme)", 10);
    const kitapSurum = (gez.meta || {}).surum || "";
    await esitBekle();
    if (kitapSurum && kitapSurum === durum.surum && basKod === kodSurumu(durum)) break;
    const fark = "basılacak kitap veri " + (kitapSurum || "?") + " / kod " + (basKod || "?") + ", yayın veri " + durum.surum + " / kod " + (kodSurumu(durum) || "?");
    if (deneme >= SURUM_DENEME) dur("kitabın sürümü yayındakinden farklı (" + fark + ")", 13);
    log("sürüm farklı, yeniden yüklenecek:", fark);
    await S("Network.setCacheDisabled", { cacheDisabled: true });   // tarayıcı önbelleğindeki eski kitap yeniden kullanılmasın
    await bekle(SURUM_ARA);
  }
  /* S2: üretici bir parçayı çizemeyip sessizce yedeğe döndüyse (?p=kitap > meta.yedek_cizim; alan yoksa 0) yayımlama */
  const yedekCizim = +((gez.meta || {}).yedek_cizim || 0) || 0;
  if (yedekCizim > 0) dur("kitapta " + yedekCizim + " yedek çizim var (?p=kitap > meta.yedek_cizim): bir blok, sayfa ya da aile çizilemedi; /api/durum > uretim", 12);
  log("gezinme: bant", gez.bantlar.length, "tür", (gez.dizin || []).length, "iç bağlantı kutusu", gez.baglantilar.length, "hedefsiz", gez.hedefsiz);

  /* 5. yazdır (CSS sayfa boyu: @page{size:A4;margin:0}) */
  log("yazdırılıyor:", d.N, "sayfa");
  const pr = await S("Page.printToPDF", {
    printBackground: true, preferCSSPageSize: true, paperWidth: 210 / 25.4, paperHeight: 297 / 25.4,
    marginTop: 0, marginBottom: 0, marginLeft: 0, marginRight: 0, displayHeaderFooter: false,
    generateTaggedPDF: false, generateDocumentOutline: false, transferMode: "ReturnAsStream",
  });
  const parca = [];
  while (true) {
    const r = await S("IO.read", { handle: pr.stream, size: 4 << 20 });
    parca.push(Buffer.from(r.data, r.base64Encoded ? "base64" : "latin1"));
    if (r.eof) break;
  }
  await S("IO.close", { handle: pr.stream });
  const pdf = Buffer.concat(parca);
  const ps = pdfSayfaSayisi(pdf);
  log("PDF:", (pdf.length / 1048576).toFixed(1), "MB, sayfa", ps.kok, "(sayfa nesnesi", ps.tek + ")");
  const sonSurum = (await S("Runtime.evaluate", { expression: "(window.AlacamKitap.gezinme().meta||{}).surum||''", returnByValue: true })).result.value;
  if (sonSurum !== gez.meta.surum) dur("yazdırırken kitap yenilendi (" + gez.meta.surum + " -> " + sonSurum + ")", 13);
  if (jsHatalari.length) dur("yazdırırken JS hatası: " + jsHatalari.slice(0, 5).join(" | "), 6);
  if (ps.kok !== d.N || ps.tek !== d.N) dur("PDF sayfa sayısı (" + ps.kok + "/" + ps.tek + ") görüntüleyicininkinden (" + d.N + ") farklı: bir sayfa A4'e sığmamış olabilir", 7);

  mkdirSync(dirname(CIKTI) || ".", { recursive: true });
  writeFileSync(CIKTI, pdf);
  try { ws.close(); } catch (e) {}
  temizle();

  /* 6. gezinme (yer imleri, iç bağlantılar, belge bilgisi): PDF yerinde güncellenir; yer imi ya da iç bağlantı yoksa yayımlanmaz */
  const gezDosya = CIKTI.replace(/\.pdf$/i, "") + ".gezinme.json";
  writeFileSync(gezDosya, JSON.stringify(gez));
  const py = spawnSync(PYTHON, [GEZINME_PY, CIKTI, gezDosya], { encoding: "utf8", maxBuffer: 16 << 20 });
  const pySatir = (py.stdout || "").trim().split("\n").pop() || "";
  let gezinme = null;
  try { gezinme = JSON.parse(pySatir); } catch (e) {}
  if (py.status !== 0 || !gezinme) dur("gezinme eklenemedi (" + PYTHON + " " + GEZINME_PY + "): " + ((py.stderr || "") + (py.error ? py.error.message : "")).trim().slice(-400), 11);
  log("gezinme:", JSON.stringify(gezinme));
  const boyut = readFileSync(CIKTI).length;
  const rapor = {
    adres: BASKI, zaman: new Date().toISOString(), sure_sn: +((Date.now() - t0) / 1000).toFixed(1), surum: gez.meta.surum, kod: kodSurumu(durum),
    kaynak: durum.kaynak,
    urun_sayilari: us, sayfa: d.N, boyut, gorsel: d.gorsel, bozuk_gorsel: d.bozukSayi, zemin: d.zmSayac, qr: d.qr,
    konsol_hatasi: konsolHatalari.length, ag_hatasi: agHatalari.length, yedek_cizim: yedekCizim, gezinme,
  };
  writeFileSync(CIKTI.replace(/\.pdf$/i, "") + ".json", JSON.stringify(rapor, null, 2));
  log("yazıldı:", CIKTI, JSON.stringify({ sayfa: rapor.sayfa, MB: +(boyut / 1048576).toFixed(1), zemin: rapor.zemin, bozuk: rapor.bozuk_gorsel }));
  process.exit(0);
}

main().catch((e) => dur("beklenmeyen hata: " + (e && e.stack || e), 9));

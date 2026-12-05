"""Hazır PDF'in yeniden üretimini başlatır: GitHub'daki katalog-pdf iş akışına "yokla" tetiği gönderir.

Neden: PDF'i GitHub Actions üretir; GitHub'ın zamanlayıcısı gecikir ve tık atlar. Katalog işlevi ise Shopify'daki
değişikliği gördüğü anı bilir (veri sürümü değişir). O anda iş akışını kendisi başlatır; iş akışı PDF'in sürümünü
karşılaştırır, gerekiyorsa üretir (gerekmiyorsa ~15 sn'de biter).

Ayar: Vercel'de GITHUB_PDF_TOKEN (yalnız bu depoda "Actions: Read and write" yetkili erişim anahtarı). Yoksa bu modül
hiçbir şey yapmaz. Anahtar hiçbir yere yazılmaz, yanıtlara ve günlüğe girmez. Yalnız üretim yayınında çalışır.
Hiçbir işlev istisna fırlatmaz: tetik gönderilemese de katalog yanıtı etkilenmez.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

ENV = "GITHUB_PDF_TOKEN"
DEPO = "alacamdagitim/alacam-dagitim-web-katalog"
IS_AKISI = "katalog-pdf.yml"
DAL = "main"
ZAMAN_ASIMI = 4.0            # sn: tetik isteği katalog yanıtını en çok bu kadar geciktirir
ARALIK = 60.0                # sn: aynı süreç bundan sık tetik göndermez

_SURUM = re.compile(r"^[0-9a-f]{8,64}$")
_DEPO = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
_son = {"surum": None, "an": None, "kod": None}
_yedek_surum = {"okundu": False, "surum": None}


def ayar_var():
    return bool((os.environ.get(ENV) or "").strip())


def uretimde():
    return os.environ.get("VERCEL_ENV") == "production"


def depo():
    ad = "%s/%s" % (os.environ.get("VERCEL_GIT_REPO_OWNER") or "", os.environ.get("VERCEL_GIT_REPO_SLUG") or "")
    return ad if _DEPO.match(ad) else DEPO


def gerekli(surum, onceki, yedek):
    """Bu süreç bu veri sürümü için tetik göndermeli mi?
    onceki: bu süreçte daha önce görülen Shopify verisinin sürümü (yoksa None: soğuk başlangıç);
    yedek: depodaki acil durum kopyasının sürümü (her gün yenilenir).
    Süreç bir sürümü yalnız bir kez tetikler. Sıcak süreçte ölçü sürümün değişmesidir. Soğuk başlangıçta önceki sürüm
    bilinmez: veri günlük kopyayla aynıysa o günün PDF'i zaten üretilmiştir, tetik gönderilmez; farklıysa gönderilir
    (PDF zaten güncelse iş akışı üretmeden çıkar)."""
    if not surum or not _SURUM.match(str(surum)) or _son["surum"] == surum:
        return False
    if onceki:
        return onceki != surum
    return surum != yedek


def tetikle(surum, saat=time.monotonic, ac=urllib.request.urlopen):
    """-> HTTP durum kodu (204 = kabul edildi), hata kodu ("ag", "http_403" …) ya da None (gönderilmedi)."""
    try:
        anahtar = (os.environ.get(ENV) or "").strip()
        if not anahtar or not _SURUM.match(str(surum or "")):
            return None
        simdi = saat()
        if _son["an"] is not None and simdi - _son["an"] < ARALIK:
            return None
        _son.update(surum=surum, an=simdi, kod=None)
        govde = json.dumps({"ref": DAL, "inputs": {"yokla": "true", "surum": surum}}).encode("utf-8")
        req = urllib.request.Request(
            "https://api.github.com/repos/%s/actions/workflows/%s/dispatches" % (depo(), IS_AKISI), data=govde, method="POST",
            headers={"Authorization": "Bearer " + anahtar, "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json",
                     "User-Agent": "alacam-katalog-pdf-tetik/1"})
        try:
            with ac(req, timeout=ZAMAN_ASIMI) as r:
                kod = int(getattr(r, "status", 0) or 0)
        except urllib.error.HTTPError as e:
            kod = "http_%d" % e.code
        except Exception:  # noqa: BLE001 — ağ, zaman aşımı
            kod = "ag"
        _son["kod"] = kod
        if kod == "ag" or str(kod).startswith("http_5"):
            _son["surum"] = None     # geçici hata: ARALIK sonra yeniden denenir (yetki hatası yeniden denenmez)
        return kod
    except Exception:  # noqa: BLE001
        return None


def veri_goruldu(veri, onceki, yedek_surum_fn):
    """?p=veri Shopify'dan tam ve hatasız veri okuduktan sonra çağrılır. -> tetik sonucu ya da None."""
    try:
        if not ayar_var() or not uretimde() or not isinstance(veri, dict):
            return None
        if veri.get("kaynak") != "shopify" or veri.get("hata_kodu"):
            return None
        e = veri.get("esitleme")
        if isinstance(e, dict) and (e.get("yenileme_suruyor") or e.get("bekleyen")):
            return None
        surum = veri.get("surum")
        if _son["surum"] == surum:
            return None
        if not onceki and not _yedek_surum["okundu"]:
            _yedek_surum.update(okundu=True, surum=yedek_surum_fn())
        if not gerekli(surum, onceki, _yedek_surum["surum"]):
            return None
        return tetikle(surum)
    except Exception:  # noqa: BLE001
        return None

#!/usr/bin/env python3
"""Hazır PDF'i GitHub sürümüne yükler (.github/workflows/katalog-pdf.yml, "Sürüme yükle").

    python3 -I scripts/pdf_yukle.py --depo sahip/depo --etiket katalog-pdf --dosya cikti/alacam-dagitim-katalog.pdf \\
        --rapor cikti/katalog-ham.json --ham cikti/katalog-ham.pdf --adres https://…

Herkese açık adres (/katalog.pdf, vercel.json) sürüm dosyasının sabit adına yönlenir. `gh release upload --clobber` eski dosyayı
yüklemeden ÖNCE siler: yükleme sürerken ya da başarısız olunca adres 404 verir. Burada sıra tersinedir:
  1. yeni PDF geçici adla (<ad>-yeni.pdf) yüklenir, gerekirse yeniden denenir; boyutu GitHub'daki kayıttan doğrulanır,
  2. eski dosya <ad>-eski.pdf, hemen ardından yeni dosya sabit ad olur (iki ad değişikliği; GitHub adların tekil olmasını şart
     koştuğundan arada bir saniyeden kısa bir boşluk kalır). İkincisi olmazsa eski dosyanın adı geri verilir,
  3. eski dosya ancak yenisi yerindeyken silinir; sürüm notu yeniden denemeyle yazılır.
Yarıda kalmış bir çalışmanın bıraktığı durum (sabit adlı dosya yok, -eski var) bir sonraki çalışmanın başında onarılır.
Sürüm notundaki "veri sürümü … · kod sürümü …" satırını iş akışları okur (katalog-pdf.yml, nobet.yml): biçimi değiştirmeyin.
Yalnız `gh` (GITHUB_TOKEN) kullanır; bağımlılık yok.
"""
import argparse
import contextlib
import datetime
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

ARALAR = (5, 15, 45, 90)        # denemeler arası bekleme (sn)


class Hata(Exception):
    pass


def gh(*arg):
    # ayrı oturum: iptal sinyali yalnız bu betiğe gelsin, süren istek yarıda kesilmesin (bkz. kesintisiz)
    r = subprocess.run(["gh", *arg], capture_output=True, text=True, timeout=900, start_new_session=True)
    if r.returncode:
        raise Hata("gh %s: %s" % (" ".join(arg[:3]), (r.stderr or r.stdout).strip()[-300:]))
    return r.stdout


def yeniden(ad, fn, aralar=ARALAR, bekle=time.sleep):
    """fn'i en çok len(aralar)+1 kez dener; son hatayı fırlatır."""
    for k in range(len(aralar) + 1):
        try:
            return fn()
        except (Hata, subprocess.TimeoutExpired, ValueError) as ex:
            if k == len(aralar):
                raise
            print("::warning::%s olmadı (%s); %d sn sonra yeniden" % (ad, str(ex)[:200], aralar[k]), flush=True)
            bekle(aralar[k])


@contextlib.contextmanager
def kesintisiz():
    """Ad değişiklikleri sürerken iptal (yeni push eski çalışmayı iptal eder: SIGINT, ~7 sn sonra SIGTERM) bekletilir; bitince iletilir."""
    gelen, eski = [], {}
    for s_ in (signal.SIGINT, signal.SIGTERM):
        eski[s_] = signal.signal(s_, lambda no, _f: gelen.append(no))
    try:
        yield
    finally:
        for s_, f in eski.items():
            signal.signal(s_, f)
    if gelen:
        raise KeyboardInterrupt


class Surum:
    def __init__(self, depo, etiket, gh_fn=gh, bekle=time.sleep):
        self.depo, self.etiket, self.gh, self.bekle = depo, etiket, gh_fn, bekle

    def dene(self, ad, fn, aralar=ARALAR):
        return yeniden(ad, fn, aralar, self.bekle)

    def dosyalar(self):
        """-> {ad: (kimlik, boyut, durum)}"""
        d = json.loads(self.gh("api", "repos/%s/releases/tags/%s" % (self.depo, self.etiket)))
        return {a["name"]: (a["id"], a.get("size"), a.get("state")) for a in d.get("assets") or []}

    def adlandir(self, kimlik, ad):
        self.gh("api", "-X", "PATCH", "repos/%s/releases/assets/%d" % (self.depo, kimlik), "-f", "name=" + ad)

    def sil(self, kimlik):
        self.gh("api", "-X", "DELETE", "repos/%s/releases/assets/%d" % (self.depo, kimlik))

    def adi_ver(self, kimlik, ad):
        """Ad değişikliği; yanıtı kaybolan ama gerçekleşmiş değişiklik ikinci denemede hata sayılmaz."""
        def bir():
            if self.dosyalar().get(ad, (None,))[0] != kimlik:
                self.adlandir(kimlik, ad)
        try:
            self.adlandir(kimlik, ad)                       # olağan yol: tek istek, boşluk en kısa
        except Hata:
            self.dene("ad değişikliği (%s)" % ad, bir, (1, 2, 4))

    def olustur(self, not_):
        try:
            self.gh("release", "view", self.etiket, "--repo", self.depo)
        except Hata:
            self.gh("release", "create", self.etiket, "--repo", self.depo, "--title", "Katalog PDF", "--prerelease", "--latest=false",
                    "--notes", not_)

    def degistir(self, yol, ad):
        """yol'daki dosyayı sürümde `ad` yapar; sabit adlı dosya yalnız iki ad değişikliği arasında yoktur."""
        kok, uz = os.path.splitext(ad)
        yeni_ad, eski_ad = kok + "-yeni" + uz, kok + "-eski" + uz
        d = self.dene("dosya listesi", self.dosyalar)
        if ad not in d and eski_ad in d:                    # önceki çalışma yarıda kalmış: eski dosya yerine döner
            self.adi_ver(d[eski_ad][0], ad)
            d = self.dene("dosya listesi", self.dosyalar)
        gecici = tempfile.mkdtemp(prefix="pdf-yukle-")
        try:
            kopya = os.path.join(gecici, yeni_ad)
            shutil.copyfile(yol, kopya)
            boy = os.path.getsize(yol)

            def yukle():
                self.gh("release", "upload", self.etiket, kopya, "--repo", self.depo, "--clobber")    # yalnız geçici adı siler
                k = self.dosyalar().get(yeni_ad)
                if not k or k[1] != boy or k[2] != "uploaded":
                    raise Hata("yüklenen dosya eksik: %s, beklenen %d bayt" % (k, boy))
                return k[0]
            yeni = self.dene("yükleme", yukle)
        finally:
            shutil.rmtree(gecici, ignore_errors=True)
        d = self.dene("dosya listesi", self.dosyalar)
        if ad in d:
            if eski_ad in d:                                # önceki çalışmadan kalan
                self.dene("eski dosyayı silme", lambda: self.sil(d[eski_ad][0]))
            eski = d[ad][0]
            with kesintisiz():
                self.adi_ver(eski, eski_ad)
                try:
                    self.adi_ver(yeni, ad)
                except Exception:
                    self.adi_ver(eski, ad)                  # yayındaki PDF eskisi olarak kalır
                    raise
            try:
                self.dene("eski dosyayı silme", lambda: self.sil(eski), (2, 10))
            except Hata as ex:
                print("::warning::eski PDF silinemedi (%s); sonraki çalışma siler" % str(ex)[:200])
        else:
            self.adi_ver(yeni, ad)

    def notu_yaz(self, not_):
        self.dene("sürüm notu", lambda: self.gh("release", "edit", self.etiket, "--repo", self.depo, "--prerelease", "--latest=false",
                                                "--notes", not_))


def surum_notu(adres, rapor, mb, ham_mb, zaman):
    return ("Kendiliğinden üretilen katalog PDF'i (.github/workflows/katalog-pdf.yml).\nKalıcı adres: %s/katalog.pdf\n\n"
            "Son üretim: %s (İstanbul) · %d sayfa · %.1f MB (ham %.1f MB) · veri sürümü %s · kod sürümü %s"
            % (adres, zaman, rapor["sayfa"], mb, ham_mb, rapor["surum"], rapor.get("kod") or "bilinmiyor"))


def main():
    ap = argparse.ArgumentParser(description="Hazır PDF'i GitHub sürümüne boşluksuz yükler")
    for a in ("depo", "etiket", "dosya", "rapor", "ham", "adres"):
        ap.add_argument("--" + a, required=True)
    a = ap.parse_args()
    with open(a.rapor, encoding="utf-8") as fh:
        rapor = json.load(fh)
    simdi = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime("%d.%m.%Y %H:%M")
    not_ = surum_notu(a.adres, rapor, os.path.getsize(a.dosya) / 1048576.0, os.path.getsize(a.ham) / 1048576.0, simdi)
    s = Surum(a.depo, a.etiket)
    s.dene("sürüm", lambda: s.olustur(not_))
    s.degistir(a.dosya, os.path.basename(a.dosya))
    s.notu_yaz(not_)
    print(not_)
    ozet = os.environ.get("GITHUB_STEP_SUMMARY")
    if ozet:
        with open(ozet, "a", encoding="utf-8") as fh:
            fh.write("### Katalog PDF\n- %s\n- %s/katalog.pdf\n" % (not_.split("\n")[-1], a.adres))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Hata, subprocess.TimeoutExpired) as ex:
        print("::error::PDF yüklenemedi: %s" % ex)
        sys.exit(1)

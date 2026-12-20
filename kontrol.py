#!/usr/bin/env python3
"""Kontrol: kaynaklar.json'daki RSS adreslerini ve sorgular.json'daki
Google Haberler sorgularını dener, bir rapor (markdown) üretir.
Sadece Python'un hazır kütüphanelerini kullanır, kurulum gerektirmez."""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; HaberKontrol/0.1)"
ZAMAN_ASIMI = 15


def getir(url):
    """(durum_kodu, veri, saniye, hata) döndürür."""
    istek = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"},
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as r:
            return r.status, r.read(), round(time.time() - t0, 1), None
    except urllib.error.HTTPError as e:
        return e.code, b"", round(time.time() - t0, 1), "HTTP %d" % e.code
    except Exception as e:  # ağ hatası, zaman aşımı vb.
        return 0, b"", round(time.time() - t0, 1), (type(e).__name__ + ": " + str(e))[:80]


def yerel(etiket):
    return etiket.rsplit("}", 1)[-1] if isinstance(etiket, str) else ""


def tarih_coz(metin):
    metin = (metin or "").strip()
    if not metin:
        return None
    try:
        d = parsedate_to_datetime(metin)
    except Exception:
        d = None
    if d is None:
        try:
            d = datetime.fromisoformat(metin.replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def ayristir(veri):
    """RSS 2.0, RDF (RSS 1.0) ve Atom'u okur; haber listesi döndürür."""
    kok = ET.fromstring(veri)
    haberler = []
    for el in kok.iter():
        if yerel(el.tag) not in ("item", "entry"):
            continue
        h = {"baslik": "", "link": "", "tarih": None, "kaynak": ""}
        for c in el:
            ad = yerel(c.tag)
            metin = (c.text or "").strip()
            if ad == "title":
                h["baslik"] = metin
            elif ad == "link" and not h["link"]:
                h["link"] = metin or c.get("href", "")
            elif ad in ("pubDate", "published", "updated", "date") and not h["tarih"]:
                h["tarih"] = tarih_coz(metin)
            elif ad == "source":
                h["kaynak"] = metin
        haberler.append(h)
    return haberler


def satir(*hucreler):
    return "| " + " | ".join(str(x).replace("|", "/").replace("\n", " ") for x in hucreler) + " |"


def sorgu_url(s):
    dil = s.get("dil", "tr")
    hl, gl, ceid = ("tr", "TR", "TR:tr") if dil == "tr" else ("en-US", "US", "US:en")
    kelimeler = " OR ".join('"%s"' % k if " " in k else k for k in s["kelimeler"])
    siteler = " OR ".join("site:" + x for x in s["siteler"])
    sorgu = "(%s) (%s) when:%dd" % (kelimeler, siteler, s.get("gun", 1))
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": sorgu, "hl": hl, "gl": gl, "ceid": ceid}
    )
    return url, sorgu


class LinkBulucu(HTMLParser):
    """Sayfanın <head> kısmındaki RSS/Atom bağlantılarını bulur."""

    def __init__(self, taban):
        super().__init__()
        self.taban = taban
        self.bulunan = []

    def handle_starttag(self, tag, attrs):
        if tag != "link":
            return
        a = dict(attrs)
        tip = (a.get("type") or "").lower()
        if "alternate" in (a.get("rel") or "").lower() and tip in (
            "application/rss+xml", "application/atom+xml", "application/rdf+xml"
        ) and a.get("href"):
            u = urllib.parse.urljoin(self.taban, a["href"])
            if u not in self.bulunan:
                self.bulunan.append(u)


def kesfet(site):
    kod, veri, sure, hata = getir(site)
    if hata or not veri:
        return []
    b = LinkBulucu(site)
    try:
        b.feed(veri.decode("utf-8", errors="ignore"))
    except Exception:
        pass
    return b.bulunan[:3]


def dene(url, simdi):
    """Bir RSS adresini dener; sonuç sözlüğü döndürür."""
    kod, veri, sure, hata = getir(url)
    s = {"url": url, "ok": False, "durum": "", "sayi": 0, "yeni": "-", "sure": sure}
    if hata:
        s["durum"] = "❌ " + str(hata)
        return s
    try:
        haberler = ayristir(veri)
    except ET.ParseError:
        s["durum"] = "❌ XML okunamadı"
        return s
    s["sayi"] = len(haberler)
    tarihler = [h["tarih"] for h in haberler if h["tarih"]]
    en_yeni = max(tarihler) if tarihler else None
    if en_yeni:
        s["yeni"] = en_yeni.strftime("%d.%m %H:%M")
    if not haberler:
        s["durum"] = "⚠️ boş"
        return s
    s["ok"] = True
    gun = (simdi - en_yeni).days if en_yeni else 0
    s["durum"] = "✅ çalışıyor" if gun < 3 else "✅ çalışıyor (seyrek: son haber %d gün önce)" % gun
    return s


def kaynak_coz(s, simdi):
    """Önce rss, sonra rss_alt, sonra site sayfasından keşif. (sonuç, yol) döndürür."""
    adaylar = [u for u in [s.get("rss")] + list(s.get("rss_alt") or []) if u]
    son = None
    for i, u in enumerate(adaylar):
        son = dene(u, simdi)
        if son["ok"]:
            return son, ("doğrudan" if i == 0 else "alternatif")
    for u in kesfet(s["site"]):
        son = dene(u, simdi)
        if son["ok"]:
            return son, "keşfedildi"
    if son is None:
        son = {"url": "", "ok": False, "durum": "❌ RSS bulunamadı", "sayi": 0, "yeni": "-", "sure": 0}
    return son, "-"


def rss_bolumu(kaynaklar, simdi):
    satirlar, calisan, toplam, sonuclar = [], 0, 0, []
    for kategori, bolumler in kaynaklar["kategoriler"].items():
        for liste in bolumler.values():
            if not isinstance(liste, list):
                continue
            for s in liste:
                toplam += 1
                r, yol = kaynak_coz(s, simdi)
                if r["ok"]:
                    calisan += 1
                    sonuclar.append({"ad": s["ad"], "kategori": kategori, "rss": r["url"], "yol": yol})
                adres = r["url"] if yol in ("alternatif", "keşfedildi") else ""
                satirlar.append(satir(s["ad"], kategori, r["durum"], r["sayi"], r["yeni"], yol, adres))
    cikti = ["## 1. RSS kaynakları", "", "%d kaynaktan %d tanesi çalışıyor." % (toplam, calisan), ""]
    cikti.append(satir("Kaynak", "Başlık", "Durum", "Haber", "En yeni (UTC)", "Yol", "Adres (doğrudan değilse)"))
    cikti.append(satir("---", "---", "---", "---", "---", "---", "---"))
    with open("kontrol_sonuc.json", "w", encoding="utf-8") as f:
        json.dump(sonuclar, f, ensure_ascii=False, indent=1)
    return cikti + satirlar + [""]


def sorgu_bolumu(sorgu_ayari):
    cikti = ["## 2. Google Haberler sorguları", ""]
    for s in sorgu_ayari["sorgular"]:
        url, sorgu = sorgu_url(s)
        kod, veri, sure, hata = getir(url)
        cikti.append("### " + s["ad"])
        cikti.append("")
        cikti.append("Sorgu: `%s`" % sorgu)
        cikti.append("")
        if hata:
            cikti += ["❌ " + str(hata), ""]
        else:
            try:
                haberler = ayristir(veri)
                cikti.append("%d haber, %s sn." % (len(haberler), sure))
                cikti.append("")
                dagilim = Counter(h["kaynak"] or "?" for h in haberler).most_common(10)
                if dagilim:
                    cikti.append("Kaynak dağılımı: " + ", ".join("%s (%d)" % d for d in dagilim))
                    cikti.append("")
                for h in haberler[:5]:
                    cikti.append("- " + h["baslik"])
                cikti.append("")
            except ET.ParseError:
                cikti += ["❌ XML okunamadı", ""]
        time.sleep(1)
    return cikti


def main():
    with open("kaynaklar.json", encoding="utf-8") as f:
        kaynaklar = json.load(f)
    with open("sorgular.json", encoding="utf-8") as f:
        sorgu_ayari = json.load(f)
    simdi = datetime.now(timezone.utc)
    cikti = ["# Kaynak kontrol raporu (%s UTC)" % simdi.strftime("%d.%m.%Y %H:%M"), ""]
    cikti += rss_bolumu(kaynaklar, simdi)
    cikti += sorgu_bolumu(sorgu_ayari)
    cikti += [
        "---",
        "Not: HTTP 403 gibi hatalar sitenin bulut sunucularını engellediğini gösterebilir. "
        "Hata veren adresler için sonraki adımda çözüm bakacağız.",
    ]
    rapor = "\n".join(cikti)
    print(rapor)
    with open("kontrol_raporu.md", "w", encoding="utf-8") as f:
        f.write(rapor)
    ozet = os.environ.get("GITHUB_STEP_SUMMARY")
    if ozet:
        with open(ozet, "a", encoding="utf-8") as f:
            f.write(rapor)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Toplama: kaynaklar.json'daki RSS'lerden son haberleri toplar, haberler.json yazar."""
import html
import json
import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
GUN = 2                      # son kaç günün haberleri
KAYNAK_BASINA_EN_FAZLA = 40  # bir kaynaktan en fazla kaç haber
OZET_UZUNLUK = 500           # kısa özet en fazla kaç harf

# kaynaklar.json'da adresi boş olup kontrolde bulunan iki kaynak
EK_RSS = {
    "BirGün": "https://www.birgun.net/rss/home",
    "Evrim Ağacı": "https://evrimagaci.org/rss.xml",
}


def getir(url):
    istek = urllib.request.Request(
        url, headers={"User-Agent": UA,
                      "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8"})
    with urllib.request.urlopen(istek, timeout=20) as r:
        return r.read()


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


def temizle(metin):
    metin = re.sub(r"<[^>]+>", " ", metin or "")
    metin = html.unescape(metin)
    metin = re.sub(r"\s+", " ", metin).strip()
    return metin[:OZET_UZUNLUK]


def ayristir(veri):
    kok = ET.fromstring(veri)
    haberler = []
    for el in kok.iter():
        if yerel(el.tag) not in ("item", "entry"):
            continue
        h = {"baslik": "", "link": "", "tarih": None, "ozet": ""}
        for c in el:
            ad = yerel(c.tag)
            metin = (c.text or "").strip()
            if ad == "title":
                h["baslik"] = temizle(metin)
            elif ad == "link" and not h["link"]:
                h["link"] = metin or c.get("href", "")
            elif ad in ("pubDate", "published", "updated", "date") and not h["tarih"]:
                h["tarih"] = tarih_coz(metin)
            elif ad in ("description", "summary") and not h["ozet"]:
                h["ozet"] = temizle(metin)
        if h["baslik"] and h["link"]:
            haberler.append(h)
    return haberler


def kaynak_cek(k):
    """Önce rss, sonra rss_alt adreslerini dener. (haberler, kullanılan_adres, hata) döndürür."""
    adaylar = [EK_RSS.get(k["ad"]), k.get("rss")] + list(k.get("rss_alt") or [])
    adaylar = [u for u in adaylar if u]
    if not adaylar:
        return None, "", "RSS adresi yok"
    son_hata = ""
    for u in adaylar:
        try:
            return ayristir(getir(u)), u, ""
        except Exception as e:
            son_hata = (type(e).__name__ + ": " + str(e))[:60]
    return None, "", son_hata


def main():
    with open("kaynaklar.json", encoding="utf-8") as f:
        kaynaklar = json.load(f)
    simdi = datetime.now(timezone.utc)
    sinir = simdi - timedelta(days=GUN)

    tum, durum, gorulen = [], [], set()
    for kategori, bolumler in kaynaklar["kategoriler"].items():
        for bolge, liste in bolumler.items():
            if not isinstance(liste, list):
                continue
            for k in liste:
                haberler, adres, hata = kaynak_cek(k)
                if haberler is None:
                    durum.append((k["ad"], kategori, "❌", 0, hata))
                    continue
                yeni = [h for h in haberler if h["tarih"] is None or h["tarih"] >= sinir]
                yeni.sort(key=lambda h: h["tarih"] or simdi, reverse=True)
                alinan = 0
                for h in yeni[:KAYNAK_BASINA_EN_FAZLA]:
                    anahtar = (kategori, h["link"])
                    if anahtar in gorulen:
                        continue
                    gorulen.add(anahtar)
                    alinan += 1
                    tum.append({
                        "baslik": h["baslik"],
                        "link": h["link"],
                        "tarih": h["tarih"].isoformat() if h["tarih"] else None,
                        "kaynak": k["ad"],
                        "kategori": kategori,
                        "bolge": bolge,
                        "tur": k.get("tur", ""),
                        "taraf": k.get("taraf", ""),
                        "ozet": h["ozet"],
                    })
                not_ = "" if alinan else "son %d günde haber yok" % GUN
                durum.append((k["ad"], kategori, "✅", alinan, not_))
                time.sleep(0.3)

    with open("haberler.json", "w", encoding="utf-8") as f:
        json.dump({"uretim": simdi.isoformat(), "haberler": tum}, f, ensure_ascii=False, indent=1)

    satirlar = ["# Toplama raporu (%s UTC)" % simdi.strftime("%d.%m.%Y %H:%M"), "",
                "Toplam %d haber." % len(tum), "",
                "| Kaynak | Başlık | Durum | Haber | Not |", "| --- | --- | --- | --- | --- |"]
    for d in durum:
        satirlar.append("| " + " | ".join(str(x).replace("|", "/") for x in d) + " |")
    rapor = "\n".join(satirlar)
    print(rapor)
    ozet = os.environ.get("GITHUB_STEP_SUMMARY")
    if ozet:
        with open(ozet, "a", encoding="utf-8") as f:
            f.write(rapor)


if __name__ == "__main__":
    main()

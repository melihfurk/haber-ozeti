#!/usr/bin/env python3
"""Ayıklama: haberler.json'u konu kurallarıyla süzer, haberler_temiz.json yazar.
Elenenler silinmez, nedeniyle birlikte 'gizlendi' listesine konur."""
import json
import os
import re
from datetime import datetime, timezone


def duz(metin):
    return (metin or "").replace("İ", "i").lower()


def rx(*parcalar):
    return re.compile("|".join(parcalar))


IC_SIYASET = rx(
    r"cumhurbaşkan", r"erdoğan", r"bahçeli", r"özgür özel", r"kılıçdaroğlu",
    r"imamoğlu", r"\bakp\b", r"ak parti", r"\bchp\b", r"\bmhp\b", r"dem parti",
    r"yeni parti", r"iyi parti", r"gelecek partisi", r"anahtar parti",
    r"yeniden refah", r"tbmm", r"meclis", r"milletvekili", r"genel başkan",
    r"seçim(?!li)", r"anket", r"kayy[ıu]m", r"belediye başkan", r"muhalefet",
    r"iktidar", r"çerçeve yasa", r"izleme komisyonu", r"bütçe", r"asgari ücret",
    r"çözüm süreci", r"barış süreci", r"\bpkk\b", r"öcalan", r"demirtaş",
    r"mutlak butlan", r"\bkabine", r"\baym\b", r"anayasa mahkemesi", r"yargıtay",
    r"\bdmm\b", r"dezenformasyon", r"içişleri bakan", r"adalet bakan",
    r"cevdet yılmaz",
    r"sendika", r"\bdisk\b", r"\bkesk\b", r"\bbaro", r"gezi davası",
)

FUTBOL_DISI = rx(
    r"basketbol", r"voleybol", r"hentbol", r"sultanlar lig", r"\bnba\b",
    r"g lig", r"cooper flagg", r"alperen", r"dart", r"\bnfl\b", r"\bnfc\b",
    r"49ers", r"cricket", r"\btest\b", r"south africa", r"koşu yarış", r"maraton",
)

YAPAY_ZEKA = rx(
    r"yapay zek", r"\bai\b", r"openai", r"anthropic", r"claude", r"gemini",
    r"chatgpt", r"\bgpt", r"\bllm", r"grok", r"nvidia", r"deepmind", r"copilot",
    r"chatbot", r"robot", r"\bajan(?!s)\w*", r"\bagents?\b", r"makine öğren",
    r"büyük dil model", r"language model", r"machine learning", r"algoritma",
    r"algorithm",
)

GOC_TR = rx(r"göçmen", r"mülteci", r"sığınmacı", r"düzensiz göç", r"geri gönder",
            r"geçici koruma")
GOC_TR_HARIC = rx(r"gazze", r"filistin")
ANKET = rx(r"anket", r"kamuoyu araştırma", r"oy oranı")
GOC_DIS = rx(r"migra", r"refugee", r"asylum", r"göçmen", r"mülteci", r"sığınmacı",
             r"rohingya", r"deport", r"returnee")

# (yeni başlık, hangi başlıktan türetilsin, içermesi gereken, içermemesi gereken)
TURETILEN = [
    ("turkiyedeki_gocmen_multeciler", "ic_siyaset", GOC_TR, GOC_TR_HARIC),
    ("secim_anketleri", "ic_siyaset", ANKET, None),
    ("uluslararasi_goc", "dis_politika", GOC_DIS, None),
]

# başlık: (tür, kural, gizleme nedeni)
KURALLAR = {
    "ic_siyaset": ("dahil", IC_SIYASET, "iç siyaset konusu değil"),
    "futbol": ("haric", FUTBOL_DISI, "futbol dışı spor"),
    "yapay_zeka": ("dahil", YAPAY_ZEKA, "yapay zekayla ilgisi görünmüyor"),
    "uluslararasi_goc": ("dahil", GOC_DIS, "göçle ilgisi görünmüyor"),
}


def metin_of(h):
    return duz((h.get("baslik") or "") + " " + (h.get("ozet") or ""))


def main():
    with open("haberler.json", encoding="utf-8") as f:
        veri = json.load(f)
    hepsi = list(veri["haberler"])

    # 1) Genel akıştan türetilen başlıklar
    ek = []
    for yeni, kaynak, dahil, haric in TURETILEN:
        for h in veri["haberler"]:
            if h["kategori"] != kaynak:
                continue
            m = metin_of(h)
            if dahil.search(m) and not (haric and haric.search(m)):
                c = dict(h)
                c["kategori"] = yeni
                ek.append(c)
    hepsi += ek

    # 2) Konu süzgeci
    temiz, gizli = [], []
    for h in hepsi:
        kural = KURALLAR.get(h["kategori"])
        if kural:
            tur, desen, neden = kural
            bulundu = bool(desen.search(metin_of(h)))
            uygun = bulundu if tur == "dahil" else not bulundu
            if not uygun:
                g = dict(h)
                g["neden"] = neden
                gizli.append(g)
                continue
        temiz.append(h)

    simdi = datetime.now(timezone.utc)
    with open("haberler_temiz.json", "w", encoding="utf-8") as f:
        json.dump({"uretim": simdi.isoformat(), "haberler": temiz, "gizlendi": gizli},
                  f, ensure_ascii=False, indent=1)

    # 3) Rapor
    satirlar = ["# Ayıklama raporu (%s UTC)" % simdi.strftime("%d.%m.%Y %H:%M"), "",
                "| Başlık | Toplam | Kalan | Gizlendi |", "| --- | --- | --- | --- |"]
    for k in sorted({h["kategori"] for h in hepsi}):
        t = sum(1 for h in hepsi if h["kategori"] == k)
        g = sum(1 for h in gizli if h["kategori"] == k)
        satirlar.append("| %s | %d | %d | %d |" % (k, t, t - g, g))
    for k in ["ic_siyaset", "futbol", "yapay_zeka", "turkiyedeki_gocmen_multeciler",
              "secim_anketleri", "uluslararasi_goc"]:
        satirlar += ["", "### %s: kalan (ilk 6)" % k]
        satirlar += ["- (%s) %s" % (h["kaynak"], h["baslik"])
                     for h in temiz if h["kategori"] == k][:6]
        if k in KURALLAR:
            satirlar += ["", "### %s: gizlenen (ilk 6)" % k]
            satirlar += ["- (%s) %s" % (h["kaynak"], h["baslik"])
                         for h in gizli if h["kategori"] == k][:6]
    rapor = "\n".join(satirlar)
    print(rapor)
    ozet = os.environ.get("GITHUB_STEP_SUMMARY")
    if ozet:
        with open(ozet, "a", encoding="utf-8") as f:
            f.write("\n\n" + rapor)


if __name__ == "__main__":
    main()

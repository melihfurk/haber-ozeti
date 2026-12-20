#!/usr/bin/env python3
"""Gemini bağlantı denemesi: anahtar çalışıyor mu, hangi model ücretsiz yanıt veriyor?"""
import json
import os
import urllib.error
import urllib.request

ANAHTAR = os.environ.get("GEMINI_API_KEY", "")
ADAYLAR = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"]
TABAN = "https://generativelanguage.googleapis.com/v1beta/models/"


def sor(model):
    govde = json.dumps({
        "contents": [{"parts": [{"text": "Şu haber hangi konuya ait: spor, siyaset, bilim? "
                                         "Haber: 'Beşiktaş Rizespor'u 3-0 yendi'. Tek kelime yaz."}]}]
    }).encode("utf-8")
    istek = urllib.request.Request(
        TABAN + model + ":generateContent", data=govde,
        headers={"Content-Type": "application/json", "x-goog-api-key": ANAHTAR})
    try:
        with urllib.request.urlopen(istek, timeout=30) as r:
            veri = json.loads(r.read())
        cevap = veri["candidates"][0]["content"]["parts"][0]["text"].strip()
        return "✅ cevap verdi: " + cevap[:60]
    except urllib.error.HTTPError as e:
        ayrinti = e.read().decode("utf-8", "ignore").replace("\n", " ")[:200]
        return "❌ HTTP %d: %s" % (e.code, ayrinti)
    except Exception as e:
        return "❌ " + type(e).__name__ + ": " + str(e)[:100]


satirlar = []
if not ANAHTAR:
    satirlar.append("❌ GEMINI_API_KEY boş. Secret adı yanlış yazılmış ya da hiç eklenmemiş olabilir.")
else:
    satirlar.append("Anahtar bulundu (uzunluk: %d karakter)." % len(ANAHTAR))
    for m in ADAYLAR:
        satirlar.append("%s -> %s" % (m, sor(m)))

rapor = "\n".join(satirlar)
print(rapor)
ozet = os.environ.get("GITHUB_STEP_SUMMARY")
if ozet:
    with open(ozet, "a", encoding="utf-8") as f:
        f.write("```\n" + rapor + "\n```\n")

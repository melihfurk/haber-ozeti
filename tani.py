#!/usr/bin/env python3
import urllib.request, urllib.error, os
import xml.etree.ElementTree as ET

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

ADAYLAR = {
    "T24": ["https://t24.com.tr/rss", "https://t24.com.tr/rss/haber/gundem", "https://t24.com.tr/rss/son-dakika"],
    "bianet": ["https://bianet.org/rss/bianet", "https://bianet.org/rss/english", "https://bianet.org/biamag.rss"],
    "Bilimfili": ["https://www.bilimfili.com/feed/", "https://bilimfili.com/feed/"],
    "NTV Spor": ["https://www.ntv.com.tr/spor.rss", "https://www.ntv.com.tr/futbol.rss", "http://www.ntv.com.tr/spor.rss"],
    "ESPN Soccer": ["https://www.espn.com/espn/rss/soccer/news", "https://www.espn.co.uk/espn/rss/soccer/news"],
    "Import AI": ["https://importai.substack.com/feed", "https://jack-clark.net/feed/"],
    "InfoMigrants": ["https://www.infomigrants.net/en/rss", "https://www.infomigrants.net/en/rss/all"],
    "UNHCR": ["https://www.unhcr.org/news/rss", "https://www.unhcr.org/rss.xml"],
    "IOM": ["https://www.iom.int/news/rss", "https://www.iom.int/rss.xml"],
    "Migration Policy Institute": ["https://www.migrationpolicy.org/rss.xml", "https://www.migrationpolicy.org/rss"],
}


def dene(url):
    istek = urllib.request.Request(
        url, headers={"User-Agent": UA,
                      "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8"})
    try:
        with urllib.request.urlopen(istek, timeout=30) as r:
            veri = r.read()
    except urllib.error.HTTPError as e:
        return "❌ HTTP %d" % e.code
    except Exception as e:
        return "❌ " + type(e).__name__
    try:
        kok = ET.fromstring(veri)
    except ET.ParseError:
        return "❌ RSS değil"
    n = sum(1 for el in kok.iter() if el.tag.rsplit("}", 1)[-1] in ("item", "entry"))
    return "✅ %d haber" % n if n else "⚠️ boş"


satirlar = []
for ad, urller in ADAYLAR.items():
    satirlar.append("\n== " + ad)
    for u in urller:
        satirlar.append("  %s  ->  %s" % (u, dene(u)))

rapor = "\n".join(satirlar)
print(rapor)
ozet = os.environ.get("GITHUB_STEP_SUMMARY")
if ozet:
    with open(ozet, "a", encoding="utf-8") as f:
        f.write("```\n" + rapor + "\n```\n")

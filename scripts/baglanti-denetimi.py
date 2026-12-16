"""
İçerik kayıtlarındaki web/profil bağlantılarını denetler: açılmayan, kapanmış, satılık ya da başka
bir siteye yönlenen adresleri listeler. Siteye hiçbir şey yazmaz; rapor üretir.

    npm run baglanti-denetimi              # → baglanti-raporu.md (git'e girmez)
    python3 -I scripts/baglanti-denetimi.py --cikti rapor.md

Notlar:
- 403/429 "erişim engeli" çoğunlukla bot korumasıdır (site açıktır); raporda ayrı ve düşük öncelikli durur.
- "kaynak" da denetlenir (çoğu kurumun sitesi orada); bir haber sayfasının kalkması sitenin kapandığı anlamına gelmez.
"""

import argparse
import re
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

KOK = Path(__file__).resolve().parent.parent
ICERIK = KOK / "src" / "content"
KLASORLER = {"aktorler": "Kurum", "akademisyenler": "Akademisyen", "yurtdisi": "Yurt dışı"}
# kaynak: kurumların çoğunda web alanı yok, sitesi kaynak alanında duruyor; haber/liste sayfası da olabilir
ALANLAR = ("web", "profil", "kaynak")
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 Chrome/126 Safari/537.36"}
# Kapanmış/satılık alan adı ve ilgisiz içerik belirtileri (sayfa metninde)
PARK = re.compile(
    r"domain (is )?for sale|buy this domain|this domain (name )?(is|may be) for sale|domain auction|"
    r"parked (free|domain)|sedo\.com|dan\.com|afternic|hugedomains|alan ad[ıi] sat[ıi]l[ıi]k|"
    r"devir i[çc]in m[üu]sait|bu alan ad[ıi] sat[ıi]l[ıi]k|account suspended|hesap ask[ıi]ya al[ıi]nd[ıi]|"
    r"web sitesi yap[ıi]m a[şs]amas[ıi]nda olabilir|default web site page|welcome to nginx|"
    r"caught by backorders|backorder domains|domain may be for sale|relevant links for|domain has expired|"
    r"casino|bahis|slot gacor|deneme bonusu",
    re.I,
)

baglam = ssl.create_default_context()
baglam.check_hostname = False
baglam.verify_mode = ssl.CERT_NONE


def kok_alan(adres: str) -> str:
    h = (urlparse(adres).hostname or "").lower().removeprefix("www.")
    parca = h.split(".")
    # .com.tr, .co.uk gibi iki parçalı uzantılarda üç parça al
    return ".".join(parca[-3:] if len(parca) > 2 and parca[-2] in {"com", "co", "org", "gov", "edu", "ac", "net", "gen", "bel"} else parca[-2:])


def kayitlar():
    for klasor, tur in KLASORLER.items():
        for dosya in sorted((ICERIK / klasor).rglob("*.md")):
            bas = dosya.read_text("utf-8").split("---")[1]
            ad = re.search(r"^ad:\s*(.+)$", bas, re.M)
            for alan in ALANLAR:
                m = re.search(rf"^{alan}:\s*(\S+)", bas, re.M)
                if m and m.group(1).strip("\"'").startswith("http"):
                    yield {
                        "tur": tur,
                        "ad": ad.group(1).strip().strip("\"'") if ad else dosya.stem,
                        "dosya": str(dosya.relative_to(KOK)),
                        "alan": alan,
                        "adres": m.group(1).strip("\"'"),
                    }


def denetle(k: dict) -> dict:
    try:
        yanit = urlopen(Request(k["adres"], headers=UA), timeout=20, context=baglam)
        son = yanit.geturl()
        metin = yanit.read(400_000).decode("utf-8", "ignore")
        baslik = re.search(r"<title[^>]*>(.*?)</title>", metin, re.I | re.S)
        k["baslik"] = re.sub(r"\s+", " ", baslik.group(1)).strip()[:90] if baslik else ""
        gorunen = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", metin, flags=re.S | re.I)
        if PARK.search(gorunen[:60_000]) and len(gorunen.split()) < 1500:
            k["sonuc"], k["ayrinti"] = "kapanmis", f"satılık/park sayfası ya da ilgisiz içerik ({PARK.search(gorunen).group(0)})"
        elif kok_alan(son) != kok_alan(k["adres"]):
            k["sonuc"], k["ayrinti"] = "yonlenme", f"→ {son}"
        else:
            k["sonuc"] = "tamam"
    except HTTPError as e:
        if e.code in (401, 403, 429, 503):
            k["sonuc"], k["ayrinti"] = "engel", f"HTTP {e.code} (bot koruması olabilir)"
        else:
            k["sonuc"], k["ayrinti"] = "hata", f"HTTP {e.code}"
    except Exception as e:  # URLError, zaman aşımı, SSL, yarım yanıt (IncompleteRead)…
        neden = getattr(e, "reason", e)
        k["sonuc"] = "acilmiyor"
        k["ayrinti"] = "alan adı çözülmüyor" if isinstance(neden, socket.gaierror) else str(neden)[:80]
    return k


BOLUMLER = [
    ("acilmiyor", "Açılmıyor (alan adı yok, zaman aşımı, bağlantı hatası)"),
    ("kapanmis", "Kapanmış, satılık ya da ilgisiz içerik gösteren"),
    ("hata", "Sayfa hatası (404, 410, 500…)"),
    ("yonlenme", "Başka bir alan adına yönleniyor (ad değişikliği, satın alma ya da yanlış adres olabilir)"),
    ("engel", "Erişim engeli (çoğunlukla bot koruması; tarayıcıda açılıyor olabilir)"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default=str(KOK / "baglanti-raporu.md"))
    ap.add_argument("--is-parcacigi", type=int, default=24)
    a = ap.parse_args()
    liste = list(kayitlar())
    with ThreadPoolExecutor(a.is_parcacigi) as ex:
        tekil = {r["adres"]: r for r in ex.map(denetle, list({k["adres"]: dict(k) for k in liste}.values()))}
    sonuc = [{**k, **{x: tekil[k["adres"]][x] for x in ("sonuc", "ayrinti", "baslik") if x in tekil[k["adres"]]}} for k in liste]
    satirlar = [f"# Bağlantı denetimi\n\n{len(sonuc)} bağlantı denetlendi ({', '.join(ALANLAR)} alanları).\n"]
    for anahtar, baslik in BOLUMLER:
        grup = [k for k in sonuc if k["sonuc"] == anahtar]
        satirlar.append(f"\n## {baslik}: {len(grup)}\n")
        if grup:
            satirlar.append("| Tür | Kayıt | Alan | Adres | Ayrıntı | Dosya |\n|---|---|---|---|---|---|")
            for k in sorted(grup, key=lambda x: (x["tur"], x["ad"])):
                hucre = lambda s: str(s).replace("|", "/")
                satirlar.append(f"| {k['tur']} | {hucre(k['ad'])} | {k['alan']} | {k['adres']} | {hucre(k.get('ayrinti', ''))} | `{k['dosya']}` |")
    Path(a.cikti).write_text("\n".join(satirlar) + "\n", "utf-8")
    ozet = {b: sum(1 for k in sonuc if k["sonuc"] == b) for b, _ in BOLUMLER}
    print(f"{len(sonuc)} bağlantı · " + " · ".join(f"{b}: {n}" for b, n in ozet.items()) + f" → {a.cikti}")


if __name__ == "__main__":
    main()

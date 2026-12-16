"""
Uydurma bilgi denetimi: kayıtlardaki iddiaları kendi kaynak sayfalarıyla karşılaştırır.

  1. Öne çıkan isim (oneCikanIsim.ad): kaynak sayfasında kişinin soyadı (ve mümkünse adı) geçiyor mu?
  2. Çarpıcı bilgi (yurt dışı carpici): içindeki sayılar carpiciKaynak sayfasında geçiyor mu?

    npm run kaynak-dogrulama            # → kaynak-raporu.md (git'e girmez)

Sonuçlar: "dogrulandi", "bulunamadi" (sayfa açıldı ama ad/sayı yok: elle bakılmalı),
"acilamadi" (sayfa açılmadı ya da bot koruması; doğrulanamadı, yanlış olduğu anlamına gelmez).
Sayfa JavaScript ile doluyorsa ad metinde görünmeyebilir; "bulunamadi" kesin hata değil, inceleme listesidir.
"""

import argparse
import html
import re
import ssl
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

KOK = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 Chrome/126 Safari/537.36"}
baglam = ssl.create_default_context()
baglam.check_hostname = False
baglam.verify_mode = ssl.CERT_NONE
_onbellek: dict[str, str | None] = {}


def sade(m: str) -> str:
    """Büyük/küçük harf, aksan ve Türkçe harf farklarını yok sayar (Çağlar = caglar)."""
    m = m.replace("ı", "i").replace("İ", "i").replace("ß", "ss")
    m = unicodedata.normalize("NFKD", m)
    return re.sub(r"\s+", " ", "".join(c for c in m if not unicodedata.combining(c))).lower()


def sayfa(adres: str) -> str | None:
    if adres in _onbellek:
        return _onbellek[adres]
    try:
        ham = urlopen(Request(adres, headers=UA), timeout=25, context=baglam).read(3_000_000)
        if ham[:4] == b"%PDF":
            metin = None  # PDF metni okunmaz; doğrulanamadı sayılır
        else:
            metin = sade(html.unescape(re.sub(r"<[^>]+>", " ", ham.decode("utf-8", "ignore"))))
    except Exception:
        metin = None
    _onbellek[adres] = metin
    return metin


def frontmatter(dosya: Path) -> str:
    return dosya.read_text("utf-8").split("---")[1]


def alan(bas: str, yol: str) -> str:
    """Basit YAML okuyucu: 'oneCikanIsim.ad' gibi iki düzeyli anahtarlar."""
    if "." in yol:
        ust, alt = yol.split(".")
        m = re.search(rf"^{ust}:\n((?:\s+.+\n?)+)", bas, re.M)
        if not m:
            return ""
        m2 = re.search(rf"^\s+{alt}:\s*(.+)$", m.group(1), re.M)
        return m2.group(1).strip().strip("\"'") if m2 else ""
    m = re.search(rf"^{yol}:\s*(.+)$", bas, re.M)
    return m.group(1).strip().strip("\"'") if m else ""


def isim_denetle(is_: dict) -> dict:
    metin = sayfa(is_["kaynak"])
    if metin is None:
        return {**is_, "sonuc": "acilamadi"}
    parcalar = [p for p in re.split(r"[\s.\-]+", sade(is_["ad"])) if len(p) > 2 and p not in {"prof", "dr", "doc"}]
    if not parcalar:
        return {**is_, "sonuc": "dogrulandi"}
    soyad_var = parcalar[-1] in metin
    ad_var = parcalar[0] in metin
    return {**is_, "sonuc": "dogrulandi" if soyad_var and ad_var else "bulunamadi"}


def sayilar(metin: str) -> list[str]:
    """Çarpıcı bilgideki anlamlı sayılar (yıllar hariç; 2 basamaktan kısa olanlar hariç)."""
    out = []
    for s in re.findall(r"\d[\d.,]*\d|\d{2,}", metin):
        yalin = re.sub(r"[.,]", "", s)
        if re.fullmatch(r"(19|20)\d\d", yalin) or len(yalin) < 2:
            continue
        out.append(s)
    return out


def carpici_denetle(is_: dict) -> dict:
    metin = sayfa(is_["kaynak"])
    if metin is None:
        return {**is_, "sonuc": "acilamadi"}
    yalin_sayfa = re.sub(r"[.,\s]", "", metin)
    eksik = [s for s in is_["sayilar"] if re.sub(r"[.,]", "", s) not in yalin_sayfa]
    return {**is_, "sonuc": "bulunamadi" if eksik else "dogrulandi", "eksik": eksik}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default=str(KOK / "kaynak-raporu.md"))
    a = ap.parse_args()
    isler_isim, isler_carpici = [], []
    for dosya in sorted((KOK / "src/content").glob("**/*.md")):
        if "/en/" in str(dosya):
            continue
        bas = frontmatter(dosya)
        ad, kaynak = alan(bas, "oneCikanIsim.ad"), alan(bas, "oneCikanIsim.kaynak")
        if ad and kaynak.startswith("http"):
            isler_isim.append({"dosya": str(dosya.relative_to(KOK)), "ad": ad, "kaynak": kaynak})
        carpici, ck = alan(bas, "carpici"), alan(bas, "carpiciKaynak")
        if carpici and ck.startswith("http") and sayilar(carpici):
            isler_carpici.append({"dosya": str(dosya.relative_to(KOK)), "metin": carpici, "kaynak": ck, "sayilar": sayilar(carpici)})
    with ThreadPoolExecutor(20) as ex:
        isim = list(ex.map(isim_denetle, isler_isim))
        carp = list(ex.map(carpici_denetle, isler_carpici))
    say = lambda l, s: sum(1 for x in l if x["sonuc"] == s)
    satir = ["# Kaynak doğrulama raporu\n"]
    satir.append(f"Öne çıkan isim: {len(isim)} · doğrulandı {say(isim, 'dogrulandi')} · kaynakta bulunamadı {say(isim, 'bulunamadi')} · sayfa açılamadı {say(isim, 'acilamadi')}\n")
    satir.append(f"Çarpıcı bilgi: {len(carp)} · doğrulandı {say(carp, 'dogrulandi')} · sayı kaynakta yok {say(carp, 'bulunamadi')} · sayfa açılamadı {say(carp, 'acilamadi')}\n")
    satir.append("\n## Öne çıkan isim kaynakta bulunamadı\n\n| Dosya | Ad | Kaynak |\n|---|---|---|")
    satir += [f"| `{x['dosya']}` | {x['ad']} | {x['kaynak']} |" for x in isim if x["sonuc"] == "bulunamadi"]
    satir.append("\n## Çarpıcı bilgideki sayı kaynakta yok\n\n| Dosya | Eksik sayı | Metin | Kaynak |\n|---|---|---|---|")
    satir += [f"| `{x['dosya']}` | {', '.join(x['eksik'])} | {x['metin'].replace('|', '/')} | {x['kaynak']} |" for x in carp if x["sonuc"] == "bulunamadi"]
    satir.append("\n## Sayfası açılamayanlar (doğrulanamadı)\n\n| Dosya | Tür | Kaynak |\n|---|---|---|")
    satir += [f"| `{x['dosya']}` | isim | {x['kaynak']} |" for x in isim if x["sonuc"] == "acilamadi"]
    satir += [f"| `{x['dosya']}` | çarpıcı | {x['kaynak']} |" for x in carp if x["sonuc"] == "acilamadi"]
    Path(a.cikti).write_text("\n".join(satir) + "\n", "utf-8")
    print(satir[1].strip())
    print(satir[2].strip())
    print("→", a.cikti)


if __name__ == "__main__":
    main()

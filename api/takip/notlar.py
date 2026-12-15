"""
Firma notlarından (ek bilgi, faaliyet, sonradan eklenen notlar) ilişki ve yatırım çıkarma, kural tabanlı.

- İlişkiler: notta adı geçen site kayıtları (kurumlar, üniversiteler). Adlar yayında imaja konan
  bilinen_kayitlar.json'dan (yoksa HARITA_VERI_URL'deki veri paketinden) okunur, bir saat önbellekte tutulur. Türü (iş birliği, yatırım, müşteri,
  kuluçka, destek) adın geçtiği cümledeki kelimelerden tahmin edilir.
- Yatırımlar: "yatırım / tohum / hibe / seri A / fon" geçen cümlelerdeki tutar, yıl ve yatırımcı.

yapay_zeka.py varsa (ANTHROPIC_API_KEY) daha kapsamlı öneriyi o yapar; buradaki eşleşmeler ona aday olarak verilir.
Saf Python (veri paketi okuma dışında); bilinenler listesi dışarıdan verilerek test edilebilir.
"""

import json
import os
import re
import threading
import time
import urllib.request

from .siniflandir import _kucuk

ILISKI_TURLERI = ("isbirligi", "yatirim", "musteri", "kulucka", "destek", "iliski")
YATIRIM_TURLERI = ("on-tohum", "tohum", "seri-a", "seri-b", "melek", "hibe", "kredi", "yatirim")
EN_COK = 20  # firma başına en çok ilişki / yatırım

# --- Site kayıtları (veri paketi) -------------------------------------------------------------------

_onbellek: dict = {"zaman": 0.0, "liste": []}
_kilit = threading.Lock()


def _veri_adresi() -> str:
    """İsteğe bağlı: veri paketinin adresi (sunucuda /veri/ yayınlanmadığından varsayılan yok)."""
    return os.environ.get("HARITA_VERI_URL", "")


def bilinen_kayitlar() -> list[dict]:
    """[{kayit: "aktor:<id>" | "universite:<id>", ad, kategori}] ; okunamazsa boş liste (çıkarma yine çalışır)."""
    with _kilit:
        if _onbellek["liste"] and time.time() - _onbellek["zaman"] < 3600:
            return _onbellek["liste"]
        # Önce yayında imaja konan liste (scripts/yayinla.sh üretir), yoksa veri paketinin adresi
        dosya = os.path.join(os.path.dirname(__file__), "bilinen_kayitlar.json")
        if os.path.exists(dosya):
            try:
                with open(dosya, encoding="utf-8") as d:
                    _onbellek.update(zaman=time.time(), liste=json.load(d))
                return _onbellek["liste"]
            except (OSError, ValueError):
                pass
        adres = _veri_adresi()
        if not adres.startswith(("http://", "https://")):
            return _onbellek["liste"]
        try:
            with urllib.request.urlopen(adres, timeout=8) as y:
                veri = json.load(y)
            t = veri.get("tablolar", {})
            liste = [{"kayit": f"aktor:{k['id']}", "ad": k["ad"], "kategori": k.get("kategori", "")} for k in t.get("kurumlar", [])]
            liste += [{"kayit": f"universite:{u['id']}", "ad": u["ad"], "kategori": "universite"} for u in t.get("universiteler", [])]
            _onbellek.update(zaman=time.time(), liste=liste)
        except Exception:
            _onbellek["zaman"] = time.time() - 3000  # 10 dk sonra yeniden dene
        return _onbellek["liste"]


# --- İlişkiler ---------------------------------------------------------------------------------------

def _sade(s: str) -> str:
    return re.sub(r"[^\w]+", " ", _kucuk(s)).strip()


def _adlar(ad: str) -> list[str]:
    """Kaydın aranacak biçimleri: tam ad, parantez içindeki kısaltma ve parantezsiz ad."""
    bicimler = {ad}
    m = re.match(r"^(.*?)\s*\(([^)]+)\)\s*$", ad)
    if m:
        bicimler |= {m.group(1), m.group(2)}
    # Kısa biçimler yalnızca büyük harfli kısaltmaysa (ODTÜ, TTGV) aranır
    return [_sade(b) for b in bicimler if len(_sade(b)) >= 5 or (len(_sade(b)) >= 3 and b.strip().isupper())]


TUR_KELIMELERI = [
    ("yatirim", ("yatırım", "yatirim", "tohum", "fon ", "hisse", "invest")),
    ("musteri", ("müşteri", "musteri", "tedarik", "satış", "satis", "sipariş", "pilot uygulama")),
    ("kulucka", ("kuluçka", "kulucka", "hızlandırıcı", "hizlandirici", "ofis", "yerleşik", "tekmer", "teknopark")),
    ("destek", ("hibe", "destek", "teşvik", "tesvik", "program")),
    ("isbirligi", ("iş birliği", "işbirliği", "is birligi", "ortak", "protokol", "proje", "konsorsiyum", "anlaşma", "mutabakat")),
]


def _tur(cumle: str) -> str:
    c = _kucuk(cumle)
    return next((tur for tur, kelimeler in TUR_KELIMELERI if any(k in c for k in kelimeler)), "iliski")


def _cumleler(metin: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<=[.!?;\n])\s+|\n+", metin or "") if c.strip()]


def iliskileri_bul(metin: str, bilinenler: list[dict], kendi_adi: str = "") -> list[dict]:
    """Notta adı geçen site kayıtları. Uzun ad önce eşleşir; içindeki kısa ad ayrıca sayılmaz."""
    kendi = _sade(kendi_adi)
    adaylar = sorted(
        ((b, k) for k in bilinenler for b in _adlar(k["ad"]) if b != kendi),
        key=lambda x: -len(x[0]),
    )
    sonuc: dict[str, dict] = {}
    for cumle in _cumleler(metin):
        sade = f" {_sade(cumle)} "
        for bicim, k in adaylar:
            i = sade.find(f" {bicim} ")
            if i < 0 or k["kayit"] in sonuc:
                continue
            # Eşleşen yeri boşlukla kapat: "ODTÜ Teknokent" eşleşince "ODTÜ" ayrıca eşleşmesin
            sade = sade[:i] + " " * (len(bicim) + 2) + sade[i + len(bicim) + 2 :]
            sonuc[k["kayit"]] = {"ad": k["ad"], "kayit": k["kayit"], "tur": _tur(cumle), "aciklama": cumle[:300]}
            if len(sonuc) >= EN_COK:
                return list(sonuc.values())
    return list(sonuc.values())


# --- Yatırımlar --------------------------------------------------------------------------------------

YATIRIM_CUMLESI = re.compile(
    r"yatırım|yatirim|tohum|seed|seri\s*[ab]\b|series\s*[ab]|hibe|melek|fon\b|fonla|kredi|raised|investment|grant", re.I
)
TUTAR = re.compile(
    r"(?P<on>[$€₺£])?\s?(?P<sayi>\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s?"
    r"(?P<kat>milyar|milyon|bin|mn|million|billion|[mkMK])?\b\.?\s?"
    r"(?P<son>\$|€|₺|£|dolar|usd|euro|eur|avro|tl|try|sterlin|gbp)?",
    re.I,
)
YIL = re.compile(r"\b(20[0-4]\d)\b")
YATIRIMCI = re.compile(
    r"((?:[A-ZÇĞİÖŞÜ0-9][\w&.\-]*\s?){1,5})(?:['’](?:t|d)[ae]n\b|\s+tarafından|\s+liderliğinde|\s+öncülüğünde|['’](?:n)?[iıuü]n\s+yatırımı)"
)
YATIRIMCI_SONRA = re.compile(r"(?:yatırımcı(?:lar)?|investor)s?\s*[:\-–]\s*([^.;\n]{2,120})", re.I)


def _yatirim_turu(cumle: str) -> str:
    c = _kucuk(cumle)
    if re.search(r"ön\s*tohum|pre-?seed", c):
        return "on-tohum"
    if re.search(r"tohum|seed", c):
        return "tohum"
    if re.search(r"seri\s*a\b|series\s*a\b", c):
        return "seri-a"
    if re.search(r"seri\s*b\b|series\s*b\b", c):
        return "seri-b"
    if "melek" in c or "angel" in c:
        return "melek"
    if re.search(r"hibe|grant|tübitak|tubitak|kosgeb|horizon|destek", c):
        return "hibe"
    if "kredi" in c or "loan" in c:
        return "kredi"
    return "yatirim"


def _tutar(cumle: str) -> str:
    for m in TUTAR.finditer(cumle):
        if YIL.fullmatch(m.group("sayi") or "") and not (m.group("on") or m.group("kat") or m.group("son")):
            continue  # yalnızca bir yıl
        if m.group("on") or m.group("son") or (m.group("kat") and m.group("kat").lower() in ("milyar", "milyon", "bin", "million", "billion", "mn")):
            return re.sub(r"\s+", " ", m.group(0)).strip(" .")
    return ""


def yatirimlari_bul(metin: str, kendi_adi: str = "") -> list[dict]:
    sonuc = []
    for cumle in _cumleler(metin):
        if not YATIRIM_CUMLESI.search(cumle):
            continue
        tutar = _tutar(cumle)
        yil = YIL.search(cumle)
        yatirimci = ""
        m = YATIRIMCI_SONRA.search(cumle) or YATIRIMCI.search(cumle)
        if m:
            yatirimci = m.group(1).strip(" ,")
            if _sade(yatirimci) == _sade(kendi_adi):
                yatirimci = ""
        if not (tutar or yatirimci):
            continue  # "yatırım arıyor" gibi cümleler yatırım kaydı değil
        sonuc.append(
            {"yatirimci": yatirimci, "tutar": tutar, "yil": int(yil.group(1)) if yil else None, "tur": _yatirim_turu(cumle), "aciklama": cumle[:300]}
        )
        if len(sonuc) >= EN_COK:
            break
    return sonuc


def notlardan_cikar(f: dict, bilinenler: list[dict] | None = None) -> dict:
    """f: ad, faaliyet, ek_bilgi (ve isteğe bağlı `notlar`). Dönen: {iliskiler, yatirimlar}."""
    metin = "\n".join(str(f.get(a) or "") for a in ("ek_bilgi", "notlar", "faaliyet", "cozum_alani"))
    if bilinenler is None:
        bilinenler = bilinen_kayitlar()
    return {
        "iliskiler": iliskileri_bul(metin, bilinenler, f.get("ad") or ""),
        "yatirimlar": yatirimlari_bul(metin, f.get("ad") or ""),
    }


# --- Doğrulama ve birleştirme (services.py) ----------------------------------------------------------

def _kisa(x, sinir: int = 300) -> str:
    return str(x or "").strip()[:sinir]


def iliskileri_dogrula(liste) -> list[dict]:
    if not isinstance(liste, list):
        raise ValueError("İlişkiler liste olmalı.")
    sonuc = []
    for x in liste[:EN_COK]:
        if not isinstance(x, dict) or not _kisa(x.get("ad")):
            raise ValueError("Her ilişkinin adı olmalı.")
        kayit = _kisa(x.get("kayit"), 200)
        if kayit and not re.fullmatch(r"(aktor|universite):[\w-]+", kayit):
            kayit = ""
        tur = x.get("tur") if x.get("tur") in ILISKI_TURLERI else "iliski"
        sonuc.append({"ad": _kisa(x["ad"], 200), "kayit": kayit, "tur": tur, "aciklama": _kisa(x.get("aciklama"))})
    return sonuc


def yatirimlari_dogrula(liste) -> list[dict]:
    if not isinstance(liste, list):
        raise ValueError("Yatırımlar liste olmalı.")
    sonuc = []
    for x in liste[:EN_COK]:
        if not isinstance(x, dict):
            raise ValueError("Geçersiz yatırım.")
        yil = x.get("yil")
        yil = int(yil) if isinstance(yil, (int, str)) and str(yil).isdigit() and 1990 <= int(yil) <= 2100 else None
        tur = x.get("tur") if x.get("tur") in YATIRIM_TURLERI else "yatirim"
        y = {"yatirimci": _kisa(x.get("yatirimci"), 200), "tutar": _kisa(x.get("tutar"), 100), "yil": yil, "tur": tur, "aciklama": _kisa(x.get("aciklama"))}
        if y["yatirimci"] or y["tutar"]:
            sonuc.append(y)
    return sonuc


def birlestir(eski: list[dict], yeni: list[dict], anahtar) -> list[dict]:
    """Yeni öğeleri, aynısı (anahtar) yoksa ekler."""
    var = {anahtar(x) for x in eski}
    return (eski + [x for x in yeni if anahtar(x) not in var])[:EN_COK * 2]


def iliski_anahtari(x: dict):
    return x.get("kayit") or _sade(x.get("ad", ""))


def yatirim_anahtari(x: dict):
    return (_sade(x.get("yatirimci", "")), _sade(x.get("tutar", "")), x.get("yil"))


GENEL_KELIMELER = {
    "universitesi", "üniversitesi", "teknoloji", "teknolojileri", "enerji", "ankara", "istanbul", "izmir", "türkiye", "turkiye",
    "merkezi", "araştırma", "arastirma", "sanayi", "bölgesi", "bolgesi", "geliştirme", "gelistirme", "genel", "müdürlüğü",
    "holding", "group", "grubu", "anonim", "şirketi", "sirketi", "derneği", "dernegi", "vakfı", "vakfi", "platformu", "global",
}


def adaylar_bul(metin: str, bilinenler: list[dict], sinir: int = 60) -> list[dict]:
    """Claude'a verilecek olası eşleşmeler: adının ayırt edici bir kelimesi notta geçen site kayıtları."""
    kelimeler = set(_sade(metin).split())
    tam = {k["kayit"] for k in iliskileri_bul(metin, bilinenler)}
    sonuc = [k for k in bilinenler if k["kayit"] in tam]
    for k in bilinenler:
        if len(sonuc) >= sinir:
            break
        if k["kayit"] in tam:
            continue
        ayirt = [w for w in _sade(k["ad"]).split() if len(w) >= 4 and w not in GENEL_KELIMELER]
        if ayirt and any(w in kelimeler for w in ayirt):
            sonuc.append(k)
    return sonuc[:sinir]

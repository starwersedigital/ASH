"""
Ana sayfadaki "İklim ve su: güncel durum" kartının verisi.

Açık ve anahtarsız üç kaynaktan çekilir, 6 saat önbellekte tutulur:
- NASA GISTEMP v4: küresel yüzey sıcaklığı anomalisi (1951–1980 ortalamasına göre, °C)
- NOAA GML Mauna Loa: atmosferdeki CO₂ (ppm, aylık ortalama)
- Dünya Bankası (FAO AQUASTAT kaynaklı): su stresi ve kişi başı yenilenebilir tatlı su

Bir kaynak çökerse o kaynak için son başarılı değer (30 gün saklanır) kullanılır; o da yoksa null döner
ve kart o satırı göstermez.
"""

import csv
import io
import json
import logging
import urllib.request

from django.core.cache import cache

log = logging.getLogger(__name__)

GISTEMP_URL = "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv"
CO2_URL = "https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv"
DUNYA_BANKASI_URL = "https://api.worldbank.org/v2/country/{ulke}/indicator/{gosterge}?format=json&mrnev=1"

TAZE_SURE = 6 * 60 * 60
YEDEK_SURE = 30 * 24 * 60 * 60
HATA_BEKLEME = 10 * 60
AYLAR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _indir(url: str) -> str:
    istek = urllib.request.Request(url, headers={"User-Agent": "surdurulebilirlik-haritasi/1.0"})
    with urllib.request.urlopen(istek, timeout=15) as yanit:
        return yanit.read().decode("utf-8", errors="replace")


def _sayi(deger: str) -> float | None:
    try:
        return float(deger)
    except (TypeError, ValueError):
        return None


def sicaklik() -> dict:
    """Son ayın ve son tam yılın küresel anomalisi; kayıtlardaki en sıcak yıl."""
    satirlar = list(csv.reader(io.StringIO(_indir(GISTEMP_URL))))
    baslik_i = next(i for i, s in enumerate(satirlar) if s and s[0] == "Year")
    baslik = satirlar[baslik_i]
    yillar = [s for s in satirlar[baslik_i + 1 :] if s and s[0].isdigit()]

    son_ay = None
    for s in reversed(yillar):
        for ay in reversed(AYLAR):
            deger = _sayi(s[baslik.index(ay)])
            if deger is not None:
                son_ay = {"yil": int(s[0]), "ay": AYLAR.index(ay) + 1, "deger": deger}
                break
        if son_ay:
            break

    yillik = [(int(s[0]), _sayi(s[baslik.index("J-D")])) for s in yillar]
    yillik = [(y, d) for y, d in yillik if d is not None]
    son_yil, son_yil_deger = yillik[-1]
    en_sicak = max(yillik, key=lambda x: x[1])
    return {
        "sonAy": son_ay,
        "sonYil": {"yil": son_yil, "deger": son_yil_deger},
        "enSicakYil": {"yil": en_sicak[0], "deger": en_sicak[1]},
        "referans": "1951–1980",
        "kaynak": "NASA GISS (GISTEMP v4)",
        "url": "https://data.giss.nasa.gov/gistemp/",
    }


def co2() -> dict:
    """Mauna Loa'da son ayın CO₂ ortalaması ve bir yıl önceki aynı aya göre artış."""
    satirlar = [s for s in csv.reader(io.StringIO(_indir(CO2_URL))) if s and s[0].strip().isdigit()]
    olcumler = {(int(s[0]), int(s[1])): _sayi(s[3]) for s in satirlar}
    (yil, ay), deger = max(olcumler.items())
    gecen = olcumler.get((yil - 1, ay))
    return {
        "yil": yil,
        "ay": ay,
        "deger": deger,
        "yillikArtis": round(deger - gecen, 2) if deger is not None and gecen is not None else None,
        "kaynak": "NOAA GML, Mauna Loa",
        "url": "https://gml.noaa.gov/ccgg/trends/",
    }


def _dunya_bankasi(ulke: str, gosterge: str) -> dict | None:
    veri = json.loads(_indir(DUNYA_BANKASI_URL.format(ulke=ulke, gosterge=gosterge)))
    if len(veri) < 2 or not veri[1]:
        return None
    kayit = veri[1][0]
    return {"yil": int(kayit["date"]), "deger": kayit["value"]}


def su() -> dict:
    return {
        "turkiyeSuStresi": _dunya_bankasi("TUR", "ER.H2O.FWST.ZS"),
        "turkiyeKisiBasi": _dunya_bankasi("TUR", "ER.H2O.INTR.PC"),
        "dunyaKisiBasi": _dunya_bankasi("WLD", "ER.H2O.INTR.PC"),
        "kaynak": "Dünya Bankası · FAO AQUASTAT",
        "url": "https://data.worldbank.org/indicator/ER.H2O.FWST.ZS?locations=TR",
    }


KAYNAKLAR = {"sicaklik": sicaklik, "co2": co2, "su": su}


def guncel_durum() -> dict:
    """Her kaynak ayrı önbelleklenir; biri düşerse diğerleri etkilenmez."""
    sonuc = {}
    for ad, getir in KAYNAKLAR.items():
        anahtar = f"iklim:{ad}"
        veri = cache.get(anahtar)
        # Kaynak yakın zamanda çöktüyse her istekte 15 sn beklememek için bir süre yeniden denenmez
        if veri is None and not cache.get(f"{anahtar}:hata"):
            try:
                veri = getir()
                cache.set(anahtar, veri, TAZE_SURE)
                cache.set(f"{anahtar}:yedek", veri, YEDEK_SURE)
            except Exception:  # ağ, biçim değişikliği: kartın tamamını düşürmesin
                log.exception("İklim verisi alınamadı: %s", ad)
                cache.set(f"{anahtar}:hata", True, HATA_BEKLEME)
        if veri is None:
            veri = cache.get(f"{anahtar}:yedek")
        sonuc[ad] = veri
    return sonuc

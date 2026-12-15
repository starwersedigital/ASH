"""
Excel'den firma okuma ve boş şablon üretme. İki biçim tanınır:

1. Şablon (sablon_uret): "Firmalar" sayfası, ilk satır başlık: Liste | Firma | Faaliyet | Çözüm alanı | E-posta |
   Kişi | Şehir | Web | Ek bilgi | Etiketler. Liste: sanayi / cop31 / truezero (ya da sayfa adları gibi yazılmış hali).
2. İletişim Excel'i (3 sayfa: "Sanayi…", "COP31…", "TrueZero…"): sütun düzenleri aşağıda. "Mail atıldı mı /
   Dönüş oldu mu" onay kutuları yeni firmanın ilk durumuna çevrilir.

Çıktı: firma sözlükleri listesi (liste, ad, bilgiler, durum?, etiketler?). Yükleme services.firmalari_ice_aktar'da.
"""

import io
import re

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.datavalidation import DataValidation

from .services import GecersizVeri

EPOSTA = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
SABLON_SAYFASI = "Firmalar"
SABLON_SUTUNLARI = [
    ("liste", "Liste"),
    ("ad", "Firma"),
    ("faaliyet", "Faaliyet"),
    ("cozum_alani", "Çözüm alanı"),
    ("eposta", "E-posta"),
    ("telefon", "Telefon"),
    ("kisi", "Kişi"),
    ("sehir", "Şehir"),
    ("web", "Web"),
    ("ek_bilgi", "Ek bilgi"),
    ("etiketler", "Etiketler"),
]
# Şablonun Liste sütunu: yazılışın başı yeter ("COP31'e katılanlar" → cop31, "Sanayi Kuruluşları" → sanayi)
LISTE_ONEKLERI = (("sanayi", "sanayi"), ("cop", "cop31"), ("true", "truezero"), ("diger", "diger"), ("diğer", "diger"))
# Serbest biçimli Excel: başlık adlarından sütun tahmini (ilk eşleşen kazanır)
GENEL_BASLIKLAR = {
    "ad": ("firma", "şirket", "sirket", "kurum", "ad", "unvan", "ünvan", "isim", "name", "company", "girişim"),
    "faaliyet": ("faaliyet", "açıklama", "aciklama", "tanım", "ne yapıyor", "hakkında", "description", "sektör", "sektor", "alan"),
    "cozum_alani": ("çözüm", "cozum", "ürün", "urun", "hizmet", "solution"),
    "eposta": ("e-posta", "eposta", "mail", "email"),
    "telefon": ("telefon", "tel", "gsm", "phone", "cep"),
    "kisi": ("kişi", "kisi", "yetkili", "iletişim kişisi", "contact"),
    "sehir": ("şehir", "sehir", "il", "konum", "adres", "city", "lokasyon"),
    "web": ("web", "site", "internet", "url"),
    "ek_bilgi": ("not", "ek bilgi", "açıklama 2", "notlar", "comment"),
    "liste": ("liste",),
    "etiketler": ("etiket",),
}
EN_FAZLA_SATIR = 5000


def _temiz(v) -> str:
    return re.sub(r"\s+", " ", "" if v is None else str(v)).strip()


def _kucuk(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def _durum(mail, donus) -> str:
    if mail is True and donus is True:
        return "donus_oldu"
    return "mail_atildi" if mail is True else "gecilecek"


def _parcalar(v) -> list[str]:
    """"Anahtar: değer | Web: x | İstanbul, Turkey" biçimindeki ek bilgi parçaları"""
    return [p.strip() for p in _temiz(v).split("|") if p.strip()]


def _bul(parcalar: list[str], onek: str) -> str:
    return next((p[len(onek):].strip() for p in parcalar if p.startswith(onek)), "")


def _satirlar(sayfa) -> list[list]:
    return [list(r) + [None] * 12 for r in sayfa.iter_rows(values_only=True)]


def _sayi_mi(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _sanayi(sayfa):
    # No | Firma | Faaliyet alanı | E-posta (kaynak) | Mail Atıldı Mı? | Dönüş Oldu Mu? | Ek Bilgi
    for v in _satirlar(sayfa):
        if not _sayi_mi(v[0]) or not _temiz(v[1]):
            continue
        ham = _temiz(v[3])
        kaynak = re.search(r"\(([^)]+)\)\s*$", ham)
        eposta = EPOSTA.search(ham)
        yield {
            "liste": "sanayi",
            "ad": _temiz(v[1]),
            "faaliyet": _temiz(v[2]),
            "eposta": eposta.group(0) if eposta else "",
            "ek_bilgi": " · ".join(x for x in (_temiz(v[6]), kaynak and f"Kaynak: {kaynak.group(1)}") if x),
            "durum": _durum(v[4], v[5]),
        }


def _cop31(sayfa):
    # No | Firma | Faaliyet | (tekrar) | — | Mail Atıldı Mı? | Dönüş Oldu Mu? | "Çözüm alanı: … | Web: …"
    for v in _satirlar(sayfa):
        if not _sayi_mi(v[0]) or not _temiz(v[1]):
            continue
        p = _parcalar(v[7])
        yield {
            "liste": "cop31",
            "ad": _temiz(v[1]),
            "faaliyet": _temiz(v[2]),
            "cozum_alani": _bul(p, "Çözüm alanı:"),
            "web": _bul(p, "Web:"),
            "durum": _durum(v[5], v[6]),
        }


def _truezero(sayfa):
    # Firma | Açıklama | "e-posta (Kişi, Unvan)" | (tekrar) | Mail | Dönüş | "Başvuru durumu: … | Şehir, Turkey | Web: …" | … | ÇIKTI
    for v in _satirlar(sayfa):
        ad = _temiz(v[0])
        if not ad or not isinstance(v[4], bool):
            continue
        iletisim = _temiz(v[2])
        p = _parcalar(v[6])
        eposta = EPOSTA.search(iletisim)
        kisi = re.search(r"\(([^)]+)\)", iletisim)
        sehir = next((re.sub(r",\s*Turkey$", "", x, flags=re.I) for x in p if re.search(r",\s*Turkey$", x, re.I)), "")
        ek = [
            next((x for x in p if x.startswith("Başvuru durumu:")), ""),
            "Bireysel başvuru" if "Bireysel başvuru" in p else "",
            f"Çıktı: {_temiz(v[11])}" if _temiz(v[11]) else "",
        ]
        yield {
            "liste": "truezero",
            "ad": ad,
            "faaliyet": _temiz(v[1]),
            "eposta": eposta.group(0) if eposta else "",
            "kisi": kisi.group(1) if kisi else "",
            "sehir": sehir,
            "web": _bul(p, "Web:"),
            "ek_bilgi": " · ".join(x for x in ek if x),
            "durum": _durum(v[4], v[5]),
        }


def _sablon(sayfa, varsayilan_liste: str | None = None):
    satirlar = list(sayfa.iter_rows(values_only=True))
    if not satirlar:
        return
    basliklar = {_kucuk(_temiz(b)): i for i, b in enumerate(satirlar[0])}
    sutun = {alan: basliklar.get(_kucuk(ad)) for alan, ad in SABLON_SUTUNLARI}
    if sutun["ad"] is None or sutun["liste"] is None:
        raise GecersizVeri('Şablonda "Liste" ve "Firma" başlıkları olmalı.')
    for n, v in enumerate(satirlar[1:], 2):
        al = lambda alan: _temiz(v[sutun[alan]]) if sutun[alan] is not None and sutun[alan] < len(v) else ""  # noqa: E731
        if not al("ad"):
            continue
        yazilan = re.sub(r"[^a-z0-9]", "", _kucuk(al("liste")))
        liste = next((d for onek, d in LISTE_ONEKLERI if yazilan.startswith(onek)), None) if yazilan else varsayilan_liste
        if liste is None:
            raise GecersizVeri(f'{n}. satır: liste "{al("liste")}" tanınmadı (sanayi, cop31, truezero ya da diger olmalı).')
        satir = {alan: al(alan) for alan, _ in SABLON_SUTUNLARI if alan != "etiketler"}
        satir["liste"] = liste
        etiketler = [e for e in re.split(r"[,\s]+", al("etiketler")) if e]
        if etiketler:
            satir["etiketler"] = etiketler
        yield satir


def _genel(sayfa, varsayilan_liste: str):
    """Tanınmayan sayfa: ilk 10 satırda başlık satırını bul, sütunları başlık adlarından eşle."""
    satirlar = list(sayfa.iter_rows(values_only=True))
    for bi, baslik in enumerate(satirlar[:10]):
        adlar = [_kucuk(_temiz(b)) for b in baslik]
        sutun: dict[str, int] = {}
        for alan, kelimeler in GENEL_BASLIKLAR.items():
            for i, ad in enumerate(adlar):
                if ad and i not in sutun.values() and any(ad == k or ad.startswith(k) for k in kelimeler):
                    sutun[alan] = i
                    break
        if "ad" not in sutun:
            continue
        for v in satirlar[bi + 1 :]:
            al = lambda alan: _temiz(v[sutun[alan]]) if alan in sutun and sutun[alan] < len(v) else ""  # noqa: E731
            if not al("ad"):
                continue
            satir = {alan: al(alan) for alan in sutun if alan not in ("liste", "etiketler")}
            yazilan = re.sub(r"[^a-zğüşıöç0-9]", "", _kucuk(al("liste")))
            satir["liste"] = next((d for onek, d in LISTE_ONEKLERI if yazilan.startswith(onek)), varsayilan_liste)
            if not satir.get("eposta"):
                m = EPOSTA.search(" ".join(str(x or "") for x in v))
                if m:
                    satir["eposta"] = m.group(0)
            etiketler = [e for e in re.split(r"[,\s]+", al("etiketler")) if e]
            if etiketler:
                satir["etiketler"] = etiketler
            yield satir
        return


def firmalari_oku(dosya: bytes, varsayilan_liste: str | None = None) -> list[dict]:
    """Excel dosyasının içeriğinden firma listesi; tanınmayan dosyada GecersizVeri."""
    try:
        kitap = load_workbook(io.BytesIO(dosya), read_only=True, data_only=True)
    except Exception as e:  # bozuk ya da Excel olmayan dosya
        raise GecersizVeri("Dosya okunamadı; .xlsx biçiminde bir Excel dosyası seçin.") from e
    sayfalar = {_kucuk(ad): kitap[ad] for ad in kitap.sheetnames}
    bul = lambda onek: next((s for ad, s in sayfalar.items() if ad.startswith(onek)), None)  # noqa: E731

    firmalar: list[dict] = []
    if (s := bul(_kucuk(SABLON_SAYFASI))) is not None:
        firmalar.extend(_sablon(s, varsayilan_liste or "diger"))
    for onek, okuyucu in (("sanayi", _sanayi), ("cop31", _cop31), ("truezero", _truezero)):
        if (s := bul(onek)) is not None:
            firmalar.extend(okuyucu(s))
    if not firmalar:
        # Serbest biçimli Excel (her sayfa): firma adı sütunu olan her sayfa okunur; liste seçilmediyse "diger"
        for ad in kitap.sheetnames:
            firmalar.extend(_genel(kitap[ad], varsayilan_liste or "diger"))
    kitap.close()
    if not firmalar:
        raise GecersizVeri(
            'Dosyada firma bulunamadı. İlk satırda "Firma" (ya da "Şirket", "Kurum", "Ad") başlıklı bir sütun olmalı.'
        )
    if len(firmalar) > EN_FAZLA_SATIR:
        raise GecersizVeri(f"Bir seferde en çok {EN_FAZLA_SATIR} firma yüklenebilir.")

    # Aynı listede aynı ad iki kez geçerse tek kayıtta birleştir (boş olmayan değer kazanır)
    tekil: dict[tuple, dict] = {}
    for f in firmalar:
        anahtar = (f["liste"], f["ad"])
        tekil[anahtar] = {**tekil.get(anahtar, {}), **{k: d for k, d in f.items() if d}}
    return list(tekil.values())


def sablon_uret() -> bytes:
    """Boş yükleme şablonu (.xlsx): başlıklar, örnek satır ve Liste sütununda açılır seçim."""
    kitap = Workbook()
    sayfa = kitap.active
    sayfa.title = SABLON_SAYFASI
    sayfa.append([ad for _, ad in SABLON_SUTUNLARI])
    for hucre in sayfa[1]:
        hucre.font = Font(bold=True)
    secim = DataValidation(type="list", formula1='"sanayi,cop31,truezero,diger"', allow_blank=False)
    sayfa.add_data_validation(secim)
    secim.add("A2:A5000")
    for sutun, genislik in zip("ABCDEFGHIJK", (12, 32, 28, 20, 28, 18, 22, 14, 24, 30, 20)):
        sayfa.column_dimensions[sutun].width = genislik
    sayfa.freeze_panes = "A2"

    # Örnek ve açıklama ayrı sayfada: veri sayfasında unutulan örnek satır firma olarak yüklenmesin
    aciklama = kitap.create_sheet("Açıklama")
    for satir in (
        ["Firmaları ilk sayfaya (Firmalar) yazın; bu sayfa yüklenmez."],
        [],
        ["Liste", "sanayi, cop31, truezero ya da diger (açılır listeden seçin; boşsa diger)."],
        ["Sınıflandırma", "Kategori, alan, il, aşama/büyüklük ve tek cümlelik özet otomatik önerilir; emin olunamayanlar yüklemeden önce sorulur."],
        ["Serbest Excel", "Şablon şart değil: ilk satırında Firma/Şirket/Kurum başlıklı sütun olan her Excel okunur (E-posta, Telefon, Şehir, Web, Açıklama sütunları tanınır)."],
        ["Firma", "Zorunlu. Aynı listede aynı ad varsa yeni kayıt açılmaz, boş olmayan bilgiler güncellenir."],
        ["Etiketler", "Virgülle ayırın (ör. yatirimci, cop32). Var olan etiketlere eklenir, silinmez."],
        ["Durum, sorumlu, notlar", "Excel'le değişmez; ekip bunları takip ekranında girer."],
        [],
        ["Örnek satır:"],
        [ad for _, ad in SABLON_SUTUNLARI],
        ["cop31", "Örnek Enerji A.Ş.", "Güneş enerjisi", "Depolama", "info@ornek.com", "0312 000 00 00", "Ad Soyad", "Ankara", "ornek.com", "", "yatirimci"],
    ):
        aciklama.append(satir)
    aciklama.column_dimensions["A"].width = 24
    aciklama.column_dimensions["B"].width = 90
    cikti = io.BytesIO()
    kitap.save(cikti)
    return cikti.getvalue()

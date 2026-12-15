"""
Claude ile otomatik öneri (yeni firma): kategori, alanlar, il, aşama/büyüklük, tek cümlelik özet ve notlardaki
ilişkiler/yatırımlar. Yalnızca sunucu .env'inde ANTHROPIC_API_KEY varsa çalışır; yoksa ya da hata olursa None döner
ve kural tabanlı öneri (siniflandir.py + notlar.py) kullanılır.

- Model: claude-opus-5-5, yapılandırılmış çıktı (JSON şeması) ile; cevap şemaya uymak zorunda.
- Uydurma önlemi: e-posta ve telefon yalnızca firmanın kendi metninde geçiyorsa kabul edilir; ilişkinin site kaydı
  (kayit) yalnızca sitede gerçekten olan bir kimlikse tutulur.
- Kişisel veri: yalnızca ekibin girdiği firma bilgileri gönderilir.
"""

import json
import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor, wait

from . import notlar, siniflandir

log = logging.getLogger(__name__)

MODEL = "claude-opus-5-5"
SORU_ALANLARI = ("kategori", "alanlar", "sehir", "seviye", "ozet")

KATEGORI_ACIKLAMALARI = {
    "girisim": "Girişim (genç, yenilikçi, ölçeklenmeye çalışan teknoloji firması)",
    "kobi": "KOBİ (250'den az çalışan, yerleşik üretim/hizmet firması)",
    "sirket": "Büyük şirket (250+ çalışan ya da büyük grup)",
    "teknopark": "Teknopark / TGB",
    "tekmer": "TEKMER, kuluçka merkezi",
    "arastirma": "Araştırma merkezi / enstitü / laboratuvar",
    "kamu": "Kamu kurumu, ajans, küme, OSB",
    "platform": "Platform, hızlandırıcı, ağ",
    "topluluk": "Topluluk, dernek, gönüllü grup",
    "yatirim": "Yatırımcı, fon, girişim sermayesi",
    "destek": "Hibe ve destek programı",
}
SEVIYE_ACIKLAMASI = (
    "seviye: girişimde aşama (1 erken: fikir/prototip/hibe; 2 gelişen: ürün pazarda, ilk müşteriler, tohum; "
    "3 büyüyen: A serisi ve sonrası), KOBİ'de büyüklük (1 mikro <10 çalışan; 2 küçük 10–49; 3 orta 50–249), "
    "büyük şirkette (1: 250–999; 2: 1.000–9.999; 3: 10.000+). Diğer kategorilerde ya da bilinmiyorsa 0."
)

SEMA = {
    "type": "object",
    "properties": {
        "kategori": {"type": "string", "enum": list(siniflandir.KATEGORILER)},
        "alanlar": {"type": "array", "items": {"type": "string", "enum": list(siniflandir.ALANLAR)}},
        "sehir": {"type": "string", "description": "Türkiye'deki il adı (ör. Ankara); bilinmiyorsa boş"},
        "seviye": {"type": "integer", "enum": [0, 1, 2, 3]},
        "ozet": {"type": "string", "description": "Firmanın ne yaptığını anlatan tek Türkçe cümle"},
        "eposta": {"type": "string"},
        "telefon": {"type": "string"},
        "emin_olunamayan": {"type": "array", "items": {"type": "string", "enum": list(SORU_ALANLARI)}},
        "iliskiler": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "ad": {"type": "string"},
                    "kayit": {"type": "string", "description": "Aday listesindeki kimlik; listede yoksa boş"},
                    "tur": {"type": "string", "enum": list(notlar.ILISKI_TURLERI)},
                    "aciklama": {"type": "string"},
                },
                "required": ["ad", "kayit", "tur", "aciklama"],
                "additionalProperties": False,
            },
        },
        "yatirimlar": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "yatirimci": {"type": "string"},
                    "tutar": {"type": "string", "description": "Metindeki gibi, ör. '1,5 milyon $'; yoksa boş"},
                    "yil": {"type": "integer", "description": "Bilinmiyorsa 0"},
                    "tur": {"type": "string", "enum": list(notlar.YATIRIM_TURLERI)},
                    "aciklama": {"type": "string"},
                },
                "required": ["yatirimci", "tutar", "yil", "tur", "aciklama"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["kategori", "alanlar", "sehir", "seviye", "ozet", "eposta", "telefon", "emin_olunamayan", "iliskiler", "yatirimlar"],
    "additionalProperties": False,
}

SISTEM = (
    "Türkiye'deki sürdürülebilirlik ekosistemi haritası için yeni eklenen bir firmayı sınıflandırıyorsun. "
    "Yalnızca verilen bilgilere dayan; bilmediğin şeyi uydurma, emin olmadığın alanı `emin_olunamayan` listesine yaz.\n\n"
    "Kategoriler:\n" + "\n".join(f"- {k}: {a}" for k, a in KATEGORI_ACIKLAMALARI.items()) + "\n\n"
    f"Alanlar (en çok 3, en uygun önce; hiçbiri uymuyorsa 'genel'): {', '.join(siniflandir.ALANLAR)}.\n"
    f"{SEVIYE_ACIKLAMASI}\n"
    "ozet: firmanın ne yaptığını anlatan tek, sade Türkçe cümle (en çok 200 karakter).\n"
    "eposta ve telefon: yalnızca metinde açıkça yazıyorsa; yoksa boş bırak.\n"
    "iliskiler: notlarda adı geçen ve firmayla bağı olan kurumlar (ortak, müşteri, yatırımcı, kuluçka/teknopark, destek veren). "
    "Aday listesinde karşılığı olan kurum için `kayit` alanına o kimliği yaz; yoksa boş bırak. Firmanın kendisini ekleme.\n"
    "yatirimlar: firmanın aldığı yatırım, hibe ya da kredi (yatırımcı, tutar, yıl, tür). Firmanın aradığı/planladığı yatırımı ekleme."
)


def acik_mi() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


_istemci = None


def _istemci_al():
    global _istemci
    if _istemci is None:
        import anthropic

        _istemci = anthropic.Anthropic(timeout=45.0, max_retries=1)
    return _istemci


def _rakamlar(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def oner(f: dict, kural: dict, adaylar: list[dict]) -> dict | None:
    """
    f: firma bilgileri; kural: siniflandir() + notlardan_cikar() sonucu (yedek ve karşılaştırma için);
    adaylar: notta adı geçebilecek site kayıtları [{kayit, ad}]. Dönen: kural ile aynı biçimde öneri ya da None.
    """
    if not acik_mi():
        return None
    metin_alanlari = {a: str(f.get(a) or "") for a in ("ad", "faaliyet", "cozum_alani", "ek_bilgi", "web", "sehir", "eposta", "telefon", "kisi")}
    kullanici = (
        "Firma bilgileri (JSON):\n" + json.dumps({k: v for k, v in metin_alanlari.items() if v}, ensure_ascii=False)
        + "\n\nAday site kayıtları (kimlik → ad):\n"
        + ("\n".join(f"{a['kayit']} → {a['ad']}" for a in adaylar[:60]) or "(yok)")
    )
    try:
        yanit = _istemci_al().messages.create(
            model=MODEL,
            max_tokens=8000,
            system=SISTEM,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SEMA}},
            messages=[{"role": "user", "content": kullanici}],
        )
        if yanit.stop_reason in ("refusal", "max_tokens"):
            log.warning("Claude önerisi tamamlanmadı: %s", yanit.stop_reason)
            return None
        veri = json.loads(next(b.text for b in yanit.content if b.type == "text"))
    except Exception as e:  # ağ, kota, anahtar ya da şema hatası: kurallara dön
        log.warning("Claude önerisi alınamadı: %s", type(e).__name__)
        return None

    tum_metin = " ".join(metin_alanlari.values())
    kayitlar = {a["kayit"] for a in notlar.bilinen_kayitlar()} | {a["kayit"] for a in adaylar}
    eposta = veri["eposta"].strip()
    if eposta and eposta.lower() not in tum_metin.lower():
        eposta = ""
    telefon = veri["telefon"].strip()
    if telefon and (len(_rakamlar(telefon)) < 7 or _rakamlar(telefon)[-7:] not in _rakamlar(tum_metin)):
        telefon = ""
    kategori = veri["kategori"]
    seviyeli = kategori in ("girisim", "kobi", "sirket")
    seviye = veri["seviye"] if seviyeli and veri["seviye"] in (1, 2, 3) else None
    alanlar = list(dict.fromkeys(veri["alanlar"]))[:3] or ["genel"]
    iliskiler = notlar.iliskileri_dogrula(
        [x | {"kayit": x["kayit"] if x["kayit"] in kayitlar else ""} for x in veri["iliskiler"] if x["ad"].strip()]
    )
    yatirimlar = notlar.yatirimlari_dogrula([x | {"yil": x["yil"] or None} for x in veri["yatirimlar"]])

    sorular = [s for s in veri["emin_olunamayan"] if s in SORU_ALANLARI]
    if seviyeli and seviye is None and "seviye" not in sorular:
        sorular.append("seviye")
    if not seviyeli:
        sorular = [s for s in sorular if s != "seviye"]
    sehir = veri["sehir"].strip() or kural.get("sehir", "")
    if not sehir and "sehir" not in sorular:
        sorular.append("sehir")
    eposta = eposta or kural.get("eposta", "")
    telefon = telefon or kural.get("telefon", "")
    if not eposta:
        sorular.append("eposta")
    if not telefon:
        sorular.append("telefon")
    if iliskiler or yatirimlar:
        sorular.append("iliskiler")
    return {
        "kategori": kategori,
        "alanlar": alanlar,
        "sehir": sehir,
        "seviye": seviye,
        "ozet": veri["ozet"].strip()[:300] or kural.get("ozet", ""),
        "eposta": eposta,
        "telefon": telefon,
        "iliskiler": iliskiler,
        "yatirimlar": yatirimlar,
        "guven": {a: (0.5 if a in sorular else 0.9) for a in SORU_ALANLARI},
        "sorular": list(dict.fromkeys(sorular)),
        "kaynak": "claude",
    }


def toplu_oner(isler: list[tuple[dict, dict, list[dict]]], sure: float = 40.0, en_cok: int = 15) -> list[dict | None]:
    """Excel'deki yeni firmalar için paralel öneri. Süre dolanlar ve ilk `en_cok`'tan sonrakiler None (kurallar kullanılır)."""
    if not acik_mi() or not isler:
        return [None] * len(isler)
    secilen = isler[:en_cok]
    havuz = ThreadPoolExecutor(max_workers=5)
    isler_f = [havuz.submit(oner, *x) for x in secilen]
    wait(isler_f, timeout=sure)
    havuz.shutdown(wait=False, cancel_futures=True)
    sonuc = [x.result() if x.done() and not x.cancelled() and x.exception() is None else None for x in isler_f]
    return sonuc + [None] * (len(isler) - len(secilen))

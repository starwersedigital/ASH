"""
Takip işlemleri: doğrulama, kaydetme, firma ↔ site kaydı eşitlemesi ve geçmiş.

Görünümler (views.py) veritabanına doğrudan yazmaz, buradaki fonksiyonları çağırır. Her işlem tek bir
transaction'dır: eşitleme yarıda kalmaz.

Eşitleme kuralları:
- Site kaydı değişince ona bağlı bütün firmalar aynı değerleri alır (ör. aynı şirket hem Sanayi hem COP31'de).
- Firma değişince bağlı olduğu site kaydı ve o kayda bağlı diğer firmalar aynı değerleri alır.
- Firma, takibi zaten olan bir site kaydına yeni bağlanırsa site kaydının durumunu alır; site kaydında boş
  olan sorumlu ve sonraki adım firmadan tamamlanır, etiketler birleşir.
Geçmişe yalnızca kullanıcının doğrudan değiştirdiği kayıt yazılır; eşitlemenin kopyaladığı değişiklik yazılmaz
(ekranlar firma ve site kaydının geçmişini birlikte gösterir).
"""

import datetime as dt
import json
import re

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Max

from . import notlar, siniflandir, yapay_zeka
from .models import Durum, Firma, FirmaNotu, Gecmis, KayitNotu, KayitTakip, Liste, TakipAlanlari

ESITLENEN = TakipAlanlari.ESITLENEN
KAYIT_KIMLIGI = re.compile(r"^(aktor|akademisyen):[\w.-]+$")
ETIKET_UZUNLUGU = 40


class GecersizVeri(ValueError):
    """İstemciye 400 olarak dönen doğrulama hatası; mesajı kullanıcıya gösterilir."""


# --- Doğrulama ---------------------------------------------------------------


def _etiketler(deger) -> list[str]:
    if not isinstance(deger, list) or not all(isinstance(x, str) for x in deger):
        raise GecersizVeri("Etiketler bir metin listesi olmalı.")
    sonuc = []
    for ham in deger:
        # Önyüz küçük harfe ve boşluksuza çevirerek gönderir (etiketDuzelt); burada yalnızca güvenlik süzgeci
        e = re.sub(r"\s+", "-", ham.strip().lstrip("#"))
        e = re.sub(r"[^\w-]", "", e)[:ETIKET_UZUNLUGU]
        if e and e not in sonuc:
            sonuc.append(e)
    return sorted(sonuc)


def _tarih(deger) -> dt.date | None:
    if deger in (None, ""):
        return None
    try:
        return dt.date.fromisoformat(str(deger))
    except ValueError as e:
        raise GecersizVeri("Tarih YYYY-AA-GG biçiminde olmalı.") from e


def _metin_ya_da_bos(deger) -> str | None:
    if deger is None:
        return None
    if not isinstance(deger, str):
        raise GecersizVeri("Metin bekleniyordu.")
    return deger.strip() or None


def _sorumlu(deger) -> str | None:
    eposta = _metin_ya_da_bos(deger)
    if eposta is None:
        return None
    eposta = eposta.lower()
    if not get_user_model().objects.filter(username=eposta, is_active=True).exists():
        raise GecersizVeri("Sorumlu, ekipte olan bir e-posta olmalı.")
    return eposta


def takip_degisikligi(veri: dict) -> dict:
    """İstemciden gelen kısmi değişikliği doğrular; yalnızca eşitlenen alanlar kabul edilir."""
    if not isinstance(veri, dict):
        raise GecersizVeri("Geçersiz istek.")
    sonuc = {}
    for alan, deger in veri.items():
        if alan == "durum":
            if deger not in Durum.values:
                raise GecersizVeri("Geçersiz durum.")
            sonuc[alan] = deger
        elif alan == "sorumlu":
            sonuc[alan] = _sorumlu(deger)
        elif alan == "sonraki_adim":
            sonuc[alan] = _metin_ya_da_bos(deger)
        elif alan == "sonraki_tarih":
            sonuc[alan] = _tarih(deger)
        elif alan == "etiketler":
            sonuc[alan] = _etiketler(deger)
    return sonuc


def kayit_kimligi(kayit: str) -> str:
    if not KAYIT_KIMLIGI.match(kayit or ""):
        raise GecersizVeri("Geçersiz site kaydı kimliği.")
    return kayit


# --- Geçmiş ------------------------------------------------------------------


def _metin(alan: str, deger) -> str | None:
    if deger is None:
        return None
    if alan == "etiketler":
        return json.dumps(list(deger), ensure_ascii=False)
    if isinstance(deger, dt.date):
        return deger.isoformat()
    return str(deger)


def _anlik(nesne, alanlar) -> dict:
    return {a: getattr(nesne, a) for a in alanlar}


def _gecmise_yaz(anahtar: str, eski: dict, yeni: dict, alanlar, kim: str | None):
    Gecmis.objects.bulk_create(
        Gecmis(kayit=anahtar, alan=a, eski=_metin(a, eski.get(a)), yeni=_metin(a, yeni.get(a)), kim=kim)
        for a in alanlar
        if _metin(a, eski.get(a)) != _metin(a, yeni.get(a))
    )


# --- Eşitleme ----------------------------------------------------------------


def _firmalara_yansit(k: KayitTakip, haric: int | None = None):
    """Site kaydının ortak alanlarını ona bağlı firmalara yazar (değişmeyenlere dokunmadan)."""
    for f in Firma.objects.select_for_update().filter(kayit=k.kayit).exclude(pk=haric):
        if any(getattr(f, a) != getattr(k, a) for a in ESITLENEN):
            for a in ESITLENEN:
                setattr(f, a, getattr(k, a))
            f.guncelleyen = k.guncelleyen
            f.save()


# --- Site kaydı takibi -------------------------------------------------------


@transaction.atomic
def takip_kaydet(kayit: str, degisiklik: dict, kim: str) -> KayitTakip:
    kayit = kayit_kimligi(kayit)
    k = KayitTakip.objects.select_for_update().filter(pk=kayit).first()
    eski = _anlik(k, ESITLENEN) if k else {"durum": Durum.GECILECEK, "etiketler": []}
    if k is None:
        k = KayitTakip(kayit=kayit)
    for alan, deger in degisiklik.items():
        setattr(k, alan, deger)
    k.guncelleyen = kim
    k.save()
    _gecmise_yaz(kayit, eski, _anlik(k, ESITLENEN), ESITLENEN, kim)
    _firmalara_yansit(k)
    return k


# --- Firmalar ----------------------------------------------------------------


@transaction.atomic
def firma_guncelle(firma_id: int, degisiklik: dict, kim: str) -> Firma:
    """`degisiklik`: takip_degisikligi() çıktısı, isteğe bağlı olarak "kayit" (eşleştirme; None = ayır)."""
    f = Firma.objects.select_for_update().get(pk=firma_id)
    alanlar = (*ESITLENEN, "kayit")
    eski = _anlik(f, alanlar)
    for alan, deger in degisiklik.items():
        setattr(f, alan, deger)
    f.guncelleyen = kim
    f.save()
    _gecmise_yaz(f"firma:{f.pk}", eski, _anlik(f, alanlar), alanlar, kim)

    if f.kayit:
        k = KayitTakip.objects.select_for_update().filter(pk=f.kayit).first()
        if k and f.kayit != eski["kayit"]:
            # Yeni eşleşme, site kaydının takibi var: durum site kaydından, boşlar firmadan, etiketler birleşir
            f.durum = k.durum
            f.sorumlu = k.sorumlu or f.sorumlu
            f.sonraki_adim = k.sonraki_adim or f.sonraki_adim
            f.sonraki_tarih = k.sonraki_tarih or f.sonraki_tarih
            f.etiketler = sorted(set(k.etiketler) | set(f.etiketler))
            f.save()
        if k is None:
            k = KayitTakip(kayit=f.kayit)
        for a in ESITLENEN:
            setattr(k, a, getattr(f, a))
        k.guncelleyen = kim
        k.save()
        _firmalara_yansit(k, haric=f.pk)
    return f


FIRMA_BILGILERI = ("liste", "ad", "faaliyet", "cozum_alani", "eposta", "telefon", "kisi", "sehir", "web", "ek_bilgi", "kategori", "ozet")
# Metin olmayan sınıflandırma alanları (ayrı doğrulanır)
SINIF_ALANLARI = ("alanlar", "seviye", "iliskiler", "yatirimlar")
ONERI_ALANLARI = ("kategori", "alanlar", "seviye", "ozet", "eposta", "telefon", "sehir", "iliskiler", "yatirimlar")


def firma_bilgileri(veri: dict) -> dict:
    """Firmanın bilgilerinden (ad, e-posta, kategori, alanlar…) gönderilenleri doğrular."""
    bilgi = {a: _metin_ya_da_bos(veri[a]) for a in FIRMA_BILGILERI if a in veri}
    if "liste" in bilgi and bilgi["liste"] not in Liste.values:
        raise GecersizVeri("Geçersiz liste.")
    if "ad" in bilgi and not bilgi["ad"]:
        raise GecersizVeri("Firma adı gerekli.")
    if bilgi.get("kategori") and bilgi["kategori"] not in siniflandir.KATEGORILER:
        raise GecersizVeri("Geçersiz kategori.")
    if "alanlar" in veri:
        alanlar = veri["alanlar"] or []
        if not isinstance(alanlar, list) or any(a not in siniflandir.ALANLAR for a in alanlar):
            raise GecersizVeri("Geçersiz alan.")
        bilgi["alanlar"] = alanlar[:3]
    if "seviye" in veri:
        sv = veri["seviye"]
        if sv in ("", None):
            bilgi["seviye"] = None
        elif isinstance(sv, (int, str)) and str(sv) in ("1", "2", "3"):
            bilgi["seviye"] = int(sv)
        else:
            raise GecersizVeri("Seviye 1, 2 ya da 3 olmalı.")
    try:
        if "iliskiler" in veri:
            bilgi["iliskiler"] = notlar.iliskileri_dogrula(veri["iliskiler"] or [])
        if "yatirimlar" in veri:
            bilgi["yatirimlar"] = notlar.yatirimlari_dogrula(veri["yatirimlar"] or [])
    except ValueError as e:
        raise GecersizVeri(str(e)) from e
    return bilgi


def oneri_uret(bilgi: dict, yapay_zeka_ile: bool = True) -> dict:
    """
    Yeni firma için öneri: kurallar (siniflandir.py + notlar.py); sunucuda ANTHROPIC_API_KEY varsa ve istenirse
    Claude (yapay_zeka.py), olmazsa kurallar. `kaynak`: "claude" | "kurallar".
    """
    kural = siniflandir.siniflandir(bilgi) | notlar.notlardan_cikar(bilgi) | {"kaynak": "kurallar"}
    if kural["iliskiler"] or kural["yatirimlar"]:
        kural["sorular"] = kural["sorular"] + ["iliskiler"]
    if yapay_zeka_ile and yapay_zeka.acik_mi():
        metin = " ".join(str(bilgi.get(a) or "") for a in ("ek_bilgi", "faaliyet", "cozum_alani"))
        return yapay_zeka.oner(bilgi, kural, notlar.adaylar_bul(metin, notlar.bilinen_kayitlar())) or kural
    return kural


def siniflandirmayi_uygula(bilgi: dict, duzeltme: dict | None = None, oneri: dict | None = None) -> tuple[dict, dict | None]:
    """
    Yeni firmanın boş sınıflandırma alanlarını doldurur; ekibin cevapları (duzeltme) önce gelir. Öneri yalnızca
    eksik kalan alan varsa üretilir (kurallarla; Claude yalnızca öneri adımında, kaydederken çağrılmaz).
    Dönen: (kaydedilecek bilgi, öneri ya da None).
    """
    cevap = firma_bilgileri(duzeltme or {})
    sonuc = dict(bilgi) | cevap
    eksik = [a for a in ONERI_ALANLARI if a not in cevap and not sonuc.get(a)]
    if eksik and oneri is None:
        oneri = oneri_uret(bilgi, yapay_zeka_ile=False)
    for alan in eksik:
        if oneri and oneri.get(alan):
            sonuc[alan] = oneri[alan]
    return {a: d for a, d in sonuc.items() if a in FIRMA_BILGILERI or a in SINIF_ALANLARI}, oneri


def _ayni_ad_var(liste: str, ad: str, haric: int | None = None) -> bool:
    return Firma.objects.filter(liste=liste, ad=ad).exclude(pk=haric).exists()


def firma_olustur(veri: dict, kim: str) -> Firma:
    # Gönderilen sınıflandırma alanları (boş da olsa) ekibin cevabıdır; yalnızca gönderilmeyenler önerilir
    cevap = {a: veri[a] for a in ONERI_ALANLARI if a in veri}
    bilgi, _ = siniflandirmayi_uygula({a: None for a in FIRMA_BILGILERI} | firma_bilgileri(veri), cevap)
    if not bilgi["liste"] or not bilgi["ad"]:
        raise GecersizVeri("Liste ve firma adı gerekli.")
    if _ayni_ad_var(bilgi["liste"], bilgi["ad"]):
        raise GecersizVeri("Bu listede aynı adla bir firma zaten var.")
    return Firma.objects.create(**bilgi, guncelleyen=kim)


@transaction.atomic
def firma_bilgisi_guncelle(firma_id: int, bilgi: dict, kim: str) -> Firma:
    """Ad, e-posta, şehir… (takip alanları değil; onlar firma_guncelle'de)."""
    f = Firma.objects.select_for_update().get(pk=firma_id)
    liste, ad = bilgi.get("liste", f.liste), bilgi.get("ad", f.ad)
    if (liste, ad) != (f.liste, f.ad) and _ayni_ad_var(liste, ad, haric=f.pk):
        raise GecersizVeri("Bu listede aynı adla bir firma zaten var.")
    for alan, deger in bilgi.items():
        setattr(f, alan, deger)
    f.guncelleyen = kim
    f.save()
    return f


@transaction.atomic
def firma_sil(firma_id: int, kim: str) -> None:
    """Firmayı notlarıyla siler; kimin sildiği geçmişte kalır. Bağlı site kaydının takibi silinmez."""
    f = Firma.objects.select_for_update().get(pk=firma_id)
    Gecmis.objects.create(kayit=f"firma:{f.pk}", alan="silindi", eski=f"{f.ad} ({f.get_liste_display()})", kim=kim)
    f.delete()


def firmalari_ice_aktar(satirlar: list[dict], kim: str, deneme: bool = False, duzeltmeler: dict | None = None) -> dict:
    """
    Excel'den okunan firmaları yükler (excel.firmalari_oku çıktısı). Yeni firmalar eklenir; var olanların
    yalnızca dolu gelen bilgileri güncellenir ve yeni etiketleri eklenir. Ekibin girdiği durum, sorumlu,
    sonraki adım ve notlara dokunulmaz. deneme=True: hiçbir şey kaydedilmez, yalnızca özet döner.
    Yeni firmalar otomatik sınıflandırılır (siniflandir.py); öneriler ve sorulacaklar ozet["siniflandirma"]'da.
    duzeltmeler: {firma adı: {kategori, alanlar, seviye, ozet, eposta, telefon, sehir}}, ekibin cevapları.
    """
    ozet = {"toplam": len(satirlar), "eklenen": [], "guncellenen": [], "ayni": 0, "siniflandirma": []}
    duzeltmeler = duzeltmeler if isinstance(duzeltmeler, dict) else {}
    # Deneme yüklemesinde yeni firmalar için öneri (Claude açıksa paralel); gerçek yüklemede ekibin cevapları kullanılır
    onceden: dict[str, dict] = {}
    if deneme:
        yeniler = []
        for s in satirlar:
            b = firma_bilgileri({a: s.get(a) for a in FIRMA_BILGILERI})
            if b.get("ad") and b.get("liste") and not Firma.objects.filter(liste=b["liste"], ad=b["ad"]).exists():
                yeniler.append(b)
        kurallar = [oneri_uret(b, yapay_zeka_ile=False) for b in yeniler]
        if yapay_zeka.acik_mi():
            metinler = [" ".join(str(b.get(a) or "") for a in ("ek_bilgi", "faaliyet", "cozum_alani")) for b in yeniler]
            bilinen = notlar.bilinen_kayitlar()
            claude = yapay_zeka.toplu_oner([(b, k, notlar.adaylar_bul(m, bilinen)) for b, k, m in zip(yeniler, kurallar, metinler)])
        else:
            claude = [None] * len(yeniler)
        onceden = {b["ad"]: c or k for b, k, c in zip(yeniler, kurallar, claude)}
    with transaction.atomic():
        for s in satirlar:
            bilgi = firma_bilgileri({a: s.get(a) for a in FIRMA_BILGILERI})
            if bilgi.get("liste") is None or not bilgi.get("ad"):
                raise GecersizVeri(f"Liste ya da ad eksik: {s.get('ad') or '?'}")
            etiketler = _etiketler(s.get("etiketler") or [])
            f = Firma.objects.filter(liste=bilgi["liste"], ad=bilgi["ad"]).first()
            if f is None:
                durum = s.get("durum") if s.get("durum") in Durum.values else Durum.GECILECEK
                kayit, oneri = siniflandirmayi_uygula(
                    {a: None for a in FIRMA_BILGILERI} | bilgi, duzeltmeler.get(bilgi["ad"]), onceden.get(bilgi["ad"])
                )
                Firma.objects.create(**kayit, durum=durum, etiketler=etiketler, guncelleyen=kim)
                ozet["eklenen"].append(bilgi["ad"])
                if deneme and oneri:
                    ozet["siniflandirma"].append(
                        {"ad": bilgi["ad"], "liste": bilgi["liste"], "faaliyet": bilgi.get("faaliyet") or "", "web": bilgi.get("web") or "", **oneri}
                    )
                continue
            degisen = {a: d for a, d in bilgi.items() if d is not None and getattr(f, a) != d}
            yeni_etiketler = sorted(set(f.etiketler) | set(etiketler))
            if degisen:
                firma_bilgisi_guncelle(f.pk, degisen, kim)
            if yeni_etiketler != sorted(f.etiketler):
                # Etiket ortak alandır: bağlı site kaydına da yansısın, geçmişe yazılsın
                firma_guncelle(f.pk, {"etiketler": yeni_etiketler}, kim)
            if degisen or yeni_etiketler != sorted(f.etiketler):
                ozet["guncellenen"].append(bilgi["ad"])
            else:
                ozet["ayni"] += 1
        if deneme:
            transaction.set_rollback(True)
    return ozet


# --- Notlar ------------------------------------------------------------------


def _not_metni(metin) -> str:
    metin = _metin_ya_da_bos(metin)
    if not metin:
        raise GecersizVeri("Not boş olamaz.")
    return metin


def kayit_notu_ekle(kayit: str, metin, kim: str) -> KayitNotu:
    return KayitNotu.objects.create(kayit=kayit_kimligi(kayit), metin=_not_metni(metin), yazar=kim)


def firma_notu_ekle(firma_id: int, metin, kim: str) -> FirmaNotu:
    """Notu ekler; notta adı geçen site kayıtları ve yatırımlar firmanın ilişki/yatırım listesine eklenir (kurallarla)."""
    with transaction.atomic():
        f = Firma.objects.select_for_update().get(pk=firma_id)
        n = FirmaNotu.objects.create(firma=f, metin=_not_metni(metin), yazar=kim)
        bulunan = notlar.notlardan_cikar({"ad": f.ad, "notlar": n.metin})
        iliskiler = notlar.birlestir(f.iliskiler or [], bulunan["iliskiler"], notlar.iliski_anahtari)
        yatirimlar = notlar.birlestir(f.yatirimlar or [], bulunan["yatirimlar"], notlar.yatirim_anahtari)
        if iliskiler != (f.iliskiler or []) or yatirimlar != (f.yatirimlar or []):
            f.iliskiler, f.yatirimlar = iliskiler, yatirimlar
            f.save(update_fields=["iliskiler", "yatirimlar", "guncellendi"])
    return n


def notu_sil(model, not_id: int, kim: str) -> bool:
    """Yalnızca yazarı silebilir. Silindiyse True."""
    silinen, _ = model.objects.filter(pk=not_id, yazar=kim).delete()
    return silinen > 0


# --- Değişiklik damgası (önyüzün yoklaması için) -----------------------------


def damga() -> str:
    """Takip verisi değişince değişen kısa değer; önyüz ETag olarak kullanır, değişmediyse 304 döner."""
    parcalar = []
    for model, alan in (
        (KayitTakip, "guncellendi"),
        (Firma, "guncellendi"),
        (KayitNotu, "id"),
        (FirmaNotu, "id"),
        (Gecmis, "id"),
    ):
        ozet = model.objects.aggregate(n=Count("pk"), son=Max(alan))
        son = ozet["son"]
        parcalar.append(f"{ozet['n']}:{son.timestamp() if hasattr(son, 'timestamp') else son}")
    return "|".join(parcalar)


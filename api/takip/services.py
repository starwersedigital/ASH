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


FIRMA_BILGILERI = ("liste", "ad", "faaliyet", "cozum_alani", "eposta", "kisi", "sehir", "web", "ek_bilgi")


def firma_olustur(veri: dict, kim: str) -> Firma:
    bilgi = {a: _metin_ya_da_bos(veri.get(a)) for a in FIRMA_BILGILERI}
    if bilgi["liste"] not in Liste.values:
        raise GecersizVeri("Geçersiz liste.")
    if not bilgi["ad"]:
        raise GecersizVeri("Firma adı gerekli.")
    if Firma.objects.filter(liste=bilgi["liste"], ad=bilgi["ad"]).exists():
        raise GecersizVeri("Bu listede aynı adla bir firma zaten var.")
    return Firma.objects.create(**bilgi, guncelleyen=kim)


# --- Notlar ------------------------------------------------------------------


def _not_metni(metin) -> str:
    metin = _metin_ya_da_bos(metin)
    if not metin:
        raise GecersizVeri("Not boş olamaz.")
    return metin


def kayit_notu_ekle(kayit: str, metin, kim: str) -> KayitNotu:
    return KayitNotu.objects.create(kayit=kayit_kimligi(kayit), metin=_not_metni(metin), yazar=kim)


def firma_notu_ekle(firma_id: int, metin, kim: str) -> FirmaNotu:
    return FirmaNotu.objects.create(firma=Firma.objects.get(pk=firma_id), metin=_not_metni(metin), yazar=kim)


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


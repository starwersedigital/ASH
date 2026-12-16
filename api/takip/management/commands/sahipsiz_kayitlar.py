"""
Sitede artık karşılığı olmayan ekip verisini bulur (takip durumu, notlar, geçmiş, iletişim bilgisi).

Kayıt kimlikleri içerik dosyalarının adından gelir; dosya taşınır ya da yeniden adlandırılırsa
sunucudaki satırlar sessizce kopar (2026-12'de yurt dışı kimlikleri "afrika/x" → "x" olunca
201 iletişim bilgisi böyle görünmez olmuştu). Yayın betiği her gönderimden sonra bunu çalıştırır.

    manage.py sahipsiz_kayitlar                 # yalnızca rapor
    manage.py sahipsiz_kayitlar --duzelt        # tek ve kesin eşleşeni yeni kimliğe taşı

Geçerli kimlikler takip/gecerli_kayitlar.json'dan okunur (yayın betiği derlenmiş siteden üretir).
Eşleştirme: aynı türde, son parçası (klasörsüz dosya adı) aynı olan tek bir geçerli kimlik varsa.
"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from takip.models import Gecmis, Iletisim, KayitNotu, KayitTakip

DOSYA = Path(__file__).resolve().parents[2] / "gecerli_kayitlar.json"
# Yalnızca site içeriğinden gelen türler denetlenir (firma: ekibin kendi kayıtlarıdır)
TURLER = ("aktor", "akademisyen", "yurtdisi", "takvim", "yatirim", "universite")


def _son_parca(kayit: str) -> str:
    tur, _, kimlik = kayit.partition(":")
    return f"{tur}:{kimlik.rsplit('/', 1)[-1]}"


class Command(BaseCommand):
    help = "Sitede karşılığı kalmamış takip/not/geçmiş/iletişim satırlarını raporlar (--duzelt ile taşır)"

    def add_arguments(self, parser):
        parser.add_argument("--duzelt", action="store_true", help="Kesin eşleşenleri yeni kimliğe taşı")
        parser.add_argument("--dosya", default=str(DOSYA))

    def handle(self, duzelt=False, dosya=str(DOSYA), **_):
        try:
            gecerli = set(json.load(open(dosya, encoding="utf-8")))
        except FileNotFoundError:
            raise CommandError(f"{dosya} yok: önce yayın betiğiyle üretilmeli")
        if len(gecerli) < 100:
            # Bozuk/eksik listeyle bütün veriyi "sahipsiz" saymamak için
            raise CommandError(f"Geçerli kimlik listesi şüpheli derecede kısa ({len(gecerli)})")
        sonaGore: dict[str, list[str]] = {}
        for k in gecerli:
            sonaGore.setdefault(_son_parca(k), []).append(k)

        toplam = tasinan = 0
        for model in (KayitTakip, KayitNotu, Gecmis, Iletisim):
            sahipsiz = sorted(
                {
                    k
                    for k in model.objects.values_list("kayit", flat=True)
                    if k and k.split(":", 1)[0] in TURLER and k not in gecerli
                }
            )
            if not sahipsiz:
                continue
            toplam += len(sahipsiz)
            self.stdout.write(self.style.WARNING(f"{model.__name__}: sitede karşılığı olmayan {len(sahipsiz)} kimlik"))
            for eski in sahipsiz:
                adaylar = sonaGore.get(_son_parca(eski), [])
                yeni = adaylar[0] if len(adaylar) == 1 else None
                self.stdout.write(f"  {eski}" + (f" → {yeni}" if yeni else "  (eşleşme yok)"))
                if duzelt and yeni:
                    tasinan += self._tasi(model, eski, yeni)

        if not toplam:
            self.stdout.write(self.style.SUCCESS("Sahipsiz kayıt yok"))
        elif duzelt:
            self.stdout.write(self.style.SUCCESS(f"{tasinan} satır yeni kimliğe taşındı"))
        else:
            self.stdout.write("Taşımak için: manage.py sahipsiz_kayitlar --duzelt")

    @transaction.atomic
    def _tasi(self, model, eski: str, yeni: str) -> int:
        if model in (KayitTakip, Iletisim):
            # kimlik birincil anahtar: hedefte zaten satır varsa ona dokunma (ekibin yeni verisi olabilir)
            if model.objects.filter(kayit=yeni).exists():
                self.stdout.write(self.style.WARNING(f"    {yeni} zaten var, {eski} olduğu gibi bırakıldı"))
                return 0
            satir = model.objects.get(kayit=eski)
            satir.pk = yeni
            satir.kayit = yeni
            satir.save(force_insert=True)
            model.objects.filter(kayit=eski).delete()
            return 1
        return model.objects.filter(kayit=eski).update(kayit=yeni)

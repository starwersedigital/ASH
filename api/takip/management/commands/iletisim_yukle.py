"""Toplu iletişim bilgisi yükler: {"aktor:x": {"eposta": "...", "telefon": "...", "kaynak": "..."}, ...}.
Ekibin elle düzelttiği kayıtlar (elle=True) korunur."""

import json

from django.core.management.base import BaseCommand

from takip.models import Iletisim


class Command(BaseCommand):
    help = "İletişim bilgilerini JSON dosyasından yükler"

    def add_arguments(self, parser):
        parser.add_argument("dosya")

    def handle(self, dosya, **_):
        veri = json.load(open(dosya, encoding="utf-8"))
        yeni = guncel = atlanan = 0
        for kayit, d in veri.items():
            i, olustu = Iletisim.objects.get_or_create(kayit=kayit[:200])
            if not olustu and i.elle:
                atlanan += 1
                continue
            i.eposta = (d.get("eposta") or "")[:500]
            i.telefon = (d.get("telefon") or "")[:200]
            i.kaynak = (d.get("kaynak") or "")[:500]
            i.save()
            yeni += olustu
            guncel += not olustu
        self.stdout.write(f"yeni {yeni}, güncellenen {guncel}, elle düzeltildiği için atlanan {atlanan}")

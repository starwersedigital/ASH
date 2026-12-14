"""
E-posta şablonlarını gerçek gönderimle dener ya da önizleme dosyası yazar:

    python manage.py eposta_dene ad@ornek.com                 # bütün şablonlar, örnek verilerle
    python manage.py eposta_dene ad@ornek.com --sablon hos_geldin
    python manage.py eposta_dene --onizle /tmp/eposta         # göndermeden .html dosyası yazar

Giriş bağlantısı şablonundaki bağlantı örnektir (gerçek giriş anahtarı değildir).
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from takip import eposta

ORNEK = {
    "giris_baglantisi": {"ad": "", "baglanti": None, "dakika": 30},
    "hos_geldin": {"ad": "", "eposta": None, "yonetici": True},
    "parola_bilgisi": {"ad": "", "eposta": None, "parola": "ORNEK-PAROLA-12345"},
    "cozum_alindi": {"ad": "Ayşe Yılmaz", "problem": "Örnek problem: OSB'de atık ısının değerlendirilmesi"},
    "cozum_geldi": {
        "problem": "Örnek problem: OSB'de atık ısının değerlendirilmesi",
        "gonderen": "Ayşe Yılmaz",
        "gonderen_eposta": "ayse@ornek.com",
        "kurum": "Örnek Enerji A.Ş.",
        "aciklama": "Isı pompası ve bölgesel ısıtma hattıyla çözüm önerisi ekte.",
        "dosya_adi": "cozum-onerisi.pdf",
    },
}


class Command(BaseCommand):
    help = "E-posta şablonlarını dener."

    def add_arguments(self, parser):
        parser.add_argument("alici", nargs="?")
        parser.add_argument("--sablon", choices=sorted(eposta.SABLONLAR))
        parser.add_argument("--onizle", metavar="KLASOR", help="Göndermeden HTML önizleme yaz")

    def handle(self, *args, alici, sablon, onizle, **options):
        if not alici and not onizle:
            raise CommandError("Alıcı e-posta ya da --onizle KLASOR verin.")
        for ad in [sablon] if sablon else sorted(eposta.SABLONLAR):
            baglam = dict(ORNEK[ad])
            if "baglanti" in baglam:
                baglam["baglanti"] = f"{settings.SITE_URL}/takip/?giris=ORNEK-DENEME-BAGLANTISI"
            if "eposta" in baglam:
                baglam["eposta"] = alici or "ad.soyad@ornek.com"
            mesaj = eposta.olustur(ad, alici or "ad.soyad@ornek.com", baglam)
            if onizle:
                klasor = Path(onizle)
                klasor.mkdir(parents=True, exist_ok=True)
                (klasor / f"{ad}.html").write_text(mesaj.alternatives[0][0], encoding="utf-8")
                (klasor / f"{ad}.txt").write_text(mesaj.body, encoding="utf-8")
                self.stdout.write(f"{ad}: {klasor / ad}.html")
            else:
                mesaj.send()
                self.stdout.write(f"{ad}: {alici} adresine gönderildi")

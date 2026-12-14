"""
E-posta gönderilemediğinde ekip üyesine elle iletilecek giriş bağlantısı üretir:

    docker compose exec api python manage.py giris_baglantisi ad.soyad@ornek.com

Bağlantı GIRIS_BAGLANTISI_SURESI (30 dk) geçerli ve tek kullanımlıktır; e-postayla gidenle aynıdır.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from takip import giris


class Command(BaseCommand):
    help = "Ekip üyesi için tek kullanımlık giriş bağlantısı yazdırır."

    def add_arguments(self, parser):
        parser.add_argument("eposta")

    def handle(self, *args, eposta, **options):
        kullanici = get_user_model().objects.filter(username=eposta.strip().lower(), is_active=True).first()
        if kullanici is None:
            raise CommandError(f"{eposta} ekipte değil (önce: manage.py ekip_ekle {eposta}).")
        dakika = settings.GIRIS_BAGLANTISI_SURESI // 60
        self.stdout.write(f"{giris.baglanti_uret(kullanici)}\n({dakika} dakika geçerli, tek kullanımlık)")

"""Ekibe üye ekler (ya da yeniden etkinleştirir): python manage.py ekip_ekle ad.soyad@ornek.com --ad "Ad Soyad"

--davet yeni üyeye "ekibe hoş geldiniz" e-postası gönderir (templates/eposta/hos_geldin.*).
Üye parolayla ya da e-postayla gelen bağlantıyla girer. --yonetici yönetim paneline (/api/admin/)
erişim verir (panel parolayla girilir: python manage.py changepassword <e-posta>).
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

from takip import eposta as eposta_modulu


class Command(BaseCommand):
    help = "Ekibe üye ekler."

    def add_arguments(self, parser):
        parser.add_argument("epostalar", nargs="+")
        parser.add_argument("--ad", default="", help="Tek e-posta eklenirken görünen ad")
        parser.add_argument("--yonetici", action="store_true", help="Yönetim paneline erişim")
        parser.add_argument("--davet", action="store_true", help="Hoş geldiniz e-postası gönder")
        parser.add_argument("--cikar", action="store_true", help="Üyeyi ekipten çıkar (geçmişi korunur)")

    def handle(self, *args, epostalar, ad, yonetici, cikar, davet, **kwargs):
        User = get_user_model()
        for ham in epostalar:
            eposta = ham.strip().lower()
            try:
                validate_email(eposta)
            except ValidationError as e:
                raise CommandError(f"Geçersiz e-posta: {ham}") from e
            if cikar:
                n = User.objects.filter(username=eposta).update(is_active=False)
                self.stdout.write(f"{eposta}: {'çıkarıldı' if n else 'zaten ekipte değil'}")
                continue
            kullanici, yeni = User.objects.get_or_create(username=eposta, defaults={"email": eposta})
            kullanici.email = eposta
            kullanici.is_active = True
            if ad and len(epostalar) == 1:
                kullanici.first_name = ad
            if yonetici:
                kullanici.is_staff = kullanici.is_superuser = True
            if yeni:
                kullanici.set_unusable_password()
            kullanici.save()
            self.stdout.write(f"{eposta}: {'eklendi' if yeni else 'güncellendi'}{' (yönetici)' if yonetici else ''}")
            if davet:
                eposta_modulu.hos_geldin_gonder(kullanici)
                self.stdout.write(f"{eposta}: hoş geldiniz e-postası gönderildi")

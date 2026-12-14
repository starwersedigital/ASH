"""
Sitenin gönderdiği e-postalar. Her e-posta iki şablondan oluşur: templates/eposta/<ad>.html (logolu
görünüm) ve <ad>.txt (düz metin; HTML göstermeyen istemciler ve spam filtreleri için).

    eposta.gonder("giris_baglantisi", "ad@ornek.com", "Konu", {"baglanti": ...})

Ortak bağlam: site_url, takip_url, admin_url, konu.
"""

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

SABLONLAR = {
    "giris_baglantisi": "Sürdürülebilirlik Ekosistemi Haritası · ekip girişi",
    "hos_geldin": "Sürdürülebilirlik Ekosistemi Haritası ekibine hoş geldiniz",
    "parola_bilgisi": "Sürdürülebilirlik Ekosistemi Haritası · giriş bilgileriniz",
    "cozum_alindi": "Askıda problem · çözümünüz bize ulaştı",
    "cozum_geldi": "Askıda probleme yeni çözüm geldi",
}
ONIZLEMELER = {
    "giris_baglantisi": "Ekip girişi bağlantınız: tek kullanımlık, kısa süreli.",
    "hos_geldin": "Takip terminaline nasıl gireceğiniz bu e-postada.",
    "parola_bilgisi": "Ekip girişi için kullanıcı adınız ve parolanız.",
    "cozum_alindi": "Gönderdiğiniz çözüm NetZero TEKMER ekibine ulaştı.",
    "cozum_geldi": "Yeni bir çözüm dosyası incelenmeyi bekliyor.",
}


def olustur(sablon: str, alici: str, baglam: dict | None = None) -> EmailMultiAlternatives:
    if sablon not in SABLONLAR:
        raise ValueError(f"Bilinmeyen e-posta şablonu: {sablon}")
    konu = SABLONLAR[sablon]
    tam = {
        "site_url": settings.SITE_URL,
        "takip_url": f"{settings.SITE_URL}/takip/",
        "admin_url": f"{settings.SITE_URL}/api/admin/",
        "konu": konu,
        "onizleme": ONIZLEMELER[sablon],
        **(baglam or {}),
    }
    mesaj = EmailMultiAlternatives(
        subject=konu,
        body=render_to_string(f"eposta/{sablon}.txt", tam),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[alici],
    )
    mesaj.attach_alternative(render_to_string(f"eposta/{sablon}.html", tam), "text/html")
    return mesaj


def gonder(sablon: str, alici: str, baglam: dict | None = None) -> None:
    olustur(sablon, alici, baglam).send()


def hos_geldin_gonder(kullanici) -> None:
    gonder(
        "hos_geldin",
        kullanici.email or kullanici.username,
        {"ad": kullanici.first_name, "eposta": kullanici.username, "yonetici": kullanici.is_staff},
    )

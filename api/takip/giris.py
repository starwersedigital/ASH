"""
E-postayla giriş (parolasız). Akış:

1. POST /api/giris/ {eposta}: e-posta ekipteyse imzalı, süreli, tek kullanımlık bir anahtar içeren bağlantı
   gönderilir: <site>/takip/?giris=<anahtar>. Ekipte olmayan e-postaya da aynı yanıt döner (kimin ekipte
   olduğu dışarıdan öğrenilemez).
2. Bağlantı sitenin /takip/ sayfasını açar; sayfadaki kod anahtarı POST /api/giris/dogrula/'ya gönderir ve
   oturum açılır. Bağlantı doğrudan API'ye gitmez: e-posta servislerinin güvenlik taraması bağlantıyı
   önceden açarsa (GET) tek kullanımlık anahtar harcanmasın.

Tek kullanım: anahtar kullanıcının son giriş zamanını içerir; giriş yapılınca last_login değişir ve aynı
anahtar bir daha geçmez.
"""

import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.cache import cache
from django.core.mail import send_mail

log = logging.getLogger(__name__)

TUZ = "takip.giris"
# Aynı e-postaya 15 dakikada en çok bu kadar bağlantı
SINIR = 5
SINIR_SURESI = 15 * 60

# Ekip araçlarının yalnızca ekip üyesinde yüklenmesi için tarayıcıya ipucu (gizli değil; yetki oturumdadır)
IPUCU_CEREZI = "harita_ekip"


def _son_giris(kullanici) -> str:
    return kullanici.last_login.isoformat() if kullanici.last_login else "-"


def baglanti_uret(kullanici) -> str:
    """Tek kullanımlık giriş bağlantısı (ilk girişte last_login değişir, bağlantı geçersizleşir)."""
    anahtar = signing.dumps({"k": kullanici.pk, "s": _son_giris(kullanici)}, salt=TUZ, compress=True)
    return f"{settings.SITE_URL}/takip/?giris={anahtar}"


def baglanti_gonder(eposta: str) -> None:
    eposta = (eposta or "").strip().lower()
    if not eposta or "@" not in eposta:
        return
    sayac = f"giris:{eposta}"
    if cache.get(sayac, 0) >= SINIR:
        log.warning("Giriş bağlantısı sınırı aşıldı: %s", eposta)
        return
    cache.set(sayac, cache.get(sayac, 0) + 1, SINIR_SURESI)

    kullanici = get_user_model().objects.filter(username=eposta, is_active=True).first()
    if kullanici is None:
        log.info("Ekipte olmayan e-postaya giriş isteği: %s", eposta)
        return
    baglanti = baglanti_uret(kullanici)
    dakika = settings.GIRIS_BAGLANTISI_SURESI // 60
    send_mail(
        subject="Sürdürülebilirlik Ekosistemi Haritası · ekip girişi",
        message=(
            f"Merhaba{(' ' + kullanici.first_name) if kullanici.first_name else ''},\n\n"
            f"Sürdürülebilirlik Ekosistemi Haritası ekip girişi için bağlantınız:\n\n{baglanti}\n\n"
            f"Bağlantı {dakika} dakika geçerlidir ve bir kez kullanılabilir. Bu isteği siz yapmadıysanız "
            "e-postayı yok sayabilirsiniz.\n"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[eposta],
    )


def anahtari_coz(anahtar: str):
    """Geçerliyse kullanıcıyı, değilse None döner."""
    try:
        veri = signing.loads(anahtar or "", salt=TUZ, max_age=settings.GIRIS_BAGLANTISI_SURESI)
    except signing.BadSignature:
        return None
    kullanici = get_user_model().objects.filter(pk=veri.get("k"), is_active=True).first()
    if kullanici is None or veri.get("s") != _son_giris(kullanici):
        return None
    return kullanici

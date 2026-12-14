"""
Ekip ipucu çerezini (giris.IPUCU_CEREZI) oturumla uyumlu tutar.

Çerez gizli değildir; yalnızca herkese açık sayfalardaki ekip araçlarının (scripts/ekip-yukle.ts) yüklenip
yüklenmeyeceğini söyler. Hangi yoldan girilirse girilsin (bağlantı, parola, yönetim paneli) oturum varsa
çerez konur, oturum düşmüşse silinir; böylece "girişli olduğu halde giriş isteme" olmaz.
"""

from . import giris


class EkipIpucuMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        yanit = self.get_response(request)
        user = getattr(request, "user", None)
        girisli = bool(user and user.is_authenticated and user.is_active)
        cerezde = request.COOKIES.get(giris.IPUCU_CEREZI) == "1"
        # Çıkış ve giriş görünümleri çerezi kendisi ayarlar; onlara dokunma
        if giris.IPUCU_CEREZI in yanit.cookies:
            return yanit
        if girisli:
            # Her istekte süresini oturumla birlikte uzat
            yanit.set_cookie(
                giris.IPUCU_CEREZI,
                "1",
                max_age=request.session.get_expiry_age(),
                samesite="Lax",
                secure=request.is_secure(),
                httponly=False,
            )
        elif cerezde:
            yanit.delete_cookie(giris.IPUCU_CEREZI, samesite="Lax")
        return yanit

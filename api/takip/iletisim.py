"""
Kayıtların iletişim bilgileri (e-posta, telefon): yalnızca giriş yapmış ekip üyesi okur ve düzeltir.
Toplu yükleme: manage.py iletisim_yukle <json>.
"""

import re

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from .models import Iletisim
from .views import _govde, ekip_gerekli


# Toplu toplanan adreslerde ekibin bilmesi gereken durumlar (elle düzeltilenler ekipçe onaylı sayılır)
UCRETSIZ = {
    "gmail.com", "googlemail.com", "hotmail.com", "hotmail.com.tr", "outlook.com", "outlook.com.tr", "live.com",
    "msn.com", "yahoo.com", "yahoo.com.tr", "yandex.com", "yandex.com.tr", "icloud.com", "mail.ru", "proton.me",
}
BASIN_DESTEK = re.compile(r"^(press|media|medya|basin|pr|news|newsroom|presse|communications?|iletisim\.kurumsal|"
                          r"support|destek|help|helpdesk|customercare|customer\.?service|marketing|pazarlama|sales|satis|"
                          r"imprint|impressum|demo)([._-]|$)", re.I)
GENEL = re.compile(r"^(info|bilgi|iletisim|contact|kontakt|contacto|contato|hello|hi|office|ofis|mail|email|hq|admin|"
                   r"secretariat|sekreterya|kurumsal|general|enquiries|inquiries|team|ekip)", re.I)


def uyarilar(i: Iletisim) -> list[str]:
    """Adres(ler) için ekibe gösterilecek uyarılar; akademisyenin kişisel kurumsal adresi olağan sayılır."""
    if i.elle or not i.eposta:
        return []
    sonuc = []
    for adres in re.split(r"\s*[,;]\s*", i.eposta.strip()):
        yerel, _, alan = adres.lower().partition("@")
        if alan in UCRETSIZ:
            sonuc.append(f"{adres}: ücretsiz e-posta servisi, kurumsal adres değil")
        elif BASIN_DESTEK.match(yerel):
            sonuc.append(f"{adres}: basın/destek adresi, genel iletişim adresi değil")
        elif not i.kayit.startswith("akademisyen:") and not GENEL.match(yerel) and re.fullmatch(r"[a-z]+[._][a-z]+", yerel):
            sonuc.append(f"{adres}: kişiye ait olabilir")
    return sonuc


def iletisim_json(i: Iletisim) -> dict:
    return {"eposta": i.eposta, "telefon": i.telefon, "kaynak": i.kaynak, "elle": i.elle, "uyari": uyarilar(i)}


@ekip_gerekli
@require_http_methods(["GET"])
def hepsi(request):
    return JsonResponse({i.kayit: iletisim_json(i) for i in Iletisim.objects.all()})


@ekip_gerekli
@require_http_methods(["PUT"])
def guncelle(request, kayit):
    g = _govde(request)
    i, _ = Iletisim.objects.get_or_create(kayit=kayit[:200])
    i.eposta = str(g.get("eposta", "")).strip()[:500]
    i.telefon = str(g.get("telefon", "")).strip()[:200]
    i.elle = True
    i.save()
    return JsonResponse(iletisim_json(i))

"""
Kayıtların iletişim bilgileri (e-posta, telefon): yalnızca giriş yapmış ekip üyesi okur ve düzeltir.
Toplu yükleme: manage.py iletisim_yukle <json>.
"""

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from .models import Iletisim
from .views import _govde, ekip_gerekli


def iletisim_json(i: Iletisim) -> dict:
    return {"eposta": i.eposta, "telefon": i.telefon, "kaynak": i.kaynak, "elle": i.elle}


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

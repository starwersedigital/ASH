"""
Askıda problem: ekip çözüm aranan bir problemi yayınlar; herkes haritadaki kutudan dosya olarak çözüm gönderir.

Herkese açık:
  GET  /api/askida/                      yayındaki ve süresi geçmemiş problemler
  POST /api/askida/<id>/cozum/           çözüm (multipart: ad, eposta, kurum, aciklama, dosya, onay)
Ekip (giriş gerekli):
  GET/POST        /api/askida/yonetim/                 bütün problemler + çözümler / yeni problem
  PATCH/DELETE    /api/askida/yonetim/<id>/            güncelle (yayına al, kapat) / sil
  GET             /api/askida/cozum/<id>/dosya/        çözüm dosyasını indir
  PATCH           /api/askida/cozum/<id>/              incelendi işareti

Kötüye kullanıma karşı: dosya türü ve boyut sınırı, IP başına saatlik gönderim sınırı, bot tuzağı alanı
("web": insan görmez, doluysa sessizce yok sayılır), KVKK onayı zorunlu.
"""

import datetime as dt
import json
import logging
from pathlib import PurePath
from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from . import eposta
from .models import AskidaProblem, Cozum
from .services import GecersizVeri

log = logging.getLogger(__name__)

AZAMI_BOYUT = 10 * 1024 * 1024
IZINLI_UZANTILAR = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp",
                    ".txt", ".csv", ".zip", ".png", ".jpg", ".jpeg"}
SAATLIK_SINIR = 5


def _hata(mesaj: str, durum: int) -> JsonResponse:
    return JsonResponse({"hata": mesaj}, status=durum)


def _bugun() -> dt.date:
    return timezone.localdate()


def _acik_mi(p: AskidaProblem) -> bool:
    return p.yayinda and (p.son_tarih is None or p.son_tarih >= _bugun())


def _problem_json(p: AskidaProblem) -> dict:
    return {
        "id": p.id,
        "baslik": p.baslik,
        "aciklama": p.aciklama,
        "son_tarih": p.son_tarih.isoformat() if p.son_tarih else None,
    }


def _istemci_ip(request) -> str | None:
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")


# --- Herkese açık -------------------------------------------------------------


@require_http_methods(["GET"])
def acik_problemler(request):
    bugun = _bugun()
    problemler = [p for p in AskidaProblem.objects.filter(yayinda=True) if p.son_tarih is None or p.son_tarih >= bugun]
    yanit = JsonResponse({"problemler": [_problem_json(p) for p in problemler]})
    yanit["Cache-Control"] = "no-cache"
    return yanit


@require_http_methods(["POST"])
def cozum_gonder(request, problem_id: int):
    problem = AskidaProblem.objects.filter(pk=problem_id).first()
    if problem is None or not _acik_mi(problem):
        return _hata("Bu problem artık çözüm kabul etmiyor.", 404)

    # Bot tuzağı: görünmeyen alan doluysa başarılı görünüp kaydetme
    if request.POST.get("web"):
        return JsonResponse({"alindi": True})

    ip = _istemci_ip(request)
    sayac = f"askida-cozum:{ip}"
    if cache.get(sayac, 0) >= SAATLIK_SINIR:
        return _hata("Kısa sürede çok fazla gönderim yapıldı. Bir saat sonra tekrar deneyin.", 429)

    ad = request.POST.get("ad", "").strip()
    adres = request.POST.get("eposta", "").strip().lower()
    kurum = request.POST.get("kurum", "").strip()
    aciklama = request.POST.get("aciklama", "").strip()
    dosya = request.FILES.get("dosya")
    if not ad or len(ad) > 150:
        return _hata("Adınızı yazın.", 400)
    try:
        validate_email(adres)
    except ValidationError:
        return _hata("Geçerli bir e-posta adresi yazın.", 400)
    if len(kurum) > 200 or len(aciklama) > 5000:
        return _hata("Kurum adı ya da açıklama çok uzun.", 400)
    if request.POST.get("onay") != "1":
        return _hata("Kişisel verilerin işlenmesine onay vermeniz gerekiyor.", 400)
    if dosya is None:
        return _hata("Çözüm dosyanızı ekleyin.", 400)
    uzanti = PurePath(dosya.name).suffix.lower()
    if uzanti not in IZINLI_UZANTILAR:
        return _hata("Bu dosya türü kabul edilmiyor. PDF, Office belgesi, görsel ya da ZIP yükleyin.", 400)
    if dosya.size > AZAMI_BOYUT:
        return _hata("Dosya 10 MB'tan büyük olamaz.", 400)

    cozum = Cozum.objects.create(
        problem=problem,
        ad=ad,
        eposta=adres,
        kurum=kurum,
        aciklama=aciklama,
        dosya_adi=PurePath(dosya.name).name[:255],
        dosya_turu=(dosya.content_type or "")[:100],
        boyut=dosya.size,
        dosya=dosya.read(),
        ip=ip,
    )
    cache.set(sayac, cache.get(sayac, 0) + 1, 60 * 60)
    _bildir(cozum)
    return JsonResponse({"alindi": True}, status=201)


def _bildir(cozum: Cozum) -> None:
    """Gönderene teşekkür, ekibe (problemi açan + yöneticiler) haber. E-posta hatası gönderimi bozmasın."""
    p = cozum.problem
    try:
        eposta.gonder("cozum_alindi", cozum.eposta, {"ad": cozum.ad, "problem": p.baslik})
    except Exception:
        log.exception("Çözüm teşekkür e-postası gönderilemedi")
    alicilar = {p.olusturan} if p.olusturan else set()
    alicilar |= set(
        get_user_model().objects.filter(is_active=True, is_staff=True).values_list("username", flat=True)
    )
    for alici in sorted(a for a in alicilar if a):
        try:
            eposta.gonder(
                "cozum_geldi",
                alici,
                {
                    "problem": p.baslik,
                    "gonderen": cozum.ad,
                    "gonderen_eposta": cozum.eposta,
                    "kurum": cozum.kurum,
                    "aciklama": cozum.aciklama,
                    "dosya_adi": cozum.dosya_adi,
                },
            )
        except Exception:
            log.exception("Çözüm bildirimi gönderilemedi: %s", alici)


# --- Ekip ---------------------------------------------------------------------


def _ekip(gorunum):
    def sarmal(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_active:
            return _hata("Giriş gerekli.", 401)
        try:
            return gorunum(request, *args, **kwargs)
        except GecersizVeri as e:
            return _hata(str(e), 400)
        except (AskidaProblem.DoesNotExist, Cozum.DoesNotExist):
            return _hata("Kayıt bulunamadı.", 404)

    sarmal.__name__ = gorunum.__name__
    return sarmal


def _cozum_json(c: Cozum) -> dict:
    return {
        "id": c.id,
        "ad": c.ad,
        "eposta": c.eposta,
        "kurum": c.kurum,
        "aciklama": c.aciklama,
        "dosya_adi": c.dosya_adi,
        "boyut": c.boyut,
        "incelendi": c.incelendi,
        "gonderildi": c.gonderildi.isoformat(),
    }


def _yonetim_json(p: AskidaProblem) -> dict:
    return {
        **_problem_json(p),
        "yayinda": p.yayinda,
        "acik": _acik_mi(p),
        "olusturan": p.olusturan,
        "olusturuldu": p.olusturuldu.isoformat(),
        "cozumler": [_cozum_json(c) for c in p.cozumler.defer("dosya").all()],
    }


def _problem_alanlari(veri: dict, p: AskidaProblem) -> None:
    if "baslik" in veri:
        p.baslik = str(veri["baslik"] or "").strip()[:200]
    if "aciklama" in veri:
        p.aciklama = str(veri["aciklama"] or "").strip()
    if "son_tarih" in veri:
        try:
            p.son_tarih = dt.date.fromisoformat(veri["son_tarih"]) if veri["son_tarih"] else None
        except (TypeError, ValueError) as e:
            raise GecersizVeri("Son tarih geçersiz.") from e
    if "yayinda" in veri:
        p.yayinda = bool(veri["yayinda"])
    if not p.baslik or not p.aciklama:
        raise GecersizVeri("Başlık ve açıklama gerekli.")


def _govde(request) -> dict:
    try:
        veri = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError) as e:
        raise GecersizVeri("Geçersiz JSON.") from e
    if not isinstance(veri, dict):
        raise GecersizVeri("Geçersiz istek.")
    return veri


@require_http_methods(["GET", "POST"])
@_ekip
def yonetim(request):
    if request.method == "POST":
        p = AskidaProblem(olusturan=request.user.username)
        _problem_alanlari(_govde(request), p)
        p.save()
        return JsonResponse(_yonetim_json(p), status=201)
    problemler = AskidaProblem.objects.all()
    return JsonResponse({"problemler": [_yonetim_json(p) for p in problemler]})


@require_http_methods(["PATCH", "DELETE"])
@_ekip
def yonetim_problem(request, problem_id: int):
    p = AskidaProblem.objects.get(pk=problem_id)
    if request.method == "DELETE":
        p.delete()
        return HttpResponse(status=204)
    _problem_alanlari(_govde(request), p)
    p.save()
    return JsonResponse(_yonetim_json(p))


@require_http_methods(["PATCH"])
@_ekip
def yonetim_cozum(request, cozum_id: int):
    c = Cozum.objects.defer("dosya").get(pk=cozum_id)
    veri = _govde(request)
    if "incelendi" in veri:
        c.incelendi = bool(veri["incelendi"])
        c.save(update_fields=["incelendi"])
    return JsonResponse(_cozum_json(c))


@require_http_methods(["GET"])
@_ekip
def cozum_dosyasi(request, cozum_id: int):
    c = Cozum.objects.get(pk=cozum_id)
    # Her zaman indirme olarak ver: tarayıcıda çalıştırılabilir içerik açılmasın
    yanit = HttpResponse(bytes(c.dosya), content_type="application/octet-stream")
    yanit["Content-Disposition"] = _ek_basligi(c.dosya_adi)
    yanit["X-Content-Type-Options"] = "nosniff"
    return yanit


def _ek_basligi(ad: str) -> str:
    guvenli = "".join(ch if ch.isascii() and (ch.isalnum() or ch in "._- ") else "_" for ch in ad) or "cozum"
    return f"attachment; filename=\"{guvenli}\"; filename*=UTF-8''{quote(ad)}"

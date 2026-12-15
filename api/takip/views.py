"""
JSON API. Bütün yanıtlar önyüzün beklediği anahtarlarla döner (src/scripts/api.ts). Yazan her istek CSRF
korumalıdır: önyüz önce /api/ben/'i çağırır (csrftoken çerezi), sonra X-CSRFToken başlığıyla yazar.

Canlı güncelleme yoklamayla yapılır: /api/takip/ ve /api/firmalar/ ETag döner; değişiklik yoksa 304.
"""

import logging
import hashlib
import json
from functools import wraps

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from . import excel, giris, iklim, services
from .models import Firma, FirmaNotu, Gecmis, KayitNotu, KayitTakip
from .services import GecersizVeri

log = logging.getLogger(__name__)

# --- Yardımcılar -------------------------------------------------------------


def _hata(mesaj: str, durum: int) -> JsonResponse:
    return JsonResponse({"hata": mesaj}, status=durum)


def _govde(request) -> dict:
    try:
        veri = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError) as e:
        raise GecersizVeri("Geçersiz JSON.") from e
    if not isinstance(veri, dict):
        raise GecersizVeri("Geçersiz istek.")
    return veri


def ekip_gerekli(gorunum):
    """Giriş yapmış ve etkin ekip üyesi; değilse 401. GecersizVeri → 400."""

    @wraps(gorunum)
    def sarmal(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_active:
            return _hata("Giriş gerekli.", 401)
        try:
            return gorunum(request, *args, **kwargs)
        except GecersizVeri as e:
            return _hata(str(e), 400)
        except (Firma.DoesNotExist, KayitTakip.DoesNotExist):
            return _hata("Kayıt bulunamadı.", 404)

    return sarmal


def _ben(request) -> str:
    return request.user.username


def _etag_ile(request, veri_fn):
    """Veri değişmediyse 304; değiştiyse JSON + ETag."""
    etag = '"' + hashlib.sha1(services.damga().encode()).hexdigest()[:20] + '"'
    if request.headers.get("If-None-Match") == etag:
        yanit = HttpResponse(status=304)
    else:
        yanit = JsonResponse(veri_fn())
    yanit["ETag"] = etag
    yanit["Cache-Control"] = "no-cache, private"
    return yanit


# --- JSON biçimleri (önyüzdeki api.ts türleriyle aynı anahtarlar) -------------


def _iso(d):
    return d.isoformat() if d else None


def takip_json(k: KayitTakip) -> dict:
    return {
        "kayit": k.kayit,
        "durum": k.durum,
        "sorumlu": k.sorumlu,
        "sonraki_adim": k.sonraki_adim,
        "sonraki_tarih": _iso(k.sonraki_tarih),
        "etiketler": k.etiketler,
        "guncelleyen": k.guncelleyen,
        "guncellendi": _iso(k.guncellendi),
    }


def firma_json(f: Firma) -> dict:
    return {
        "id": f.pk,
        "liste": f.liste,
        "ad": f.ad,
        "faaliyet": f.faaliyet,
        "cozum_alani": f.cozum_alani,
        "eposta": f.eposta,
        "kisi": f.kisi,
        "sehir": f.sehir,
        "web": f.web,
        "ek_bilgi": f.ek_bilgi,
        "telefon": f.telefon,
        "kategori": f.kategori,
        "alanlar": f.alanlar,
        "seviye": f.seviye,
        "ozet": f.ozet,
        "iliskiler": f.iliskiler,
        "yatirimlar": f.yatirimlar,
        "durum": f.durum,
        "sorumlu": f.sorumlu,
        "sonraki_adim": f.sonraki_adim,
        "sonraki_tarih": _iso(f.sonraki_tarih),
        "etiketler": f.etiketler,
        "kayit": f.kayit,
        "guncelleyen": f.guncelleyen,
        "guncellendi": _iso(f.guncellendi),
    }


def kayit_notu_json(n: KayitNotu) -> dict:
    return {"id": n.pk, "kayit": n.kayit, "yazar": n.yazar, "metin": n.metin, "olusturuldu": _iso(n.olusturuldu)}


def firma_notu_json(n: FirmaNotu) -> dict:
    return {"id": n.pk, "firma_id": n.firma_id, "yazar": n.yazar, "metin": n.metin, "olusturuldu": _iso(n.olusturuldu)}


def gecmis_json(g: Gecmis) -> dict:
    return {"id": g.pk, "kayit": g.kayit, "alan": g.alan, "eski": g.eski, "yeni": g.yeni, "kim": g.kim, "zaman": _iso(g.zaman)}


def _uyeler() -> list[dict]:
    return [
        {"eposta": u.username, "ad": u.first_name or None}
        for u in get_user_model().objects.filter(is_active=True).order_by("username")
    ]


# --- Oturum ------------------------------------------------------------------


@ensure_csrf_cookie
@require_http_methods(["GET"])
def ben(request):
    """Oturumdaki kullanıcı; CSRF çerezini de verir. Giriş yoksa ekipte=false."""
    u = request.user
    if not u.is_authenticated or not u.is_active:
        return JsonResponse({"eposta": None, "ad": None, "ekipte": False})
    return JsonResponse({"eposta": u.username, "ad": u.first_name or None, "ekipte": True})


@require_http_methods(["POST"])
def giris_iste(request):
    try:
        veri = _govde(request)
    except GecersizVeri as e:
        return _hata(str(e), 400)
    try:
        giris.baglanti_gonder(str(veri.get("eposta", "")))
    except OSError:
        # SMTP'ye ulaşılamadı ya da reddedildi (smtplib hataları OSError'dur); ayrıntı kayıtta
        log.exception("Giriş e-postası gönderilemedi")
        return _hata("Giriş e-postası şu an gönderilemiyor. Biraz sonra tekrar deneyin.", 503)
    # Ekipte olsun olmasın aynı yanıt
    return JsonResponse({"gonderildi": True})


@require_http_methods(["POST"])
def giris_dogrula(request):
    try:
        veri = _govde(request)
    except GecersizVeri as e:
        return _hata(str(e), 400)
    kullanici = giris.anahtari_coz(str(veri.get("anahtar", "")))
    if kullanici is None:
        return _hata("Bağlantının süresi dolmuş ya da daha önce kullanılmış. Yeni bağlantı isteyin.", 400)
    return _oturum_ac(request, kullanici)


def _oturum_ac(request, kullanici) -> JsonResponse:
    login(request, kullanici, backend="django.contrib.auth.backends.ModelBackend")
    yanit = JsonResponse({"eposta": kullanici.username, "ad": kullanici.first_name or None, "ekipte": True})
    yanit.set_cookie(
        giris.IPUCU_CEREZI,
        "1",
        max_age=request.session.get_expiry_age(),
        samesite="Lax",
        secure=request.is_secure(),
        httponly=False,
    )
    return yanit


PAROLA_DENEME_SINIRI = 10  # e-posta başına, 15 dakikada


@require_http_methods(["POST"])
def giris_parola(request):
    """E-posta + parola ile giriş (bağlantılı girişe ek). Hatalı denemeler e-posta başına sınırlıdır."""
    try:
        veri = _govde(request)
    except GecersizVeri as e:
        return _hata(str(e), 400)
    eposta = str(veri.get("eposta", "")).strip().lower()
    parola = str(veri.get("parola", ""))
    sayac = f"parola-deneme:{eposta}"
    if cache.get(sayac, 0) >= PAROLA_DENEME_SINIRI:
        return _hata("Çok fazla hatalı deneme. 15 dakika sonra tekrar deneyin.", 429)
    kullanici = authenticate(request, username=eposta, password=parola)
    if kullanici is None or not kullanici.is_active:
        cache.set(sayac, cache.get(sayac, 0) + 1, 15 * 60)
        return _hata("E-posta ya da parola hatalı.", 400)
    cache.delete(sayac)
    return _oturum_ac(request, kullanici)


@require_http_methods(["POST"])
def cikis(request):
    logout(request)
    yanit = JsonResponse({"cikildi": True})
    yanit.delete_cookie(giris.IPUCU_CEREZI, samesite="Lax")
    return yanit


# --- Site kayıtlarının takibi ------------------------------------------------


@ekip_gerekli
@require_http_methods(["GET"])
def takip_verisi(request):
    """Liste, kurum sayfası ve harita için her şey: takip, notlar, geçmiş, bağlı firmalar ve notları, üyeler."""

    def veri():
        bagli = list(Firma.objects.exclude(kayit__isnull=True).exclude(kayit=""))
        return {
            "takip": [takip_json(k) for k in KayitTakip.objects.all()],
            "notlar": [kayit_notu_json(n) for n in KayitNotu.objects.all()],
            "gecmis": [gecmis_json(g) for g in Gecmis.objects.all()[:5000]],
            "firmalar": [{"id": f.pk, "liste": f.liste, "ad": f.ad, "kayit": f.kayit} for f in bagli],
            "firmaNotlari": [firma_notu_json(n) for n in FirmaNotu.objects.filter(firma__in=bagli)],
            "uyeler": _uyeler(),
        }

    return _etag_ile(request, veri)


@ekip_gerekli
@require_http_methods(["PUT", "PATCH"])
def takip_kaydet(request, kayit):
    degisiklik = services.takip_degisikligi(_govde(request))
    return JsonResponse(takip_json(services.takip_kaydet(kayit, degisiklik, _ben(request))))


@ekip_gerekli
@require_http_methods(["POST"])
def kayit_notu_ekle(request, kayit):
    n = services.kayit_notu_ekle(kayit, _govde(request).get("metin"), _ben(request))
    return JsonResponse(kayit_notu_json(n), status=201)


@ekip_gerekli
@require_http_methods(["DELETE"])
def kayit_notu_sil(request, not_id):
    if not services.notu_sil(KayitNotu, not_id, _ben(request)):
        return _hata("Not bulunamadı ya da size ait değil.", 404)
    return HttpResponse(status=204)


# --- Excel firmaları (/takip) ------------------------------------------------


@ekip_gerekli
@require_http_methods(["GET", "POST"])
def firmalar(request):
    if request.method == "POST":
        return JsonResponse(firma_json(services.firma_olustur(_govde(request), _ben(request))), status=201)

    def veri():
        not_sayilari = dict(FirmaNotu.objects.values_list("firma_id").annotate(n=Count("pk")))
        return {"firmalar": [firma_json(f) for f in Firma.objects.all()], "notSayilari": not_sayilari}

    return _etag_ile(request, veri)


@ekip_gerekli
@require_http_methods(["PATCH", "DELETE"])
def firma_guncelle(request, firma_id):
    """PATCH: takip alanları, eşleştirme (kayit) ve/veya firma bilgileri (ad, e-posta…). DELETE: sil."""
    if request.method == "DELETE":
        services.firma_sil(firma_id, _ben(request))
        return HttpResponse(status=204)
    veri = _govde(request)
    bilgi = services.firma_bilgileri(veri)
    degisiklik = services.takip_degisikligi(veri)
    if "kayit" in veri:
        degisiklik["kayit"] = services.kayit_kimligi(veri["kayit"]) if veri["kayit"] else None
    with transaction.atomic():
        if bilgi:
            services.firma_bilgisi_guncelle(firma_id, bilgi, _ben(request))
        f = services.firma_guncelle(firma_id, degisiklik, _ben(request)) if degisiklik else Firma.objects.get(pk=firma_id)
    return JsonResponse(firma_json(f))


EXCEL_SINIRI = 10 * 1024 * 1024


@ekip_gerekli
@require_http_methods(["POST"])
def firma_excel_yukle(request):
    """Toplu yükleme: multipart "dosya" (.xlsx). ?deneme=1 ile yalnızca özet döner, kaydetmez."""
    dosya = request.FILES.get("dosya")
    if dosya is None:
        raise GecersizVeri("Excel dosyası seçin.")
    if dosya.size > EXCEL_SINIRI:
        raise GecersizVeri("Dosya en çok 10 MB olabilir.")
    satirlar = excel.firmalari_oku(dosya.read(), varsayilan_liste=request.POST.get("liste") or None)
    try:
        duzeltmeler = json.loads(request.POST.get("duzeltmeler") or "{}")
    except ValueError as e:
        raise GecersizVeri("Sınıflandırma cevapları okunamadı.") from e
    ozet = services.firmalari_ice_aktar(satirlar, _ben(request), deneme=request.GET.get("deneme") == "1", duzeltmeler=duzeltmeler)
    return JsonResponse(ozet)


@ekip_gerekli
@require_http_methods(["POST"])
def firma_siniflandir(request):
    """Tek firma için öneri: kategori, alanlar, il, seviye, tek cümlelik özet ve sorulacaklar. Kaydetmez."""
    veri = _govde(request)
    if not isinstance(veri.get("ad"), str) or not veri["ad"].strip():
        raise GecersizVeri("Firma adı gerekli.")
    return JsonResponse(services.oneri_uret({k: v for k, v in veri.items() if isinstance(v, str)}))


@ekip_gerekli
@require_http_methods(["GET"])
def firma_sablonu(request):
    yanit = HttpResponse(excel.sablon_uret(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    yanit["Content-Disposition"] = 'attachment; filename="firma-yukleme-sablonu.xlsx"'
    return yanit


@ekip_gerekli
@require_http_methods(["GET"])
def firma_akisi(request, firma_id):
    """Firmanın ayrıntı penceresi: kendi notları, bağlı site kaydının notları, ikisinin geçmişi."""
    f = Firma.objects.get(pk=firma_id)
    anahtarlar = [f"firma:{f.pk}", *([f.kayit] if f.kayit else [])]
    return JsonResponse(
        {
            "notlar": [firma_notu_json(n) for n in f.notlar.all()],
            "kayitNotlari": [kayit_notu_json(n) for n in KayitNotu.objects.filter(kayit=f.kayit)] if f.kayit else [],
            "gecmis": [gecmis_json(g) for g in Gecmis.objects.filter(kayit__in=anahtarlar)],
        }
    )


@ekip_gerekli
@require_http_methods(["POST"])
def firma_notu_ekle(request, firma_id):
    n = services.firma_notu_ekle(firma_id, _govde(request).get("metin"), _ben(request))
    return JsonResponse(firma_notu_json(n), status=201)


@ekip_gerekli
@require_http_methods(["DELETE"])
def firma_notu_sil(request, not_id):
    if not services.notu_sil(FirmaNotu, not_id, _ben(request)):
        return _hata("Not bulunamadı ya da size ait değil.", 404)
    return HttpResponse(status=204)


# --- Herkese açık: ana sayfanın iklim ve su kartı -----------------------------


@require_http_methods(["GET"])
def iklim_durumu(request):
    """Giriş gerektirmez. Veri sunucuda 6 saat önbelleklenir; tarayıcı 10 dakika tutabilir."""
    yanit = JsonResponse(iklim.guncel_durum())
    yanit["Cache-Control"] = "public, max-age=600"
    return yanit

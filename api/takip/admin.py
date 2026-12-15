"""Yönetim paneli (/api/admin/): ekip üyeleri Django kullanıcılarıdır; takip verisi burada da görülür."""

from django.contrib import admin

from .models import AskidaProblem, Cozum, Firma, FirmaNotu, Gecmis, KayitNotu, KayitTakip, Iletisim


@admin.register(Firma)
class FirmaAdmin(admin.ModelAdmin):
    list_display = ("ad", "liste", "durum", "sorumlu", "sonraki_tarih", "kayit", "guncellendi")
    list_filter = ("liste", "durum")
    search_fields = ("ad", "faaliyet", "eposta", "sehir", "kayit")


@admin.register(KayitTakip)
class KayitTakipAdmin(admin.ModelAdmin):
    list_display = ("kayit", "durum", "sorumlu", "sonraki_tarih", "guncellendi")
    list_filter = ("durum",)
    search_fields = ("kayit",)


@admin.register(FirmaNotu)
class FirmaNotuAdmin(admin.ModelAdmin):
    list_display = ("firma", "yazar", "olusturuldu")
    search_fields = ("metin", "firma__ad")


@admin.register(KayitNotu)
class KayitNotuAdmin(admin.ModelAdmin):
    list_display = ("kayit", "yazar", "olusturuldu")
    search_fields = ("metin", "kayit")


@admin.register(Gecmis)
class GecmisAdmin(admin.ModelAdmin):
    list_display = ("kayit", "alan", "eski", "yeni", "kim", "zaman")
    list_filter = ("alan",)
    search_fields = ("kayit", "kim")


@admin.register(AskidaProblem)
class AskidaProblemAdmin(admin.ModelAdmin):
    list_display = ("baslik", "yayinda", "son_tarih", "olusturan", "olusturuldu")
    list_filter = ("yayinda",)
    search_fields = ("baslik", "aciklama")


@admin.register(Cozum)
class CozumAdmin(admin.ModelAdmin):
    list_display = ("problem", "ad", "eposta", "kurum", "dosya_adi", "boyut", "incelendi", "gonderildi")
    list_filter = ("incelendi", "problem")
    search_fields = ("ad", "eposta", "kurum", "aciklama")
    exclude = ("dosya",)
    readonly_fields = ("problem", "ad", "eposta", "kurum", "aciklama", "dosya_adi", "dosya_turu", "boyut", "ip", "gonderildi")


@admin.register(Iletisim)
class IletisimAdmin(admin.ModelAdmin):
    list_display = ("kayit", "eposta", "telefon", "elle", "guncellendi")
    search_fields = ("kayit", "eposta", "telefon")

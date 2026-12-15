"""/api/ altındaki adresler. Önyüzde karşılıkları src/scripts/api.ts'tedir."""

from django.urls import path

from . import iletisim, askida, views

urlpatterns = [
    path("ben/", views.ben),
    path("iletisim/", iletisim.hepsi),
    path("iletisim/<str:kayit>/", iletisim.guncelle),
    path("iklim/", views.iklim_durumu),
    path("askida/", askida.acik_problemler),
    path("askida/<int:problem_id>/cozum/", askida.cozum_gonder),
    path("askida/yonetim/", askida.yonetim),
    path("askida/yonetim/<int:problem_id>/", askida.yonetim_problem),
    path("askida/cozum/<int:cozum_id>/", askida.yonetim_cozum),
    path("askida/cozum/<int:cozum_id>/dosya/", askida.cozum_dosyasi),
    path("giris/", views.giris_iste),
    path("giris/dogrula/", views.giris_dogrula),
    path("giris/parola/", views.giris_parola),
    path("cikis/", views.cikis),
    path("takip/", views.takip_verisi),
    path("takip/<str:kayit>/", views.takip_kaydet),
    path("takip/<str:kayit>/notlar/", views.kayit_notu_ekle),
    path("kayit-notlari/<int:not_id>/", views.kayit_notu_sil),
    path("firmalar/", views.firmalar),
    path("firmalar/yukle/", views.firma_excel_yukle),
    path("firmalar/sablon/", views.firma_sablonu),
    path("firmalar/siniflandir/", views.firma_siniflandir),
    path("firmalar/<int:firma_id>/", views.firma_guncelle),
    path("firmalar/<int:firma_id>/akis/", views.firma_akisi),
    path("firmalar/<int:firma_id>/notlar/", views.firma_notu_ekle),
    path("firma-notlari/<int:not_id>/", views.firma_notu_sil),
]

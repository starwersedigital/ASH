"""/api/ altındaki adresler. Önyüzde karşılıkları src/scripts/api.ts'tedir."""

from django.urls import path

from . import views

urlpatterns = [
    path("ben/", views.ben),
    path("iklim/", views.iklim_durumu),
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
    path("firmalar/<int:firma_id>/", views.firma_guncelle),
    path("firmalar/<int:firma_id>/akis/", views.firma_akisi),
    path("firmalar/<int:firma_id>/notlar/", views.firma_notu_ekle),
    path("firma-notlari/<int:not_id>/", views.firma_notu_sil),
]

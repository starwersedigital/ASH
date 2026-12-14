"""Bütün adresler /api/ altında; nginx yalnızca bu öneki Django'ya iletir."""

from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Sürdürülebilirlik Ekosistemi Haritası"
admin.site.site_title = "Sürdürülebilirlik Ekosistemi Haritası"
admin.site.index_title = "Yönetim"

urlpatterns = [
    path("api/admin/", admin.site.urls),
    path("api/", include("takip.urls")),
]

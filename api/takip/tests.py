"""python manage.py test  (yerelde SQLite; sunucuda aynı testler PostgreSQL ile de çalışır)"""

import json
import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from .models import Firma, FirmaNotu, Gecmis, KayitNotu, KayitTakip


def json_istek(client, yontem, adres, veri=None, **ek):
    return getattr(client, yontem)(adres, data=json.dumps(veri or {}), content_type="application/json", **ek)


@override_settings(SITE_URL="https://harita.ornek")
class GirisTesti(TestCase):
    def setUp(self):
        cache.clear()
        get_user_model().objects.create(username="uye@ornek.com", email="uye@ornek.com", first_name="Üye")

    def _baglanti_al(self, eposta="uye@ornek.com"):
        json_istek(self.client, "post", "/api/giris/", {"eposta": eposta})
        return re.search(r"\?giris=(\S+)", mail.outbox[-1].body).group(1)

    def test_ekip_uyesine_baglanti_gider_ve_giris_yapilir(self):
        anahtar = self._baglanti_al("UYE@ornek.com ")
        self.assertIn("https://harita.ornek/takip/?giris=", mail.outbox[0].body)
        yanit = json_istek(self.client, "post", "/api/giris/dogrula/", {"anahtar": anahtar})
        self.assertEqual(yanit.status_code, 200)
        self.assertEqual(yanit.json()["eposta"], "uye@ornek.com")
        self.assertEqual(yanit.cookies["harita_ekip"].value, "1")
        self.assertTrue(self.client.get("/api/ben/").json()["ekipte"])

    def test_baglanti_tek_kullanimlik(self):
        anahtar = self._baglanti_al()
        self.assertEqual(json_istek(Client(), "post", "/api/giris/dogrula/", {"anahtar": anahtar}).status_code, 200)
        self.assertEqual(json_istek(Client(), "post", "/api/giris/dogrula/", {"anahtar": anahtar}).status_code, 400)

    def test_ekipte_olmayana_ayni_yanit_ama_e_posta_gitmez(self):
        yanit = json_istek(self.client, "post", "/api/giris/", {"eposta": "yabanci@ornek.com"})
        self.assertEqual(yanit.json(), {"gonderildi": True})
        self.assertEqual(len(mail.outbox), 0)

    def test_ekipten_cikarilan_giremez(self):
        anahtar = self._baglanti_al()
        get_user_model().objects.filter(username="uye@ornek.com").update(is_active=False)
        self.assertEqual(json_istek(self.client, "post", "/api/giris/dogrula/", {"anahtar": anahtar}).status_code, 400)

    def test_bozuk_anahtar(self):
        self.assertEqual(json_istek(self.client, "post", "/api/giris/dogrula/", {"anahtar": "abc"}).status_code, 400)

    def test_cok_istek_sinirlanir(self):
        for _ in range(8):
            json_istek(self.client, "post", "/api/giris/", {"eposta": "uye@ornek.com"})
        self.assertEqual(len(mail.outbox), 5)

    def test_cikis(self):
        json_istek(self.client, "post", "/api/giris/dogrula/", {"anahtar": self._baglanti_al()})
        yanit = json_istek(self.client, "post", "/api/cikis/")
        self.assertEqual(yanit.cookies["harita_ekip"].value, "")
        self.assertFalse(self.client.get("/api/ben/").json()["ekipte"])


class TakipTesti(TestCase):
    def setUp(self):
        User = get_user_model()
        self.ben = User.objects.create(username="ben@ornek.com")
        User.objects.create(username="arkadas@ornek.com")
        self.client.force_login(self.ben)

    # --- Yetki ---------------------------------------------------------------

    def test_giris_yoksa_401(self):
        c = Client()
        self.assertEqual(c.get("/api/takip/").status_code, 401)
        self.assertEqual(json_istek(c, "put", "/api/takip/aktor:x/", {"durum": "mail_atildi"}).status_code, 401)
        self.assertEqual(c.get("/api/firmalar/").status_code, 401)

    def test_csrf_olmadan_yazilamaz(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.ben)
        self.assertEqual(json_istek(c, "put", "/api/takip/aktor:x/", {"durum": "mail_atildi"}).status_code, 403)
        c.get("/api/ben/")
        token = c.cookies["csrftoken"].value
        yanit = json_istek(c, "put", "/api/takip/aktor:x/", {"durum": "mail_atildi"}, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(yanit.status_code, 200)

    # --- Site kaydı takibi ---------------------------------------------------

    def test_ilk_kayit_ve_gecmis(self):
        yanit = json_istek(self.client, "put", "/api/takip/aktor:netzero/", {"durum": "mail_atildi", "sorumlu": "ben@ornek.com"})
        self.assertEqual(yanit.status_code, 200)
        self.assertEqual(yanit.json()["guncelleyen"], "ben@ornek.com")
        alanlar = sorted(Gecmis.objects.filter(kayit="aktor:netzero").values_list("alan", "eski", "yeni"))
        self.assertEqual(alanlar, [("durum", "gecilecek", "mail_atildi"), ("sorumlu", None, "ben@ornek.com")])

    def test_kismi_guncelleme_digerlerini_korur(self):
        json_istek(self.client, "put", "/api/takip/aktor:a/", {"durum": "mail_atildi", "sonraki_adim": "ara"})
        json_istek(self.client, "put", "/api/takip/aktor:a/", {"sorumlu": "arkadas@ornek.com"})
        k = KayitTakip.objects.get(pk="aktor:a")
        self.assertEqual((k.durum, k.sonraki_adim, k.sorumlu), ("mail_atildi", "ara", "arkadas@ornek.com"))

    def test_dogrulama(self):
        for veri in ({"durum": "yok"}, {"sorumlu": "ekipte-degil@ornek.com"}, {"sonraki_tarih": "12.01.2027"}, {"etiketler": "cop31"}):
            self.assertEqual(json_istek(self.client, "put", "/api/takip/aktor:a/", veri).status_code, 400, veri)
        self.assertEqual(json_istek(self.client, "put", "/api/takip/baska:a/", {"durum": "gorusuldu"}).status_code, 400)

    def test_etiketler_temizlenir_ve_siralanir(self):
        json_istek(self.client, "put", "/api/takip/aktor:a/", {"etiketler": ["truezero", "#cop31", "cop31", "kötü etiket!", ""]})
        self.assertEqual(KayitTakip.objects.get(pk="aktor:a").etiketler, ["cop31", "kötü-etiket", "truezero"])

    def test_notlar_yalnizca_yazari_siler(self):
        n = json_istek(self.client, "post", "/api/takip/aktor:a/notlar/", {"metin": "  aradım  "}).json()
        self.assertEqual(n["metin"], "aradım")
        self.assertEqual(json_istek(self.client, "post", "/api/takip/aktor:a/notlar/", {"metin": " "}).status_code, 400)
        arkadas = Client()
        arkadas.force_login(get_user_model().objects.get(username="arkadas@ornek.com"))
        self.assertEqual(arkadas.delete(f"/api/kayit-notlari/{n['id']}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/kayit-notlari/{n['id']}/").status_code, 204)
        self.assertFalse(KayitNotu.objects.exists())

    def test_degismediyse_304(self):
        ilk = self.client.get("/api/takip/")
        self.assertEqual(ilk.status_code, 200)
        self.assertEqual(self.client.get("/api/takip/", HTTP_IF_NONE_MATCH=ilk["ETag"]).status_code, 304)
        json_istek(self.client, "post", "/api/takip/aktor:a/notlar/", {"metin": "yeni"})
        self.assertEqual(self.client.get("/api/takip/", HTTP_IF_NONE_MATCH=ilk["ETag"]).status_code, 200)

    # --- Firma ↔ site kaydı eşitlemesi --------------------------------------

    def _firma(self, ad="ABC Enerji", liste="sanayi", **alanlar):
        return Firma.objects.create(liste=liste, ad=ad, **alanlar)

    def test_firma_baglaninca_takipsiz_kayda_kendi_durumunu_tasir(self):
        f = self._firma(durum="mail_atildi", etiketler=["cop31"])
        json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": "aktor:abc"})
        k = KayitTakip.objects.get(pk="aktor:abc")
        self.assertEqual((k.durum, k.etiketler), ("mail_atildi", ["cop31"]))

    def test_firma_takipli_kayda_baglaninca_kaydin_durumunu_alir(self):
        json_istek(self.client, "put", "/api/takip/aktor:abc/", {"durum": "gorusuldu", "etiketler": ["truezero"]})
        f = self._firma(durum="mail_atildi", sorumlu="arkadas@ornek.com", etiketler=["cop31"])
        yanit = json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": "aktor:abc"}).json()
        self.assertEqual(yanit["durum"], "gorusuldu")
        self.assertEqual(yanit["sorumlu"], "arkadas@ornek.com")  # kayıtta boştu, firmadan tamamlandı
        self.assertEqual(yanit["etiketler"], ["cop31", "truezero"])
        k = KayitTakip.objects.get(pk="aktor:abc")
        self.assertEqual((k.durum, k.sorumlu, k.etiketler), ("gorusuldu", "arkadas@ornek.com", ["cop31", "truezero"]))

    def test_iki_yonlu_esitleme_ve_ayni_kayda_bagli_diger_firma(self):
        f1 = self._firma("ABC", "sanayi")
        f2 = self._firma("ABC", "cop31")
        for f in (f1, f2):
            json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": "aktor:abc"})
        # Site kaydından → iki firma
        json_istek(self.client, "put", "/api/takip/aktor:abc/", {"durum": "donus_oldu", "sonraki_tarih": "2027-01-12"})
        for f in (f1, f2):
            f.refresh_from_db()
            self.assertEqual((f.durum, str(f.sonraki_tarih)), ("donus_oldu", "2027-01-12"))
        # Bir firmadan → site kaydı ve diğer firma
        json_istek(self.client, "patch", f"/api/firmalar/{f1.pk}/", {"durum": "gorusuldu"})
        f2.refresh_from_db()
        self.assertEqual(KayitTakip.objects.get(pk="aktor:abc").durum, "gorusuldu")
        self.assertEqual(f2.durum, "gorusuldu")

    def test_firma_gecmisi_yalnizca_dogrudan_degisikligi_yazar(self):
        f = self._firma()
        json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": "aktor:abc", "durum": "mail_atildi"})
        self.assertEqual(
            sorted(Gecmis.objects.values_list("kayit", "alan")),
            [(f"firma:{f.pk}", "durum"), (f"firma:{f.pk}", "kayit")],
        )

    def test_eslesmeyi_kaldirmak(self):
        f = self._firma()
        json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": "aktor:abc"})
        json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": None})
        f.refresh_from_db()
        self.assertIsNone(f.kayit)
        self.assertTrue(KayitTakip.objects.filter(pk="aktor:abc").exists())  # site kaydının takibi kalır

    def test_firma_ekleme_ve_tekrar(self):
        veri = {"liste": "cop31", "ad": "Yeni Firma", "eposta": "a@b.com"}
        self.assertEqual(json_istek(self.client, "post", "/api/firmalar/", veri).status_code, 201)
        self.assertEqual(json_istek(self.client, "post", "/api/firmalar/", veri).status_code, 400)
        self.assertEqual(json_istek(self.client, "post", "/api/firmalar/", {"liste": "yok", "ad": "x"}).status_code, 400)

    def test_firma_akisi(self):
        f = self._firma()
        json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": "aktor:abc"})
        json_istek(self.client, "post", f"/api/firmalar/{f.pk}/notlar/", {"metin": "firma notu"})
        json_istek(self.client, "post", "/api/takip/aktor:abc/notlar/", {"metin": "site notu"})
        akis = self.client.get(f"/api/firmalar/{f.pk}/akis/").json()
        self.assertEqual([n["metin"] for n in akis["notlar"]], ["firma notu"])
        self.assertEqual([n["metin"] for n in akis["kayitNotlari"]], ["site notu"])
        self.assertTrue(any(g["alan"] == "kayit" for g in akis["gecmis"]))
        liste = self.client.get("/api/firmalar/").json()
        self.assertEqual(liste["notSayilari"], {str(f.pk): 1})  # JSON nesne anahtarları metindir

    def test_takip_verisi_bagli_firmalari_ve_uyeleri_icerir(self):
        f = self._firma()
        json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": "aktor:abc"})
        FirmaNotu.objects.create(firma=f, yazar="ben@ornek.com", metin="x")
        veri = self.client.get("/api/takip/").json()
        self.assertEqual(veri["firmalar"], [{"id": f.pk, "liste": "sanayi", "ad": "ABC Enerji", "kayit": "aktor:abc"}])
        self.assertEqual(len(veri["firmaNotlari"]), 1)
        self.assertEqual([u["eposta"] for u in veri["uyeler"]], ["arkadas@ornek.com", "ben@ornek.com"])

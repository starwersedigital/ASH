"""python manage.py test  (yerelde SQLite; sunucuda aynı testler PostgreSQL ile de çalışır)"""

import datetime as dt
import io
import json
import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from unittest import mock

from . import notlar, yapay_zeka
from .models import Firma, FirmaNotu, Gecmis, KayitNotu, KayitTakip

# Testler ağa çıkmaz: site kayıtları sabit bir listeden gelir
BILINENLER = [
    {"kayit": "aktor:odtu-teknokent", "ad": "ODTÜ Teknokent", "kategori": "teknopark"},
    {"kayit": "aktor:tenmak", "ad": "TENMAK Temiz Enerji Araştırma Enstitüsü (TENMAK)", "kategori": "arastirma"},
    {"kayit": "universite:odtu", "ad": "ODTÜ", "kategori": "universite"},
]
_yama = mock.patch("takip.notlar.bilinen_kayitlar", return_value=BILINENLER)


def setUpModule():
    _yama.start()


def tearDownModule():
    _yama.stop()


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

    def test_parola_ile_giris_ve_deneme_siniri(self):
        u = get_user_model().objects.get(username="uye@ornek.com")
        u.set_password("dogru-parola-123")
        u.save()
        self.assertEqual(
            json_istek(Client(), "post", "/api/giris/parola/", {"eposta": "uye@ornek.com", "parola": "yanlis"}).status_code, 400
        )
        yanit = json_istek(self.client, "post", "/api/giris/parola/", {"eposta": " UYE@ornek.com", "parola": "dogru-parola-123"})
        self.assertEqual(yanit.status_code, 200)
        self.assertEqual(yanit.cookies["harita_ekip"].value, "1")
        self.assertTrue(self.client.get("/api/ben/").json()["ekipte"])
        for _ in range(10):
            json_istek(Client(), "post", "/api/giris/parola/", {"eposta": "uye@ornek.com", "parola": "yanlis"})
        kilitli = json_istek(Client(), "post", "/api/giris/parola/", {"eposta": "uye@ornek.com", "parola": "dogru-parola-123"})
        self.assertEqual(kilitli.status_code, 429)

    def test_ipucu_cerezi_her_giris_yolunda_ve_cikista(self):
        u = get_user_model().objects.get(username="uye@ornek.com")
        self.client.force_login(u)  # ör. yönetim paneli girişi: ipucu çerezini giriş görünümü koymaz
        self.assertEqual(self.client.get("/api/ben/").cookies["harita_ekip"].value, "1")
        cikis = json_istek(self.client, "post", "/api/cikis/", {})
        self.assertEqual(cikis.cookies["harita_ekip"].value, "")
        c = Client()
        c.cookies["harita_ekip"] = "1"  # oturum düşmüş ama çerez kalmış
        self.assertEqual(c.get("/api/ben/").cookies["harita_ekip"].value, "")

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


def _excel(sayfalar: dict[str, list[list]]) -> bytes:
    """Test için .xlsx: {"Sayfa adı": [[hücreler], …]}"""
    import io

    from openpyxl import Workbook

    kitap = Workbook()
    kitap.remove(kitap.active)
    for ad, satirlar in sayfalar.items():
        sayfa = kitap.create_sheet(ad)
        for s in satirlar:
            sayfa.append(s)
    cikti = io.BytesIO()
    kitap.save(cikti)
    return cikti.getvalue()


class VeriGirisiTesti(TestCase):
    def setUp(self):
        self.ben = get_user_model().objects.create(username="ben@ornek.com")
        self.client.force_login(self.ben)

    def _yukle(self, icerik: bytes, deneme=False):
        from django.core.files.uploadedfile import SimpleUploadedFile

        dosya = SimpleUploadedFile("liste.xlsx", icerik)
        return self.client.post("/api/firmalar/yukle/" + ("?deneme=1" if deneme else ""), {"dosya": dosya})

    def _uc_sayfali(self):
        return _excel(
            {
                "Sanayi Kuruluşları": [
                    ["No", "Firma", "Faaliyet", "E-posta", "Mail", "Dönüş", "Ek"],
                    [1, "ABC Enerji", "Güneş", "info@abc.com (web sitesi)", True, False, "not"],
                ],
                "COP31'e katılanlar": [
                    ["No", "Firma", "Faaliyet", "", "", "Mail", "Dönüş", "Bilgi"],
                    [1, "Yeşil Ltd", "Atık", "", "", True, True, "Çözüm alanı: Döngüsel | Web: yesil.com"],
                ],
                "TrueZero": [
                    ["Firma", "Açıklama", "İletişim", "", "Mail", "Dönüş", "Bilgi"],
                    ["Karbon AŞ", "Ölçüm", "ali@karbon.com (Ali Veli, CEO)", "", False, False, "Başvuru durumu: Kabul | İzmir, Turkey | Web: karbon.io"],
                ],
            }
        )

    def test_uc_sayfali_excel_onizleme_ve_yukleme(self):
        onizleme = self._yukle(self._uc_sayfali(), deneme=True).json()
        self.assertEqual((onizleme["toplam"], len(onizleme["eklenen"])), (3, 3))
        self.assertFalse(Firma.objects.exists())  # deneme kaydetmez
        self.assertEqual(self._yukle(self._uc_sayfali()).status_code, 200)
        abc = Firma.objects.get(ad="ABC Enerji")
        self.assertEqual((abc.liste, abc.eposta, abc.durum, abc.ek_bilgi), ("sanayi", "info@abc.com", "mail_atildi", "not · Kaynak: web sitesi"))
        yesil = Firma.objects.get(ad="Yeşil Ltd")
        self.assertEqual((yesil.durum, yesil.cozum_alani, yesil.web), ("donus_oldu", "Döngüsel", "yesil.com"))
        karbon = Firma.objects.get(ad="Karbon AŞ")
        self.assertEqual((karbon.kisi, karbon.sehir, karbon.web), ("Ali Veli, CEO", "İzmir", "karbon.io"))

    def test_tekrar_yukleme_ekibin_girdigini_korur(self):
        self._yukle(self._uc_sayfali())
        abc = Firma.objects.get(ad="ABC Enerji")
        json_istek(self.client, "patch", f"/api/firmalar/{abc.pk}/", {"durum": "gorusuldu", "sorumlu": "ben@ornek.com"})
        ozet = self._yukle(self._uc_sayfali()).json()
        self.assertEqual((len(ozet["eklenen"]), len(ozet["guncellenen"]), ozet["ayni"]), (0, 0, 3))
        abc.refresh_from_db()
        self.assertEqual((abc.durum, abc.sorumlu), ("gorusuldu", "ben@ornek.com"))

    def test_sablon_indir_ve_sablonla_yukle(self):
        yanit = self.client.get("/api/firmalar/sablon/")
        self.assertEqual(yanit.status_code, 200)
        self.assertIn("firma-yukleme-sablonu.xlsx", yanit["Content-Disposition"])
        icerik = _excel(
            {
                "Firmalar": [
                    ["Liste", "Firma", "Faaliyet", "Çözüm alanı", "E-posta", "Kişi", "Şehir", "Web", "Ek bilgi", "Etiketler"],
                    ["COP31'e katılanlar", "Yeni Firma", "Hidrojen", "", "a@b.com", "", "Ankara", "", "", "yatirimci, cop32"],
                    ["sanayi", "Diğer", "", "", "", "", "", "", "", ""],
                ]
            }
        )
        ozet = self._yukle(icerik).json()
        self.assertEqual(len(ozet["eklenen"]), 2)
        self.assertEqual(Firma.objects.get(ad="Yeni Firma").etiketler, ["cop32", "yatirimci"])

    def test_sablonda_yeni_etiket_bagli_kayda_yansir(self):
        f = Firma.objects.create(liste="cop31", ad="Yeni Firma")
        json_istek(self.client, "patch", f"/api/firmalar/{f.pk}/", {"kayit": "aktor:yeni"})
        icerik = _excel({"Firmalar": [["Liste", "Firma", "Etiketler"], ["cop31", "Yeni Firma", "truezero"]]})
        self.assertEqual(self._yukle(icerik).json()["guncellenen"], ["Yeni Firma"])
        self.assertEqual(KayitTakip.objects.get(pk="aktor:yeni").etiketler, ["truezero"])

    def test_tanınmayan_dosya(self):
        self.assertEqual(self._yukle(b"excel degil").status_code, 400)
        bos = self._yukle(_excel({"Başka": [["x"]]}))
        self.assertEqual(bos.status_code, 400)
        self.assertIn("firma bulunamadı", bos.json()["hata"])
        hatali = self._yukle(_excel({"Firmalar": [["Liste", "Firma"], ["bilinmeyen", "X"]]}))
        self.assertIn("tanınmadı", hatali.json()["hata"])

    def test_bilgi_duzenleme_ve_ayni_ad(self):
        a = Firma.objects.create(liste="sanayi", ad="A")
        Firma.objects.create(liste="sanayi", ad="B")
        yanit = json_istek(self.client, "patch", f"/api/firmalar/{a.pk}/", {"eposta": " yeni@a.com ", "sehir": "", "durum": "mail_atildi"})
        self.assertEqual((yanit.json()["eposta"], yanit.json()["sehir"], yanit.json()["durum"]), ("yeni@a.com", None, "mail_atildi"))
        self.assertEqual(json_istek(self.client, "patch", f"/api/firmalar/{a.pk}/", {"ad": "B"}).status_code, 400)
        self.assertEqual(json_istek(self.client, "patch", f"/api/firmalar/{a.pk}/", {"ad": " "}).status_code, 400)

    def test_silme_gecmise_yazilir(self):
        f = Firma.objects.create(liste="cop31", ad="Silinecek")
        FirmaNotu.objects.create(firma=f, yazar="ben@ornek.com", metin="x")
        self.assertEqual(self.client.delete(f"/api/firmalar/{f.pk}/").status_code, 204)
        self.assertFalse(Firma.objects.exists())
        self.assertFalse(FirmaNotu.objects.exists())
        g = Gecmis.objects.get(kayit=f"firma:{f.pk}")
        self.assertEqual((g.alan, g.kim), ("silindi", "ben@ornek.com"))
        self.assertEqual(self.client.delete(f"/api/firmalar/{f.pk}/").status_code, 404)

    def test_giris_yoksa_yuklenemez(self):
        self.assertEqual(Client().post("/api/firmalar/yukle/").status_code, 401)
        self.assertEqual(Client().get("/api/firmalar/sablon/").status_code, 401)


class IklimVerisiTesti(TestCase):
    """Kaynak dosyalarının biçimini ağa çıkmadan doğrular (takip/iklim.py)."""

    GISTEMP = (
        "Land-Ocean: Global Means\n"
        "Year,Jan,Feb,Mar,Apr,May,Jun,Jul,Aug,Sep,Oct,Nov,Dec,J-D,D-N,DJF,MAM,JJA,SON\n"
        "2024,1.25,1.43,1.39,1.32,1.16,1.23,1.20,1.30,1.21,1.34,1.29,1.26,1.28,1.29,1.35,1.29,1.24,1.28\n"
        "2025,1.37,1.25,1.36,1.24,1.07,1.06,1.02,1.17,1.24,1.19,1.21,1.05,1.19,1.20,1.29,1.22,1.08,1.21\n"
        "2026,1.08,1.23,***,***,***,***,***,***,***,***,***,***,***,***,1.12,***,***,***\n"
    )
    CO2 = "# yorum\nyear,month,decimal date,average,deseasonalized,ndays,sdev,unc\n2025,3,2025.2,424.0,1,1,1,1\n2026,2,2026.1,428.5,1,1,1,1\n2026,3,2026.2,426.0,1,1,1,1\n"

    def test_ayristirma(self):
        from unittest import mock

        from takip import iklim

        with mock.patch.object(iklim, "_indir", return_value=self.GISTEMP):
            s = iklim.sicaklik()
        self.assertEqual(s["sonAy"], {"yil": 2026, "ay": 2, "deger": 1.23})
        self.assertEqual(s["sonYil"], {"yil": 2025, "deger": 1.19})
        self.assertEqual(s["enSicakYil"]["yil"], 2024)
        with mock.patch.object(iklim, "_indir", return_value=self.CO2):
            c = iklim.co2()
        self.assertEqual((c["yil"], c["ay"], c["deger"], c["yillikArtis"]), (2026, 3, 426.0, 2.0))

    def test_kaynak_dusunce_bos_doner(self):
        from unittest import mock

        from takip import iklim

        with mock.patch.object(iklim, "_indir", side_effect=OSError("ağ yok")), self.assertLogs("takip.iklim", "ERROR"):
            veri = self.client.get("/api/iklim/").json()
        self.assertEqual(veri, {"sicaklik": None, "co2": None, "su": None})


@override_settings(SITE_URL="https://harita.ornek")
class EpostaSablonTesti(TestCase):
    """templates/eposta/*: her e-posta HTML + düz metin; bağlantı ikisinde de doğru."""

    def setUp(self):
        cache.clear()

    def test_giris_epostasi_html_ve_duz_metin(self):
        get_user_model().objects.create(username="uye@ornek.com", email="uye@ornek.com", first_name="Ayşe")
        json_istek(self.client, "post", "/api/giris/", {"eposta": "uye@ornek.com"})
        m = mail.outbox[-1]
        html, tur = m.alternatives[0]
        self.assertEqual(tur, "text/html")
        baglanti = re.search(r"https://harita\.ornek/takip/\?giris=\S+", m.body).group(0)
        self.assertIn(f'href="{baglanti}"', html)
        self.assertIn("Merhaba Ayşe", m.body)
        self.assertIn("Merhaba Ayşe", html)
        self.assertIn("netzero-tekmer-logo.png", html)
        self.assertIn("30 dakika", m.body)

    def test_ekip_ekle_davet_hos_geldin_gonderir(self):
        from django.core.management import call_command

        call_command("ekip_ekle", "yeni@ornek.com", "--ad", "Ali", "--davet", stdout=io.StringIO())
        m = mail.outbox[-1]
        self.assertEqual(m.to, ["yeni@ornek.com"])
        self.assertIn("hoş geldiniz", m.subject)
        self.assertIn("https://harita.ornek/takip/", m.body)
        self.assertIn("yeni@ornek.com", m.alternatives[0][0])
        self.assertNotIn("yönetim paneli", m.body.lower())  # yönetici değil

    def test_eposta_dene_komutu(self):
        from django.core.management import call_command

        call_command("eposta_dene", "deneme@ornek.com", stdout=io.StringIO())
        self.assertEqual(len(mail.outbox), 5)
        self.assertTrue(all(m.alternatives for m in mail.outbox))


@override_settings(SITE_URL="https://harita.ornek")
class AskidaProblemTesti(TestCase):
    def setUp(self):
        cache.clear()
        from django.utils import timezone

        from .models import AskidaProblem

        self.bugun = timezone.localdate()
        self.acik = AskidaProblem.objects.create(baslik="Atık ısı", aciklama="OSB atık ısısı", yayinda=True, olusturan="uye@ornek.com")
        self.taslak = AskidaProblem.objects.create(baslik="Taslak", aciklama="x", yayinda=False)
        self.gecmis = AskidaProblem.objects.create(
            baslik="Süresi geçmiş", aciklama="x", yayinda=True, son_tarih=self.bugun - dt.timedelta(days=1)
        )
        self.uye = get_user_model().objects.create(username="uye@ornek.com", email="uye@ornek.com")
        get_user_model().objects.create(username="yonetici@ornek.com", email="yonetici@ornek.com", is_staff=True)

    def _gonder(self, client=None, **alanlar):
        from django.core.files.uploadedfile import SimpleUploadedFile

        veri = {
            "ad": "Ayşe Yılmaz",
            "eposta": "ayse@ornek.com",
            "kurum": "Örnek A.Ş.",
            "aciklama": "Isı pompası",
            "onay": "1",
            "dosya": SimpleUploadedFile("çözüm önerisi.pdf", b"%PDF-1.4 deneme", content_type="application/pdf"),
        }
        veri.update(alanlar)
        return (client or self.client).post(f"/api/askida/{alanlar.pop('problem_id', self.acik.id)}/cozum/", veri)

    def test_yalnizca_acik_problemler_listelenir(self):
        veri = self.client.get("/api/askida/").json()["problemler"]
        self.assertEqual([p["baslik"] for p in veri], ["Atık ısı"])

    def test_cozum_kaydedilir_ve_epostalar_gider(self):
        from .models import Cozum

        yanit = self._gonder()
        self.assertEqual(yanit.status_code, 201)
        c = Cozum.objects.get()
        self.assertEqual((c.ad, c.dosya_adi, bytes(c.dosya)), ("Ayşe Yılmaz", "çözüm önerisi.pdf", b"%PDF-1.4 deneme"))
        alicilar = sorted(m.to[0] for m in mail.outbox)
        self.assertEqual(alicilar, ["ayse@ornek.com", "uye@ornek.com", "yonetici@ornek.com"])
        bildirim = next(m for m in mail.outbox if m.to == ["uye@ornek.com"])
        self.assertIn("https://harita.ornek/takip/askida/", bildirim.body)
        self.assertNotIn("%PDF", bildirim.body)

    def test_kapali_problem_ve_gecersiz_gonderimler_reddedilir(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from .models import Cozum

        for pid in (self.taslak.id, self.gecmis.id):
            self.assertEqual(self.client.post(f"/api/askida/{pid}/cozum/", {}).status_code, 404)
        self.assertEqual(self._gonder(onay="").status_code, 400)
        self.assertEqual(self._gonder(eposta="gecersiz").status_code, 400)
        self.assertEqual(self._gonder(dosya=SimpleUploadedFile("x.exe", b"MZ")).status_code, 400)
        buyuk = SimpleUploadedFile("buyuk.pdf", b"0" * (10 * 1024 * 1024 + 1))
        self.assertEqual(self._gonder(dosya=buyuk).status_code, 400)
        self.assertEqual(Cozum.objects.count(), 0)

    def test_bot_tuzagi_ve_saatlik_sinir(self):
        from .models import Cozum

        self.assertEqual(self._gonder(web="http://spam").status_code, 200)
        self.assertEqual(Cozum.objects.count(), 0)
        for _ in range(5):
            self.assertEqual(self._gonder().status_code, 201)
        self.assertEqual(self._gonder().status_code, 429)

    def test_ekip_yonetimi_ve_dosya_indirme(self):
        from .models import Cozum

        self._gonder()
        c = Cozum.objects.get()
        # Ekip dışı: yönetim ve dosya kapalı
        self.assertEqual(self.client.get("/api/askida/yonetim/").status_code, 401)
        self.assertEqual(self.client.get(f"/api/askida/cozum/{c.id}/dosya/").status_code, 401)
        self.client.force_login(self.uye)
        liste = self.client.get("/api/askida/yonetim/").json()["problemler"]
        self.assertEqual(len(liste), 3)
        acik = next(p for p in liste if p["id"] == self.acik.id)
        self.assertEqual(acik["cozumler"][0]["dosya_adi"], "çözüm önerisi.pdf")
        indir = self.client.get(f"/api/askida/cozum/{c.id}/dosya/")
        self.assertEqual(indir.content, b"%PDF-1.4 deneme")
        self.assertIn("attachment;", indir["Content-Disposition"])
        self.assertEqual(indir["Content-Type"], "application/octet-stream")
        # Yeni problem, yayına alma, incelendi işareti
        yeni = json_istek(self.client, "post", "/api/askida/yonetim/", {"baslik": "Yeni", "aciklama": "Açıklama", "son_tarih": "2099-01-01"})
        self.assertEqual(yeni.status_code, 201)
        self.assertEqual(yeni.json()["olusturan"], "uye@ornek.com")
        pid = yeni.json()["id"]
        self.assertFalse(yeni.json()["yayinda"])
        json_istek(self.client, "patch", f"/api/askida/yonetim/{pid}/", {"yayinda": True})
        self.assertIn("Yeni", [p["baslik"] for p in Client().get("/api/askida/").json()["problemler"]])
        self.assertTrue(json_istek(self.client, "patch", f"/api/askida/cozum/{c.id}/", {"incelendi": True}).json()["incelendi"])
        self.assertEqual(json_istek(self.client, "post", "/api/askida/yonetim/", {"baslik": "", "aciklama": ""}).status_code, 400)


class NotlardanCikarmaTesti(TestCase):
    NOT = (
        "ODTÜ Teknokent'te yerleşik. 2025'te Arya VC'den 1,5 milyon $ tohum yatırım aldı. "
        "TENMAK ile hidrojen projesi ortağı. Seri A için yatırım arıyor."
    )

    def setUp(self):
        self.ben = get_user_model().objects.create(username="ben@ornek.com")
        self.client.force_login(self.ben)

    def test_kurallar_iliski_ve_yatirim_bulur(self):
        r = notlar.notlardan_cikar({"ad": "Deneme", "ek_bilgi": self.NOT}, BILINENLER)
        self.assertEqual({(x["kayit"], x["tur"]) for x in r["iliskiler"]}, {("aktor:odtu-teknokent", "kulucka"), ("aktor:tenmak", "isbirligi")})
        # "ODTÜ Teknokent" eşleşince içindeki "ODTÜ" ayrıca sayılmaz; aranan yatırım kayıt değildir
        self.assertEqual(r["yatirimlar"], [
            {"yatirimci": "Arya VC", "tutar": "1,5 milyon $", "yil": 2025, "tur": "tohum", "aciklama": "2025'te Arya VC'den 1,5 milyon $ tohum yatırım aldı."}
        ])

    def test_firma_eklerken_notlardan_kaydedilir_ve_sonraki_not_eklenir(self):
        r = json_istek(self.client, "post", "/api/firmalar/", {"liste": "diger", "ad": "Deneme", "ek_bilgi": self.NOT})
        self.assertEqual(r.status_code, 201)
        f = Firma.objects.get(ad="Deneme")
        self.assertEqual(len(f.iliskiler), 2)
        self.assertEqual(f.yatirimlar[0]["yatirimci"], "Arya VC")
        json_istek(self.client, "post", f"/api/firmalar/{f.pk}/notlar/", {"metin": "ODTÜ ile protokol imzalandı. ODTÜ Teknokent ofisi büyüdü."})
        f.refresh_from_db()
        self.assertEqual([x["kayit"] for x in f.iliskiler], ["aktor:odtu-teknokent", "aktor:tenmak", "universite:odtu"])

    def test_ekibin_cevabi_oneriden_once_gelir_ve_dogrulanir(self):
        veri = {"liste": "diger", "ad": "Deneme", "ek_bilgi": self.NOT, "iliskiler": [], "yatirimlar": [{"yatirimci": "X", "tur": "uydurma"}]}
        self.assertEqual(json_istek(self.client, "post", "/api/firmalar/", veri).status_code, 201)
        f = Firma.objects.get(ad="Deneme")
        self.assertEqual(f.iliskiler, [])
        self.assertEqual(f.yatirimlar, [{"yatirimci": "X", "tutar": "", "yil": None, "tur": "yatirim", "aciklama": ""}])
        self.assertEqual(json_istek(self.client, "post", "/api/firmalar/", veri | {"ad": "B", "iliskiler": "x"}).status_code, 400)

    def test_oneri_anahtar_yoksa_kurallarla(self):
        with mock.patch.dict("os.environ", {}, clear=False):
            import os

            os.environ.pop("ANTHROPIC_API_KEY", None)
            r = json_istek(self.client, "post", "/api/firmalar/siniflandir/", {"ad": "Deneme", "ek_bilgi": self.NOT}).json()
        self.assertEqual(r["kaynak"], "kurallar")
        self.assertIn("iliskiler", r["sorular"])

    def _claude(self, cevap=None, hata=None):
        istemci = mock.MagicMock()
        if hata:
            istemci.messages.create.side_effect = hata
        else:
            blok = mock.MagicMock(type="text", text=json.dumps(cevap))
            istemci.messages.create.return_value = mock.MagicMock(stop_reason="end_turn", content=[blok])
        return mock.patch.multiple(yapay_zeka, _istemci=istemci, acik_mi=lambda: True)

    def test_claude_onerisi_uydurmalari_ayiklar(self):
        cevap = {
            "kategori": "girisim", "alanlar": ["hidrojen", "hidrojen"], "sehir": "Ankara", "seviye": 2,
            "ozet": "Hidrojen depolama tankları geliştiriyor.", "eposta": "uydurma@ornek.com", "telefon": "",
            "emin_olunamayan": [],
            "iliskiler": [
                {"ad": "TENMAK", "kayit": "aktor:tenmak", "tur": "isbirligi", "aciklama": "ortak proje"},
                {"ad": "Başka Kurum", "kayit": "aktor:olmayan", "tur": "musteri", "aciklama": ""},
            ],
            "yatirimlar": [{"yatirimci": "Arya VC", "tutar": "1,5 milyon $", "yil": 2025, "tur": "tohum", "aciklama": ""}],
        }
        with self._claude(cevap):
            r = json_istek(self.client, "post", "/api/firmalar/siniflandir/", {"ad": "Deneme", "ek_bilgi": self.NOT}).json()
        self.assertEqual(r["kaynak"], "claude")
        self.assertEqual(r["alanlar"], ["hidrojen"])
        self.assertEqual(r["seviye"], 2)
        self.assertEqual(r["eposta"], "")  # metinde geçmeyen e-posta alınmaz
        self.assertEqual([x["kayit"] for x in r["iliskiler"]], ["aktor:tenmak", ""])
        self.assertIn("eposta", r["sorular"])
        self.assertIn("iliskiler", r["sorular"])

    def test_claude_hata_verirse_kurallar(self):
        with self._claude(hata=RuntimeError("ağ")):
            r = json_istek(self.client, "post", "/api/firmalar/siniflandir/", {"ad": "Deneme", "ek_bilgi": self.NOT}).json()
        self.assertEqual(r["kaynak"], "kurallar")


class SahipsizKayitTesti(TestCase):
    """Kimliği değişen site kaydının ekip verisi raporlanır; --duzelt tek eşleşeni yeni kimliğe taşır."""

    def setUp(self):
        import tempfile

        from .models import Iletisim

        gecerli = ["yurtdisi:d-light", "aktor:var"] + [f"aktor:dolgu-{i}" for i in range(100)]
        self.dosya = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(gecerli, self.dosya)
        self.dosya.close()
        Iletisim.objects.create(kayit="yurtdisi:afrika/d-light", eposta="info@dlight.com")
        Iletisim.objects.create(kayit="aktor:var", eposta="a@b.com")
        KayitNotu.objects.create(kayit="yurtdisi:afrika/d-light", metin="not", yazar="a@b.com")
        KayitNotu.objects.create(kayit="aktor:silinmis", metin="not", yazar="a@b.com")

    def calistir(self, *ek):
        from django.core.management import call_command

        cikti = io.StringIO()
        call_command("sahipsiz_kayitlar", "--dosya", self.dosya.name, *ek, stdout=cikti)
        return cikti.getvalue()

    def test_rapor_dokunmaz(self):
        from .models import Iletisim

        cikti = self.calistir()
        self.assertIn("yurtdisi:afrika/d-light → yurtdisi:d-light", cikti)
        self.assertIn("aktor:silinmis  (eşleşme yok)", cikti)
        self.assertTrue(Iletisim.objects.filter(kayit="yurtdisi:afrika/d-light").exists())

    def test_duzelt_tasir(self):
        from .models import Iletisim

        self.calistir("--duzelt")
        self.assertEqual(Iletisim.objects.get(kayit="yurtdisi:d-light").eposta, "info@dlight.com")
        self.assertFalse(Iletisim.objects.filter(kayit="yurtdisi:afrika/d-light").exists())
        self.assertTrue(KayitNotu.objects.filter(kayit="yurtdisi:d-light").exists())
        self.assertTrue(KayitNotu.objects.filter(kayit="aktor:silinmis").exists())  # eşleşmeyen yerinde kalır


class IletisimUyariTesti(TestCase):
    def uyari(self, kayit, eposta, elle=False):
        from .iletisim import uyarilar
        from .models import Iletisim

        return uyarilar(Iletisim(kayit=kayit, eposta=eposta, elle=elle))

    def test_uyarilar(self):
        self.assertEqual(self.uyari("aktor:x", "info@firma.com.tr"), [])
        self.assertIn("ücretsiz", self.uyari("aktor:x", "firma@gmail.com")[0])
        self.assertIn("basın", self.uyari("yurtdisi:x", "press@tesla.com")[0])
        self.assertIn("basın", self.uyari("yurtdisi:x", "Media.Relations@nexteraenergy.com")[0])
        self.assertIn("kişiye", self.uyari("aktor:x", "ali.veli@firma.com")[0])
        self.assertEqual(self.uyari("akademisyen:x", "ali.veli@uni.edu.tr"), [])  # akademisyende olağan
        self.assertEqual(self.uyari("aktor:x", "firma@gmail.com", elle=True), [])  # ekip onayladı
        self.assertEqual(len(self.uyari("aktor:x", "info@a.com, press@a.com")), 1)

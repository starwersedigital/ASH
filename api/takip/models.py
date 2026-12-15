"""
Ekip takibi. Alan adları önyüzün kullandığı JSON anahtarlarıyla aynıdır (GELISTIRME.md 3.4).

- Firma: iletişim Excel'indeki firmalar (Sanayi, COP31, TrueZero). Sitedeki bir kayda bağlanabilir (`kayit`).
- KayitTakip: sitedeki bir kaydın (kurum, akademisyen) takibi. `kayit` = "aktor:<id>" / "akademisyen:<id>",
  sitedeki kalıcı kimliktir (content.ts → takipKimligi).
- Bağlı firma ile site kaydı durum, sorumlu, sonraki adım ve etiketleri ortak tutar; eşitleme servis
  katmanındadır (services.py), notlar ayrı kalır.
- Gecmis: kullanıcının yaptığı değişikliklerin kaydı (kim, ne zaman, eski → yeni).

Ekip üyeliği: etkin (is_active) Django kullanıcısı. Kullanıcı adı e-postadır; sorumlu ve yazar alanları
e-posta tutar (ekipten çıkan kişinin geçmişi okunur kalsın diye yabancı anahtar değil).
"""

from django.db import models


class Durum(models.TextChoices):
    GECILECEK = "gecilecek", "İletişime geçilecek"
    MAIL_ATILDI = "mail_atildi", "Mail atıldı"
    DONUS_OLDU = "donus_oldu", "Dönüş oldu"
    GORUSULDU = "gorusuldu", "Görüşüldü"
    ILGILENMIYOR = "ilgilenmiyor", "İlgilenmiyor"


class Liste(models.TextChoices):
    SANAYI = "sanayi", "Sanayi Kuruluşları"
    COP31 = "cop31", "COP31'e katılanlar"
    TRUEZERO = "truezero", "TrueZero'ya katılanlar"
    DIGER = "diger", "Diğer (haritaya aday)"


class TakipAlanlari(models.Model):
    """Firma ile site kaydının ortak (eşitlenen) alanları."""

    durum = models.CharField(max_length=20, choices=Durum.choices, default=Durum.GECILECEK)
    sorumlu = models.EmailField(blank=True, null=True)
    sonraki_adim = models.TextField(blank=True, null=True)
    sonraki_tarih = models.DateField(blank=True, null=True)
    # Serbest etiketler: küçük harf, boşluksuz (ör. "cop31"); yeni etiket için şema değişmez
    etiketler = models.JSONField(default=list, blank=True)
    guncelleyen = models.EmailField(blank=True, null=True)
    guncellendi = models.DateTimeField(auto_now=True)

    ESITLENEN = ("durum", "sorumlu", "sonraki_adim", "sonraki_tarih", "etiketler")

    class Meta:
        abstract = True


class Firma(TakipAlanlari):
    liste = models.CharField(max_length=20, choices=Liste.choices)
    ad = models.CharField(max_length=300)
    faaliyet = models.TextField(blank=True, null=True)
    cozum_alani = models.TextField(blank=True, null=True)
    eposta = models.CharField(max_length=300, blank=True, null=True)
    kisi = models.CharField(max_length=300, blank=True, null=True)
    sehir = models.CharField(max_length=200, blank=True, null=True)
    web = models.CharField(max_length=500, blank=True, null=True)
    ek_bilgi = models.TextField(blank=True, null=True)
    telefon = models.CharField(max_length=100, blank=True, null=True)
    # Sınıflandırma (siniflandir.py önerir, ekip onaylar): sitenin kategori/alan kimlikleri
    kategori = models.CharField(max_length=40, blank=True, null=True)
    alanlar = models.JSONField(default=list, blank=True)
    # Girişimde aşama, KOBİ/şirkette büyüklük (1–3)
    seviye = models.PositiveSmallIntegerField(blank=True, null=True)
    ozet = models.TextField(blank=True, null=True)
    # Notlardan çıkarılan (notlar.py / yapay_zeka.py) ve ekibin onayladığı ilişkiler ve yatırımlar:
    # iliskiler: [{ad, kayit ("aktor:<id>" ya da ""), tur, aciklama}]; yatirimlar: [{yatirimci, tutar, yil, tur, aciklama}]
    iliskiler = models.JSONField(default=list, blank=True)
    yatirimlar = models.JSONField(default=list, blank=True)
    # Eşleştiği site kaydı ("aktor:<id>")
    kayit = models.CharField(max_length=200, blank=True, null=True, db_index=True)

    class Meta:
        verbose_name_plural = "firmalar"
        ordering = ["liste", "ad"]
        constraints = [models.UniqueConstraint(fields=["liste", "ad"], name="firma_liste_ad_tekil")]

    def __str__(self):
        return f"{self.ad} ({self.get_liste_display()})"


class FirmaNotu(models.Model):
    firma = models.ForeignKey(Firma, on_delete=models.CASCADE, related_name="notlar")
    yazar = models.EmailField()
    metin = models.TextField()
    olusturuldu = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "firma notları"
        ordering = ["-olusturuldu"]


class KayitTakip(TakipAlanlari):
    kayit = models.CharField(max_length=200, primary_key=True)

    class Meta:
        verbose_name = "site kaydı takibi"
        verbose_name_plural = "site kaydı takipleri"

    def __str__(self):
        return self.kayit


class KayitNotu(models.Model):
    kayit = models.CharField(max_length=200, db_index=True)
    yazar = models.EmailField()
    metin = models.TextField()
    olusturuldu = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "site kaydı notları"
        ordering = ["-olusturuldu"]


class Gecmis(models.Model):
    # Site kaydı için "aktor:<id>", Excel firması için "firma:<id>"
    kayit = models.CharField(max_length=200, db_index=True)
    alan = models.CharField(max_length=40)
    eski = models.TextField(blank=True, null=True)
    yeni = models.TextField(blank=True, null=True)
    kim = models.EmailField(blank=True, null=True)
    zaman = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name_plural = "geçmiş"
        ordering = ["-zaman", "-id"]


# --- Askıda problem: ekip bir problem yayınlar, herkes dosya olarak çözüm gönderir -------------------


class AskidaProblem(models.Model):
    """Haritadaki "Askıda problem" kutusunda yayınlanan, çözüm aranan problem."""

    baslik = models.CharField(max_length=200)
    aciklama = models.TextField()
    # Bu tarihten sonra form kapanır (boşsa süresiz)
    son_tarih = models.DateField(blank=True, null=True)
    yayinda = models.BooleanField(default=False)
    olusturan = models.EmailField(blank=True)
    olusturuldu = models.DateTimeField(auto_now_add=True)
    guncellendi = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-olusturuldu"]
        verbose_name = "askıda problem"
        verbose_name_plural = "askıda problemler"

    def __str__(self):
        return self.baslik


class Cozum(models.Model):
    """Bir probleme gönderilen çözüm. Dosya veritabanında durur: gecelik yedeğe kendiliğinden girer."""

    problem = models.ForeignKey(AskidaProblem, on_delete=models.CASCADE, related_name="cozumler")
    ad = models.CharField(max_length=150)
    eposta = models.EmailField()
    kurum = models.CharField(max_length=200, blank=True)
    aciklama = models.TextField(blank=True)
    dosya_adi = models.CharField(max_length=255)
    dosya_turu = models.CharField(max_length=100, blank=True)
    boyut = models.PositiveIntegerField()
    dosya = models.BinaryField()
    ip = models.GenericIPAddressField(blank=True, null=True)
    incelendi = models.BooleanField(default=False)
    gonderildi = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-gonderildi"]
        verbose_name = "çözüm"
        verbose_name_plural = "çözümler"

    def __str__(self):
        return f"{self.ad} → {self.problem}"


class Iletisim(models.Model):
    """
    Site kaydının iletişim bilgisi (aktor:<id>, akademisyen:<id>, yurtdisi:<id>). Yalnızca ekip görür:
    statik siteye hiç girmez, giriş yapmış ekip üyesine /api/iletisim/'den verilir.
    """

    kayit = models.CharField(max_length=200, primary_key=True)
    eposta = models.CharField(max_length=500, blank=True)
    telefon = models.CharField(max_length=200, blank=True)
    kaynak = models.URLField(max_length=500, blank=True, help_text="Bilginin alındığı sayfa")
    elle = models.BooleanField(default=False, help_text="Ekip elle düzeltti; toplu yükleme üzerine yazmaz")
    guncellendi = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "iletişim bilgisi"
        verbose_name_plural = "iletişim bilgileri"

    def __str__(self):
        return self.kayit

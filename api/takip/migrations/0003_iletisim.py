from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("takip", "0002_askida_problem")]

    operations = [
        migrations.CreateModel(
            name="Iletisim",
            fields=[
                ("kayit", models.CharField(max_length=200, primary_key=True, serialize=False)),
                ("eposta", models.CharField(blank=True, max_length=500)),
                ("telefon", models.CharField(blank=True, max_length=200)),
                ("kaynak", models.URLField(blank=True, help_text="Bilginin alındığı sayfa", max_length=500)),
                ("elle", models.BooleanField(default=False, help_text="Ekip elle düzeltti; toplu yükleme üzerine yazmaz")),
                ("guncellendi", models.DateTimeField(auto_now=True)),
            ],
            options={"verbose_name": "iletişim bilgisi", "verbose_name_plural": "iletişim bilgileri"},
        ),
    ]

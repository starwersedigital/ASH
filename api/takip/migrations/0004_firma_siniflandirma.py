from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("takip", "0003_iletisim")]

    operations = [
        migrations.AlterField(
            model_name="firma",
            name="liste",
            field=models.CharField(
                choices=[
                    ("sanayi", "Sanayi Kuruluşları"),
                    ("cop31", "COP31'e katılanlar"),
                    ("truezero", "TrueZero'ya katılanlar"),
                    ("diger", "Diğer (haritaya aday)"),
                ],
                max_length=20,
            ),
        ),
        migrations.AddField(model_name="firma", name="telefon", field=models.CharField(blank=True, max_length=100, null=True)),
        migrations.AddField(model_name="firma", name="kategori", field=models.CharField(blank=True, max_length=40, null=True)),
        migrations.AddField(model_name="firma", name="alanlar", field=models.JSONField(blank=True, default=list)),
        migrations.AddField(model_name="firma", name="seviye", field=models.PositiveSmallIntegerField(blank=True, null=True)),
        migrations.AddField(model_name="firma", name="ozet", field=models.TextField(blank=True, null=True)),
    ]

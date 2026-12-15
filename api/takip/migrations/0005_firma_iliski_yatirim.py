from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("takip", "0004_firma_siniflandirma")]

    operations = [
        migrations.AddField(model_name="firma", name="iliskiler", field=models.JSONField(blank=True, default=list)),
        migrations.AddField(model_name="firma", name="yatirimlar", field=models.JSONField(blank=True, default=list)),
    ]

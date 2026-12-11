"""Excel'deki firmaları yükler: python manage.py firmalari_yukle iletisim.xlsx [--deneme]

/takip'teki "Excel yükle" ile aynı işi yapar (aynı kod: excel.firmalari_oku + services.firmalari_ice_aktar).
Tanınan biçimler excel.py'de. Yeniden yüklemek güvenlidir: yeni firmalar eklenir, var olanların yalnızca dolu
gelen bilgileri güncellenir; ekibin girdiği durum, sorumlu, sonraki adım ve notlara dokunulmaz.
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from takip.excel import firmalari_oku
from takip.services import GecersizVeri, firmalari_ice_aktar


class Command(BaseCommand):
    help = "Excel'deki firmaları yükler."

    def add_arguments(self, parser):
        parser.add_argument("dosya")
        parser.add_argument("--deneme", action="store_true", help="Yalnızca ne olacağını göster, kaydetme")
        parser.add_argument("--kim", default="komut-satiri", help="Geçmişte görünecek kişi (e-posta)")

    def handle(self, *args, dosya, deneme, kim, **kwargs):
        try:
            ozet = firmalari_ice_aktar(firmalari_oku(Path(dosya).read_bytes()), kim, deneme)
        except OSError as e:
            raise CommandError(f"Dosya okunamadı: {e}") from e
        except GecersizVeri as e:
            raise CommandError(str(e)) from e
        self.stdout.write(
            f"{'[deneme, kaydedilmedi] ' if deneme else ''}{ozet['toplam']} firma: "
            f"{len(ozet['eklenen'])} eklendi, {len(ozet['guncellenen'])} güncellendi, {ozet['ayni']} aynı."
        )

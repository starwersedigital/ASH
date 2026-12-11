#!/usr/bin/env python
"""Django yönetim komutları (ör. python manage.py migrate, ekip_ekle, firmalari_yukle)."""
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "harita_api.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)

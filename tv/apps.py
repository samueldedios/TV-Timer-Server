# SPDX-License-Identifier: AGPL-3.0-or-later
from django.apps import AppConfig


class TvConfig(AppConfig):
    name = "tv"

    def ready(self):
        from . import avisos  # noqa: F401  (conecta las señales)

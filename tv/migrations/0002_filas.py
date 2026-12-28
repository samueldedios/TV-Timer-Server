# SPDX-License-Identifier: AGPL-3.0-or-later
"""Seguridad por filas: aunque una consulta olvide filtrar, PostgreSQL no entrega otra familia."""

from django.db import migrations

SOLO_FAMILIA = ("tv_estado", "tv_dia", "tv_uso", "tv_evento")
FAMILIA = "familia_id::text = current_setting('app.familia', true)"
PROPIO = "id::text = current_setting('app.tv', true)"

sql = [
    "ALTER TABLE tv_tv ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE tv_tv FORCE ROW LEVEL SECURITY",
    f"CREATE POLICY familia ON tv_tv USING ({FAMILIA}) WITH CHECK ({FAMILIA})",
    f"CREATE POLICY lee_propio ON tv_tv FOR SELECT USING ({PROPIO})",
    f"CREATE POLICY cambia_propio ON tv_tv FOR UPDATE USING ({PROPIO}) WITH CHECK ({PROPIO})",
    "CREATE POLICY operador ON tv_tv FOR SELECT"
    " USING (current_setting('app.operador', true) = 'si')",
]
for t in SOLO_FAMILIA:
    sql += [
        f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY",
        f"CREATE POLICY familia ON {t} USING ({FAMILIA}) WITH CHECK ({FAMILIA})",
    ]
sql.append("REVOKE UPDATE, DELETE, TRUNCATE ON tv_auditoria FROM panel_app")


class Migration(migrations.Migration):
    dependencies = [("tv", "0001_initial")]
    operations = [migrations.RunSQL(sql, migrations.RunSQL.noop)]

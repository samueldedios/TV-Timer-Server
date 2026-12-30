# SPDX-License-Identifier: AGPL-3.0-or-later
"""Quién vio cada rato, con la misma seguridad por filas que lo demás."""

import django.db.models.deletion
from django.db import migrations, models


FAMILIA = "familia_id::text = current_setting('app.familia', true)"
sql = []
for t in ("tv_persona", "tv_tramo"):
    sql += [
        f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY",
        f"CREATE POLICY familia ON {t} USING ({FAMILIA}) WITH CHECK ({FAMILIA})",
    ]


class Migration(migrations.Migration):
    dependencies = [
        ("tv", "0002_filas"),
    ]

    operations = [
        migrations.CreateModel(
            name="Persona",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("ident", models.CharField(max_length=40)),
                ("nombre", models.CharField(max_length=40)),
                ("color", models.PositiveSmallIntegerField()),
                (
                    "familia",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="tv.familia"),
                ),
                (
                    "tv",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="tv.tv"),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("tv", "ident"), name="una_persona_por_tv")
                ],
            },
        ),
        migrations.CreateModel(
            name="Tramo",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("dia", models.DateField()),
                ("desde", models.DateTimeField()),
                ("segundos", models.PositiveIntegerField()),
                ("bloqueo", models.BooleanField()),
                ("app", models.CharField(max_length=150)),
                ("nombre", models.CharField(max_length=150)),
                ("quien", models.CharField(blank=True, max_length=40)),
                (
                    "familia",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="tv.familia"),
                ),
                (
                    "tv",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="tv.tv"),
                ),
            ],
            options={
                "indexes": [
                    models.Index(fields=["familia", "dia"], name="tv_tramo_familia_c3ff54_idx")
                ],
                "constraints": [
                    models.UniqueConstraint(fields=("tv", "desde"), name="un_tramo_por_inicio")
                ],
            },
        ),
        migrations.RunSQL(sql, migrations.RunSQL.noop),
    ]

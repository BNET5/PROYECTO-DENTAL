from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("radiographs", "0005_radiographreview")]

    operations = [
        migrations.CreateModel(
            name="RadiographAnalysisAudit",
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
                ("radiograph_id", models.PositiveBigIntegerField(db_index=True)),
                ("patient_id", models.PositiveBigIntegerField(db_index=True)),
                ("analyzed_at", models.DateTimeField()),
                ("payload", models.JSONField()),
                ("previous_hash", models.CharField(blank=True, max_length=64)),
                ("record_hash", models.CharField(max_length=64, unique=True)),
            ],
            options={"ordering": ("pk",)},
        )
    ]

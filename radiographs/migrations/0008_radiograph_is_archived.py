from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("radiographs", "0007_radiograph_is_synthetic")]

    operations = [
        migrations.AddField(
            model_name="radiograph",
            name="is_archived",
            field=models.BooleanField(
                default=False,
                help_text="Oculta la radiografía del expediente activo sin borrar el archivo ni su revisión.",
                verbose_name="archivada",
            ),
        ),
    ]

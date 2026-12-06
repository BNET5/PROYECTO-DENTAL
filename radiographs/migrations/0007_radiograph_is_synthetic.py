from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("radiographs", "0006_radiographanalysisaudit")]

    operations = [
        migrations.AddField(
            model_name="radiograph",
            name="is_synthetic",
            field=models.BooleanField(
                default=False,
                help_text="Imagen generada para pruebas de interfaz; no es una radiografía clínica.",
                verbose_name="imagen sintética de demostración",
            ),
        ),
    ]

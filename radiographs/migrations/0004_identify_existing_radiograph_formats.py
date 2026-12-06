from django.db import migrations


def identify_existing_formats(apps, schema_editor):
    Radiograph = apps.get_model("radiographs", "Radiograph")
    extensions = {
        ".dcm": "dicom",
        ".dicom": "dicom",
        ".jpg": "jpeg",
        ".jpeg": "jpeg",
        ".png": "png",
        ".tif": "tiff",
        ".tiff": "tiff",
    }
    database = schema_editor.connection.alias
    for radiograph in Radiograph.objects.using(database).filter(file_format="unknown").only(
        "pk", "image"
    ).iterator():
        extension = "." + radiograph.image.name.rsplit(".", 1)[-1].lower()
        file_format = extensions.get(extension)
        if file_format:
            Radiograph.objects.using(database).filter(pk=radiograph.pk).update(
                file_format=file_format
            )


class Migration(migrations.Migration):
    dependencies = [
        ("radiographs", "0003_radiograph_analysis_error_and_more"),
    ]

    operations = [
        migrations.RunPython(
            identify_existing_formats,
            migrations.RunPython.noop,
        ),
    ]

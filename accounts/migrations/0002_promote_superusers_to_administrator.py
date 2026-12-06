from django.db import migrations


def promote_superusers(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.using(schema_editor.connection.alias).filter(is_superuser=True).exclude(
        role="administrator"
    ).update(role="administrator")


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]

    operations = [migrations.RunPython(promote_superusers, migrations.RunPython.noop)]

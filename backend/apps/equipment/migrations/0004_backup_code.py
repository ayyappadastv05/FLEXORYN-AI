import secrets

from django.db import migrations, models

import apps.equipment.models


def give_every_machine_a_code(apps, schema_editor):
    """Machines that already exist get their own random 5-digit number. Nothing else about them changes."""
    Equipment = apps.get_model('equipment', 'Equipment')
    used = set()
    for eq in Equipment.objects.order_by('id'):
        while True:
            code = str(secrets.randbelow(90000) + 10000)
            if code not in used:
                break
        used.add(code)
        Equipment.objects.filter(pk=eq.pk).update(backup_code=code)


class Migration(migrations.Migration):
    dependencies = [('equipment', '0003_downtime_intervals')]

    operations = [
        migrations.AddField(model_name='equipment', name='backup_code', field=models.CharField(max_length=5, null=True, blank=True, editable=False)),
        migrations.RunPython(give_every_machine_a_code, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='equipment', name='backup_code',
            field=models.CharField(default=apps.equipment.models.new_backup_code, editable=False, max_length=5, unique=True,
                                   help_text='5-digit number printed under the QR code. Used when the QR cannot be scanned.')),
    ]

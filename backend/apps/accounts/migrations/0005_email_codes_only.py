from django.db import migrations, models


def drop_text_message_codes(apps, schema_editor):
    apps.get_model('accounts', 'OneTimeCode').objects.filter(channel='sms').delete()


class Migration(migrations.Migration):
    """Sign-in codes are sent by email only. Old text-message codes are removed and the phone-verified flag goes away; the phone number itself stays as a contact detail."""

    dependencies = [('accounts', '0004_otp_codes_and_verification')]

    operations = [
        migrations.RunPython(drop_text_message_codes, migrations.RunPython.noop),
        migrations.RemoveField(model_name='user', name='phone_verified'),
        migrations.AlterField(model_name='onetimecode', name='channel', field=models.CharField(choices=[('email', 'Email')], max_length=10)),
    ]

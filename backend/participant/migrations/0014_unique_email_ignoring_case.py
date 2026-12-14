# One account per email, whatever the case. Sign-up already checks it; this also stops two concurrent sign-ups (whose
# IntegrityError register_participant reports as `email_taken`). Accounts without an email (admin-only) are exempt.
# The 22 legacy duplicates were merged by hand on 2026-12-14; on a database that still has some, this fails.

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('participant', '0013_plan_addons_kept_by_default'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.RunSQL(
            "CREATE UNIQUE INDEX auth_user_email_lower_unique ON auth_user (lower(email)) WHERE email <> ''",
            'DROP INDEX auth_user_email_lower_unique',
        ),
    ]

"""Deletes every stream row, before 0004 links streams to the session they stream.

One-way. The rows deleted are the 10th edition's 21 streams (April 2025), all over and never shown again. They only
copied a title and a time, with no link to their sub-event, so they cannot be carried into the new shape. Reversing
this migration does not bring them back. It runs on its own so the deletion is committed before 0004 alters the
table: PostgreSQL refuses to alter a table with pending deferred foreign-key checks.
"""

from django.db import migrations


def delete_streams(apps, schema_editor):
    apps.get_model('skyroom', 'SkyroomEvent').objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ('skyroom', '0002_remove_skyroomevent_plan_skyroomevent_plans'),
    ]

    operations = [
        migrations.RunPython(delete_streams, migrations.RunPython.noop),
    ]

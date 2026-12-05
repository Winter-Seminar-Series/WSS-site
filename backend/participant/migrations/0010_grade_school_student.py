from django.db import migrations, models


class Migration(migrations.Migration):
    """Adds School Student below Bachelor. Choices only: no column change, existing rows keep their grade."""

    dependencies = [
        ('participant', '0009_grade_no_default'),
    ]

    operations = [
        migrations.AlterField(
            model_name='participantinfo',
            name='grade',
            field=models.CharField(
                blank=True,
                choices=[('S', 'School Student'), ('B', 'Bachelor'), ('M', 'Master'), ('P', 'PhD')],
                max_length=1,
            ),
        ),
    ]

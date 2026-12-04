from django.db import migrations, models


class Migration(migrations.Migration):
    """Adds the Hybrid venue (in person and streamed). Choices only: no column change."""

    dependencies = [
        ('core', '0021_lab_lounge_brochure'),
    ]

    operations = [
        migrations.AlterField(
            model_name='subevent',
            name='venue',
            field=models.CharField(choices=[('V', 'Virtual'), ('P', 'Physical'), ('H', 'Hybrid')], default='V', max_length=1),
        ),
    ]

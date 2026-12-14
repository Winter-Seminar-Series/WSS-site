# Group checkout was never offered by the frontend and the table is empty in production.

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('payment', '0010_protect_used_discounts'),
    ]

    operations = [
        migrations.DeleteModel(name='GroupPaymentRequest'),
    ]

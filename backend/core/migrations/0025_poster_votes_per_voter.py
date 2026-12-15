from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    """A visitor now votes for up to three posters instead of one. The cap is enforced in core.services, under a lock
    on the voter; the database still forbids two votes for the same poster. Every existing row stays valid, so this
    is reversible only while nobody has cast a second vote in an edition."""

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('core', '0024_poster_voting'),
    ]

    operations = [
        migrations.RemoveConstraint(model_name='postervote', name='unique_poster_vote_per_user_event'),
        migrations.AddConstraint(
            model_name='postervote',
            constraint=models.UniqueConstraint(fields=('user', 'poster'), name='unique_poster_vote_per_user_poster'),
        ),
        migrations.AddIndex(
            model_name='postervote',
            index=models.Index(fields=('user', 'event'), name='core_postervote_user_event'),
        ),
    ]

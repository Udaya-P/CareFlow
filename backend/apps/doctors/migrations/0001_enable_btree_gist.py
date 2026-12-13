from django.contrib.postgres.operations import BtreeGistExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Lets the slot overlap constraint compare doctor IDs in a GiST index."""

    initial = True

    dependencies = []

    operations = [BtreeGistExtension()]

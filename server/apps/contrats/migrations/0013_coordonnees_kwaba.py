# Contracts, preamble: Kwa-Ba's phone numbers and email (variable societe.coordonnees, « joignable au … et à
# l'adresse … »). Only this sentence changes, in the templates as the back-office may have edited them; a template that
# changes gets a new version, the contracts already issued keep the text of theirs.
from django.db import migrations

ANCIEN = "exploitant la plateforme Kwa-Ba ({{ societe.site }}), représentée par"
NOUVEAU = "exploitant la plateforme Kwa-Ba ({{ societe.site }}), {{ societe.coordonnees }}, représentée par"


def appliquer(apps, schema_editor):
    Modele = apps.get_model('contrats', 'ModeleContratModel')
    for modele in Modele.objects.all():
        corps = modele.corps.replace('\r\n', '\n')
        if ANCIEN in corps:
            modele.corps, modele.version = corps.replace(ANCIEN, NOUVEAU, 1), modele.version + 1
            modele.save(update_fields=['corps', 'version'])


class Migration(migrations.Migration):
    dependencies = [('contrats', '0012_hote_sans_lien_direct')]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]

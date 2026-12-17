# Host contract, article 2: the line of the Kwa-Ba Direct link (5 %) is taken out, the contract does not need it. Only
# this line goes, in the template as the back-office may have edited it; a template that changes gets a new version,
# the contracts already issued keep the text of theirs.
from django.db import migrations

LIGNE = "– Lien Kwa-Ba Direct (propres clients de l'Hôte, dès son ouverture) : 5 %, sans frais de service pour le client.\n"


def appliquer(apps, schema_editor):
    Modele = apps.get_model('contrats', 'ModeleContratModel')
    for modele in Modele.objects.filter(type='hote'):
        corps = modele.corps.replace('\r\n', '\n')
        if LIGNE in corps:
            modele.corps, modele.version = corps.replace(LIGNE, '', 1), modele.version + 1
            modele.save(update_fields=['corps', 'version'])


class Migration(migrations.Migration):
    dependencies = [('contrats', '0011_grille_15_decembre_2026')]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]

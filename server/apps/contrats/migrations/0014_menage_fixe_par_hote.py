# Host contract, article 3.1 (17 December 2026): the host sets the cleaning fee of their listing within the range of
# Kwa-Ba by listing type, or charges none. Only this sentence changes, in the template as the back-office may have
# edited it; a template that changes gets a new version, the contracts already issued keep the text of theirs.
from django.db import migrations

ANCIEN = ("Les frais de ménage suivent le barème de KWA-BA selon le type de logement ({{ tarifs.frais_menage }}) : "
          "payés par le client, ils sont reversés en totalité à l'Hôte, sans commission.")
NOUVEAU = ("Il fixe aussi ses frais de ménage, dans la fourchette de KWA-BA selon le type de logement "
           "({{ tarifs.frais_menage }}), ou n'en demande pas : payés par le client, ils sont reversés en totalité à "
           "l'Hôte, sans commission.")


def appliquer(apps, schema_editor):
    Modele = apps.get_model('contrats', 'ModeleContratModel')
    for modele in Modele.objects.filter(type='hote'):
        corps = modele.corps.replace('\r\n', '\n')
        if ANCIEN in corps:
            modele.corps, modele.version = corps.replace(ANCIEN, NOUVEAU, 1), modele.version + 1
            modele.save(update_fields=['corps', 'version'])


class Migration(migrations.Migration):
    dependencies = [('contrats', '0013_coordonnees_kwaba')]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]

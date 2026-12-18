# Charter of the Kwa-Ba Partners Network, appended to every contract (18 December 2026): the sentence on the Lien Kwa-Ba
# Direct and its rates is removed. Only this sentence changes, in the templates as the back-office may have edited
# them; a template that changes gets a new version, the contracts already issued keep the text of theirs.
from django.db import migrations

PHRASE = (" Le partenaire qui souhaite servir ses propres clients par la Plateforme peut utiliser le Lien Kwa-Ba Direct, "
          "à tarif réduit, dès son ouverture : 5 % pour un hôte, 6 % pour un hôtel, 8 % pour un propriétaire de "
          "véhicule, 500 F CFA par jour pour un chauffeur.")


def appliquer(apps, schema_editor):
    Modele = apps.get_model('contrats', 'ModeleContratModel')
    for modele in Modele.objects.all():
        corps = modele.corps.replace('\r\n', '\n')
        if PHRASE in corps:
            modele.corps, modele.version = corps.replace(PHRASE, '', 1), modele.version + 1
            modele.save(update_fields=['corps', 'version'])


class Migration(migrations.Migration):
    dependencies = [('contrats', '0014_menage_fixe_par_hote')]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]

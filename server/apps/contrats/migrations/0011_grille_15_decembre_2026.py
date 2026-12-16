# Contracts, price grid of 15 December 2026 (decision of the associates): the Founders Programme of the hosts lasts 3
# months (was 6), and a hotel's prices are shown "all included" to the customer (the service fees melt into the price,
# with no line of their own). Only these sentences change, in the templates as the back-office may have edited them; a
# template that changes gets a new version, the contracts already issued keep the text of theirs.
from django.db import migrations

REMPLACEMENTS = [
    # Charter, article 5 (appended to every template)
    ("– Fondateurs : 50 premiers hôtes, 20 premiers propriétaires de véhicules, 10 premiers chauffeurs ; avantages du "
     "Programme Fondateurs pendant 6 mois.",
     "– Fondateurs : 50 premiers hôtes, 20 premiers propriétaires de véhicules, 10 premiers chauffeurs ; avantages du "
     "Programme Fondateurs pendant 3 mois pour les hôtes, 6 mois pour les propriétaires de véhicules et les "
     "chauffeurs."),
    # Host, article 2
    ("– Programme Fondateurs (50 premiers hôtes) : {{ tarifs.commission_fondateur }} pendant 6 mois ;",
     "– Programme Fondateurs (50 premiers hôtes) : {{ tarifs.commission_fondateur }} pendant 3 mois ;"),
    # Hotel, article 2
    ("4 % entreprises) : payés par le client, ils ne réduisent pas le revenu de l'Établissement.",
     "4 % entreprises) : inclus dans le prix affiché au client (prix tout compris, sans frais visibles), ils sont "
     "payés par le client et ne réduisent pas le revenu de l'Établissement."),
]


def appliquer(apps, schema_editor):
    Modele = apps.get_model('contrats', 'ModeleContratModel')
    for modele in Modele.objects.all():
        corps = modele.corps.replace('\r\n', '\n')
        nouveau = corps
        for ancien, remplacant in REMPLACEMENTS:
            nouveau = nouveau.replace(ancien, remplacant)
        if nouveau != corps:
            modele.corps, modele.version = nouveau, modele.version + 1
            modele.save(update_fields=['corps', 'version'])


class Migration(migrations.Migration):
    dependencies = [('contrats', '0010_versement_48h')]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]

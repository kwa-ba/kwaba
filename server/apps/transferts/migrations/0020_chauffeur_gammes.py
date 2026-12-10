from django.db import migrations, models


def remplir(apps, schema_editor):
    """Each driver drives at least their range."""
    Chauffeur = apps.get_model('transferts', 'ChauffeurModel')
    for c in Chauffeur.objects.exclude(categorie='').only('pk', 'categorie'):
        Chauffeur.objects.filter(pk=c.pk).update(gammes=[c.categorie])


class Migration(migrations.Migration):

    dependencies = [
        ('transferts', '0019_groupe_sanguin'),
    ]

    operations = [
        migrations.AddField(
            model_name='chauffeurmodel',
            name='gammes',
            field=models.JSONField(blank=True, default=list, help_text='Gammes conduites, la principale en premier'),
        ),
        migrations.RunPython(remplir, migrations.RunPython.noop),
    ]

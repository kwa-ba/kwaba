from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('legal', '0005_legal_notice_version_1')]

    operations = [
        migrations.AlterField(
            model_name='legaldocumentversionmodel',
            name='document',
            field=models.CharField(choices=[('terms_of_sale', 'Conditions générales de vente'),
                                            ('terms_of_use', "Conditions générales d'utilisation"),
                                            ('legal_notice', 'Mentions légales')], max_length=30),
        ),
    ]

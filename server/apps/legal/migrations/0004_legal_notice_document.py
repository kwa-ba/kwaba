from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('legal', '0003_terms_of_sale_2_6')]

    operations = [
        migrations.AlterField(
            model_name='legaldocumentversionmodel',
            name='document',
            field=models.CharField(choices=[('terms_of_sale', 'Conditions générales de vente'),
                                            ('legal_notice', 'Mentions légales')], max_length=30),
        ),
    ]

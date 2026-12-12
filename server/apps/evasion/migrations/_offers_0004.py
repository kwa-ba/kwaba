"""The former Bord de mer boards are not carried over (ADR-059): the module was hidden in production and the
pre-production only held the boards of seed_evasion_demo. The migration checks it before dropping them."""
DEMO_LISTINGS = ('Hôtel Sarakawa View', 'Résidence Baguida Plage', 'Avépozo Beach Lodge', 'Lac Togo Resort',
                 'Aného Bay Resort')


def _listing_names(schema_editor, listing_ids) -> set[str]:
    """Names of these listings, read in the table of the hebergements module: a one-time read, the migration cannot
    go through its interface."""
    if not listing_ids:
        return set()
    with schema_editor.connection.cursor() as cursor:
        cursor.execute('SELECT name FROM hebergements_hebergementmodel WHERE id::text = ANY(%s)',
                       [[str(i) for i in listing_ids]])
        return {row[0] for row in cursor.fetchall()}


def drop_seaside_boards(apps, schema_editor):
    offers = apps.get_model('evasion', 'EvasionOfferModel')
    listing_ids = list(offers.objects.values_list('listing_id', flat=True))
    names = _listing_names(schema_editor, listing_ids)
    others = names - set(DEMO_LISTINGS)
    if others:
        raise RuntimeError(
            f'{len(listing_ids)} formule(s) Bord de mer dont certaines hors démonstration ({", ".join(sorted(others))}) '
            ': reprenez-les avant de migrer (ADR-059).')
    offers.objects.all().delete()


def delete_offers(apps, schema_editor):
    """Back to one board per listing: the offers of the collections cannot become boards, they are dropped."""
    for name in ('EvasionOfferFileModel', 'EvasionOfferDraftModel', 'EvasionOfferModel'):
        apps.get_model('evasion', name).objects.all().delete()

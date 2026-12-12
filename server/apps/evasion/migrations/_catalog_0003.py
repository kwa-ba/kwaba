"""Collections, zones and localities created by the migration 0003 (ADR-058). Frozen here: later changes are made in
the back-office. The name starts with « _ »: Django does not take it for a migration."""

COLLECTIONS = [
    {
        'code': 'seaside', 'icon': 'waves', 'position': 1, 'state': 'active',
        'name': {'fr': 'Bord de mer', 'en': 'Seaside'},
        'tagline': {'fr': 'Les pieds dans le sable, de Lomé-plage à Aného.',
                    'en': 'Feet in the sand, from Lomé beach to Aného.'},
        'presentation': {
            'fr': "Des établissements du littoral qui proposent une formule de séjour à un seul prix, de la nuitée au "
                  "tout compris. L'équipe Kwa-Ba vérifie sur place ce qui est inclus.",
            'en': 'Coastal establishments offering a stay package at a single price, from the room only to all '
                  'inclusive. The Kwa-Ba team checks on site what is included.',
        },
        'accepted_listing_types': ['chambre_hotel', 'residence', 'auberge', 'villa'],
    },
    {
        'code': 'nature_forest', 'icon': 'trees', 'position': 2, 'state': 'draft',
        'name': {'fr': 'Nature et forêt', 'en': 'Nature and forest'},
        'tagline': {'fr': 'Dormez au pied des sentiers, des cascades et de la forêt de Kpalimé.',
                    'en': 'Sleep close to the trails, waterfalls and forests around Kpalimé town.'},
        'presentation': {
            'fr': "Pour les logements proches de la nature. Vous proposez des randonnées ou des sorties, avec ou sans "
                  "guide. L'équipe Kwa-Ba vérifie sur place.",
            'en': 'For stays surrounded by nature. You offer hikes or outings, with or without a guide. The Kwa-Ba '
                  'team checks everything on site.',
        },
        'accepted_listing_types': ['auberge', 'villa', 'maison_entiere', 'chambre_hotel', 'residence'],
    },
    {
        'code': 'culture_traditions', 'icon': 'drum', 'position': 3, 'state': 'draft',
        'name': {'fr': 'Culture et traditions', 'en': 'Culture and traditions'},
        'tagline': {'fr': 'Faites découvrir un village, ses savoir-faire et ses usages, avec respect.',
                    'en': 'Introduce guests to a village, its crafts and its customs, with respect.'},
        'presentation': {
            'fr': 'Pour les hôtes qui font rencontrer une communauté. Vous précisez le lieu visité et les règles à '
                  "suivre. L'accord du village est demandé.",
            'en': 'For hosts who introduce guests to a community. You state the place visited and the rules to '
                  "follow. The village's consent is required.",
        },
        'accepted_listing_types': ['chambre_privee', 'maison_entiere', 'auberge', 'chambre_hotel'],
    },
]

# Code → (French name, English name, position, localities). The coastal zones keep the codes of shared/coastal_zones.
ZONES = {
    'lome_beach': ('Lomé-plage', 'Lomé beach', 1, []),
    'baguida': ('Baguida', 'Baguida', 2, ['baguida']),
    'avepozo': ('Avépozo', 'Avépozo', 3, ['avepozo']),
    'agbodrafo': ('Agbodrafo / lac Togo', 'Agbodrafo / Lake Togo', 4, ['agbodrafo', 'lac togo', 'togoville']),
    'aneho': ('Aného', 'Aného', 5, ['aneho', 'glidji']),
    'plateaux': ('Plateaux', 'Plateaux', 10, ['kpalime', 'kloto', 'kpime', 'agou', 'atakpame', 'badou', 'danyi']),
    'centrale': ('Centrale', 'Central', 11, ['sokode', 'tchamba', 'sotouboua', 'blitta']),
    'kara': ('Kara', 'Kara', 12, ['kara', 'bassar', 'niamtougou', 'kande']),
    'savanes': ('Savanes', 'Savanes', 13, ['dapaong', 'mango', 'cinkasse']),
}
SEASIDE_ZONES = ('lome_beach', 'baguida', 'avepozo', 'agbodrafo', 'aneho')


def _check_constraints_now(schema_editor):
    """Checks the deferred foreign keys now: PostgreSQL refuses to alter a table with pending checks, which the
    migration does right after these rows."""
    schema_editor.execute('SET CONSTRAINTS ALL IMMEDIATE')
    schema_editor.execute('SET CONSTRAINTS ALL DEFERRED')


def create_catalog(apps, schema_editor):
    collections = apps.get_model('evasion', 'EvasionCollectionModel')
    zones = apps.get_model('evasion', 'EvasionZoneModel')
    localities = apps.get_model('evasion', 'EvasionZoneLocalityModel')
    openings = apps.get_model('evasion', 'EvasionZoneOpeningModel')
    for data in COLLECTIONS:
        collections.objects.create(**data)
    for code, (french, english, position, labels) in ZONES.items():
        zone, created = zones.objects.get_or_create(code=code)
        zone.country, zone.name, zone.position = 'TG', {'fr': french, 'en': english}, position
        zone.save()
        localities.objects.bulk_create(localities(zone=zone, label=label) for label in labels)
        # Bord de mer keeps the zones switched in the back-office (ADR-050); everything else starts closed
        if code in SEASIDE_ZONES:
            openings.objects.create(collection_id='seaside', zone=zone, is_open=created or zone.is_open,
                                    updated_at=None if created else zone.updated_at,
                                    updated_by_id=None if created else zone.updated_by_id)
    _check_constraints_now(schema_editor)


def back_to_seaside_zones(apps, schema_editor):
    """Only the coastal zones, open as they were for Bord de mer."""
    zones = apps.get_model('evasion', 'EvasionZoneModel')
    openings = apps.get_model('evasion', 'EvasionZoneOpeningModel')
    zones.objects.exclude(code__in=SEASIDE_ZONES).delete()
    for opening in openings.objects.filter(collection_id='seaside'):
        zones.objects.filter(code=opening.zone_id).update(
            is_open=opening.is_open, updated_at=opening.updated_at, updated_by_id=opening.updated_by_id)
    _check_constraints_now(schema_editor)

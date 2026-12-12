"""Version 1 of the forms of the three collections, created by the migration 0004 (ADR-059): Bord de mer from the
former board (ADR-049), Nature et forêt and Culture et traditions from the mock-up « Proposition Évasion » of
9 December 2026. Frozen here: later changes are new versions published in the back-office."""
from ._catalog_0003 import _check_constraints_now


def _t(fr: str, en: str) -> dict:
    return {'fr': fr, 'en': en}


def _choices(*items) -> list[dict]:
    return [{'code': code, 'label': _t(fr, en)} for code, fr, en in items]


HOST_NOTES = {
    'code': 'host_notes', 'type': 'text', 'display_role': 'host_notes', 'options': {'max_length': 1000},
    'label': _t("Précisions de l'hôte", 'Notes from the host'),
    'help': _t('Affiché à part, non vérifié par Kwa-Ba.', 'Shown apart, not checked by Kwa-Ba.'),
}

INCLUSIONS = _choices(
    ('pool_access', 'Accès piscine', 'Pool access'), ('sun_loungers', 'Transats', 'Sun loungers'),
    ('kayak', 'Kayak', 'Kayak'), ('paddle', 'Paddle', 'Paddle board'), ('pedal_boat', 'Pédalo', 'Pedal boat'),
    ('beach_volleyball', 'Beach-volley', 'Beach volleyball'),
    ('water_sports_initiation', 'Initiation aux sports nautiques', 'Water sports initiation'),
    ('beach_gear', 'Matériel de plage', 'Beach gear'), ('dj_night', 'Soirée DJ', 'DJ night'),
    ('bonfire', 'Feu de camp', 'Bonfire'), ('kids_club', 'Club enfants', 'Kids club'), ('spa', 'Spa', 'Spa'),
    ('airport_transfer', 'Transfert aéroport', 'Airport transfer'),
    ('beach_shuttle', 'Navette plage', 'Beach shuttle'), ('air_conditioning', 'Climatisation', 'Air conditioning'),
    ('daily_housekeeping', 'Ménage quotidien', 'Daily housekeeping'), ('wifi', 'Wi-Fi', 'Wi-Fi'),
    ('wristband', 'Bracelet tout compris', 'All-inclusive wristband'),
    ('seafood_table', 'Table de fruits de mer', 'Seafood table'),
    ('beach_barbecue', 'Barbecue sur la plage', 'Beach barbecue'),
    ('sunset_cocktail', 'Cocktail au coucher du soleil', 'Sunset cocktail'),
    ('private_dinner', 'Dîner privé', 'Private dinner'), ('drinks', 'Boissons', 'Drinks'),
)

FORMS = {
    'seaside': [
        {'code': 'beach_access_on_foot', 'type': 'yes_no', 'required': True, 'disqualifying': True,
         'agent_check': 'visit', 'display_role': 'vital_commitment', 'traveller_visible': True,
         'label': _t('Les voyageurs accèdent à la plage à pied', 'Guests can walk to the beach')},
        {'code': 'board_type', 'type': 'choice', 'required': True, 'traveller_visible': True, 'filterable': True,
         'agent_check': 'visit', 'display_role': 'all_inclusive_badge',
         'label': _t('Formule', 'Board'),
         'options': {'choices': _choices(
             ('room_only', 'Nuitée seule', 'Room only'), ('breakfast', 'Petit-déjeuner', 'Breakfast'),
             ('half_board', 'Demi-pension', 'Half board'), ('full_board', 'Pension complète', 'Full board'),
             ('all_inclusive', 'Tout compris', 'All inclusive'))}},
        {'code': 'view', 'type': 'choice', 'traveller_visible': True, 'filterable': True,
         'label': _t('Vue', 'View'),
         'options': {'choices': _choices(('sea', 'Vue mer', 'Sea view'), ('lagoon', 'Vue lagune', 'Lagoon view'),
                                         ('garden', 'Vue jardin', 'Garden view'))}},
        {'code': 'inclusions', 'type': 'choice', 'traveller_visible': True, 'agent_check': 'visit',
         'label': _t('Inclus dans le prix', 'Included in the price'),
         'options': {'multiple': True, 'choices': INCLUSIONS}},
        {'code': 'supervised_beach', 'type': 'yes_no', 'traveller_visible': True, 'agent_check': 'visit',
         'display_role': 'swimming_safety', 'label': _t('Plage surveillée', 'Lifeguards on the beach')},
        {'code': 'swimming_rules', 'type': 'text', 'traveller_visible': True, 'display_role': 'swimming_safety',
         'options': {'max_length': 1000}, 'label': _t('Consignes de baignade', 'Swimming rules')},
        HOST_NOTES,
    ],
    'nature_forest': [
        {'code': 'first_aid_kit', 'type': 'yes_no', 'required': True, 'disqualifying': True, 'agent_check': 'visit',
         'display_role': 'vital_commitment',
         'label': _t('Je fournis une trousse de premiers secours accessible aux voyageurs',
                     'I commit to keeping a stocked first-aid kit that guests can reach at any time')},
        {'code': 'hikes_offered', 'type': 'yes_no', 'traveller_visible': True, 'filterable': True,
         'label': _t('Randonnées proposées', 'Hikes offered')},
        {'code': 'hike_duration_hours', 'type': 'number', 'required': True, 'depends_on': 'hikes_offered',
         'traveller_visible': True, 'label': _t('Durée habituelle', 'Usual duration'),
         'options': {'min': 0.5, 'max': 12, 'unit': _t('heures', 'hours')}},
        {'code': 'hike_level', 'type': 'choice', 'required': True, 'depends_on': 'hikes_offered',
         'traveller_visible': True, 'filterable': True, 'label': _t('Niveau', 'Level'),
         'options': {'choices': _choices(('easy', 'Facile', 'Easy'), ('medium', 'Moyen', 'Moderate'),
                                         ('hard', 'Soutenu', 'Challenging'))}},
        {'code': 'guide_included', 'type': 'yes_no', 'traveller_visible': True, 'filterable': True,
         'agent_check': 'visit', 'label': _t('Guide inclus', 'Guide included')},
        {'code': 'guide_name', 'type': 'text', 'required': True, 'depends_on': 'guide_included',
         'agent_check': 'remote', 'options': {'max_length': 120}, 'label': _t('Nom du guide', "Guide's name")},
        {'code': 'guide_phone', 'type': 'phone', 'required': True, 'depends_on': 'guide_included',
         'agent_check': 'remote', 'label': _t('Téléphone du guide', "Guide's phone")},
        HOST_NOTES,
        {'code': 'trail_photos', 'type': 'photo', 'required': True, 'traveller_visible': True,
         'agent_check': 'remote', 'options': {'max_files': 6},
         'label': _t('Photos du sentier ou de la cascade', 'Photos of the trail or the waterfall'),
         'help': _t('JPG ou PNG. Compressée avant envoi.', 'JPG or PNG. Compressed before sending.')},
    ],
    'culture_traditions': [
        {'code': 'village_consent', 'type': 'yes_no', 'required': True, 'disqualifying': True,
         'agent_check': 'visit',
         'label': _t('Le village visité a-t-il donné son accord ?', 'Has the village you visit given its consent?')},
        {'code': 'village_visited', 'type': 'text', 'required': True, 'traveller_visible': True,
         'options': {'max_length': 120}, 'label': _t('Village visité', 'Village visited')},
        {'code': 'photo_rule', 'type': 'choice', 'required': True, 'traveller_visible': True, 'agent_check': 'visit',
         'label': _t('Règle de photo', 'Photo rule'),
         'options': {'choices': _choices(('allowed', 'Autorisées', 'Allowed'),
                                         ('on_request', 'Sur demande', 'On request'),
                                         ('forbidden', 'Interdites', 'Not allowed'))}},
        {'code': 'village_letter', 'type': 'document', 'required': True, 'agent_check': 'remote',
         'options': {'max_files': 3}, 'label': _t('Courrier ou attestation du village', "The village's letter"),
         'help': _t('PDF ou photo. Jamais visible des voyageurs.', 'PDF or photo. Never shown to guests.')},
        HOST_NOTES,
    ],
}


def create_forms(apps, schema_editor):
    from django.utils import timezone

    versions = apps.get_model('evasion', 'EvasionFormVersionModel')
    definitions = apps.get_model('evasion', 'EvasionFieldDefinitionModel')
    for collection, fields in FORMS.items():
        version = versions.objects.create(collection_id=collection, number=1, published_at=timezone.now())
        definitions.objects.bulk_create(definitions(version=version, position=position, **field)
                                        for position, field in enumerate(fields))
    _check_constraints_now(schema_editor)


def delete_forms(apps, schema_editor):
    """Nature and Culture stay as drafts: the team activates them in the back-office (ADR-058)."""
    # Without cascade: Django mixes up the historical models when it collects them on the way back
    for name in ('EvasionFieldDefinitionModel', 'EvasionFormVersionModel'):
        apps.get_model('evasion', name).objects.all()._raw_delete(schema_editor.connection.alias)
    _check_constraints_now(schema_editor)

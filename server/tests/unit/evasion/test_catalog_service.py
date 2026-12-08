import uuid

import pytest

from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.exceptions import CatalogRefused
from apps.evasion.domain.places import Zone

from .fakes import NOW, coastal_zones, make_catalog, seaside_collection

ADMIN = uuid.uuid4()
PLATEAUX = Zone(code='plateaux', country='TG', name={'fr': 'Plateaux'}, position=10, localities=['kpalime'])
NATURE = Collection(code='nature_forest', name={'fr': 'Nature et forêt'}, tagline={'fr': 'Sentiers'},
                    presentation={'fr': 'Pour les logements proches de la nature.'}, accepted_listing_types=['auberge'],
                    state='active', position=2)


def test_travellers_see_active_collections_only_while_the_module_is_shown():
    draft = Collection(code='culture_traditions', name={'fr': 'Culture'}, tagline={}, presentation={},
                       accepted_listing_types=[])
    catalog = make_catalog(collections=[seaside_collection(), draft])

    assert [c.code for c in catalog.active_collections()] == ['seaside']
    assert make_catalog(module_active=False).active_collections() == []


def test_a_zone_opens_for_one_collection_only():
    catalog = make_catalog(collections=[seaside_collection(), NATURE], zones=[*coastal_zones(), PLATEAUX])

    catalog.switch_opening('nature_forest', 'plateaux', True, ADMIN)

    assert [z.code for z in catalog.zones_for_travellers('nature_forest')] == ['plateaux']
    assert 'plateaux' not in catalog.open_zone_codes('seaside')
    assert catalog.switch_opening('nature_forest', 'dakar', True, ADMIN) is None


def test_zones_filter_by_country_and_hide_an_inactive_collection():
    catalog = make_catalog(zones=[*coastal_zones(), Zone(code='grand_popo', country='BJ', name={'fr': 'Grand-Popo'})],
                           open_codes=('aneho', 'grand_popo'))

    assert [z.code for z in catalog.zones_for_travellers('seaside', 'bj')] == ['grand_popo']
    assert catalog.zones_for_travellers('unknown') is None
    assert make_catalog(module_active=False).zones_for_travellers('seaside') is None


def test_a_new_collection_is_a_draft_and_checks_what_the_team_entered():
    catalog = make_catalog()

    created = catalog.create_collection({'code': 'nature_forest', 'name': {'fr': ' Nature et forêt ', 'en': ''},
                                         'accepted_listing_types': ['auberge', 'auberge']})

    assert (created.state, created.name, created.accepted_listing_types) == ('draft', {'fr': 'Nature et forêt'},
                                                                            ['auberge'])
    with pytest.raises(CatalogRefused) as refusal:
        catalog.create_collection({'code': 'nature_forest'})
    assert 'code' in refusal.value.errors
    with pytest.raises(CatalogRefused) as refusal:
        catalog.create_collection({'code': 'x2', 'name': {'xx': 'Nope'}, 'accepted_listing_types': ['chateau']})
    assert set(refusal.value.errors) == {'name', 'accepted_listing_types'}


def test_activating_needs_the_french_texts():
    catalog = make_catalog()
    catalog.create_collection({'code': 'nature_forest', 'name': {'fr': 'Nature et forêt'}})

    with pytest.raises(CatalogRefused) as refusal:
        catalog.update_collection('nature_forest', {'state': 'active'})

    assert "l'accroche" in refusal.value.errors['state'][0]
    assert catalog.collections.get('nature_forest').state == 'draft'


def test_the_internal_note_keeps_its_author_and_date():
    catalog = make_catalog()

    collection = catalog.set_internal_note('seaside', ' Vérifier les maîtres-nageurs. ', ADMIN)

    assert (collection.internal_note, collection.internal_note_updated_by_id, collection.internal_note_updated_at) == \
        ('Vérifier les maîtres-nageurs.', ADMIN, NOW)
    assert catalog.set_internal_note('unknown', 'x', ADMIN) is None


def test_localities_are_normalized_and_give_the_zone_of_a_listing():
    catalog = make_catalog(zones=[*coastal_zones(), PLATEAUX])

    catalog.set_localities('plateaux', ['Kpalimé', 'Kpalimé', 'Kpimé-Atikpai', ' '])

    assert catalog.zones.get('plateaux').localities == ['kpalime', 'kpime atikpai']
    assert catalog.zone_of('KPIMÉ ATIKPAI', '') == 'plateaux'


def test_a_notice_needs_a_kind_and_a_french_text():
    catalog = make_catalog(zones=[PLATEAUX])

    with pytest.raises(CatalogRefused) as refusal:
        catalog.set_notice('plateaux', 'danger', {'en': 'Rainy season'}, ADMIN)
    assert set(refusal.value.errors) == {'kind', 'text'}

    zone = catalog.set_notice('plateaux', 'vigilance', {'fr': 'Pistes glissantes en saison des pluies.'}, ADMIN)
    assert (zone.notice.kind, zone.notice.updated_by_id) == ('vigilance', ADMIN)
    assert catalog.remove_notice('plateaux').notice is None


def test_a_new_zone_needs_a_country_and_a_french_name():
    catalog = make_catalog()

    with pytest.raises(CatalogRefused) as refusal:
        catalog.create_zone({'code': 'grand_popo', 'country': 'benin', 'name': {'en': 'Grand-Popo'}})
    assert set(refusal.value.errors) == {'country', 'name'}

    zone = catalog.create_zone({'code': 'grand_popo', 'country': 'bj', 'name': {'fr': 'Grand-Popo'}, 'position': 20})
    assert (zone.country, zone.position) == ('BJ', 20)

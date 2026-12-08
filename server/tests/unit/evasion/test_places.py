from apps.evasion.domain.catalog import Collection, missing_to_activate
from apps.evasion.domain.places import normalize_locality, zone_of

LOCALITIES = {'plateaux': ['kpalime', 'kpalime centre', 'kloto'], 'aneho': ['aneho', 'glidji']}


def test_localities_are_compared_without_case_accents_or_hyphens():
    assert normalize_locality('  Kpalimé-Centre ') == 'kpalime centre'


def test_the_zone_comes_from_the_city_then_from_the_place():
    assert zone_of('Kpalimé', '', LOCALITIES) == 'plateaux'
    assert zone_of('Ville inconnue', 'Glidji', LOCALITIES) == 'aneho'


def test_without_a_match_the_host_chooses_the_zone():
    assert zone_of('Lomé', 'Bè', LOCALITIES) is None
    assert zone_of('', '', LOCALITIES) is None


def test_a_collection_needs_its_french_texts_and_a_type_to_become_active():
    draft = Collection(code='nature_forest', name={'fr': 'Nature et forêt'}, tagline={'en': 'Sleep by the trails'},
                       presentation={'fr': ''}, accepted_listing_types=[])

    assert missing_to_activate(draft) == ['tagline', 'presentation', 'accepted_listing_types']

    ready = Collection(code='nature_forest', name={'fr': 'Nature et forêt'}, tagline={'fr': 'Dormez au pied des sentiers'},
                       presentation={'fr': 'Pour les logements proches de la nature.'}, accepted_listing_types=['villa'])
    assert missing_to_activate(ready) == []
    assert ready.accepts('villa') and not ready.accepts('studio')

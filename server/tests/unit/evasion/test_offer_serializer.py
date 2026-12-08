from apps.evasion.infrastructure.http.serializers import OfferSerializer


def _errors(**data):
    serializer = OfferSerializer(data={'coastal_zone': 'aneho', 'board_type': 'room_only', **data})
    serializer.is_valid()
    return serializer.errors


def test_inclusions_come_from_the_catalog():
    assert 'inclusions' in _errors(inclusions=['casino'])
    assert _errors(inclusions=['kayak', 'drinks']) == {}


def test_swimming_rules_have_a_maximum_length():
    assert 'swimming_rules' in _errors(swimming_rules='x' * 1001)

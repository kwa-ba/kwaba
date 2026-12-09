import uuid

import pytest

from apps.evasion.domain import answers
from apps.evasion.domain.fields import FieldDefinition, FormVersion, definition_errors

from .fakes import NATURE_FORM

PHOTO = str(uuid.uuid4())


def test_a_complete_offer_has_no_error():
    cleaned, errors = answers.check(NATURE_FORM, {'first_aid_kit': True, 'guide_included': True,
                                                  'guide_name': ' Komlan Agbeko ', 'guide_phone': '+228 90 00 00 00',
                                                  'trail_photos': [PHOTO, PHOTO]})

    assert errors == {}
    assert cleaned['guide_name'] == 'Komlan Agbeko'
    assert cleaned['guide_phone'] == '+22890000000'
    assert cleaned['trail_photos'] == [PHOTO]


def test_details_are_asked_only_when_their_parent_is_yes():
    cleaned, errors = answers.check(NATURE_FORM, {'first_aid_kit': True, 'guide_included': False,
                                                  'guide_name': 'Ignoré', 'trail_photos': [PHOTO]})

    assert errors == {}
    assert 'guide_name' not in cleaned


def test_missing_and_wrong_answers():
    _, errors = answers.check(NATURE_FORM, {'first_aid_kit': True, 'guide_included': True, 'guide_phone': '90 00'})

    assert errors == {'guide_name': 'field_required', 'guide_phone': 'phone_incomplete',
                      'trail_photos': 'field_required'}
    assert answers.missing(NATURE_FORM, {'first_aid_kit': True}) == ['trail_photos']


@pytest.mark.parametrize('phone, expected', [
    ('+228 90 00 00 00', '+22890000000'),
    ('00228 90-00-00-00', '+22890000000'),
    ('+228 90 00 00', None),
    ('90000000', None),
    ('+229 01 97 00 00 00', '+2290197000000'),
])
def test_phone_numbers(phone, expected):
    assert answers.normalized_phone(phone) == expected


def test_choices_numbers_and_text_lengths():
    version = FormVersion(collection='c', number=1, fields=[
        FieldDefinition(code='level', label={'fr': 'Niveau'}, type='choice',
                        options={'choices': [{'code': 'easy'}, {'code': 'hard'}]}),
        FieldDefinition(code='tags', label={'fr': 'Tags'}, type='choice',
                        options={'multiple': True, 'choices': [{'code': 'a'}, {'code': 'b'}]}),
        FieldDefinition(code='hours', label={'fr': 'Heures'}, type='number', options={'min': 0.5, 'max': 12}),
        FieldDefinition(code='note', label={'fr': 'Note'}, type='text', options={'max_length': 5}),
    ])

    cleaned, errors = answers.check(version, {'level': 'medium', 'tags': ['a', 'a', 'b'], 'hours': 20,
                                              'note': 'trop long'})

    assert cleaned == {'tags': ['a', 'b']}
    assert errors == {'level': 'field_unknown_choice', 'hours': 'field_out_of_range', 'note': 'field_too_long'}


def test_the_agent_rechecks_only_changed_fields_he_checks():
    changed = answers.changed_checked_fields(NATURE_FORM, {'guide_name': 'A', 'first_aid_kit': True},
                                             {'guide_name': 'B', 'first_aid_kit': True})
    assert [d.code for d in changed] == ['guide_name']


def test_definitions_the_team_cannot_publish():
    errors = definition_errors([
        FieldDefinition(code='a', label={}, type='color'),
        FieldDefinition(code='b', label={'fr': 'B'}, type='text', depends_on='a', disqualifying=True),
        FieldDefinition(code='b', label={'fr': 'B'}, type='photo', filterable=True),
    ])

    assert set(errors) == {'a', 'b'}
    assert 'Type inconnu.' in errors['a']
    assert 'Code en double.' in errors['b']


def test_a_disqualifying_answer_is_the_only_error_since_it_hides_the_form():
    _, errors = answers.check(NATURE_FORM, {'first_aid_kit': False, 'guide_included': True})

    assert errors == {'first_aid_kit': 'field_disqualifying'}

"""ADR-061: search filters read in the current form of a collection."""
from apps.evasion.domain.fields import FieldDefinition, FormVersion
from apps.evasion.domain.search import AnswerFilter, answer_filters

CHOICES = {'choices': [{'code': 'room_only'}, {'code': 'all_inclusive'}, {'code': 'half_board'}]}
FORM = FormVersion(collection='seaside', number=1, fields=[
    FieldDefinition(code='board_type', label={'fr': 'Formule'}, type='choice', options=CHOICES, filterable=True),
    FieldDefinition(code='inclusions', label={'fr': 'Inclus'}, type='choice', filterable=True,
                    options={'choices': [{'code': 'kayak'}, {'code': 'spa'}], 'multiple': True}),
    FieldDefinition(code='supervised_beach', label={'fr': 'Surveillée'}, type='yes_no', filterable=True),
    FieldDefinition(code='hike_duration_hours', label={'fr': 'Durée'}, type='number', filterable=True),
    FieldDefinition(code='view', label={'fr': 'Vue'}, type='choice', options={'choices': [{'code': 'sea'}]}),
])


def test_each_type_gives_its_filter():
    params = {'f_board_type': 'all_inclusive', 'f_inclusions': 'kayak,spa', 'f_supervised_beach': 'true',
              'f_hike_duration_hours_min': '2', 'f_hike_duration_hours_max': '4.5'}

    assert answer_filters(FORM, params) == [
        AnswerFilter('board_type', 'equals', 'all_inclusive'),
        AnswerFilter('inclusions', 'contains', ['kayak', 'spa']),
        AnswerFilter('supervised_beach', 'equals', True),
        AnswerFilter('hike_duration_hours', 'at_least', 2.0),
        AnswerFilter('hike_duration_hours', 'at_most', 4.5),
    ]


def test_several_values_of_a_single_choice_mean_one_or_the_other():
    assert answer_filters(FORM, {'f_board_type': 'room_only,half_board,casino'}) == [
        AnswerFilter('board_type', 'any_of', ['room_only', 'half_board'])]


def test_unknown_unfilterable_or_invalid_filters_are_left_out():
    params = {'f_view': 'sea', 'f_unknown': 'x', 'f_board_type': 'casino', 'f_supervised_beach': 'oui',
              'f_hike_duration_hours_min': 'deux', 'board_type': 'room_only'}

    assert answer_filters(FORM, params) == []
    assert answer_filters(None, {'f_board_type': 'room_only'}) == []

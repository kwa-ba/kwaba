import copy

import pytest

from apps.billetterie.domain import style
from apps.billetterie.domain.exceptions import EventRefused

# The palette of the mock-up: terracotta, sand, soft gold, sage
TERRE = {
    'colours': [{'name': 'Terracotta', 'hex': '#9c4a2f'}, {'name': 'Sable', 'hex': '#F3E3D0'},
                {'name': 'Or doux', 'hex': '#D9A441'}, {'name': 'Vert sauge', 'hex': '#8FA58A'}],
    'parts': {'cloths': {'colour': None}, 'chairs': {'colour': 2}, 'flowers': {'colour': 3}, 'walls': {'colour': 1},
              'carpet': {'colour': 0}, 'stage': {'colour': 2}},
    'code': {'shape': 'round', 'initials': 'A&K', 'dots': {'colour': 0, 'shade': -22}, 'marks': {'colour': 0},
             'background': {'colour': 1, 'shade': 75}},
    'guests': {'wear': [3, 1, 3], 'avoid': [{'name': 'Blanc', 'hex': '#FFFFFF'}]},
}


def changed(**paths) -> dict:
    data = copy.deepcopy(TERRE)
    for path, value in paths.items():
        *parents, last = path.split('__')
        target = data
        for name in parents:
            target = target[name]
        target[last] = value
    return data


def test_the_style_of_the_mock_up_is_accepted_and_cleaned():
    found = style.check({**TERRE, 'script': '<script>'})
    assert found['colours'][0] == {'name': 'Terracotta', 'hex': '#9C4A2F'}
    assert found['guests']['wear'] == [1, 3]
    assert found['parts']['cloths'] == {'colour': None, 'shade': 0}
    assert set(found) == {'colours', 'parts', 'code', 'guests'}


def test_never_more_than_four_colours():
    five = [{'name': f'C{n}', 'hex': f'#00000{n}'} for n in range(5)]
    for wrong in (five, [], [TERRE['colours'][0]] * 2, [{'name': 'X', 'hex': 'red'}], [{'name': '', 'hex': '#000000'}], None):
        with pytest.raises(EventRefused) as refusal:
            style.check(changed(colours=wrong))
        assert set(refusal.value.errors) == {'colours'}


@pytest.mark.parametrize('fields', [
    {'code__dots': {'colour': 2, 'shade': 0}},
    {'code__marks': {'colour': 3, 'shade': 40}},
    {'code__background': {'colour': 0, 'shade': 0}},
    # Light on dark: contrasted, but many phones do not read it
    {'code__background': {'colour': 0, 'shade': -80}, 'code__dots': {'colour': None}, 'code__marks': {'colour': None}},
])
def test_a_code_too_pale_or_inverted_is_refused(fields):
    with pytest.raises(EventRefused) as refusal:
        style.check(changed(**fields))
    assert set(refusal.value.errors) == {'code'}


@pytest.mark.parametrize('fields', [
    {'parts__carpet': {'colour': 4}}, {'parts__carpet': {'colour': '0'}}, {'parts__carpet': {'colour': True}},
    {'parts__carpet': {'colour': 0, 'shade': 81}}, {'parts': {}}, {'code__shape': 'star'}, {'code__initials': 'AWAKO'},
    {'guests__wear': [7]}, {'guests__avoid': [{'name': 'Blanc', 'hex': '#FFFFFF'}] * 3}, {'code': None}, {'guests': []},
])
def test_an_incomplete_style_is_refused(fields):
    with pytest.raises(EventRefused) as refusal:
        style.check(changed(**fields))
    assert set(refusal.value.errors) == {'style'}


def test_shades_and_contrast():
    assert style.shaded('#9C4A2F', 0) == '#9C4A2F'
    assert (style.shaded('#9C4A2F', 100), style.shaded('#9C4A2F', -100)) == ('#FFFFFF', '#000000')
    # Same values in the tests of the site (colours.test.ts)
    assert (style.shaded('#9C4A2F', 35), style.shaded('#9C4A2F', -22)) == ('#BF8978', '#7A3A25')
    assert round(style.contrast('#000000', '#FFFFFF'), 1) == 21
    assert round(style.contrast('#7A3522', '#FFFAF3'), 1) == 8.6

from shared.language import translated


def test_a_missing_translation_shows_the_french_text():
    value = {'fr': 'Bord de mer', 'en': ''}
    assert translated.resolve(value, 'en') == 'Bord de mer'
    assert translated.resolve({'fr': 'Bord de mer', 'en': 'Seaside'}, 'en') == 'Seaside'
    assert translated.resolve(None, 'en') == ''


def test_the_french_text_is_the_minimum():
    assert translated.has_reference({'fr': ' Nature '})
    assert not translated.has_reference({'en': 'Nature'})
    assert not translated.has_reference({'fr': '  '})


def test_languages_without_files_are_reported():
    assert translated.unknown_languages({'fr': 'a', 'en': 'b', 'xx': 'c'}) == ['xx']


def test_cleaned_strips_and_drops_empty_texts():
    assert translated.cleaned({'fr': ' a ', 'en': '  ', 'es': 3}) == {'fr': 'a'}

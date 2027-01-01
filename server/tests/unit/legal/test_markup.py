"""ADR-067: the text format of the legal documents, parsed into blocks without any HTML."""
from apps.legal import markup


def test_titles_paragraphs_and_lists_become_blocks():
    parsed = markup.parse('## 1. Object {#object}\n\nFirst line\nsame paragraph.\n\n- one\n- **two**\n')

    assert parsed.errors == []
    assert parsed.blocks == [
        {'type': 'heading', 'level': 2, 'anchor': 'object', 'content': [{'type': 'text', 'value': '1. Object'}]},
        {'type': 'paragraph', 'content': [{'type': 'text', 'value': 'First line same paragraph.'}]},
        {'type': 'list', 'items': [[{'type': 'text', 'value': 'one'}],
                                   [{'type': 'bold', 'content': [{'type': 'text', 'value': 'two'}]}]]},
    ]


def test_inline_links_and_variables():
    parsed = markup.parse('Read the [terms of use](/cgu) and pay {{ fees.traveller }}.')

    assert parsed.errors == []
    assert parsed.blocks[0]['content'] == [
        {'type': 'text', 'value': 'Read the '},
        {'type': 'link', 'href': '/cgu', 'content': [{'type': 'text', 'value': 'terms of use'}]},
        {'type': 'text', 'value': ' and pay '},
        {'type': 'variable', 'name': 'fees.traveller'},
        {'type': 'text', 'value': '.'},
    ]


def test_a_table_with_its_header():
    parsed = markup.parse('| Service | Fee |\n|---|---|\n| Stay | 6 % |')

    assert parsed.errors == []
    assert parsed.blocks == [{'type': 'table',
                              'header': [[{'type': 'text', 'value': 'Service'}], [{'type': 'text', 'value': 'Fee'}]],
                              'rows': [[[{'type': 'text', 'value': 'Stay'}], [{'type': 'text', 'value': '6 %'}]]]}]


def test_a_block_variable_stands_alone_on_its_line():
    parsed = markup.parse('Scale:\n\n{{ deposit_scale }}')

    assert parsed.errors == []
    assert parsed.blocks[1] == {'type': 'variable', 'name': 'deposit_scale'}


def test_html_stays_plain_text():
    parsed = markup.parse('<script>alert(1)</script>')

    assert parsed.blocks == [{'type': 'paragraph', 'content': [{'type': 'text', 'value': '<script>alert(1)</script>'}]}]


def test_errors_name_the_line_and_how_to_fix_it():
    errors = markup.parse('ok\n\n{{ unknown }}\n\n[site](https://evil.example)\n\n**open\n\n# Title').errors

    assert errors == [
        'Ligne 3 : « {{ unknown }} » n\'est pas un bloc connu.',
        'Ligne 5 : le lien « https://evil.example » doit être une page du site (« /cgu ») ou une ancre (« #annexe-1 »).',
        'Ligne 7 : « ** » sans sa fermeture : le gras s\'écrit **ainsi**.',
        'Ligne 9 : un titre commence par « ## » (article) ou « ### » (sous-titre), suivi d\'une espace.',
    ]


def test_a_block_variable_inside_a_sentence_is_refused():
    assert markup.parse('See {{ deposit_scale }} here.').errors == [
        'Ligne 1 : la variable « {{ deposit_scale }} » est un bloc, à placer seul sur sa ligne.']


def test_a_protocol_relative_link_is_refused():
    assert markup.parse('[x](//evil.example)').errors != []


def test_a_table_row_with_a_wrong_number_of_cells_is_refused():
    assert markup.parse('| a | b |\n|---|---|\n| c |').errors == [
        'Ligne 3 : cette ligne du tableau a 1 cases au lieu de 2.']


def test_two_titles_cannot_share_an_anchor():
    assert markup.parse('## A {#same}\n\n## B {#same}').errors == ['Ligne 3 : l\'ancre « #same » existe déjà.']


def test_an_empty_text_is_refused():
    assert markup.parse('  \n\n').errors == ['Le texte est vide.']


def test_headings_lists_the_articles_for_the_table_of_contents():
    blocks = markup.parse('## A {#a}\n\n### sub\n\n## B').blocks

    assert [h['anchor'] for h in markup.headings(blocks)] == ['a', None]


def test_a_variable_is_found_by_its_whole_name():
    assert markup.uses_variable('## 1. Object\n\n{{ direct_deposit_scale }}', 'direct_deposit_scale')
    assert not markup.uses_variable('{{ direct_deposit_scale }}', 'deposit_scale')

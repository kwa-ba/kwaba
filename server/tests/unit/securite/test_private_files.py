"""Headers of the private files read through the API."""
import io

import pytest

from shared.securite.private_files import private_file_response


@pytest.mark.parametrize(('content_type', 'disposition'), [
    ('application/pdf', 'attachment; filename="document.pdf"'),
    ('image/jpeg', 'inline; filename="document.jpg"'),
])
def test_no_cache_keeps_the_file_and_it_runs_no_script(content_type, disposition):
    response = private_file_response(io.BytesIO(b'content'), content_type, 'document')

    assert response['Cache-Control'] == 'no-store'
    assert response['X-Content-Type-Options'] == 'nosniff'
    assert 'sandbox' in response['Content-Security-Policy']
    assert response['Content-Type'] == content_type
    assert response['Content-Disposition'] == disposition


def test_a_file_without_a_known_type_is_not_guessed():
    assert private_file_response(io.BytesIO(b'?'), '', 'document')['Content-Type'] == 'application/octet-stream'

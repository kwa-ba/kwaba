"""Names shown in the official emails: no address to another site (ADR-055), but every real name."""
import pytest

from apps.users.infrastructure.http.serializers.auth_serializers import nom_interdit


@pytest.mark.parametrize('name', ['Confirmez ici : https://evil.example', 'www.evil.example', 'evil.com', 'evil.com/x',
                                  'Compte: suspendu', 'ama@evil.example', 'Ama\nKofi', 'Ama\u202eKofi'])
def test_refused(name):
    assert nom_interdit(name)


@pytest.mark.parametrize('name', ['Ama', "N'Guessan", 'Jean-Pierre', 'J.-P.', 'Jean P. Mensah', 'KPOGLO Jr.', 'É. Ayélé',
                                  'Adjoa Afi Mawuli', '李小龙'])
def test_accepted(name):
    assert not nom_interdit(name)

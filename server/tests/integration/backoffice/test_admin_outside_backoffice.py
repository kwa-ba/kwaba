"""Rights of an admin on the routes outside /api/v1/admin/: same rules as in the back-office (ADR-023, ADR-028)."""
import pytest

MISSIONS = '/api/v1/verifications/visites/'


@pytest.fixture
def hidden(make_hebergement):
    listing = make_hebergement()
    type(listing).objects.filter(pk=listing.pk).update(statut_verification='en_attente')
    return listing


def test_a_read_only_admin_changes_nothing_in_the_agents_space(client_for, make_user, make_hebergement):
    client = client_for(make_user(role='admin', admin_lecture_seule=True))
    assert client.get(MISSIONS).status_code == 200
    assert client.post(f'{MISSIONS}{make_hebergement().pk}/decision/', {}, format='json').status_code == 403


def test_an_unpublished_listing_needs_the_second_factor(client_for, unverified_client_for, make_user, hidden):
    url = f'/api/v1/hebergements/{hidden.pk}/'
    admin = make_user(role='admin')
    assert client_for(admin).get(url).status_code == 200
    assert client_for(make_user(role='agent')).get(url).status_code == 200
    assert unverified_client_for(admin).get(url).status_code == 404


def test_an_admin_without_the_second_factor_still_sees_the_public_page(unverified_client_for, make_user, make_hebergement):
    url = f'/api/v1/hebergements/{make_hebergement().pk}/'
    assert unverified_client_for(make_user(role='admin')).get(url).status_code == 200

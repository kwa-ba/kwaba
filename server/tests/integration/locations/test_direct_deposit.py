"""Vehicle rental under the terms of sale with a direct deposit (ADR-096): none is paid online any more."""
from apps.locations import services
from apps.locations.models import ParametresLocationModel
from apps.paiements import direct_deposit


def test_the_terms_in_force_win_over_the_setting(monkeypatch, db):
    params = ParametresLocationModel(caution_en_ligne=True)
    assert services.online_deposit(params)

    monkeypatch.setattr(direct_deposit, 'is_open', lambda: True)
    assert not services.online_deposit(params)

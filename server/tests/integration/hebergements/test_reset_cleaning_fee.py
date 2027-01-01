"""Migration 0028: the older listings lose the cleaning fee that migration 0027 gave them, not the one of their host."""
import importlib
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.apps import apps as registry
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder

from apps.hebergements.models import HebergementModel
from apps.paiements.models import FraisMenageModel

pytestmark = pytest.mark.django_db


@pytest.fixture
def listing(make_hebergement):
    inherited_at = MigrationRecorder(connection).migration_qs.get(
        app='hebergements', name='0027_frais_menage_hote').applied

    def make(type_, fee, days):
        h = make_hebergement(type=type_, frais_menage=fee)
        HebergementModel.tous.filter(pk=h.pk).update(created_at=inherited_at + timedelta(days=days))
        return h

    return make


def _fee_after(h):
    module = importlib.import_module('apps.hebergements.migrations.0028_reset_inherited_cleaning_fee')
    module.reset_inherited_fee(registry, SimpleNamespace(connection=connection))
    h.refresh_from_db()
    return h.frais_menage


def test_an_older_listing_at_the_scale_of_its_type_charges_nothing(listing):
    assert _fee_after(listing('appartement', 7500, days=-1)) == 0


def test_the_amount_set_by_the_team_is_inherited_too(listing):
    FraisMenageModel.objects.update_or_create(type_logement='studio', defaults={'montant': 5500})
    assert _fee_after(listing('studio', 5500, days=-1)) == 0


def test_an_amount_typed_by_the_host_stays(listing):
    assert _fee_after(listing('appartement', 9000, days=-1)) == 9000


def test_a_listing_created_since_keeps_its_fee(listing):
    assert _fee_after(listing('appartement', 7500, days=1)) == 7500

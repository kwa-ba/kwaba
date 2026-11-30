from apps.etablissements import roles


def test_the_holder_may_do_everything():
    assert all(roles.peut('titulaire', c) for c in roles.CAPACITES['titulaire'])
    assert all(roles.CAPACITES['titulaire'] >= roles.CAPACITES[r] for r in roles.ROLES_MEMBRES)


def test_only_the_holder_manages_the_team():
    assert [r for r in roles.CAPACITES if roles.peut(r, roles.EQUIPE_GERER)] == ['titulaire']


def test_accounting_never_sees_the_travellers():
    assert not roles.peut('comptabilite', roles.RECEPTION_JOUR)
    assert roles.peut('comptabilite', roles.TABLEAU)


def test_no_role_no_right():
    assert not roles.peut(None, roles.TABLEAU)
    assert not roles.peut('directeur', roles.TABLEAU)
    assert roles.capacites(None) == []


def test_the_holder_is_never_an_invited_role():
    assert 'titulaire' not in roles.ROLES_MEMBRES


def test_who_reads_the_statements():
    assert roles.roles_pouvant(roles.RELEVES) == ['gerant', 'comptabilite']


def test_who_acts_on_the_listings():
    assert roles.roles_pouvant(roles.ANNONCES) == ['gerant']
    assert roles.roles_pouvant(roles.FERMETURES) == ['gerant', 'reception']
    assert not roles.peut('comptabilite', roles.FERMETURES)

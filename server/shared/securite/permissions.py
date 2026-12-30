from rest_framework.permissions import SAFE_METHODS, IsAuthenticated

from . import two_factor

ADMIN_API = '/api/v1/admin/'

# Back-office sections an admin can be limited to, shown in this order to the super admins
SECTIONS_ADMIN = {
    'tableau-de-bord': 'Tableau de bord',
    'verifications': 'Vérifications',
    'utilisateurs': 'Utilisateurs',
    'annonces': 'Annonces',
    'reservations': 'Réservations',
    'avis': 'Avis',
    'anti-fraude': 'Anti-fraude',
    'transferts': 'Transferts aéroport',
    'location': 'Location de voiture',
    'mobilite': 'Mobilité (chauffeurs, véhicules, propriétaires, gammes)',
    'experiences': 'Expériences',
    'evasion': 'Kwa-Ba Évasion (bord de mer)',
    'billetterie': 'Billetterie (événements)',
    'give': 'Kwa-Ba Give',
    'documents': 'Documents',
    'finances': 'Finances',
    'tarifs': 'Tarifs',
}

# Granted one by one by a super admin, on top of the sections: an admin without limits does not have them (ADR-023)
SPECIAL_PERMISSIONS = {
    'agenda_settings': "Réglages de l'agenda",
    'validate_without_visit': 'Valider une annonce sans visite',
    'activity_log': "Journal d'activité",
    # Refunds decided in the back-office, approval of a second person (GL-9, GL-10)
    'finance_operations': 'Opérations financières (remboursements, validations)',
    # Field definitions of the Evasion collections (ADR-059)
    'evasion_fields': 'Champs des collections Évasion',
    # Write and publish the terms of sale (ADR-067): the documents section only reads them
    'legal_documents': 'Documents légaux (CGV) : modifier et publier',
}

# Start of the path after /api/v1/admin/ → section. A route listed nowhere is refused to a limited admin
_ROUTES_SECTIONS = {
    'stats/': 'tableau-de-bord',
    'users/': 'utilisateurs',
    'hebergements/': 'annonces',
    'lancement/': 'annonces',
    'reservations/': 'reservations',
    'avis/': 'avis',
    'anti-fraude/': 'anti-fraude',
    # The shared mobility registers (harmonisation of 26 November 2026, T-H2): before 'transferts/' and 'location/'
    'mobilite/': 'mobilite',
    'transferts/chauffeurs': 'mobilite',
    'transferts/vehicules': 'mobilite',
    'location/categories': 'mobilite',
    'location/loueurs': 'mobilite',
    'location/tarifs-mobilite': 'mobilite',
    'transferts/': 'transferts',
    'location/': 'location',
    'experiences/': 'experiences',
    'evasion/': 'evasion',
    'billetterie/': 'billetterie',
    'give/': 'give',
    # Deposit documents and their evidence belong to the money (GL-14): before 'documents/', which would catch them
    'documents/cautions/': 'finances',
    'documents/justificatifs/': 'finances',
    'documents/': 'documents',
    'contrats/': 'documents',
    'legal/': 'documents',
    'paiements/finances/': 'finances',
    'paiements/rapprochement/': 'finances',
    'finance/': 'finances',
    'paiements/tarifs/': 'tarifs',
    'agenda/': 'verifications',
}
# Open to every admin, whatever their sections
ROUTES_TOUS_ADMINS = ('droits/', 'activity/')


def section_de(chemin: str) -> str | None:
    """Section of a back-office API path, None if it belongs to none."""
    route = chemin.removeprefix(ADMIN_API)
    return next((section for debut, section in _ROUTES_SECTIONS.items() if route.startswith(debut)), None)


def a_acces_section(utilisateur, section: str | None) -> bool:
    """Super admin, admin without limits (admin_sections NULL) or section granted."""
    return utilisateur.is_superuser or utilisateur.admin_sections is None or section in utilisateur.admin_sections


def est_en_lecture_seule(user) -> bool:
    """Finance role (GL-10): sees, never changes. A super admin is never read only."""
    return not user.is_superuser and bool(getattr(user, 'admin_lecture_seule', False))


def has_special_permission(user, permission: str) -> bool:
    return user.role == 'admin' and (user.is_superuser or permission in (user.admin_permissions or []))


def agent_space_access(request) -> bool:
    """Agents' space: a field agent, or an admin who gave the second factor (ADR-028) and has the verifications
    section, without changing anything if read only. Shared by the permissions of terrain, agenda and verifications."""
    if request.user.role != 'admin':
        return True
    two_factor.require(request)
    if request.method not in SAFE_METHODS and est_en_lecture_seule(request.user):
        return False
    return a_acces_section(request.user, 'verifications')


def admin_may_read(request, section: str) -> bool:
    """A public route that also serves the team: an admin with this section, who gave the second factor (403 with its
    code otherwise)."""
    if request.user.role != 'admin' or not a_acces_section(request.user, section):
        return False
    two_factor.require(request)
    return True


def sees_unpublished_listings(request) -> bool:
    """A field agent, or an admin who gave the second factor. Never refuses: the public page stays open to an admin."""
    if not request.user.is_authenticated:
        return False
    return request.user.role == 'agent' or (request.user.role == 'admin' and two_factor.is_verified(request))


class EstAdministrateur(IsAuthenticated):
    """Back-office: role and sections read from the database at every request (request.user), never from the frontend
    session."""

    message = "Accès réservé aux administrateurs."

    def has_permission(self, request, view):
        if not (super().has_permission(request, view) and request.user.role == 'admin'):
            return False
        # Second factor verified less than 12 h ago, whatever the route (ADR-028)
        two_factor.require(request)
        if request.path.removeprefix(ADMIN_API).startswith(ROUTES_TOUS_ADMINS):
            return True
        if not a_acces_section(request.user, section_de(request.path)):
            self.message = "Cette section ne vous est pas ouverte."
            return False
        if request.method not in SAFE_METHODS and est_en_lecture_seule(request.user):
            self.message = "Compte en lecture seule : aucune modification n'est possible."
            return False
        return True

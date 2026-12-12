"""API of the establishment space (ADR-051). Every route answers 404 while MODULE_ETABLISSEMENTS is off, and 404 to a
person without a role in the establishment (its existence is not revealed); 403 when the role does not allow the action."""
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from config.site import exiger_module
from shared.export.api import csv_response
from shared.language.api import t

from . import roles, services
from .models import EtablissementModel
from .services import Refus

NOM_MAX = 120


def _refus(refus: Refus) -> Response:
    return Response({'detail': t(refus.cle, **refus.valeurs), 'code': refus.cle.split('.')[-1]}, status=refus.statut)


def _acces(request, etablissement_id, capacite: str) -> tuple[EtablissementModel, str]:
    etablissement = EtablissementModel.objects.filter(pk=etablissement_id).first()
    role = services.role_de(etablissement, request.user) if etablissement else None
    if role is None:
        raise Refus('etablissements.not_found', 404)
    if not roles.peut(role, capacite):
        raise Refus('etablissements.not_allowed', 403)
    return etablissement, role


def _nom(request) -> str:
    nom = str(request.data.get('nom', '')).strip()
    if not nom or len(nom) > NOM_MAX:
        raise Refus('etablissements.invalid_name', maximum=NOM_MAX)
    return nom


class Vue(APIView):
    """Module switch first, then the refusals of the services as readable answers."""
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        exiger_module('etablissements')
        super().initial(request, *args, **kwargs)

    def handle_exception(self, exc):
        if isinstance(exc, Refus):
            return _refus(exc)
        return super().handle_exception(exc)


class EtablissementsView(Vue):
    """GET: my establishments and whether I may create one. POST {nom}: the holder creates theirs."""

    def get(self, request):
        return Response({
            'results': [{'id': str(e.id), 'nom': e.nom, 'role': role} for e, role in
                        services.mes_etablissements(request.user)],
            'peut_creer': services.peut_creer(request.user),
        })

    def post(self, request):
        etablissement = services.creer(request.user, _nom(request), request)
        return Response(services.donnees(etablissement, roles.TITULAIRE), status=status.HTTP_201_CREATED)


class EtablissementView(Vue):
    def get(self, request, pk):
        etablissement, role = _acces(request, pk, roles.TABLEAU)
        return Response(services.donnees(etablissement, role))

    def patch(self, request, pk):
        etablissement, role = _acces(request, pk, roles.RENOMMER)
        return Response(services.donnees(services.renommer(etablissement, _nom(request)), role))


class TableauView(Vue):
    def get(self, request, pk):
        etablissement, _ = _acces(request, pk, roles.TABLEAU)
        return Response(services.tableau(etablissement, services.lire_jour(request.query_params.get('jour'))))


class ReceptionView(Vue):
    def get(self, request, pk):
        etablissement, _ = _acces(request, pk, roles.RECEPTION_JOUR)
        return Response(services.reception(etablissement, services.lire_jour(request.query_params.get('jour'))))


class ReleveView(Vue):
    """GET ?mois=YYYY-MM: the month's statement; &export=csv: the same as a spreadsheet for the accountant (not
    ?format=, which DRF keeps for choosing its renderer)."""

    def get(self, request, pk):
        etablissement, _ = _acces(request, pk, roles.RELEVES)
        releve = services.releve(etablissement, services.lire_mois(request.query_params.get('mois')))
        if request.query_params.get('export') != 'csv':
            return Response(releve)
        entete = [t(f'etablissements.csv_{c}') for c in services.COLONNES_CSV]
        lignes = [[ligne[c] for c in services.COLONNES_CSV] for ligne in releve['lignes']]
        totaux = releve['totaux']
        lignes.append([t('etablissements.csv_total'), '', '', '', '', '', totaux['nuits'], '', totaux['prix_nuits'],
                       totaux['commission'], totaux['frais_menage'], totaux['part_hote']])
        return csv_response(entete, lignes, f"releve-kwaba-{releve['mois']}.csv")


class ArriveeView(Vue):
    """POST: the traveller of this booking has arrived. DELETE: marked by mistake."""

    def post(self, request, pk, reservation_id):
        etablissement, _ = _acces(request, pk, roles.POINTER)
        services.pointer_arrivee(etablissement, reservation_id, request.user, request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def delete(self, request, pk, reservation_id):
        etablissement, _ = _acces(request, pk, roles.POINTER)
        services.annuler_arrivee(etablissement, reservation_id, request.user, request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MembresView(Vue):
    """GET: the team. POST {email, role}: the holder invites someone."""

    def get(self, request, pk):
        etablissement, _ = _acces(request, pk, roles.EQUIPE_VOIR)
        return Response({'results': services.equipe(etablissement), 'roles': list(roles.ROLES_MEMBRES)})

    def post(self, request, pk):
        etablissement, _ = _acces(request, pk, roles.EQUIPE_GERER)
        email = str(request.data.get('email', '')).strip()
        if '@' not in email or len(email) > 254:
            raise Refus('etablissements.invalid_email')
        membre = services.inviter(etablissement, request.user, email, str(request.data.get('role', '')), request)
        return Response(services.donnees_membre(membre, {}), status=status.HTTP_201_CREATED)


class MembreView(Vue):
    """PATCH {role}: another role. DELETE: the member is taken out (or the invitation withdrawn)."""

    def patch(self, request, pk, membre_id):
        etablissement, _ = _acces(request, pk, roles.EQUIPE_GERER)
        services.changer_role(etablissement, membre_id, str(request.data.get('role', '')), request.user, request)
        return Response({'results': services.equipe(etablissement), 'roles': list(roles.ROLES_MEMBRES)})

    def delete(self, request, pk, membre_id):
        etablissement, _ = _acces(request, pk, roles.EQUIPE_GERER)
        services.retirer(etablissement, membre_id, request.user, request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RenvoiInvitationView(Vue):
    def post(self, request, pk, membre_id):
        etablissement, _ = _acces(request, pk, roles.EQUIPE_GERER)
        services.renvoyer_invitation(etablissement, membre_id, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class InvitationView(Vue):
    """GET: what the invitation is for. POST: the invited person, signed in with the invited address, accepts."""

    def get(self, request, jeton):
        return Response(services.lire_invitation(jeton, request.user))

    def post(self, request, jeton):
        etablissement = services.accepter(jeton, request.user, request)
        return Response({'id': str(etablissement.id), 'nom': etablissement.nom})

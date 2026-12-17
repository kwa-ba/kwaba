"""Back-office: Kwa-Ba's rates (AN-B1) and the money of a period (AN-B2)."""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.response import Response

from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin

from . import finances, tarifs
from .models import FraisMenageModel, ReglagesTarifsModel

# Highest rate the team can set, in %: a typing mistake (60 instead of 6) cannot go through
TAUX_MAX = Decimal('30')
MENAGE_MAX = 100_000
# Rate of the Tarifs page -> its steered parameter (finance module, GL-20), in %
PARAMETRES_TAUX = {'frais_voyageur': 'frais_service_voyageur', 'frais_reduits': 'frais_service_reduit',
                   'commission_particulier': 'commission_hote', 'commission_hotel': 'commission_hotel',
                   'commission_fondateur': 'commission_hote_fondateur', 'commission_transfert': 'commission_transfert'}
# Cleaning fee of a listing type -> its parameter, when the referential has one
PARAMETRES_MENAGE = {'chambre_privee': 'menage_chambre_privee', 'studio': 'menage_studio',
                     'appartement': 'menage_appartement_t2', 'villa': 'menage_villa'}


def _pourcent(valeur: Decimal) -> float:
    return float((valeur * 100).quantize(Decimal('0.01')))


def _tarifs_json() -> dict:
    taux = ReglagesTarifsModel.actuels()
    return {
        # In %: 6 means 6 %
        'taux': {champ: _pourcent(getattr(taux, champ)) for champ in ReglagesTarifsModel.TAUX},
        # Suggested amount and range of the cleaning fee the host sets, by listing type
        'frais_menage': tarifs.grille_menage(),
        'fourchettes_menage': tarifs.fourchettes_menage(),
        # Types that never charge it (hotels, serviced residences, hostels): not editable
        'sans_menage': sorted(tarifs.SANS_MENAGE),
        'mis_a_jour_le': taux.mis_a_jour_le,
    }


def _referentiel() -> dict:
    """The other rates and delays of the referential (vehicles, drivers, network, payouts), shown read only with the
    page, and the dated history of the rates of the page (GL-20)."""
    from apps.finance import api as finance  # local import: finance is read at the call only

    cles = set(PARAMETRES_TAUX.values()) | set(PARAMETRES_MENAGE.values())
    autres = [p for p in finance.parametres() if p['actif'] and p['cle'] not in cles
              and p['categorie'] in ('tarif', 'forfait', 'delai')]
    historique = [h for h in finance.historique_parametres(limite=500) if h['cle'] in cles][:50]
    return {'autres_taux': autres, 'historique': historique}


def _synchroniser_referentiel(avant: dict, apres: dict, par_id) -> None:
    """Each rate changed here is written in the referential of the finance module, with its history."""
    from apps.finance import api as finance  # local import: finance is read at the call only

    changements = [(PARAMETRES_TAUX[c], v) for c, v in apres['taux'].items()
                   if c in PARAMETRES_TAUX and v != avant['taux'].get(c)]
    changements += [(PARAMETRES_MENAGE[c], v) for c, v in apres['frais_menage'].items()
                    if c in PARAMETRES_MENAGE and v != avant['frais_menage'].get(c)]
    for cle, valeur in changements:
        finance.enregistrer_taux_de_la_page_tarifs(cle, valeur, par_id=par_id)


def _montant(valeur) -> int | None:
    """An integer amount in FCFA within the bounds of the page, else None."""
    if not isinstance(valeur, int) or isinstance(valeur, bool) or not 0 <= valeur <= MENAGE_MAX:
        return None
    return valeur


def _menage_demande(donnees: dict, erreurs: dict) -> dict[str, dict]:
    """{type: {montant, minimum, maximum}} of the types changed by the request (suggested amount in frais_menage,
    range in fourchettes_menage {type: {min, max}}), checked together: min ≤ suggested ≤ max. The types that never
    charge a cleaning fee are left out."""
    message = f"Montant entier entre 0 et {MENAGE_MAX:,} F CFA.".replace(',', ' ')
    types = set(tarifs.GRILLE_MENAGE) - tarifs.SANS_MENAGE
    conseilles = {c: v for c, v in (donnees.get('frais_menage') or {}).items() if c in types}
    fourchettes = {c: v for c, v in (donnees.get('fourchettes_menage') or {}).items() if c in types}
    actuels, actuelles = tarifs.grille_menage(), tarifs.fourchettes_menage()
    menage = {}
    for code in conseilles.keys() | fourchettes.keys():
        conseille = _montant(conseilles[code]) if code in conseilles else actuels[code]
        fourchette = fourchettes.get(code) or {}
        if not isinstance(fourchette, dict):
            fourchette = {'min': None}
        bas = _montant(fourchette['min']) if 'min' in fourchette else actuelles[code]['min']
        haut = _montant(fourchette['max']) if 'max' in fourchette else actuelles[code]['max']
        if None in (conseille, bas, haut):
            erreurs[f'frais_menage.{code}'] = [message]
        elif not bas <= conseille <= haut:
            erreurs[f'frais_menage.{code}'] = ["Le montant conseillé doit être entre le minimum et le maximum."]
        else:
            menage[code] = {'montant': conseille, 'minimum': bas, 'maximum': haut}
    return menage


def _journal(etat: dict) -> dict:
    """Rates and cleaning fees of the page, flat, for the audit log."""
    menage = {f'menage_{k}': v for k, v in etat['frais_menage'].items()}
    fourchettes = {f'menage_{k}_{borne}': f[borne] for k, f in etat['fourchettes_menage'].items() for borne in ('min', 'max')}
    return {**etat['taux'], **menage, **fourchettes}


class TarifsView(VueAdmin):
    """GET: the rates in force. PUT {taux: {frais_voyageur: 6, …}, frais_menage: {studio: 5000, …},
    fourchettes_menage: {studio: {min: 2500, max: 10000}, …}}: changes them, for the bookings made afterwards (the
    amounts of a booking are frozen). Every change goes to the audit log."""

    def get(self, request):
        return Response({**_tarifs_json(), **_referentiel()})

    def put(self, request):
        avant = _tarifs_json()
        nouveaux_taux, erreurs = {}, {}
        for champ, valeur in (request.data.get('taux') or {}).items():
            if champ not in ReglagesTarifsModel.TAUX:
                continue
            try:
                pourcent = Decimal(str(valeur)).quantize(Decimal('0.01'))
            except (InvalidOperation, ValueError):
                erreurs[champ] = ["Nombre attendu."]
                continue
            if not Decimal('0') <= pourcent <= TAUX_MAX:
                erreurs[champ] = [f"Entre 0 et {TAUX_MAX} %."]
                continue
            nouveaux_taux[champ] = pourcent / 100
        menage = _menage_demande(request.data, erreurs)
        if erreurs:
            return Response(erreurs, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            taux = ReglagesTarifsModel.objects.select_for_update().order_by('pk').first() or ReglagesTarifsModel()
            for champ, valeur in nouveaux_taux.items():
                setattr(taux, champ, valeur)
            if taux.frais_reduits > taux.frais_voyageur:
                return Response({'frais_reduits': ["Les frais réduits ne peuvent pas dépasser les frais de service."]},
                                status=status.HTTP_400_BAD_REQUEST)
            taux.mis_a_jour_par_id = request.user.pk
            taux.save()
            for code, valeurs in menage.items():
                FraisMenageModel.objects.update_or_create(type_logement=code, defaults=valeurs)
            apres = _tarifs_json()
            _synchroniser_referentiel(avant, apres, request.user.pk)
        activity.record('tarifs_modifies', request, actor=request.user, avant=_journal(avant), apres=_journal(apres))
        return Response({**apres, **_referentiel()})


# Longest period of a report: a year, enough for the accounts, never a query on the whole history by mistake
PERIODE_MAX_JOURS = 366


def _periode(request):
    """?debut=&fin= (YYYY-MM-DD, both included); this month so far by default."""
    aujourd_hui = timezone.localdate()
    debut = parse_date(request.query_params.get('debut') or '') or aujourd_hui.replace(day=1)
    fin = parse_date(request.query_params.get('fin') or '') or aujourd_hui
    if fin < debut:
        return None, None, Response({'detail': 'La fin doit être après le début.'}, status=status.HTTP_400_BAD_REQUEST)
    if (fin - debut) > timedelta(days=PERIODE_MAX_JOURS):
        return None, None, Response({'detail': 'Un an au plus.'}, status=status.HTTP_400_BAD_REQUEST)
    return debut, fin, None


class FinancesView(VueAdmin):
    """GET ?debut=&fin=: collected, refunded, paid to the partners, due to them, Kwa-Ba's revenue, day by day."""

    def get(self, request):
        debut, fin, erreur = _periode(request)
        return erreur or Response(finances.rapport(debut, fin))


class FinancesExportView(VueAdmin):
    """GET ?debut=&fin=: the report as a CSV file (every movement) or a PDF (summary and reconciliation)."""

    def get(self, request, format_export):
        if format_export not in ('csv', 'pdf'):
            return Response({'detail': 'Format inconnu : csv ou pdf.'}, status=status.HTTP_404_NOT_FOUND)
        debut, fin, erreur = _periode(request)
        if erreur:
            return erreur
        donnees = finances.rapport(debut, fin)
        nom = f"kwaba-finances-{debut:%Y%m%d}-{fin:%Y%m%d}"
        if format_export == 'csv':
            reponse = HttpResponse(finances.en_csv(donnees), content_type='text/csv; charset=utf-8')
        else:
            reponse = HttpResponse(finances.en_pdf(donnees), content_type='application/pdf')
        reponse['Content-Disposition'] = f'attachment; filename="{nom}.{format_export}"'
        reponse['Cache-Control'] = 'no-store'
        activity.record('finances_exportees', request, actor=request.user, format=format_export,
                        debut=str(debut), fin=str(fin))
        return reponse


class RapprochementImportView(VueAdmin):
    """POST {debut, fin} (YYYY-MM-DD, a single day if fin is missing, 31 days at most): reads FedaPay again for these
    finished days, writes the real fees (D01) and reconciles each day (GL-12). Logged."""

    def post(self, request):
        from apps.finance import api as finance

        from . import rapprochement

        debut = parse_date(str(request.data.get('debut') or ''))
        fin = parse_date(str(request.data.get('fin') or '')) or debut
        if debut is None or fin < debut:
            return Response({'detail': 'Journée attendue au format AAAA-MM-JJ.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            jours = rapprochement.importer_periode(debut, fin, par_id=request.user.pk)
        except finance.RapprochementRefuse as refus:
            return Response({'detail': str(refus)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as erreur:  # FedaPay unconfigured or out of reach before the first day
            return Response({'detail': f'Import impossible : {erreur}'}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({'jours': jours})

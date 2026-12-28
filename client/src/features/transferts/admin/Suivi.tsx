"use client";

import { annulerTransfertAdmin, attribuerChauffeur, fixerLogementTransfert, listerChauffeursDisponibles } from "../api";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import api, { apiErrorMessage } from "@/lib/api";
import { formatDate, formatPrice } from "@/lib/utils";
import { PAGE_SIZE, useAdminList, useDebounced } from "@/lib/useAdminList";
import AdminTable, { ActionButton, Pagination, Pill, SearchInput, type Colonne } from "@/components/backoffice/AdminTable";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import { BoutonFacture } from "@/features/documents";
import Panneau, { Champ, Liste, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import Select from "@/components/ui/Select";
import type { AdminTransfert } from "@/types/api/admin";

// Single booking cycle of the mobility (T-H11): the same words for the transfers and the rentals
const STATUTS = [
  { value: "", label: "Tous les statuts" },
  { value: "confirme", label: "À attribuer" },
  { value: "chauffeur_assigne", label: "Attribuées (et en cours)" },
  { value: "en_attente_paiement", label: "En attente de paiement" },
  { value: "termine", label: "Terminées" },
  { value: "annule", label: "Annulées" },
];
const TON: Record<AdminTransfert["statut"], "vert" | "orange" | "gris" | "rouge" | "bleu"> = {
  confirme: "orange", chauffeur_assigne: "vert", en_attente_paiement: "gris", termine: "bleu", annule: "rouge",
};
const dateHeure = (d: string) => formatDate(d, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

/** An arrival is known by its flight, a return from an event by the place it leaves from (ADR-083). */
const rideTitle = (t: AdminTransfert) => (t.trip_type === "event_return" ? `Retour · ${t.pickup_address}` : `${t.aeroport.ville} · vol ${t.numero_vol}`);

export default function Suivi() {
  const queryClient = useQueryClient();
  const [q, setQ] = useState("");
  const [statut, setStatut] = useState("confirme");
  const recherche = useDebounced(q);
  const { data, isLoading, isFetching, isError, refetch, page, setPage } = useAdminList<AdminTransfert>("transferts/transferts", { q: recherche, statut });
  const [attribution, setAttribution] = useState<AdminTransfert | null>(null);
  const [chauffeur, setChauffeur] = useState("");
  const [mission, setMission] = useState({ jours_mission: "1", nuitees: "0" });
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  // Abroad (R7, F-08): the driver's nights and board and lodging, set before the traveller pays
  const [logement, setLogement] = useState<AdminTransfert | null>(null);
  const [saisieLogement, setSaisieLogement] = useState({ nuitees: "1", montant: "" });

  const fixerLogement = async () => {
    if (!logement) return;
    setEnvoi(true);
    try {
      await fixerLogementTransfert(logement.id, Number(saisieLogement.nuitees) || 0, Number(saisieLogement.montant) || 0);
      toast.success("Logement et repas fixés : le voyageur peut payer");
      setLogement(null);
      queryClient.invalidateQueries({ queryKey: ["admin"] });
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };

  const { data: chauffeurs = [] } = useQuery({
    queryKey: ["admin", "transferts", "chauffeurs-dispo", attribution?.id],
    queryFn: () => listerChauffeursDisponibles((attribution as AdminTransfert).id),
    enabled: !!attribution,
  });

  const attribuer = async () => {
    if (!attribution) return;
    setEnvoi(true);
    try {
      await attribuerChauffeur(attribution.id, Number(chauffeur), attribution.transfrontalier
        ? { jours_mission: Number(mission.jours_mission) || 1, nuitees: Number(mission.nuitees) || 0 } : {});
      toast.success("Chauffeur attribué : le voyageur reçoit ses coordonnées");
      setAttribution(null);
      queryClient.invalidateQueries({ queryKey: ["admin"] });
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };

  const colonnes: Colonne<AdminTransfert>[] = [
    { titre: "Transfert", masquerMobile: true, cellule: (t) => (
      <div className="min-w-0"><p className="font-semibold text-dark">{rideTitle(t)}</p><p className="text-xs text-muted font-mono">{t.reference}</p></div>
    ) },
    { titre: "Heure", cellule: (t) => <div className="text-xs"><p className="text-dark">{dateHeure(t.arrivee)}</p>{t.majoration_nuit && <p className="text-muted">Tarif de nuit</p>}{t.night_bonus > 0 && <p className="text-muted">Prime de nuit : {formatPrice(t.night_bonus)}</p>}</div> },
    { titre: "Voyageur", cellule: (t) => <div className="text-xs"><p className="text-dark font-medium">{t.voyageur.nom}</p><p className="text-muted">{t.telephone}</p></div> },
    { titre: "Véhicule", cellule: (t) => <span className="text-xs">{t.categorie_libelle} · {t.passagers} pers. · {t.bagages} val.</span> },
    { titre: "Montant", cellule: (t) => <span className="tabular-nums whitespace-nowrap">{formatPrice(t.prix)}</span> },
    { titre: "Statut", cellule: (t) => <div className="flex flex-col items-start gap-1"><Pill ton={TON[t.statut]}>{t.statut_libelle}</Pill>
      {t.chauffeur && <span className="text-xs text-muted">{t.chauffeur.nom}</span>}
      {t.repartition && <span className="text-[11px] text-muted">Kwa-Ba {formatPrice(t.repartition.kwaba)} · chauffeur {formatPrice(t.repartition.chauffeur)}{t.repartition.proprietaire ? ` · propriétaire ${formatPrice(t.repartition.proprietaire)}` : ""}</span>}</div> },
  ];

  const actions = (t: AdminTransfert) => (
    <>
      {["confirme", "chauffeur_assigne", "termine"].includes(t.statut) && <BoutonFacture objet="transfert" id={t.id} />}
      {t.statut === "chauffeur_assigne" && (
        <ActionButton onClick={async () => {
          const code = window.prompt(`Code de fin de mission de ${t.reference} (donné par le voyageur ou le partenaire au téléphone) :`);
          if (!code) return;
          try {
            await api.post(`/v1/admin/transferts/transferts/${t.id}/fin/`, { action: "code", code });
            toast.success("Terminée : facture et versements suivent.");
            queryClient.invalidateQueries({ queryKey: ["admin"] });
          } catch (err) {
            toast.error(apiErrorMessage(err));
          }
        }}>Saisir le code de fin</ActionButton>
      )}

      {t.transfrontalier && t.statut === "en_attente_paiement" && (
        <ActionButton onClick={() => { setLogement(t); setSaisieLogement({ nuitees: String(t.nuitees || 1), montant: t.logement_repas ? String(t.logement_repas) : "" }); setErreurs({}); }}>
          {t.logement_fixe ? "Modifier logement et repas" : "Fixer logement et repas"}
        </ActionButton>
      )}
      {(t.statut === "confirme" || t.statut === "chauffeur_assigne") && (
        <ActionButton onClick={() => { setAttribution(t); setChauffeur(t.chauffeur ? String(t.chauffeur.id) : ""); setErreurs({}); }}>
          {t.chauffeur ? "Changer de chauffeur" : "Attribuer"}
        </ActionButton>
      )}
      {(t.statut === "confirme" || t.statut === "chauffeur_assigne" || t.statut === "en_attente_paiement") && (
        <ActionButton danger onClick={() => setConfirmation({
          titre: "Annuler le transfert", danger: true, motif: true, libelle: "Annuler et rembourser",
          message: <>Le transfert <strong>{t.reference}</strong> sera annulé et le voyageur remboursé intégralement s&apos;il a payé.</>,
          action: async (motif) => {
            try {
              await annulerTransfertAdmin(t.id, motif);
              toast.success("Transfert annulé");
              queryClient.invalidateQueries({ queryKey: ["admin"] });
            } catch (err) {
              toast.error(apiErrorMessage(err));
              throw err;
            }
          },
        })}>Annuler</ActionButton>
      )}
    </>
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row gap-3">
        <SearchInput value={q} onChange={setQ} placeholder="Référence, email, téléphone ou n° de vol" />
        <Select label="Statut" value={statut} onChange={setStatut} options={STATUTS} className="sm:w-64" />
      </div>
      <AdminTable colonnes={colonnes} lignes={data?.results} cle={(t) => t.id} titreMobile={(t) => colonnes[0].cellule(t)} actions={actions}
        chargement={isLoading || isFetching} erreur={isError} onReessayer={refetch} />
      {data && <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={setPage} />}

      <Panneau ouvert={!!attribution} titre="Attribuer un chauffeur" onFermer={() => setAttribution(null)} onValider={attribuer} envoi={envoi} libelle="Attribuer">
        {attribution && (
          <div className="text-sm bg-light-muted rounded-xl p-3 space-y-1">
            <p className="font-semibold text-dark">{rideTitle(attribution)} · {dateHeure(attribution.arrivee)}</p>
            <p className="text-gray-600">{attribution.categorie_libelle} · {attribution.passagers} passager(s) · {attribution.bagages} valise(s)</p>
            <p className="text-gray-600">Destination : {attribution.destination}</p>
            {attribution.message && <p className="text-gray-600 italic">« {attribution.message} »</p>}
          </div>
        )}
        {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.detail}</p>}
        {attribution?.transfrontalier && (
          <div className="grid grid-cols-2 gap-3">
            <Champ label="Jours de mission" aide="Tarif journée et prime hors pays du chauffeur"><Saisie type="number" min={1} value={mission.jours_mission} onChange={(e) => setMission({ ...mission, jours_mission: e.target.value })} /></Champ>
            <Champ label="Nuits" aide="Le logement et les repas sont fixés avant le paiement (montant à part)"><Saisie type="number" min={0} value={mission.nuitees} onChange={(e) => setMission({ ...mission, nuitees: e.target.value })} /></Champ>
          </div>
        )}
        <Champ label="Chauffeur" erreur={erreurs.chauffeur} aide={chauffeurs.length ? "Chauffeurs publiés de cet aéroport dont le véhicule convient, le moins cher d'abord (habilités pour le pays à l'étranger)" : "Aucun chauffeur publié de cet aéroport n'a un véhicule qui convient."}>
          <Liste value={chauffeur} onChange={(e) => setChauffeur(e.target.value)} required
            options={[{ value: "", label: "Choisir" }, ...chauffeurs.map((c) => ({ value: String(c.id), disabled: !c.attribuable,
              label: c.attribuable
                ? `${c.nom} · ${c.vehicule} · chauffeur ${formatPrice(c.part_chauffeur ?? 0)}${c.part_proprietaire ? `, propriétaire ${formatPrice(c.part_proprietaire)}` : ""}, Kwa-Ba ${formatPrice(c.part_kwaba ?? 0)}`
                : `${c.nom} · ${c.vehicule} · non attribuable : ${c.motif}` }))]} />
        </Champ>
      </Panneau>
      <Panneau ouvert={!!logement} titre="Logement et repas du chauffeur" onFermer={() => setLogement(null)} onValider={fixerLogement} envoi={envoi} libelle="Enregistrer">
        <p className="text-sm text-gray-600">Trajet vers ou depuis l&apos;étranger : le montant s&apos;ajoute au prix payé par le voyageur, lui est montré avant le paiement, et revient en totalité au chauffeur. La commission Kwa-Ba ne change pas.</p>
        {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.detail}</p>}
        <div className="grid grid-cols-2 gap-3">
          <Champ label="Nuits"><Saisie type="number" min={0} value={saisieLogement.nuitees} onChange={(e) => setSaisieLogement({ ...saisieLogement, nuitees: e.target.value })} /></Champ>
          <Champ label="Logement et repas (FCFA, total)"><Saisie type="number" min={0} value={saisieLogement.montant} onChange={(e) => setSaisieLogement({ ...saisieLogement, montant: e.target.value })} /></Champ>
        </div>
      </Panneau>
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}

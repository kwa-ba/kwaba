"use client";

import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import api, { apiErrorMessage } from "@/lib/api";
import { formatDate, formatPrice } from "@/lib/utils";
import { Pill } from "@/components/backoffice/AdminTable";
import { lireATraiter } from "../api";
import { clesMobilite } from "../hooks";
import type { LigneATraiter, ObjetDossier, VersementAConfirmer } from "../types";
import AControler from "./AControler";

const ONGLETS: Record<ObjetDossier, string> = { chauffeur: "chauffeurs", vehicule: "vehicules", proprietaire: "proprietaires" };
const OBJETS: Record<ObjetDossier, string> = { chauffeur: "Chauffeur", vehicule: "Véhicule", proprietaire: "Propriétaire" };
const SECTIONS: { cle: Exclude<keyof Awaited<ReturnType<typeof lireATraiter>>, "pieces" | "versements_a_confirmer" | "echeances">; titre: string; aide: string }[] = [
  { cle: "a_verifier", titre: "À vérifier", aide: "Dossier soumis : visite du véhicule, entretien et essai de conduite du chauffeur, puis « Valider la vérification »." },
  { cle: "contrats_a_signer", titre: "Contrats à signer", aide: "Vérifiés : émettez le contrat (B4 propriétaire, B5 chauffeur) dans Documents → Contrats." },
  { cle: "a_publier", titre: "À publier", aide: "Contrat signé : « Publier » met en ligne." },
  { cle: "en_grace", titre: "En ligne sous délai de grâce", aide: "En ligne avant la vérification : suspendus automatiquement à la date si le dossier ou le contrat manque encore." },
  { cle: "a_reverifier", titre: "À revérifier", aide: "Vérifiés il y a plus de 12 mois (T-H23)." },
  { cle: "suspendus", titre: "Suspendus", aide: "Pièce expirée, délai de grâce écoulé ou décision de l'équipe." },
];

function Ligne({ l }: { l: LigneATraiter }) {
  return (
    <li className="py-2 flex justify-between gap-3 text-sm">
      <span><Pill ton="gris">{OBJETS[l.objet_type]}</Pill> <strong className="text-dark">{l.libelle}</strong>
        {l.visite_prevue_le && <span className="text-muted"> · visite le {formatDate(l.visite_prevue_le)}</span>}
        {l.grace_jusqu_au && <span className="text-orange-700"> · jusqu&apos;au {formatDate(l.grace_jusqu_au)}</span>}
        {l.suspendu_motif && <span className="text-red-700"> · {l.suspendu_motif}</span>}
      </span>
      <Link href={`/backoffice/mobilite?onglet=${ONGLETS[l.objet_type]}`} className="text-xs font-semibold text-brand shrink-0">Ouvrir</Link>
    </li>
  );
}

const dateHeure = (d: string) => formatDate(d, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

/** F-12 (decision 16): a ride or a rental closed without its code; the agent calls the traveller or the partner, then
 * confirms (the payouts go) or reports a dispute (they stay blocked). */
function VersementsAConfirmer({ lignes }: { lignes: VersementAConfirmer[] }) {
  const queryClient = useQueryClient();
  const decider = async (l: VersementAConfirmer, action: "confirmer" | "litige") => {
    const motif = action === "litige" ? window.prompt(`Litige sur ${l.reference} : expliquez (10 caractères au moins).`) ?? "" : "";
    if (action === "litige" && !motif) return;
    const url = l.produit === "transfert" ? `/v1/admin/transferts/transferts/${l.id}/fin/` : `/v1/admin/location/locations/${l.id}/fin/`;
    try {
      await api.post(url, { action, motif });
      toast.success(action === "confirmer" ? "Course confirmée : les versements partent." : "Litige enregistré : versements bloqués.");
      queryClient.invalidateQueries({ queryKey: ["admin"] });
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };
  return (
    <section className="space-y-1">
      <h2 className="font-heading font-bold text-dark">Versements à confirmer <span className="text-muted text-sm">({lignes.length})</span></h2>
      <p className="text-xs text-muted">Courses et locations clôturées automatiquement 24 h après la fin prévue, sans code de fin de mission : la facture est émise, les versements attendent votre confirmation (après un appel au voyageur ou au partenaire).</p>
      {lignes.length === 0 ? <p className="text-sm text-muted">Rien pour l&apos;instant.</p> : (
        <ul className="divide-y divide-gray-50">{lignes.map((l) => (
          <li key={l.id} className="py-2 flex flex-wrap justify-between gap-3 text-sm">
            <span>
              <Pill ton={l.litige ? "rouge" : "orange"}>{l.produit === "transfert" ? "Transfert" : "Location"}</Pill>{" "}
              <strong className="text-dark">{l.reference}</strong> · {l.quoi} · {formatPrice(l.montant)}
              <span className="block text-xs text-muted">Fin prévue {dateHeure(l.fin_prevue)} · {l.partenaire || "-"} · voyageur {l.telephone_voyageur}</span>
              {l.litige && <span className="block text-xs text-red-700">Litige : {l.litige}</span>}
            </span>
            <span className="flex gap-3 shrink-0">
              <button type="button" onClick={() => decider(l, "confirmer")} className="text-xs font-semibold text-green-700">Confirmer la course</button>
              <button type="button" onClick={() => decider(l, "litige")} className="text-xs font-semibold text-red-700">Signaler un litige</button>
            </span>
          </li>
        ))}</ul>
      )}
    </section>
  );
}

/** The common « À traiter » queue of the mobility (T-H7): documents to check, partners to verify, contracts to sign,
 * to publish, under grace period, to re-verify, suspended. */
export default function ATraiter() {
  const { data, isLoading } = useQuery({ queryKey: [...clesMobilite.admin, "a-traiter"], queryFn: lireATraiter });
  if (isLoading || !data) return <div className="h-40 skeleton rounded-2xl" />;
  return (
    <div className="space-y-6">
      <VersementsAConfirmer lignes={data.versements_a_confirmer ?? []} />
      <section className="space-y-1">
        <h2 className="font-heading font-bold text-dark">Échéances dans les 30 jours <span className="text-muted text-sm">({(data.echeances ?? []).length})</span></h2>
        <p className="text-xs text-muted">Les alertes partent par email au partenaire (J-30, J-15, J-7) ; appelez-le ou écrivez-lui sur WhatsApp pour qu&apos;il apporte la nouvelle pièce. À l&apos;échéance, l&apos;assurance et le permis suspendent ; la visite technique, 7 jours après avec un rendez-vous.</p>
        {(data.echeances ?? []).length === 0 ? <p className="text-sm text-muted">Rien pour l&apos;instant.</p> : (
          <ul className="divide-y divide-gray-50">{data.echeances!.map((e) => (
            <li key={`${e.objet_type}-${e.objet_id}-${e.piece}`} className="py-2 flex flex-wrap justify-between gap-3 text-sm">
              <span>
                <Pill ton={e.jours <= 7 ? "rouge" : e.jours <= 15 ? "orange" : "gris"}>J-{e.jours}</Pill>{" "}
                <strong className="text-dark">{e.libelle}</strong> · {e.piece} · fin le {formatDate(e.echeance)}
              </span>
              {e.telephone && (
                <span className="flex gap-3 shrink-0 text-xs font-semibold">
                  <a href={`tel:${e.telephone.replace(/\s/g, "")}`} className="text-brand">Appeler</a>
                  <a href={`https://wa.me/${e.telephone.replace(/\D/g, "")}`} target="_blank" rel="noopener noreferrer" className="text-green-700">WhatsApp</a>
                </span>
              )}
            </li>
          ))}</ul>
        )}
      </section>
      <section className="space-y-2">
        <h2 className="font-heading font-bold text-dark">Pièces à contrôler <span className="text-muted text-sm">({data.pieces.length})</span></h2>
        <AControler />
      </section>
      {SECTIONS.map(({ cle, titre, aide }) => (
        <section key={cle} className="space-y-1">
          <h2 className="font-heading font-bold text-dark">{titre} <span className="text-muted text-sm">({data[cle].length})</span></h2>
          <p className="text-xs text-muted">{aide}</p>
          {data[cle].length === 0 ? <p className="text-sm text-muted">Rien pour l&apos;instant.</p> : (
            <ul className="divide-y divide-gray-50">{data[cle].map((l) => <Ligne key={`${l.objet_type}-${l.objet_id}`} l={l} />)}</ul>
          )}
        </section>
      ))}
    </div>
  );
}

"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { formatDate } from "@/lib/utils";
import { Pill } from "@/components/backoffice/AdminTable";
import { lireATraiter } from "../api";
import { clesMobilite } from "../hooks";
import type { LigneATraiter, ObjetDossier } from "../types";
import AControler from "./AControler";

const ONGLETS: Record<ObjetDossier, string> = { chauffeur: "chauffeurs", vehicule: "vehicules", proprietaire: "proprietaires" };
const OBJETS: Record<ObjetDossier, string> = { chauffeur: "Chauffeur", vehicule: "Véhicule", proprietaire: "Propriétaire" };
const SECTIONS: { cle: Exclude<keyof Awaited<ReturnType<typeof lireATraiter>>, "pieces">; titre: string; aide: string }[] = [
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

/** The common « À traiter » queue of the mobility (T-H7): documents to check, partners to verify, contracts to sign,
 * to publish, under grace period, to re-verify, suspended. */
export default function ATraiter() {
  const { data, isLoading } = useQuery({ queryKey: [...clesMobilite.admin, "a-traiter"], queryFn: lireATraiter });
  if (isLoading || !data) return <div className="h-40 skeleton rounded-2xl" />;
  return (
    <div className="space-y-6">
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

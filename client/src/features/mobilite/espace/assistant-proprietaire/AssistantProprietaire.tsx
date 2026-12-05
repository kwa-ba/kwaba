"use client";

import { useEffect, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import ParcoursPartenaire from "@/components/assistant/ParcoursPartenaire";
import { useMoi } from "@/features/users";
import { usePathname, useRouter } from "@/i18n/navigation";
import { brouillonsParcours, inscrireProprietaire, lireEspaceProprietaire } from "../api";
import { ecransAvecLieux } from "./Ecrans";
import { estEntreprise, ETAPES, PICTOS_PHASES, SENSIBLES, VIDE, type DonneesProprietaire } from "./etapes";

const CLE = ["espace-partenaire", "proprietaire"];

// A private owner sends no company identity, even if typed before changing their mind
const envoyer = (d: DonneesProprietaire) => inscrireProprietaire({
  ...d, ...(estEntreprise(d) ? {} : { representant: "", rccm: "", nif: "" }),
});

/**
 * « Rent out my car » wizard: who you are, where your cars are handed over, where to pay you. The contact's name and
 * phone come from the account. Already an owner: the owner's space, where the vehicles are added.
 */
export default function AssistantProprietaire() {
  const router = useRouter();
  const pathname = usePathname();
  const { status } = useSession();
  const connecte = status === "authenticated";
  const { data: espace } = useQuery({ queryKey: CLE, queryFn: lireEspaceProprietaire, enabled: connecte });
  const { data: moi } = useMoi(connecte);
  const ecrans = useMemo(() => ecransAvecLieux(espace?.lieux_disponibles ?? []), [espace?.lieux_disponibles]);

  useEffect(() => {
    if (status === "unauthenticated") router.replace(`/login?callbackUrl=${encodeURIComponent(pathname)}`);
    else if (espace?.proprietaire) router.replace("/auto/espace");
  }, [status, espace, router, pathname]);

  if (!connecte || !espace || espace.proprietaire || !moi) return <div className="min-h-dvh bg-light-muted" />;
  const contact = [moi.first_name, moi.last_name].filter(Boolean).join(" ");
  return (
    <ParcoursPartenaire parcours="proprietaire" compte={moi.id} etapes={ETAPES} sensibles={SENSIBLES} espaceDeNoms="assistantProprietaire"
      initial={{ ...VIDE, nom: contact, contact, telephone: moi.phone ?? "" }}
      ecrans={ecrans} pictosPhases={PICTOS_PHASES} envoyer={envoyer}
      destination="/auto/espace" quitterVers="/partenaire" cleEspace={CLE} brouillonDistant={brouillonsParcours} />
  );
}

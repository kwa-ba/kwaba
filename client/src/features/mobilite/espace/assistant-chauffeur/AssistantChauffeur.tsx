"use client";

import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import ParcoursPartenaire from "@/components/assistant/ParcoursPartenaire";
import { useMoi } from "@/features/users";
import { usePathname, useRouter } from "@/i18n/navigation";
import { brouillonsParcours, inscrireChauffeur, lireEspaceChauffeur } from "../api";
import { ECRANS } from "./Ecrans";
import { ETAPES, languesEnvoyees, PICTOS_PHASES, SENSIBLES, VIDE, type DonneesChauffeur } from "./etapes";

const CLE = ["espace-partenaire", "chauffeur"];
const FACULTATIVES = [{ cle: "disponibilites" as const, vide: (d: DonneesChauffeur) => !d.disponibilites.trim() }];

const envoyer = (d: DonneesChauffeur) => inscrireChauffeur({
  ...d, autres_langues: undefined, langues: languesEnvoyees(d), aeroports: d.types_missions.includes("transfert") ? d.aeroports : [],
});

/**
 * « Become a partner driver » wizard: one question per screen, the answers kept on the device until they are sent.
 * The name and the phone come from the account. Already a driver: the driver's space.
 */
export default function AssistantChauffeur() {
  const router = useRouter();
  const pathname = usePathname();
  const { status } = useSession();
  const connecte = status === "authenticated";
  const { data: espace } = useQuery({ queryKey: CLE, queryFn: lireEspaceChauffeur, enabled: connecte });
  const { data: moi } = useMoi(connecte);

  useEffect(() => {
    if (status === "unauthenticated") router.replace(`/login?callbackUrl=${encodeURIComponent(pathname)}`);
    else if (espace?.chauffeur) router.replace("/chauffeur/espace");
  }, [status, espace, router, pathname]);

  if (!connecte || !espace || espace.chauffeur || !moi) return <div className="min-h-dvh bg-light-muted" />;
  return (
    <ParcoursPartenaire parcours="chauffeur" compte={moi.id} etapes={ETAPES} sensibles={SENSIBLES} espaceDeNoms="assistantChauffeur"
      initial={{ ...VIDE, prenom: moi.first_name ?? "", nom: moi.last_name ?? "", telephone: moi.phone ?? "" }}
      ecrans={ECRANS} pictosPhases={PICTOS_PHASES} facultatives={FACULTATIVES} envoyer={envoyer}
      destination="/chauffeur/espace" quitterVers="/partenaire" cleEspace={CLE} brouillonDistant={brouillonsParcours} />
  );
}

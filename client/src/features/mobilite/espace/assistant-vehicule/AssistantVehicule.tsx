"use client";

import { useEffect, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import ParcoursPartenaire from "@/components/assistant/ParcoursPartenaire";
import { useMoi } from "@/features/users";
import { usePathname, useRouter } from "@/i18n/navigation";
import { useGammes } from "../../hooks";
import { brouillonsParcours, creerVehiculeEspace, lireEspaceProprietaire, type VehiculeEspace } from "../api";
import { ecransAvecGammes } from "./Ecrans";
import { ETAPES, PICTOS_PHASES, SENSIBLES, VIDE, versApi, type DonneesVehicule } from "./etapes";

const CLE = ["espace-partenaire", "proprietaire"];
const FACULTATIVES = [
  { cle: "immatriculation" as const, vide: (d: DonneesVehicule) => !d.immatriculation.trim() },
  { cle: "equipements" as const, vide: (d: DonneesVehicule) => d.equipements_securite.length === 0 },
];

const envoyer = (d: DonneesVehicule) => creerVehiculeEspace(versApi(d));
// Once created, the car opens in the owner's space: its photos and its papers are added there
const destination = (v: VehiculeEspace) => `/auto/espace?vehicule=${v.id}`;

/**
 * « Add a car » wizard, for a registered owner: the range, the car, its comfort, the owner's terms and price. The
 * answers stay on the device until the car is created. Not an owner yet: the owner's sign-up first.
 */
export default function AssistantVehicule() {
  const router = useRouter();
  const pathname = usePathname();
  const { status } = useSession();
  const connecte = status === "authenticated";
  const { data: espace } = useQuery({ queryKey: CLE, queryFn: lireEspaceProprietaire, enabled: connecte });
  const { data: moi } = useMoi(connecte);
  const { data: gammes } = useGammes("location");
  const ecrans = useMemo(() => ecransAvecGammes(gammes ?? [], espace?.fourchettes_prix ?? {}), [gammes, espace?.fourchettes_prix]);

  useEffect(() => {
    if (status === "unauthenticated") router.replace(`/login?callbackUrl=${encodeURIComponent(pathname)}`);
    else if (espace && !espace.proprietaire) router.replace("/auto/inscription");
  }, [status, espace, router, pathname]);

  if (!connecte || !espace?.proprietaire || !moi || !gammes) return <div className="min-h-dvh bg-light-muted" />;
  return (
    <ParcoursPartenaire parcours="vehicule" compte={moi.id} etapes={ETAPES} sensibles={SENSIBLES} espaceDeNoms="assistantVehicule"
      initial={VIDE} ecrans={ecrans} pictosPhases={PICTOS_PHASES} facultatives={FACULTATIVES} envoyer={envoyer}
      destination={destination} quitterVers="/auto/espace" cleEspace={CLE} brouillonDistant={brouillonsParcours} />
  );
}

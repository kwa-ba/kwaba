import { useQuery } from "@tanstack/react-query";
import { useModule } from "@/lib/site";
import { lireEquipe, lireEtablissement, lireMesEtablissements, lireReception, lireTableau } from "./api";

export const etablissementsKeys = {
  tous: ["etablissements"] as const,
  mes: () => ["etablissements", "mes"] as const,
  detail: (id: string) => ["etablissements", id, "detail"] as const,
  tableau: (id: string, jour: string) => ["etablissements", id, "tableau", jour] as const,
  reception: (id: string, jour: string) => ["etablissements", id, "reception", jour] as const,
  equipe: (id: string) => ["etablissements", id, "equipe"] as const,
  releve: (id: string, mois: string) => ["etablissements", id, "releve", mois] as const,
};

/** Module displayed (MODULE_ETABLISSEMENTS)? False while the site settings are not read. */
export function useEspaceProActif(): boolean {
  return useModule("etablissements");
}

export function useMesEtablissements(actif = true) {
  const moduleActif = useEspaceProActif();
  return useQuery({ queryKey: etablissementsKeys.mes(), queryFn: lireMesEtablissements, enabled: moduleActif && actif });
}

export function useEtablissement(id: string | undefined) {
  return useQuery({ queryKey: etablissementsKeys.detail(id ?? ""), queryFn: () => lireEtablissement(id!), enabled: Boolean(id) });
}

/** Refreshed every minute: the reception keeps the page open all day. */
export function useTableau(id: string, jour: string) {
  return useQuery({ queryKey: etablissementsKeys.tableau(id, jour), queryFn: () => lireTableau(id, jour), refetchInterval: 60_000 });
}

export function useReception(id: string, jour: string) {
  return useQuery({ queryKey: etablissementsKeys.reception(id, jour), queryFn: () => lireReception(id, jour), refetchInterval: 60_000 });
}

export function useEquipe(id: string) {
  return useQuery({ queryKey: etablissementsKeys.equipe(id), queryFn: () => lireEquipe(id) });
}

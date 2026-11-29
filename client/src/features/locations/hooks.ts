import { useQuery } from "@tanstack/react-query";
import { lireCatalogue, listerCategories, listerLieux, listerLoueurs } from "./api";

export const clesLocations = {
  mesLocations: ["locations"],
  location: (id: string) => ["location", id],
  admin: ["admin", "location"],
};

export function useCatalogue() {
  return useQuery({ queryKey: ["location", "catalogue"], queryFn: lireCatalogue });
}

/** Rental is really open (settings, published vehicles and places): the same answer as the /location page, so no
 * other screen announces it while that page says « bientôt » (recette mobilité du 25/11, M-02). */
export function useLocationOuverte(): boolean {
  return !!useCatalogue().data?.active;
}

export function useCategoriesAdmin() {
  return useQuery({ queryKey: [...clesLocations.admin, "categories"], queryFn: listerCategories });
}

export function useLoueursAdmin() {
  return useQuery({ queryKey: [...clesLocations.admin, "loueurs"], queryFn: listerLoueurs });
}

export function useLieuxAdmin() {
  return useQuery({ queryKey: [...clesLocations.admin, "lieux"], queryFn: listerLieux });
}

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { listerAeroportsAdmin, listerChauffeurs, readAdminReturnOffer, readReturnOffer } from "./api";

export const clesTransferts = {
  tous: ["transferts"],
  admin: ["admin", "transferts"],
  eventReturn: (eventId: string) => ["transferts", "event-return", eventId],
  adminEventReturn: (eventId: string) => ["admin", "transferts", "event-return", eventId],
};

export function useAeroportsAdmin() {
  return useQuery({ queryKey: [...clesTransferts.admin, "aeroports"], queryFn: listerAeroportsAdmin });
}

export function useChauffeurs() {
  return useQuery({ queryKey: [...clesTransferts.admin, "chauffeurs"], queryFn: listerChauffeurs });
}

/** Returns on sale for an event; with a departure, the price of each vehicle. */
export function useReturnOffer(eventId: string, departure = "", passengers = 1) {
  return useQuery({
    queryKey: [...clesTransferts.eventReturn(eventId), departure, passengers],
    queryFn: () => readReturnOffer(eventId, departure ? { departure, passengers } : undefined),
    placeholderData: keepPreviousData,
  });
}

export function useAdminReturnOffer(eventId: string) {
  return useQuery({ queryKey: clesTransferts.adminEventReturn(eventId), queryFn: () => readAdminReturnOffer(eventId) });
}

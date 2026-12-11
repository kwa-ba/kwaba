import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useEvasionActive } from "../hooks";
import { readHostInvitations, readInvitation } from "./api";
import type { ListingPlace } from "./types";

// Waits for the host to stop typing the city before asking
const TYPING_PAUSE_MS = 600;

export const invitationKeys = {
  all: ["evasion", "invitations"],
  place: ({ type, city, place }: ListingPlace) => ["evasion", "invitations", "place", type, city, place],
  host: () => ["evasion", "invitations", "host"],
};

function useSettled<T>(value: T): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
  }, [value]);
  return settled;
}

/** Collections a listing being created could join, once its type and city are known. */
export function usePlaceInvitation(type: string, city: string, place: string) {
  const active = useEvasionActive();
  const settledType = useSettled(type);
  const settledCity = useSettled(city.trim());
  const settledPlace = useSettled(place.trim());
  const asked: ListingPlace = { type: settledType, city: settledCity, place: settledPlace };
  return useQuery({
    queryKey: invitationKeys.place(asked),
    queryFn: () => readInvitation(asked),
    enabled: active && Boolean(asked.type && asked.city),
    staleTime: 5 * 60_000,
  });
}

/** For each listing of the host, the collections it could still join. */
export function useHostInvitations() {
  const active = useEvasionActive();
  return useQuery({ queryKey: invitationKeys.host(), queryFn: readHostInvitations, enabled: active });
}

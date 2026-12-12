import api, { estErreurApi } from "@/lib/api";
import type { Invitation, InvitedCollection, ListingPlace } from "./types";

/** Collections a listing of this type, there, could join. */
export async function readInvitation({ type, city, place }: ListingPlace): Promise<Invitation> {
  return (await api.get<Invitation>("/v1/evasion/invitation/", { params: { type, city, place } })).data;
}

/** For each listing of the signed-in host, the collections it could join and has not joined yet; none while the
 * module is hidden. */
export async function readHostInvitations(): Promise<Record<string, InvitedCollection[]>> {
  try {
    return (await api.get<{ results: Record<string, InvitedCollection[]> }>("/v1/evasion/invitations/")).data.results;
  } catch (err) {
    if (estErreurApi(err) && err.response?.status === 404) return {};
    throw err;
  }
}

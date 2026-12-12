import { readHostInvitations } from "./api";

/** Where to send the host who just created a listing: its Evasion page when it could join a collection, else
 * nowhere in particular (null). Never blocks the creation: an error gives null. */
export async function evasionPageAfterCreation(listingId: string): Promise<string | null> {
  try {
    const invitations = await readHostInvitations();
    return invitations[listingId]?.length ? `/hote/espace/evasion/${listingId}` : null;
  } catch {
    return null;
  }
}

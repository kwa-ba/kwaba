import { signOut } from "next-auth/react";
import { forgetDrafts } from "./personal-storage";

/**
 * Sign-out asked by the person: what they typed leaves this device too (wizard drafts, forms of the tab, email being
 * checked), the next person may be someone else. A session that expires keeps them (AuthProvider, lib/api.ts): the
 * last answers may not have reached the account yet.
 */
export async function signOutAndForget(callbackUrl: string): Promise<void> {
  try {
    forgetDrafts(localStorage);
    sessionStorage.clear();
  } catch { /* storage unavailable: nothing was kept */ }
  await signOut({ callbackUrl });
}

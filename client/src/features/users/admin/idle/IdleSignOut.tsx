"use client";

import { useEffect } from "react";
import { signOut, useSession } from "next-auth/react";
import { toast } from "sonner";
import { idleState, signInAddress } from "./rules";

const CHECK_MS = 15_000;
const NOTICE = "idle-sign-out";
const GESTURES = ["pointerdown", "keydown", "wheel", "touchstart"] as const;
/** Shared by the tabs of this browser: working in one keeps the others open. */
const LAST_ACTIVITY = "kwaba-admin-activity";

function readLastActivity(): number {
  try {
    return Number(localStorage.getItem(LAST_ACTIVITY)) || 0;
  } catch {
    return 0;
  }
}

function saveLastActivity(now: number) {
  try {
    localStorage.setItem(LAST_ACTIVITY, String(now));
  } catch { /* storage unavailable: each tab counts for itself */ }
}

/**
 * Signs an admin out of an unattended computer (ADR-090). While a tab is open the session is renewed every minute
 * (AuthProvider), so it would never end by itself. Field agents are not concerned: a visit can last longer.
 */
export default function IdleSignOut() {
  const { data: session } = useSession();
  const isAdmin = session?.user?.role === "admin";

  useEffect(() => {
    if (!isAdmin) return;
    let last = Date.now();
    let leaving = false;
    saveLastActivity(last);

    const check = () => {
      const state = idleState(Math.max(last, readLastActivity()), Date.now());
      if (state === "active") toast.dismiss(NOTICE);
      if (state === "warning") toast.warning("Sans action de votre part, vous serez déconnecté dans moins de 2 minutes.", { id: NOTICE, duration: Infinity });
      if (state === "over" && !leaving) {
        leaving = true;
        void signOut({ callbackUrl: signInAddress(window.location.pathname + window.location.search) });
      }
      return state;
    };
    const onGesture = () => {
      // First gesture after a long absence (computer asleep, timers stopped): too late to go on
      if (check() === "over") return;
      last = Date.now();
      saveLastActivity(last);
      toast.dismiss(NOTICE);
    };

    const timer = setInterval(check, CHECK_MS);
    for (const gesture of GESTURES) window.addEventListener(gesture, onGesture, { capture: true, passive: true });
    return () => {
      clearInterval(timer);
      for (const gesture of GESTURES) window.removeEventListener(gesture, onGesture, { capture: true });
    };
  }, [isAdmin]);

  return null;
}

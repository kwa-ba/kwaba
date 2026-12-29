"use client";

import { useEffect } from "react";
import { forgetExpired } from "@/lib/personal-storage";

/** On every page: the personal data whose time is over leaves this device (lib/personal-storage.ts). */
export default function ExpiredDataPurge() {
  useEffect(() => {
    try {
      forgetExpired(localStorage);
    } catch { /* storage unavailable: nothing was kept */ }
  }, []);
  return null;
}

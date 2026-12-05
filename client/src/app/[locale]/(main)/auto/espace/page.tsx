"use client";

import { Suspense } from "react";
import EspaceProprietaire from "@/features/mobilite/espace/EspaceProprietaire";

export default function EspaceProprietairePage() {
  return (
    <Suspense>
      <EspaceProprietaire />
    </Suspense>
  );
}

"use client";

import { Suspense } from "react";
import AssistantVehicule from "@/features/mobilite/espace/assistant-vehicule/AssistantVehicule";

export default function NouveauVehiculePage() {
  return (
    <Suspense fallback={<div className="min-h-dvh bg-light-muted" />}>
      <AssistantVehicule />
    </Suspense>
  );
}

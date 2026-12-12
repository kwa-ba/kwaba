"use client";

import { Suspense } from "react";
import AssistantProprietaire from "@/features/mobilite/espace/assistant-proprietaire/AssistantProprietaire";

export default function InscriptionProprietairePage() {
  return (
    <Suspense fallback={<div className="min-h-dvh bg-light-muted" />}>
      <AssistantProprietaire />
    </Suspense>
  );
}

"use client";

import { Suspense } from "react";
import AssistantChauffeur from "@/features/mobilite/espace/assistant-chauffeur/AssistantChauffeur";

export default function InscriptionChauffeurPage() {
  return (
    <Suspense fallback={<div className="min-h-dvh bg-light-muted" />}>
      <AssistantChauffeur />
    </Suspense>
  );
}

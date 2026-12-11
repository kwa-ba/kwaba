"use client";

import { use } from "react";
import AnnonceEnvoyee from "@/features/hebergements/assistant/AnnonceEnvoyee";

export default function AnnonceEnvoyeePage({ searchParams }: { searchParams: Promise<{ annonce?: string }> }) {
  const { annonce } = use(searchParams);
  return <AnnonceEnvoyee annonceId={annonce} />;
}

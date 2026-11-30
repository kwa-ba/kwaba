"use client";

import { useTranslations } from "next-intl";
import { BedDouble } from "lucide-react";
import { SynchroIcal } from "@/features/hebergements";
import type { Etablissement } from "./types";

const ETAPES = ["1", "2", "3"] as const;

/**
 * Sales channels (ADR-051, lot 4): every room type of the establishment with its synchronisation with Booking,
 * Airbnb… open, and the three steps to connect them.
 */
export default function Canaux({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.canaux");
  const annonces = etablissement.annonces.filter((a) => a.types.length > 0);

  return (
    <div className="space-y-6">
      <section className="rounded-3xl bg-primary-50 border border-primary-100 p-5 sm:p-6">
        <h2 className="font-heading font-semibold text-lg text-dark">{t("titre")}</h2>
        <p className="text-sm text-gray-600 mt-1 max-w-3xl">{t("intro")}</p>
        <ol className="mt-5 grid gap-3 sm:grid-cols-3">
          {ETAPES.map((etape) => (
            <li key={etape} className="flex gap-3 rounded-2xl bg-surface p-4">
              <span className="w-7 h-7 rounded-full bg-primary text-white text-sm font-semibold flex items-center justify-center shrink-0">{etape}</span>
              <div>
                <p className="font-semibold text-dark text-sm">{t(`etapes.${etape}.titre`)}</p>
                <p className="text-xs text-gray-600 mt-0.5">{t(`etapes.${etape}.texte`)}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {annonces.length === 0 ? <p className="text-gray-600">{t("vide")}</p> : annonces.map((annonce) => (
        <section key={annonce.id} id={`annonce-${annonce.id}`} className="scroll-mt-24 space-y-3">
          <h3 className="font-heading font-semibold text-dark">{annonce.nom}</h3>
          <div className="grid gap-4 lg:grid-cols-2">
            {annonce.types.map((type) => (
              <article key={type.id} className="rounded-3xl bg-surface border border-gray-100 shadow-xs p-5">
                <p className="flex items-center gap-2 font-semibold text-dark">
                  <BedDouble size={16} className="text-brand" aria-hidden /> {type.nom}
                  <span className="text-xs font-normal text-gray-500">{t("chambres", { n: type.quantite })}</span>
                </p>
                <SynchroIcal typeId={type.id} ouvertParDefaut />
              </article>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

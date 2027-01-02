"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import type { LegalDocumentScreen } from "../types";

/** The steps of a publication, according to the rules of the document. */
function steps(screen: LegalDocumentScreen) {
  const publication = screen.notice_article
    ? `Une modification importante prend effet au plus tôt ${screen.notice_days} jours après la publication, et chaque client reçoit un email qui résume les changements. Une correction mineure (faute de frappe, tournure) prend effet tout de suite, sans email.`
    : "Ce document n'est pas un contrat : la nouvelle version s'affiche tout de suite, sans préavis ni email.";
  return [
    { title: "1. Commencer une nouvelle version", text: "Le brouillon part du texte publié en dernier. Il n'apparaît nulle part sur le site : vous pouvez l'enregistrer et y revenir autant de fois que nécessaire." },
    { title: "2. Modifier et relire", text: "Le texte s'écrit en français et en anglais (le français fait foi). L'aperçu montre la page telle que les clients la verront ; les erreurs sont listées avec leur numéro de ligne." },
    { title: "3. Publier", text: publication },
    { title: "4. La version est figée", text: "Une version publiée ne peut plus être modifiée ni supprimée, même par un développeur : elle prouve ce que le site affichait. Pour corriger, publiez une nouvelle version." },
  ];
}

/** Explanation of the whole process, open by default, folded once read. */
export default function HowItWorks({ screen }: { screen: LegalDocumentScreen }) {
  const [open, setOpen] = useState(true);
  return (
    <section className="bg-surface rounded-2xl border border-gray-100">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
        className="w-full flex items-center justify-between gap-3 px-4 py-3 text-left">
        <span className="font-heading font-bold text-dark">Comment modifier les {screen.title.toLowerCase()} ?</span>
        <ChevronDown size={18} className={cn("text-gray-500 transition-transform", open && "rotate-180")} aria-hidden />
      </button>
      {open && (
        <div className="px-4 pb-4 space-y-3 text-sm text-gray-700">
          <ol className="grid gap-3 sm:grid-cols-2">
            {steps(screen).map((step) => (
              <li key={step.title} className="rounded-xl bg-gray-50 p-3">
                <p className="font-semibold text-dark">{step.title}</p>
                <p className="mt-1">{step.text}</p>
              </li>
            ))}
          </ol>
          {screen.notice_article && (
            <p>
              <strong>Pourquoi ces règles ?</strong> Le texte le prévoit ({screen.notice_article}) : toute modification
              importante est annoncée au moins {screen.notice_days} jours à l&apos;avance aux clients qui ont un compte.
            </p>
          )}
        </div>
      )}
    </section>
  );
}

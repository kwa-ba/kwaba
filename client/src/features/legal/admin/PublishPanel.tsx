"use client";

import { useState } from "react";
import { toast } from "sonner";
import Panneau, { Champ, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { publishDraft } from "../api";
import { useReplaceScreen } from "../hooks";
import type { LegalDocumentScreen } from "../types";
import { day } from "./dates";
import Note from "./Note";

type Kind = "important" | "minor";

/** Publication of the draft: the admin says whether the change is important (notice and email) or minor. A document
 * without notice article (the legal notice) has no such choice: it applies at once. */
export default function PublishPanel({ screen, open, onClose }: { screen: LegalDocumentScreen; open: boolean; onClose: () => void }) {
  const replaceScreen = useReplaceScreen(screen.document);
  const earliest = laterOf(screen.earliest_effective_date, screen.upcoming?.effective_on);
  const [kind, setKind] = useState<Kind>(screen.notice_article ? "important" : "minor");
  const [effectiveOn, setEffectiveOn] = useState(earliest);
  const [confirmed, setConfirmed] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [sending, setSending] = useState(false);
  const minorDate = screen.upcoming?.effective_on ?? null;

  const publish = async () => {
    if (!confirmed) return setErrors({ confirmed: "Cochez la case pour confirmer : une version publiée ne peut plus être modifiée." });
    setSending(true);
    setErrors({});
    try {
      replaceScreen(await publishDraft(screen.document, { minor: kind === "minor", effective_on: kind === "minor" ? null : effectiveOn }));
      toast.success(kind === "minor" ? "Version publiée" : "Version publiée : les emails partent par lots");
      onClose();
    } catch (err) {
      setErrors(erreursApi(err));
    } finally {
      setSending(false);
    }
  };

  const fieldErrors = Object.entries(errors).filter(([field]) => field !== "confirmed" && field !== "effective_on");

  return (
    <Panneau ouvert={open} titre={`Publier : ${screen.title}`} onFermer={onClose} onValider={publish} envoi={sending} libelle="Publier la version">
      {screen.notice_article && <fieldset className="space-y-2">
        <legend className="text-xs font-bold text-dark uppercase tracking-wide mb-1.5">Type de changement</legend>
        <Choice checked={kind === "important"} onSelect={() => setKind("important")} title="Modification importante"
          text={`Un changement qui touche les droits ou obligations des clients (prix, frais, annulation, caution, responsabilité…). Préavis d'au moins ${screen.notice_days} jours et email à chaque client.`} />
        <Choice checked={kind === "minor"} onSelect={() => setKind("minor")} title="Correction mineure"
          text="Une faute de frappe, une tournure, une mise en page : rien qui change les droits des clients. Prend effet tout de suite, sans email. Elle reste marquée « mineure » dans l'historique." />
      </fieldset>}

      {kind === "important" ? (
        <>
          <Champ label="Date d'entrée en vigueur" erreur={errors.effective_on}
            aide={`Au plus tôt le ${day(earliest)} : ${screen.notice_days} jours après aujourd'hui (${screen.notice_article})${screen.upcoming ? ", et pas avant la version déjà annoncée" : ""}.`}>
            <Saisie type="date" min={earliest} value={effectiveOn} onChange={(e) => setEffectiveOn(e.target.value)} required />
          </Champ>
          <Note title="Ce qui va se passer">
            <ul className="list-disc pl-4 space-y-0.5">
              <li>La version reçoit le numéro suivant et ne peut plus être modifiée.</li>
              <li>Jusqu&apos;au {day(effectiveOn)}, le site affiche la version actuelle, avec l&apos;annonce de la nouvelle et le résumé des changements.</li>
              <li>{screen.notice_recipients} compte(s) client recevront un email dans leur langue, envoyés par lots de 200 toutes les 5 minutes.</li>
              <li>Les réservations faites avant le {day(effectiveOn)} restent régies par la version qu&apos;elles ont acceptée.</li>
            </ul>
          </Note>
        </>
      ) : (
        <Note tone="warning" title="Ce qui va se passer">
          <ul className="list-disc pl-4 space-y-0.5">
            <li>{minorDate ? `Le texte prendra effet le ${day(minorDate)}, avec la version déjà annoncée.` : "Le texte s'applique dès maintenant sur le site (quelques minutes au plus)."}</li>
            <li>Aucun email n&apos;est envoyé.{screen.notice_article && ` Si le changement touche les droits des clients, choisissez « Modification importante » : le préavis de ${screen.notice_days} jours est alors obligatoire (${screen.notice_article}).`}</li>
          </ul>
        </Note>
      )}

      {fieldErrors.length > 0 && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          <p className="font-semibold">Publication refusée :</p>
          <ul className="list-disc pl-4">{fieldErrors.map(([field, message]) => <li key={field}>{FIELD_LABELS[field] ?? ""}{message}</li>)}</ul>
        </div>
      )}

      <label className="flex gap-2 text-sm text-dark">
        <input type="checkbox" className="accent-primary mt-0.5" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
        J&apos;ai relu le texte en français et en anglais. Je sais qu&apos;une version publiée ne peut plus être modifiée ni supprimée.
      </label>
      {errors.confirmed && <p role="alert" className="text-xs text-red-600">{errors.confirmed}</p>}
    </Panneau>
  );
}

const FIELD_LABELS: Record<string, string> = {
  body_fr: "Texte français : ",
  body_en: "Texte anglais : ",
  change_summary_fr: "Résumé français : ",
  change_summary_en: "Résumé anglais : ",
};

function Choice({ checked, onSelect, title, text }: { checked: boolean; onSelect: () => void; title: string; text: string }) {
  return (
    <label className={cn("flex gap-3 rounded-xl border p-3 cursor-pointer", checked ? "border-primary bg-primary/5" : "border-gray-200")}>
      <input type="radio" name="kind" className="accent-primary mt-1" checked={checked} onChange={onSelect} />
      <span>
        <span className="block text-sm font-semibold text-dark">{title}</span>
        <span className="block text-xs text-gray-600 mt-0.5">{text}</span>
      </span>
    </label>
  );
}

/** ISO dates compare as text. */
function laterOf(a: string, b: string | null | undefined) {
  return b && b > a ? b : a;
}

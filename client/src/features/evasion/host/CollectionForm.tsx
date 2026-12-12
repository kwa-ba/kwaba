"use client";

import { useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import FieldInput from "./FieldInput";
import { answersToSend, disqualifyingAnswer, isPhoneComplete, missingFields, visibleFields, type Answers } from "./form";
import type { HostDraft, HostOffer, OfferFiles, ProposedCollection } from "./types";
import { useOfferActions } from "./useOfferActions";

interface CollectionFormProps {
  listingId: string;
  zone: string;
  collection: ProposedCollection;
  offer?: HostOffer;
  draft?: HostDraft;
}

/** The questions of one collection, drawn from its current form; sent once complete, kept as a draft before. */
export default function CollectionForm({ listingId, zone, collection, offer, draft }: CollectionFormProps) {
  const t = useTranslations("evasion.host");
  const fields = collection.form.fields;
  const [answers, setAnswers] = useState<Answers>(() => offer?.data ?? draft?.data ?? {});
  const [files, setFiles] = useState<OfferFiles>(() => offer?.files ?? {});
  const actions = useOfferActions(listingId, collection.code);

  const change = (code: string, value: unknown, added?: OfferFiles) => {
    setAnswers((current) => ({ ...current, [code]: value }));
    if (added) setFiles((current) => ({ ...current, ...added }));
  };

  const shown = visibleFields(fields, answers);
  const missing = missingFields(fields, answers);
  const disqualified = disqualifyingAnswer(fields, answers);
  const badPhones = shown.filter((f) => f.type === "phone" && answers[f.code] && !isPhoneComplete(answers[f.code]));
  const ready = !disqualified && missing.length === 0 && badPhones.length === 0;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    actions.submit(answersToSend(fields, answers), zone, t("saved"));
  };
  const remove = () => {
    if (window.confirm(t("removeQuestion", { collection: collection.name }))) actions.remove(t("removed", { collection: collection.name }));
  };

  return (
    <form onSubmit={submit} className="space-y-5">
      {shown.map((field) => (
        <FieldInput key={field.code} field={field} value={answers[field.code]} listingId={listingId} collection={collection.code}
          files={files} onChange={(value, added) => change(field.code, value, added)}
          error={actions.errors[field.code]?.message ?? (badPhones.includes(field) ? t("phoneIncomplete") : undefined)} />
      ))}

      {disqualified ? (
        <p role="status" className="rounded-xl bg-amber-50 text-amber-900 text-sm p-3">{t("disqualified", { collection: collection.name })}</p>
      ) : missing.length > 0 && (
        <p role="status" className="text-sm font-semibold text-dark">{t("missing", { count: missing.length })}</p>
      )}

      <div className="flex flex-wrap gap-3">
        <button type="submit" disabled={actions.busy || !ready}
          className="bg-primary text-white font-bold px-6 py-3 rounded-xl hover:bg-primary-600 disabled:opacity-50">
          {offer ? t("save") : t("propose")}
        </button>
        {!offer && (
          <button type="button" disabled={actions.busy} onClick={() => actions.keepDraft(answersToSend(fields, answers), t("draftSaved"))}
            className="border border-gray-200 text-dark font-semibold px-6 py-3 rounded-xl hover:bg-light-muted disabled:opacity-50">
            {t("keepDraft")}
          </button>
        )}
        {/* An offer taken out by the team cannot be deleted by its host (the API refuses: ADR-050) */}
        {offer && !offer.removal && (
          <button type="button" onClick={remove} disabled={actions.busy}
            className="border border-gray-200 text-dark font-semibold px-6 py-3 rounded-xl hover:bg-light-muted disabled:opacity-50">
            {t("remove", { collection: collection.name })}
          </button>
        )}
      </div>
    </form>
  );
}

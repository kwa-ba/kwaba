"use client";

import { FileText } from "lucide-react";
import { Pill } from "@/components/backoffice/AdminTable";
import { urlExterneSure } from "@/lib/url-sure";
import { formatDate } from "@/lib/utils";
import type { FieldDefinition } from "../../types";
import type { OfferDetail } from "../types";
import { RECHECK_NAMES, REVIEW_REASONS, STATUS_NAMES, STATUS_TONES } from "./labels";

/** Documents are never public: the team reads them through the agents' route (verifications section). */
const documentUrl = (listingId: string, fileId: string) => `/api/proxy/v1/evasion/agent/listings/${listingId}/files/${fileId}/`;

function Answer({ field, offer }: { field: FieldDefinition; offer: OfferDetail }) {
  const value = offer.data[field.code];
  if (value === undefined || value === null || value === "" || (Array.isArray(value) && value.length === 0)) {
    return <span className="text-muted">Non renseigné</span>;
  }
  if (field.type === "yes_no") return <>{value ? "Oui" : "Non"}</>;
  if (field.type === "choice") {
    const labels = Object.fromEntries((field.options.choices ?? []).map((c) => [c.code, c.label]));
    return <>{(Array.isArray(value) ? value : [value]).map((code) => labels[String(code)] ?? String(code)).join(", ")}</>;
  }
  if (field.type === "photo" || field.type === "document") {
    return (
      <span className="flex flex-wrap gap-2">
        {(value as string[]).map((id) => offer.files[id]?.kind === "photo"
          // eslint-disable-next-line @next/next/no-img-element
          ? <a key={id} href={urlExterneSure(offer.files[id].url)} target="_blank" rel="noreferrer"><img src={offer.files[id].url} alt="" className="w-16 h-16 object-cover rounded-lg" /></a>
          : <a key={id} href={documentUrl(offer.listing_id, id)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-primary font-semibold"><FileText size={14} aria-hidden /> Document</a>)}
      </span>
    );
  }
  return <span className="whitespace-pre-line">{String(value)}{field.type === "number" && field.options.unit ? ` ${field.options.unit}` : ""}</span>;
}

/** What the host answered, under the questions of the offer's own form version. */
export default function OfferAnswers({ offer }: { offer: OfferDetail }) {
  return (
    <div className="space-y-5">
      <div>
        <p className="font-heading font-bold text-dark text-lg">{offer.listing_name}</p>
        <p className="text-sm text-muted">{offer.host_name} · {offer.collection} · {offer.zone} · version {offer.form_version}</p>
        <div className="flex flex-wrap gap-2 mt-2">
          <Pill ton={STATUS_TONES[offer.status]}>{STATUS_NAMES[offer.status]}</Pill>
          {offer.recheck_mode && <Pill ton="orange">{RECHECK_NAMES[offer.recheck_mode]}</Pill>}
          {offer.needs_review && <Pill ton="orange">À revoir · {REVIEW_REASONS[offer.review_reason] ?? offer.review_reason}</Pill>}
          {!offer.zone_open && <Pill ton="gris">Zone fermée</Pill>}
        </div>
      </div>
      {offer.check_note && <p className="text-sm rounded-xl bg-light-muted p-3">Note de l&apos;agent{offer.checked_at && ` (${formatDate(offer.checked_at)})`} : « {offer.check_note} »</p>}
      {offer.removal && (
        <p className="text-sm rounded-xl bg-orange-50 text-orange-900 p-3">
          Retirée le {formatDate(offer.removal.removed_at)}{offer.removal.removed_by && ` par ${offer.removal.removed_by}`} : « {offer.removal.reason} »</p>
      )}
      <dl className="divide-y divide-gray-100 rounded-xl border border-gray-100 text-sm">
        {offer.form.fields.map((field) => (
          <div key={field.code} className="px-4 py-2.5 space-y-0.5">
            <dt className="text-muted">{field.label}{field.agent_check !== "none" && <span className="ml-1 text-xs">(contrôlé {field.agent_check === "visit" ? "à la visite" : "à distance"})</span>}</dt>
            <dd className="font-semibold text-dark"><Answer field={field} offer={offer} /></dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

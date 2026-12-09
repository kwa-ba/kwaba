"use client";

import { useState } from "react";
import { MinusCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import { removeOffer } from "../api";
import Fenetre, { BoutonsFenetre } from "../Fenetre";
import { useAdminAction } from "../queries";
import { QUICK_REASONS } from "./labels";

// Same rule as every reason of the back-office (shared/backoffice_kit: 5 to 500 characters)
const REASON_MIN = 5;
const REASON_MAX = 500;

/** « Retirer cette offre de sa collection ? »: a required reason, written to the audit log. */
export default function RemovalDialog({ listingId, collection, listingName, open, onClose }: {
  listingId: string; collection: string; listingName: string; open: boolean; onClose: () => void;
}) {
  const [reason, setReason] = useState("");
  const { busy, run } = useAdminAction();
  const length = reason.trim().length;
  const valid = length >= REASON_MIN && length <= REASON_MAX;
  const close = () => { setReason(""); onClose(); };
  const remove = async () => {
    if (await run(() => removeOffer(listingId, collection, reason.trim()), "Offre retirée de la collection")) close();
  };

  return (
    <Fenetre ouverte={open} icone={<MinusCircle size={20} className="text-orange-700" />} titre="Retirer cette offre de sa collection ?"
      texte={<>« {listingName} » ne sera plus proposée dans cette collection. L&apos;annonce reste publiée et les réponses de l&apos;hôte ne changent pas.</>}
      onFermer={close} envoi={busy}>
      <div>
        <label htmlFor="evasion-reason" className="block text-sm font-semibold text-dark mb-1.5">Motif du retrait <span className="text-orange-700">*</span></label>
        <textarea id="evasion-reason" value={reason} onChange={(e) => setReason(e.target.value.slice(0, REASON_MAX))} rows={4} required
          className="w-full px-3 py-2.5 bg-surface border border-gray-200 rounded-xl text-base sm:text-sm text-dark focus:outline-hidden focus:border-primary" />
        <div className="flex justify-between gap-2 mt-1 text-xs">
          <span className="text-muted">Le motif est enregistré dans le journal d&apos;activité et lu par l&apos;hôte.</span>
          <span className={cn("font-semibold", valid ? "text-brand" : "text-muted")}>{length} / {REASON_MAX}</span>
        </div>
        <div className="flex flex-wrap gap-2 mt-3">
          {QUICK_REASONS.map((r) => (
            <button key={r} type="button" onClick={() => setReason(r)}
              className="px-3 py-1.5 rounded-full border border-gray-200 text-xs font-semibold text-dark hover:bg-light-muted">{r}</button>
          ))}
        </div>
      </div>
      <BoutonsFenetre onAnnuler={close} libelle="Retirer de la collection" onValider={remove} envoi={busy} desactive={!valid} danger />
    </Fenetre>
  );
}

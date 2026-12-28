"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import Panneau, { Champ, Saisie } from "@/components/backoffice/Panneau";
import { apiErrorMessage } from "@/lib/api";
import { formatPrice } from "@/lib/utils";
import type { VersementPartenaire } from "../api";
import { readManualPayout, recordManualPayout, type ManualPayoutPreview, type ManualPayoutRecord } from "../manualPayoutApi";

const KEY = (type: string, id: string) => ["admin", "paiements", "versements", "manual", type, id] as const;
const SELECT = "w-full px-3 py-2.5 bg-surface border border-gray-200 rounded-xl text-base sm:text-sm text-dark";

/** A payout made by hand (ADR-086): shows what to pay and where, then records it with its reference. */
export default function ManualPayoutPanel({ payout, onClose }: { payout: VersementPartenaire; onClose: () => void }) {
  const client = useQueryClient();
  const [reference, setReference] = useState("");
  const [chosen, setChosen] = useState<string | null>(null);
  // Always read again: the amount may have changed since the last opening
  const { data, error, isFetching } = useQuery({
    queryKey: KEY(payout.type, payout.id), queryFn: () => readManualPayout(payout.type, payout.id), staleTime: 0, gcTime: 0, retry: false,
  });
  const record = useMutation({
    mutationFn: (body: ManualPayoutRecord) => recordManualPayout(payout.type, payout.id, body),
    onSuccess: ({ waiting, message }) => {
      if (waiting) toast.info(message);
      else toast.success(message);
      client.invalidateQueries({ queryKey: ["admin"] });
      onClose();
    },
    onError: (err) => {
      toast.error(apiErrorMessage(err, "Enregistrement refusé."));
      client.invalidateQueries({ queryKey: KEY(payout.type, payout.id) });
    },
  });

  const account = chosen ?? data?.default_account ?? "";
  const toValidate = data?.validation === "required";
  const canSubmit = !!data && !isFetching && !data.blocked && data.validation !== "waiting"
    && (toValidate || data.amount === 0 || (reference.trim().length >= 3 && (!data.money_accounts.length || !!account)));

  return (
    <Panneau ouvert titre="Versement fait à la main" onFermer={onClose} envoi={record.isPending}
      libelle={toValidate ? "Demander la validation" : "Enregistrer le versement"}
      onValider={canSubmit ? () => record.mutate({ amount: data.amount, reference: reference.trim(), money_account: account }) : undefined}>
      <p className="text-sm"><strong>{payout.beneficiaire || payout.objet}</strong> · {payout.categorie} · {payout.objet}</p>
      {error && <p role="alert" className="text-sm text-red-700">{apiErrorMessage(error, "Versement illisible.")}</p>}
      {data && <Instructions preview={data} />}
      {data && !data.blocked && !data.validation && data.amount > 0 && (
        <>
          <Champ label="Référence du versement" aide="Celle donnée par l'opérateur, la banque ou le prestataire.">
            <Saisie value={reference} onChange={(e) => setReference(e.target.value)} maxLength={50} />
          </Champ>
          {data.money_accounts.length > 0 && (
            <Champ label="Compte d'où l'argent est parti">
              <select className={SELECT} value={account} onChange={(e) => setChosen(e.target.value)}>
                <option value="" disabled>Choisir</option>
                {data.money_accounts.map((a) => <option key={a.code} value={a.code}>{a.label}</option>)}
              </select>
            </Champ>
          )}
        </>
      )}
    </Panneau>
  );
}

function Instructions({ preview }: { preview: ManualPayoutPreview }) {
  if (preview.blocked) return <p role="alert" className="text-sm bg-red-50 text-red-800 rounded-xl px-4 py-3">Ne pas payer : {preview.blocked}</p>;
  if (preview.validation) {
    return (
      <p className="text-sm bg-amber-50 text-amber-900 rounded-xl px-4 py-3">
        {preview.validation === "waiting" ? "En attente de la validation d'une deuxième personne (Finance → Validations)." : "Ce montant demande la validation d'une deuxième personne."} Ne payez rien avant.
      </p>
    );
  }
  if (preview.amount === 0) {
    return <p className="text-sm">Rien à payer : les {formatPrice(preview.withheld)} sont retenus pour récupérer un versement antérieur.</p>;
  }
  return (
    <div className="rounded-2xl border border-gray-100 p-4 text-sm space-y-1">
      <p className="text-muted">1. Payez exactement</p>
      <p className="font-heading font-bold text-2xl tabular-nums">{formatPrice(preview.amount)}</p>
      {preview.withheld > 0 && <p className="text-xs text-muted">{formatPrice(preview.withheld)} déjà retenus pour récupérer un versement antérieur.</p>}
      {preview.account && (
        <p>{preview.account.operator} · <strong className="tabular-nums select-all">{preview.account.number}</strong> ({preview.account.country}){preview.account.holder && ` · ${preview.account.holder}`}</p>
      )}
      <p className="text-muted pt-2">2. Puis notez la référence ci-dessous.</p>
    </div>
  );
}

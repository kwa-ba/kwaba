"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import Panneau, { Champ, Liste, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { urlJustificatif, useAssocies, useFournisseurs } from "@/features/finance";
import { messageErreurPdf, telechargerPdf } from "@/lib/documents";
import { formatPrice, isoDate } from "@/lib/utils";
import { recordTaxiRefund } from "../../api";
import type { GuaranteeClaim } from "./types";

const toOptions = (rows: { id: string; nom: string; actif: boolean }[]) =>
  [{ value: "", label: "Choisir" }, ...rows.filter((row) => row.actif).map((row) => ({ value: row.id, label: row.nom }))];

/** Records the taxi an associate paid back to the traveller: a D04 expense of the ledger, with its receipt. */
export default function TaxiRefundPanel({ claim, onClose, onSaved }: { claim: GuaranteeClaim; onClose: () => void; onSaved: () => void }) {
  const { taxi } = claim;
  const most = Math.min(taxi.cap, taxi.claimed ?? 0);
  const { data: suppliers = [] } = useFournisseurs();
  const { data: associates = [] } = useAssocies();
  const [form, setForm] = useState({ amount: String(most), paid_on: isoDate(), supplier: "", associate: "" });
  const set = (values: Partial<typeof form>) => setForm((before) => ({ ...before, ...values }));
  const save = useMutation({
    mutationFn: () => recordTaxiRefund(claim.id, { ...form, amount: Number(form.amount) }),
    onSuccess: (saved) => {
      toast.success(saved.taxi.expense_status === "en_attente" ? "Enregistré : une seconde personne doit valider" : "Taxi écrit au grand livre");
      onSaved();
    },
  });
  const errors = save.isError ? erreursApi(save.error) : {};
  const download = async (id: string, name: string) => {
    try {
      await telechargerPdf(urlJustificatif(id), name);
    } catch (error) {
      toast.error(await messageErreurPdf(error));
    }
  };
  return (
    <Panneau ouvert titre={`Taxi du retour ${claim.transfer.reference}`} onFermer={onClose} onValider={() => save.mutate()} envoi={save.isPending} libelle="Enregistrer">
      <p className="text-sm text-dark">Remboursez d&apos;abord {claim.traveller.name} ({claim.traveller.phone}), puis enregistrez la dépense ici.</p>
      <ul className="space-y-1">
        {taxi.receipts.map((receipt) => <li key={receipt.id}><button type="button" onClick={() => download(receipt.id, receipt.nom)} className="text-sm font-semibold text-brand hover:underline">Voir le reçu : {receipt.nom}</button></li>)}
      </ul>
      {errors.detail && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{errors.detail}</p>}
      <Champ label="Montant (FCFA)" erreur={errors.amount} aide={`Reçu de ${formatPrice(taxi.claimed ?? 0)}, plafond de ${formatPrice(taxi.cap)}`}>
        <Saisie type="number" min={1} max={most} required value={form.amount} onChange={(e) => set({ amount: e.target.value })} />
      </Champ>
      <Champ label="Remboursé le" erreur={errors.paid_on}><Saisie type="date" max={isoDate()} required value={form.paid_on} onChange={(e) => set({ paid_on: e.target.value })} /></Champ>
      <Champ label="Associé qui a payé" erreur={errors.associate}><Liste required value={form.associate} onChange={(e) => set({ associate: e.target.value })} options={toOptions(associates)} /></Champ>
      <Champ label="Fournisseur" erreur={errors.supplier} aide="Le taxi. À créer une fois dans Finance, Dépenses."><Liste required value={form.supplier} onChange={(e) => set({ supplier: e.target.value })} options={toOptions(suppliers)} /></Champ>
    </Panneau>
  );
}

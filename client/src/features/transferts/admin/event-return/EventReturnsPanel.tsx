"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Champ, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { openReturns } from "../../api";
import { clesTransferts, useAdminReturnOffer } from "../../hooks";
import type { AdminReturnOffer } from "./types";

/** The returns of an event: how many drivers confirmed, how many returns are sold. */
export default function EventReturnsPanel({ eventId, open }: { eventId: string; open: boolean }) {
  const { data: offer, isError, refetch } = useAdminReturnOffer(eventId);
  if (isError) return <p role="alert" className="rounded-2xl border border-gray-100 bg-surface p-8 text-center">Impossible de lire les retours. <button type="button" onClick={() => refetch()} className="font-bold text-brand">Réessayer</button></p>;
  if (!offer) return <div className="h-48 skeleton rounded-2xl" />;
  const figures = [["Retours en vente", offer.seats], ["Réservés", offer.booked], ["Places restantes", offer.places_left]] as const;
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_340px]">
      <section aria-labelledby="returns" className="space-y-5 rounded-2xl border border-gray-100 bg-surface p-5">
        <div>
          <h2 id="returns" className="font-heading text-lg font-bold text-dark">Retour garanti après l&apos;événement</h2>
          <p className="mt-1 text-sm text-muted">On vend un retour par chauffeur confirmé, moins un chauffeur gardé en réserve.</p>
        </div>
        <dl className="grid grid-cols-3 gap-3">
          {figures.map(([label, value]) => (
            <div key={label} className="rounded-xl bg-light-muted p-3"><dt className="text-xs text-muted">{label}</dt><dd className="font-heading text-2xl font-bold tabular-nums text-dark">{value}</dd></div>
          ))}
        </dl>
        {offer.booked > 0 && <Link href="/backoffice/transferts" className="inline-block text-sm font-semibold text-brand hover:underline">Attribuer les chauffeurs dans Transferts</Link>}
      </section>
      {open ? <DriversForm key={offer.confirmed_drivers} eventId={eventId} offer={offer} />
        : <p className="rounded-2xl border border-gray-100 bg-surface p-5 text-sm text-dark">Cet événement n&apos;est pas en vente : ses retours ne peuvent pas être ouverts.</p>}
    </div>
  );
}

function DriversForm({ eventId, offer }: { eventId: string; offer: AdminReturnOffer }) {
  const queryClient = useQueryClient();
  const [drivers, setDrivers] = useState(String(offer.confirmed_drivers));
  const save = useMutation({
    mutationFn: () => openReturns(eventId, Number(drivers)),
    onSuccess: (saved) => {
      queryClient.setQueryData(clesTransferts.adminEventReturn(eventId), saved);
      toast.success(saved.seats ? `${saved.seats} retour(s) en vente` : "Aucun retour en vente");
    },
  });
  const errors = save.isError ? erreursApi(save.error) : {};
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); save.mutate(); }} className="space-y-4 rounded-2xl border border-gray-100 bg-surface p-5">
      <Champ label="Chauffeurs confirmés" erreur={errors.confirmed_drivers ?? errors.detail} aide="Seulement ceux qui ont dit oui pour cette nuit. 0 arrête la vente.">
        <Saisie type="number" min={0} max={500} required value={drivers} onChange={(e) => setDrivers(e.target.value)} />
      </Champ>
      <button type="submit" disabled={save.isPending} className="w-full rounded-xl bg-primary px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60">{save.isPending ? "Enregistrement…" : "Enregistrer"}</button>
    </form>
  );
}

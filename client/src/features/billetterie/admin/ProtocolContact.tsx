"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Champ, erreursApi, LIBELLE_ADMIN, Saisie } from "@/components/backoffice/Panneau";
import PhoneInput from "@/components/ui/PhoneInput";
import { saveProtocol } from "./api";
import type { Entrance } from "./types";

/** Person the reception calls when a guest of honour comes through the ordinary entrance. */
export default function ProtocolContact({ eventId, name, phone, onSaved }: { eventId: string; name: string; phone: string; onSaved: (entrance: Entrance) => void }) {
  const [form, setForm] = useState<{ name: string; phone: string } | null>(null);
  const save = useMutation({
    mutationFn: (values: { name: string; phone: string }) => saveProtocol(eventId, { protocol_name: values.name, protocol_phone: values.phone }),
    onSuccess: (next) => { onSaved(next); setForm(null); toast.success("Protocole enregistré"); },
  });
  const errors = save.isError ? erreursApi(save.error) : {};
  return (
    <div className="border-t border-gray-100 pt-4 space-y-3">
      <h3 className="font-heading font-bold text-dark">Protocole</h3>
      <p className="text-xs text-muted">Il reçoit les invités d&apos;honneur. L&apos;accueil ne voit pas leurs noms : il voit seulement qu&apos;il faut l&apos;appeler.</p>
      {form ? (
        <form method="post" onSubmit={(e) => { e.preventDefault(); save.mutate(form); }} className="space-y-3">
          <Champ label="Nom" erreur={errors.protocol_name}><Saisie autoFocus maxLength={80} autoComplete="off" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Champ>
          <PhoneInput label="Téléphone" labelClassName={LIBELLE_ADMIN} taille="compact" autoComplete="off" value={form.phone} onChange={(next) => setForm({ ...form, phone: next })} error={errors.protocol_phone} />
          {errors.detail && <p role="alert" className="text-sm text-red-600">{errors.detail}</p>}
          <div className="flex gap-2">
            <button type="submit" disabled={save.isPending} className="px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-60">Enregistrer</button>
            <button type="button" onClick={() => setForm(null)} className="px-4 py-2.5 text-sm font-semibold text-dark">Annuler</button>
          </div>
        </form>
      ) : (
        <p className="flex items-center justify-between gap-3 text-sm text-dark"><span>{name || phone ? <>{name}{phone && <span className="block text-muted">{phone}</span>}</> : "Personne pour l'instant"}</span>
          <button type="button" onClick={() => setForm({ name, phone })} className="min-h-[40px] font-bold text-brand hover:underline">{name || phone ? "Changer" : "Choisir"}</button></p>
      )}
    </div>
  );
}

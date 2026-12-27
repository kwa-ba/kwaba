"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { RefreshCw, Trash2 } from "lucide-react";
import Panneau, { Champ, erreursApi, Interrupteur, LIBELLE_ADMIN, Liste, Saisie } from "@/components/backoffice/Panneau";
import PhoneInput from "@/components/ui/PhoneInput";
import type { AdminMoment } from "../types";
import { groupOptions } from "./Groups";
import { addHousehold, changeHousehold } from "./api";
import type { GuestGroup, GuestList, Household, HouseholdForm } from "./types";

export const PLACES_MAX = 20;
const checkbox = "flex items-center gap-3 rounded-xl border border-gray-200 px-3 py-2.5 text-sm text-dark cursor-pointer";

/** `household`: the one to change, or null for a new one. */
export default function HouseholdPanel({ eventId, moments, groups, group, household, onRemove, onRenew, onClose, onSaved }: {
  eventId: string; moments: AdminMoment[]; groups: GuestGroup[]; /** The one shown when a new household is added. */ group: string | null; household: Household | null; onRemove: (household: Household) => void; onRenew?: (household: Household) => void; onClose: () => void; onSaved: (list: GuestList) => void;
}) {
  const [form, setForm] = useState<HouseholdForm>(() => household ?? {
    name: "", places: 2, moments: moments.map((m) => m.id), phone: "", no_smartphone: false, helper_name: "", helper_phone: "", note: "", honour: false, title: "", group,
  });
  const [helped, setHelped] = useState(form.helper_name !== "");
  const [sameName, setSameName] = useState(false);
  const set = (values: Partial<HouseholdForm>) => setForm((before) => ({ ...before, ...values }));
  const save = useMutation({
    mutationFn: () => {
      const { name, places, moments: invited, phone, no_smartphone, note, honour, title, group: chosen } = form;
      const values: HouseholdForm = { name, places, moments: invited, phone, no_smartphone, note, group: chosen, honour, title: honour ? title : "", helper_name: helped ? form.helper_name : "", helper_phone: helped ? form.helper_phone : "" };
      return household ? changeHousehold(eventId, household.id, values) : addHousehold(eventId, { ...values, same_name: sameName });
    },
    onSuccess: onSaved,
  });
  const errors = save.isError ? erreursApi(save.error) : {};
  return (
    <Panneau ouvert titre={household ? "Modifier le foyer" : "Ajouter un foyer"} onFermer={onClose} onValider={() => save.mutate()} envoi={save.isPending}>
      <Champ label="Nom" aide="Celui qui sera lu à l'entrée, par exemple Famille Mensah" erreur={errors.name}>
        <Saisie required autoFocus minLength={2} maxLength={80} autoComplete="off" value={form.name} onChange={(e) => set({ name: e.target.value })} />
      </Champ>
      {errors.same_name && (
        <div role="alert" className="rounded-xl bg-amber-50 text-amber-900 p-3 text-sm space-y-2">
          <p>{errors.same_name}</p>
          <label className="flex items-center gap-2 font-semibold"><input type="checkbox" className="accent-primary w-5 h-5" checked={sameName} onChange={(e) => setSameName(e.target.checked)} />Ce sont deux foyers différents</label>
        </div>
      )}
      <Champ label={form.honour ? "Places, délégation comprise" : "Places, enfants compris"} aide={form.honour ? "Avec le chauffeur, la sécurité et les proches qui entrent" : undefined} erreur={errors.places}>
        <Saisie type="number" inputMode="numeric" required min={1} max={PLACES_MAX} value={form.places || ""} onChange={(e) => set({ places: Number(e.target.value) })} />
      </Champ>
      {groups.length > 0 && (
        <Champ label="Groupe" aide="Ses places sont prises sur celles de ce groupe" erreur={errors.group}>
          <Liste required={!household || household.group !== null} value={form.group ?? ""} onChange={(e) => set({ group: e.target.value || null })} options={groupOptions(groups, "Choisir un groupe")} />
        </Champ>
      )}
      {moments.length > 1 && (
        <fieldset>
          <legend className={LIBELLE_ADMIN}>Invité à</legend>
          <div className="space-y-2">
            {moments.map((m) => (
              <label key={m.id} className={checkbox}>
                <input type="checkbox" className="accent-primary w-5 h-5" checked={form.moments.includes(m.id)}
                  onChange={(e) => set({ moments: e.target.checked ? [...form.moments, m.id] : form.moments.filter((id) => id !== m.id) })} />{m.name}
              </label>
            ))}
          </div>
          <p className="text-xs text-gray-500 mt-1">Le foyer ne voit que ce à quoi il est invité.</p>
        </fieldset>
      )}
      {errors.moments && <p role="alert" className="text-xs text-red-600">{errors.moments}</p>}
      <PhoneInput label="Téléphone" labelClassName={LIBELLE_ADMIN} taille="compact" autoComplete="off" value={form.phone} onChange={(phone) => set({ phone })} error={errors.phone} />
      <Interrupteur label="N'a pas de smartphone" checked={form.no_smartphone} onChange={(no_smartphone) => set({ no_smartphone })} />
      <Interrupteur label="Une personne de confiance s'en occupe" checked={helped} onChange={setHelped} />
      {helped && (
        <div className="space-y-4 border-l-2 border-gray-200 pl-4">
          <Champ label="Son nom" aide="Elle reçoit la carte et répond à sa place" erreur={errors.helper_name}><Saisie required maxLength={80} autoComplete="off" value={form.helper_name} onChange={(e) => set({ helper_name: e.target.value })} /></Champ>
          <PhoneInput label="Son téléphone" labelClassName={LIBELLE_ADMIN} taille="compact" autoComplete="off" value={form.helper_phone} onChange={(helper_phone) => set({ helper_phone })} error={errors.helper_phone} />
        </div>
      )}
      <Interrupteur label="Invité d'honneur" checked={form.honour} onChange={(honour) => set({ honour })} />
      {form.honour && (
        <div className="space-y-3 border-l-2 border-gray-200 pl-4">
          <Champ label="Titre" aide="Par exemple Ministre, Chef traditionnel" erreur={errors.title}><Saisie maxLength={60} value={form.title} onChange={(e) => set({ title: e.target.value })} /></Champ>
          <p className="text-sm text-dark">Ni QR code, ni réponse : ses places sont gardées et le protocole le reçoit. L&apos;accueil ne voit jamais son nom.</p>
        </div>
      )}
      <Champ label="Note" aide="Pour l'équipe seulement, par exemple « à asseoir sans escaliers »" erreur={errors.note}><Saisie maxLength={200} value={form.note} onChange={(e) => set({ note: e.target.value })} /></Champ>
      {household && onRenew && <button type="button" onClick={() => onRenew(household)} className="flex items-center gap-2 text-sm font-semibold text-brand hover:underline"><RefreshCw size={16} aria-hidden /> Refaire le lien (perdu, ou tombé dans d&apos;autres mains)</button>}
      {household && <button type="button" onClick={() => onRemove(household)} className="inline-flex items-center gap-2 text-sm font-semibold text-red-700 hover:underline"><Trash2 size={16} aria-hidden /> Retirer ce foyer de la liste</button>}
      {errors.detail && <p role="alert" className="text-sm text-red-600">{errors.detail}</p>}
    </Panneau>
  );
}

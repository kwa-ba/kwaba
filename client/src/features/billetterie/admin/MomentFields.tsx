"use client";

import { Plus, Trash2 } from "lucide-react";
import { Champ, Interrupteur, Saisie, Zone } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { type CategoryForm, emptyCategory, type MomentForm, placesOnSale } from "./form";

const remove = "inline-flex items-center gap-1.5 text-sm font-semibold text-red-600 hover:underline";
export const addButton = "inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-gray-50";

export default function MomentFields({ moment, number, sells, onChange, onRemove }: {
  moment: MomentForm; number: number; sells: boolean; onChange: (moment: MomentForm) => void; onRemove?: () => void;
}) {
  const set = (values: Partial<MomentForm>) => onChange({ ...moment, ...values });
  const setCategory = (key: string, values: Partial<CategoryForm>) =>
    set({ categories: moment.categories.map((c) => (c.key === key ? { ...c, ...values } : c)) });
  const { onSale, available } = placesOnSale(moment);
  return (
    <fieldset className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4">
      <legend className="sr-only">Moment {number}</legend>
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-heading font-bold text-dark">Moment {number}</h2>
        {onRemove && <button type="button" onClick={onRemove} className={remove}><Trash2 size={15} aria-hidden /> Retirer ce moment</button>}
      </div>
      <div className="grid sm:grid-cols-2 gap-3">
        <Champ label="Nom" aide="Soirée, cérémonie, premier jour…"><Saisie required maxLength={60} value={moment.name} onChange={(e) => set({ name: e.target.value })} /></Champ>
        <Champ label="Lieu"><Saisie required maxLength={200} value={moment.place} onChange={(e) => set({ place: e.target.value })} /></Champ>
        <Champ label="Début" aide="Heure de Lomé"><Saisie type="datetime-local" required value={moment.starts_at} onChange={(e) => set({ starts_at: e.target.value })} /></Champ>
        <Champ label="Fin" aide="Heure de Lomé"><Saisie type="datetime-local" required min={moment.starts_at || undefined} value={moment.ends_at} onChange={(e) => set({ ends_at: e.target.value })} /></Champ>
        <Champ label="Capacité" aide="Nombre de personnes que le lieu peut accueillir"><Saisie type="number" required min={1} inputMode="numeric" value={moment.capacity} onChange={(e) => set({ capacity: e.target.value })} /></Champ>
        <Champ label="Réserve" aide="Places jamais vendues, pour les imprévus à l'entrée"><Saisie type="number" required min={0} inputMode="numeric" value={moment.reserve} onChange={(e) => set({ reserve: e.target.value })} /></Champ>
      </div>
      <Interrupteur label="Contrôler les entrées" checked={moment.entry_control} onChange={(entry_control) => set({ entry_control })} />

      {sells && (
        <div className="space-y-3 border-t border-gray-100 pt-4">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3 className="font-heading font-bold text-dark text-sm">Catégories de billets</h3>
            <p role="status" className={cn("text-xs", onSale > available ? "font-bold text-red-700" : "text-muted")}>
              {onSale} places en vente sur {available}{onSale > available && " : c'est trop"}
            </p>
          </div>
          {moment.categories.map((c, index) => (
            <fieldset key={c.key} className="rounded-xl border border-gray-200 p-4 space-y-3">
              <legend className="sr-only">Catégorie {index + 1}</legend>
              <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
                <Champ label="Nom" className="col-span-2 lg:col-span-1"><Saisie required maxLength={24} placeholder="Standard" value={c.name} onChange={(e) => setCategory(c.key, { name: e.target.value })} /></Champ>
                <Champ label="Prix (F)" aide="0 : gratuit"><Saisie type="number" required min={0} inputMode="numeric" value={c.price} onChange={(e) => setCategory(c.key, { price: e.target.value })} /></Champ>
                <Champ label="Billets"><Saisie type="number" required min={1} inputMode="numeric" value={c.quantity} onChange={(e) => setCategory(c.key, { quantity: e.target.value })} /></Champ>
                <Champ label="Personnes" aide="Par billet"><Saisie type="number" required min={1} max={50} inputMode="numeric" value={c.places} onChange={(e) => setCategory(c.key, { places: e.target.value })} /></Champ>
                <Champ label="Maximum" aide="Par achat"><Saisie type="number" required min={1} max={20} inputMode="numeric" value={c.max_per_order} onChange={(e) => setCategory(c.key, { max_per_order: e.target.value })} /></Champ>
              </div>
              <Champ label="Avantages" aide="Un par ligne, 6 au maximum"><Zone rows={3} value={c.perks} onChange={(e) => setCategory(c.key, { perks: e.target.value })} /></Champ>
              <button type="button" onClick={() => set({ categories: moment.categories.filter((x) => x.key !== c.key) })} className={remove}><Trash2 size={15} aria-hidden /> Retirer cette catégorie</button>
            </fieldset>
          ))}
          <button type="button" onClick={() => set({ categories: [...moment.categories, emptyCategory()] })} className={addButton}><Plus size={16} aria-hidden /> Ajouter une catégorie</button>
        </div>
      )}
    </fieldset>
  );
}

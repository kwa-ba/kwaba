"use client";

import { useState } from "react";
import { toast } from "sonner";
import { MapPin, Plus, TriangleAlert, X } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { villeConnue } from "@/lib/quartiers";
import { saveCities } from "../api";
import { citySuggestions } from "../citySuggestions";
import { useAgendaMutation, useListingCities } from "../hooks";

const inputClass = "rounded-xl border border-gray-200 px-3 py-2 text-sm bg-surface";

/** The cities the agent covers, saved as soon as one is added or removed. A slot is offered only to listings whose city
 * has the same name: the buttons give the known cities and those typed by hosts, where listings wait first. */
export default function CoveredCities({ cities }: { cities: string[] }) {
  const [input, setInput] = useState("");
  const { data: listingCities = [] } = useListingCities();
  const save = useAgendaMutation((next: string[]) => saveCities(next));
  const suggestions = citySuggestions(input, cities, listingCities);
  const typed = input.trim();
  const unknown = typed !== "" && suggestions.length === 0;

  const apply = (next: string[], message: string) => save.mutate(next, {
    onSuccess: () => toast.success(message),
    onError: (err) => toast.error(apiErrorMessage(err, "Enregistrement impossible.")),
  });
  const add = (city: string) => {
    const name = villeConnue(city) ?? city.trim();
    if (!name || cities.some((c) => c.toLowerCase() === name.toLowerCase())) return;
    apply([...cities, name], `${name} ajoutée à vos villes.`);
    setInput("");
  };
  const remove = (city: string) => apply(cities.filter((c) => c !== city), `${city} retirée de vos villes.`);

  return (
    <section className="rounded-3xl bg-surface shadow-xs p-5 sm:p-6 mt-4" aria-labelledby="villes-couvertes">
      <h2 id="villes-couvertes" className="font-heading font-bold text-lg text-dark">Villes couvertes</h2>
      <p className="text-xs text-gray-500 mt-1">Enregistrées dès que vous en ajoutez ou en retirez une.</p>
      <div className="flex flex-wrap gap-2 mt-3">
        {cities.length === 0 && <p className="text-sm text-gray-500">Aucune ville : aucun hôte ne peut réserver avec vous.</p>}
        {cities.map((c) => (
          <span key={c} className="inline-flex items-center gap-1 rounded-full bg-primary/10 text-brand font-semibold text-sm pl-3 pr-1 py-1">
            {c}
            <button type="button" onClick={() => remove(c)} disabled={save.isPending} aria-label={`Retirer ${c}`}
              className="w-6 h-6 rounded-full flex items-center justify-center hover:bg-primary/10"><X size={14} /></button>
          </span>
        ))}
      </div>

      <form className="flex gap-1 mt-4" onSubmit={(e) => { e.preventDefault(); add(input); }}>
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Chercher ou ajouter une ville" aria-label="Ville"
          className={`${inputClass} flex-1 min-w-0`} />
        <button type="submit" disabled={!typed || save.isPending} aria-label="Ajouter la ville"
          className="w-10 rounded-xl bg-gray-100 flex items-center justify-center text-dark disabled:opacity-50"><Plus size={16} /></button>
      </form>
      {unknown && (
        <p className="mt-2 flex items-start gap-1.5 text-xs text-amber-800">
          <TriangleAlert size={14} className="shrink-0 mt-0.5" aria-hidden />
          Aucune annonce ni ville connue à ce nom : seules les annonces dont la ville est écrite exactement ainsi vous seront proposées.
        </p>
      )}
      {suggestions.length > 0 && (
        <div className="flex flex-wrap gap-2 mt-3" aria-label="Villes proposées">
          {suggestions.map((s) => (
            <button key={s.name} type="button" onClick={() => add(s.name)} disabled={save.isPending}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-sm border border-gray-200 bg-surface text-dark hover:border-primary/40">
              {s.fromDistrict && <MapPin size={13} className="text-gray-500" aria-hidden />}
              {s.name}
              {s.waiting ? <span className="text-xs font-bold text-amber-800">· {s.waiting} à visiter</span> : null}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

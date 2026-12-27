"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { useQuery } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { Liste } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { eventDates } from "../../display";
import { readCodes, readGuests } from "../guests/api";
import { heldBy } from "../tables/seating";
import type { AdminEvent } from "../types";
import { Cards, EntryList, HonourSheet, type SheetData, TableSheet } from "./sheets";

const SHEETS = [
  { value: "entry", label: "Liste de l'entrée", help: "Tous les invités par ordre alphabétique, à garder à l'entrée si un téléphone ou le réseau s'arrête." },
  { value: "tables", label: "Plan de table", help: "Qui est assis où, table par table." },
  { value: "honour", label: "Invités d'honneur", help: "Pour le protocole seulement. Ne la laissez pas à l'accueil." },
  { value: "cards", label: "Cartes papier", help: "Quatre cartes par page avec leur QR code, pour ceux qui n'ont pas de smartphone." },
] as const;
type Kind = (typeof SHEETS)[number]["value"];

export default function PrintsAdmin({ event }: { event: AdminEvent }) {
  const guests = useQuery({ queryKey: ["admin", "billetterie", "guests", event.id], queryFn: () => readGuests(event.id) });
  const codes = useQuery({ queryKey: ["admin", "billetterie", "prints", event.id], queryFn: () => readCodes(event.id), staleTime: 0, gcTime: 0 });
  const [kind, setKind] = useState<Kind>("entry");
  const [momentId, setMomentId] = useState("");
  const [everyone, setEveryone] = useState(false);
  // The sheet is a child of the body: only it is left on the paper (globals.css)
  const [body, setBody] = useState<HTMLElement | null>(null);
  useEffect(() => setBody(document.body), []);

  if ((guests.isError && !guests.data) || (codes.isError && !codes.data)) return <p role="alert" className="bg-surface rounded-2xl border border-gray-100 p-8 text-center">Impossible de charger les listes. <button type="button" onClick={() => { guests.refetch(); codes.refetch(); }} className="font-bold text-brand hover:underline">Réessayer</button></p>;
  if (!guests.data || !codes.data) return <div className="h-64 skeleton rounded-2xl" />;

  const list = guests.data;
  const checked = event.moments.filter((m) => m.entry_control);
  const seated = event.moments.find((m) => m.id === list.seated_moment);
  const moment = kind === "tables" ? seated : checked.find((m) => m.id === momentId) ?? seated ?? checked[0];
  if (!moment) return <p className="bg-surface rounded-2xl border border-gray-100 p-8 text-center text-dark">Aucun moment de cet événement n&apos;a de contrôle à l&apos;entrée.</p>;
  const data: SheetData = { event, moment, list, codes: codes.data, showTable: moment.id === seated?.id };
  const coming = list.households.filter((h) => heldBy(h, moment.id) > 0);
  const withCode = coming.filter((h) => !h.honour && codes.data.some((c) => c.household === h.id && c.moment === moment.id));
  const cards = everyone ? withCode : withCode.filter((h) => h.no_smartphone);
  const empty = { entry: coming.every((h) => h.honour), tables: !list.tables.length, honour: !coming.some((h) => h.honour), cards: !cards.length }[kind];
  const sheet = kind === "entry" ? <EntryList {...data} /> : kind === "tables" ? <TableSheet {...data} /> : kind === "honour" ? <HonourSheet {...data} /> : <Cards {...data} households={cards} />;
  return (
    <div className="space-y-5">
      <fieldset>
        <legend className="sr-only">Feuille à imprimer</legend>
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
          {SHEETS.map((s) => (
            <label key={s.value} className={cn("rounded-2xl border bg-surface p-4 cursor-pointer has-focus-visible:ring-2 has-focus-visible:ring-primary", kind === s.value ? "border-primary ring-1 ring-primary" : "border-gray-200")}>
              <input type="radio" name="feuille" className="sr-only" checked={kind === s.value} onChange={() => setKind(s.value)} />
              <span className="block font-bold text-dark">{s.label}</span><span className="block text-sm text-muted mt-1">{s.help}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="flex flex-wrap items-center gap-4">
        {checked.length > 1 && kind !== "tables" && <Liste aria-label="Moment" className="w-auto!" value={moment.id} onChange={(e) => setMomentId(e.target.value)} options={checked.map((m) => ({ value: m.id, label: m.name }))} />}
        {kind === "cards" && <label className="flex items-center gap-2.5 text-sm text-dark min-h-[44px]"><input type="checkbox" className="accent-primary w-5 h-5" checked={everyone} onChange={(e) => setEveryone(e.target.checked)} />Imprimer aussi pour ceux qui ont un smartphone</label>}
        <button type="button" disabled={empty} onClick={() => window.print()} className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-60 sm:ml-auto"><Printer size={16} aria-hidden /> Imprimer</button>
      </div>
      {kind === "entry" && <p className="rounded-2xl bg-amber-50 text-amber-900 p-4 text-sm">Imprimez-la le jour même : elle ne suit pas les changements faits ensuite. Elle contient des noms : reprenez-la à la fin.</p>}
      {empty ? <p role="status" className="bg-surface rounded-2xl border border-gray-100 p-8 text-center text-dark">{{ entry: "Aucun invité attendu pour l'instant.", tables: "Créez d'abord les tables.", honour: "Aucun invité d'honneur à ce moment.", cards: "Aucune carte à imprimer : un QR code existe seulement après la réponse du foyer." }[kind]}</p> : (
        <>
          <div aria-label="Aperçu" role="region" className="rounded-2xl border border-gray-200 bg-white text-black p-6 sm:p-10 overflow-x-auto max-h-[900px]">{sheet}</div>
          {body && createPortal(<div aria-hidden className="impression hidden print:block bg-white text-black">{sheet}</div>, body)}
        </>
      )}
      <p className="text-sm text-muted">{moment.name}, {eventDates(moment.starts_at, "fr").long}.</p>
    </div>
  );
}

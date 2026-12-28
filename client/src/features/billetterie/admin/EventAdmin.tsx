"use client";

import { Fragment, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CalendarClock, ExternalLink, Plus } from "lucide-react";
import { toast } from "sonner";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import { Champ, Liste, Saisie, Zone } from "@/components/backoffice/Panneau";
import { EventReturnsPanel } from "@/features/transferts";
import { cancelEvent, createEvent, publishEvent, readEvent, sendPoster, updateEvent } from "./api";
import BuyersAdmin from "./buyers/BuyersAdmin";
import EntrancePanel from "./EntrancePanel";
import EventSummary from "./EventSummary";
import EventTabs from "./EventTabs";
import { emptyEvent, emptyMoment, errorLines, type EventForm, fromEvent, toPayload } from "./form";
import { StatusPill } from "./labels";
import GuestsAdmin from "./guests/GuestsAdmin";
import HostLinkPanel from "./HostLinkPanel";
import MomentFields, { addButton } from "./MomentFields";
import MovePanel from "./MovePanel";
import PartnersField from "./PartnersField";
import PosterField, { NewPosterField } from "./PosterField";
import CardEditor from "./style/CardEditor";
import PrintsAdmin from "./prints/PrintsAdmin";
import StyleEditor from "./style/StyleEditor";
import TablesAdmin from "./tables/TablesAdmin";
import WarningsPanel from "./WarningsPanel";
import type { AdminEvent, EventKind } from "./types";

const LIST = "/backoffice/billetterie";
const WARNINGS_MS = 60_000;
const KINDS = [{ value: "public", label: "Public, avec des billets" }, { value: "private", label: "Privé, sur invitation" }];

function BackLink() {
  return <Link href={LIST} className="inline-flex items-center gap-2 text-sm font-semibold text-dark hover:text-brand"><ArrowLeft size={16} aria-hidden /> Tous les événements</Link>;
}

/** `id`: an event, or null for a new one. */
export default function EventAdmin({ id, page = "event" }: { id: string | null; page?: "event" | "guests" | "tables" | "colours" | "prints" | "buyers" | "returns" }) {
  const queryClient = useQueryClient();
  const key = ["admin", "billetterie", "event", id];
  const { data: event, isError, refetch } = useQuery({
    queryKey: key, queryFn: () => readEvent(id!), enabled: !!id,
    // The number of people still to be told goes down
    refetchInterval: ({ state }) => ((state.data?.warnings?.buyers ?? 0) > 0 ? WARNINGS_MS : false),
  });
  const changed = (next: AdminEvent) => {
    queryClient.setQueryData(["admin", "billetterie", "event", next.id], next);
    queryClient.invalidateQueries({ queryKey: ["admin", "billetterie/events"] });
  };

  if (!id) return <div className="space-y-5"><BackLink /><EventEditor onChange={changed} /></div>;
  if (isError) return <div className="space-y-5"><BackLink /><p role="alert" className="bg-surface rounded-2xl border border-gray-100 p-8 text-center">Impossible de charger cet événement. <button type="button" onClick={() => refetch()} className="font-bold text-brand hover:underline">Réessayer</button></p></div>;
  if (!event) return <div className="h-64 skeleton rounded-2xl" />;
  return (
    <div className="space-y-5">
      <BackLink />
      <EventHeader event={event} onChange={changed} />
      <EventTabs event={event} />
      {page === "returns" ? <EventReturnsPanel eventId={event.id} open={event.status === "published"} /> : page === "buyers" ? <BuyersAdmin event={event} /> : page === "guests" ? <GuestsAdmin event={event} /> : page === "tables" ? <TablesAdmin event={event} /> : page === "prints" ? <PrintsAdmin event={event} /> : page === "colours" ? <Fragment key={event.id}>{event.kind === "private" && <CardEditor event={event} onChange={changed} />}<StyleEditor event={event} onChange={changed} /></Fragment> : event.status === "draft" ? <EventEditor key={event.id} event={event} onChange={changed} /> : (
        <div className="grid xl:grid-cols-[1fr_340px] gap-5 items-start">
          <div className="space-y-4"><WarningsPanel event={event} /><EventSummary event={event} /></div>
          <div className="space-y-5">
            {event.status === "published" && <EntrancePanel eventId={event.id} invited={event.kind === "private"} />}
            {event.kind === "private" && <HostLinkPanel event={event} onChange={changed} />}
            <PosterField event={event} onChange={changed} />
            {event.kind === "public" && <PartnersField event={event} onChange={changed} />}
          </div>
        </div>
      )}
    </div>
  );
}

function EventHeader({ event, onChange }: { event: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const [moving, setMoving] = useState(false);
  const run = (action: () => Promise<AdminEvent>, done: string) => async () => {
    try {
      onChange(await action());
      toast.success(done);
    } catch (error) {
      toast.error(errorLines(error).join(" "));
      throw error;
    }
  };
  const publish = () => setConfirmation({
    titre: "Publier cet événement ?", libelle: "Publier",
    message: `Ensuite, seuls la date, le lieu, l'affiche et les partenaires pourront changer.${event.kind === "public" ? " Il sera visible par tous." : ""} Enregistrez vos changements avant de publier.`,
    action: run(() => publishEvent(event.id), "Événement publié"),
  });
  const cancel = () => setConfirmation({
    titre: "Annuler cet événement ?", libelle: "Annuler l'événement", danger: true, motif: true,
    message: `C'est définitif. Les places gardées sont rendues, et les commandes payées passent « à rembourser ». ${event.kind === "public" ? "Les acheteurs reçoivent un e-mail dans les minutes qui suivent." : "Prévenez ensuite chaque foyer depuis l'onglet Invités."}`,
    option: { label: "Force majeure", help: "Les chauffeurs ne sont pas payés pour les trajets non effectués." },
    action: (motif, forceMajeure) => run(() => cancelEvent(event.id, motif, forceMajeure), "Événement annulé")(),
  });
  return (
    <div className="flex flex-wrap items-center gap-3">
      <h1 className="font-heading font-bold text-2xl text-dark">{event.title}</h1>
      <StatusPill status={event.status} />
      <div className="flex flex-wrap gap-2 sm:ml-auto">
        {event.status === "published" && event.kind === "public" && (
          <a href={`/evenements/${event.id}`} target="_blank" rel="noreferrer" className={addButton}><ExternalLink size={16} aria-hidden /> Voir la page</a>
        )}
        {event.status === "published" && <button type="button" onClick={() => setMoving(true)} className={addButton}><CalendarClock size={16} aria-hidden /> Changer la date ou le lieu</button>}
        {event.status !== "cancelled" && <button type="button" onClick={cancel} className="px-4 py-2.5 rounded-xl border border-red-200 text-sm font-semibold text-red-700 hover:bg-red-50">Annuler l&apos;événement</button>}
        {event.status === "draft" && <button type="button" onClick={publish} className="px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold">Publier</button>}
      </div>
      {moving && <MovePanel event={event} onClose={() => setMoving(false)} onSaved={(saved) => { onChange(saved); setMoving(false); }} />}
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}

function EventEditor({ event, onChange }: { event?: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const router = useRouter();
  const [form, setForm] = useState<EventForm>(() => (event ? fromEvent(event) : emptyEvent()));
  const [poster, setPoster] = useState<File | null>(null);
  const set = (values: Partial<EventForm>) => setForm((before) => ({ ...before, ...values }));
  const save = useMutation({
    mutationFn: async () => {
      if (event) return updateEvent(event.id, toPayload(form));
      const created = await createEvent(toPayload(form));
      if (!poster) return created;
      try {
        return await sendPoster(created.id, poster);
      } catch (error) {
        // The event exists: only its poster has to be chosen again, on its page
        toast.error(`Événement créé, mais sans l'affiche. ${errorLines(error)[0]}`);
        return created;
      }
    },
    onSuccess: (saved) => {
      onChange(saved);
      // With the ids given by the server: saving again changes the same moments
      setForm(fromEvent(saved));
      toast.success("Événement enregistré");
      if (!event) router.replace(`${LIST}/${saved.id}`);
    },
  });
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); save.mutate(); }} className="space-y-4">
      {!event && <h1 className="font-heading font-bold text-2xl text-dark">Nouvel événement</h1>}
      <section aria-label="Présentation" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4">
        <div className="grid sm:grid-cols-[1fr_240px] gap-3">
          <Champ label="Titre"><Saisie required minLength={3} maxLength={120} value={form.title} onChange={(e) => set({ title: e.target.value })} /></Champ>
          <Champ label="Type"><Liste value={form.kind} onChange={(e) => set({ kind: e.target.value as EventKind })} options={KINDS} /></Champ>
        </div>
        <Champ label="Description"><Zone rows={4} maxLength={5000} value={form.description} onChange={(e) => set({ description: e.target.value })} /></Champ>
      </section>
      {event ? <PosterField event={event} onChange={onChange} /> : <NewPosterField image={poster} onChange={setPoster} />}
      {event?.kind === "public" && form.kind === "public" && <PartnersField event={event} onChange={onChange} />}
      {form.moments.map((moment, index) => (
        <MomentFields key={moment.key} moment={moment} number={index + 1} sells={form.kind === "public"}
          onChange={(next) => set({ moments: form.moments.map((m) => (m.key === moment.key ? next : m)) })}
          onRemove={form.moments.length > 1 ? () => set({ moments: form.moments.filter((m) => m.key !== moment.key) }) : undefined} />
      ))}
      {save.isError && <ul role="alert" className="rounded-2xl bg-red-50 text-red-700 p-4 text-sm space-y-1">{errorLines(save.error).map((line) => <li key={line}>{line}</li>)}</ul>}
      <div className="flex flex-wrap justify-between gap-3">
        <button type="button" onClick={() => set({ moments: [...form.moments, emptyMoment()] })} className={addButton}><Plus size={16} aria-hidden /> Ajouter un moment</button>
        <button type="submit" disabled={save.isPending} className="px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-60">{save.isPending ? "Enregistrement…" : "Enregistrer"}</button>
      </div>
    </form>
  );
}

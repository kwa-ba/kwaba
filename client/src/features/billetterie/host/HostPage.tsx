"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Clock, MessageCircle, Search, X } from "lucide-react";
import api, { estErreurApi } from "@/lib/api";
import { useReglagesSite } from "@/lib/site";
import { cn } from "@/lib/utils";
import { GroupBar } from "../admin/guests/Groups";
import { plainText, shortDay } from "../admin/guests/list";
import { eventDates } from "../display";
import { Problem, Screen, secondary } from "../entrance/ui";
import Front from "../invitation/Front";
import type { HostHousehold, HostMoment, HostView } from "./types";

const REFRESH_MS = 20_000;
const address = (link: string) => `/v1/billetterie/host/${encodeURIComponent(link)}/`;
const FILTERS = [["all", "Tous"], ["yes", "Viennent"], ["waiting", "Sans réponse"], ["no", "Ne viennent pas"]] as const;
type Filter = (typeof FILTERS)[number][0];
const answerOf = (h: HostHousehold): Exclude<Filter, "all"> => (h.coming === null ? (h.honour ? "yes" : "waiting") : h.coming.length ? "yes" : "no");
const plural = (n: number, word: string) => `${n} ${word}${n > 1 ? "s" : ""}`;

export default function HostPage({ link }: { link: string }) {
  const { data, isPending, isError, refetch } = useQuery({
    queryKey: ["hote", link], refetchInterval: REFRESH_MS,
    queryFn: async () => {
      try {
        return (await api.get<HostView>(address(link))).data;
      } catch (error) {
        if (estErreurApi(error) && error.response?.status === 404) return null;
        throw error;
      }
    },
  });
  if (isPending) return <Screen title="Mon événement"><p role="status">Chargement…</p></Screen>;
  if (isError && !data) return <Screen title="Mon événement"><Problem>Pas de réponse. Vérifiez le réseau.</Problem><button type="button" onClick={() => refetch()} className={secondary}>Réessayer</button></Screen>;
  if (!data) return <Screen title="Mon événement"><Problem>Ce lien n&apos;est plus valable. Demandez le nouveau à l&apos;équipe Kwa-Ba.</Problem></Screen>;
  return <Host link={link} view={data} />;
}

function Host({ link, view }: { link: string; view: HostView }) {
  const [momentId, setMomentId] = useState(() => (view.moments.find((m) => m.entered !== null) ?? view.moments[0])?.id);
  const [showCard, setShowCard] = useState(false);
  const moment = view.moments.find((m) => m.id === momentId) ?? view.moments[0];
  return (
    <div className="max-w-2xl mx-auto px-4 py-6 space-y-6">
      <header>
        <h1 className="font-heading font-bold text-2xl text-dark">{view.title}</h1>
        {moment && <p className="text-muted">{eventDates(moment.starts_at, "fr").long}, {moment.place}</p>}
      </header>
      {view.status === "cancelled" && <Problem>Cet événement est annulé.</Problem>}
      {view.status === "draft" && <p className="rounded-2xl bg-amber-50 text-amber-950 p-4">L&apos;équipe prépare encore votre événement. Aucune invitation n&apos;est partie.</p>}
      {view.to_warn > 0 && <p role="status" className="rounded-2xl bg-amber-50 text-amber-950 p-4"><strong>{plural(view.to_warn, "foyer")} {view.to_warn > 1 ? "ne connaissent" : "ne connaît"} pas encore {view.status === "cancelled" ? "l'annulation" : "le changement de date ou de lieu"}.</strong> L&apos;équipe Kwa-Ba s&apos;occupe de prévenir vos invités.</p>}
      <Requests link={link} view={view} />
      {view.moments.length > 1 && (
        <div role="group" aria-label="Moment" className="flex flex-wrap gap-2">
          {view.moments.map((m) => <Chip key={m.id} chosen={m.id === moment?.id} onClick={() => setMomentId(m.id)}>{m.name}</Chip>)}
        </div>
      )}
      {moment && <Counts moment={moment} />}
      {view.answers_until && view.status === "published" && <p className="text-dark">Réponses possibles jusqu&apos;au <strong>{shortDay(view.answers_until)}</strong>.</p>}
      {view.groups.length > 0 && <Quotas view={view} />}
      {moment && <Guests groups={view.groups} households={view.households.filter((h) => h.moments.includes(moment.id))} moment={moment} />}
      <section className="space-y-4">
        <button type="button" aria-expanded={showCard} onClick={() => setShowCard(!showCard)} className={secondary}>{showCard ? "Cacher la carte" : "Voir la carte de vos invités"}</button>
        {showCard && <div className="rounded-3xl border border-gray-200 overflow-hidden"><Front preview onAnswer={() => undefined} card={{
          state: "open", style: view.style, event: { title: view.title, card: view.card }, voices: view.voices, answers_until: view.answers_until ?? moment.starts_at, can_answer: true, news: [], phones: 0,
          household: { name: "Nom de l'invité", places: 4, helper: "", coming: null, people: 0, children: 0, call_asked: false },
          moments: view.moments.map((m) => ({ id: m.id, name: m.name, starts_at: m.starts_at, ends_at: m.ends_at, place: m.place, code: null, number: null, entered: 0 })),
        }} /></div>}
      </section>
      <Team title={view.title} />
    </div>
  );
}

function Requests({ link, view }: { link: string; view: HostView }) {
  const queryClient = useQueryClient();
  const decide = useMutation({
    mutationFn: async ({ id, accepted }: { id: string; accepted: boolean }) => (await api.patch<HostView>(`${address(link)}phones/${id}/`, { accepted })).data,
    onSuccess: (next) => queryClient.setQueryData(["hote", link], next),
    // Already decided by the team: the list says so
    onError: () => queryClient.invalidateQueries({ queryKey: ["hote", link] }),
  });
  if (!view.requests.length) return null;
  return (
    <section aria-labelledby="demandes" className="rounded-2xl border border-amber-300 bg-amber-50 text-amber-950 p-5 space-y-4">
      <h2 id="demandes" className="font-heading font-bold text-xl">Un autre téléphone demande l&apos;accès</h2>
      {view.requests.map((r) => (
        <div key={r.id} className="space-y-3 border-t border-amber-300 pt-4">
          <p className="text-lg"><strong>{r.person}</strong> demande la carte de <strong>{r.household}</strong>.</p>
          <p>Accepter n&apos;ajoute aucune place : toujours {plural(r.places, "place")} au total.</p>
          <div className="grid grid-cols-2 gap-3">
            <button type="button" disabled={decide.isPending} aria-label={`Refuser ${r.person}`} onClick={() => decide.mutate({ id: r.id, accepted: false })} className="min-h-[52px] rounded-2xl border border-amber-900/40 font-bold disabled:opacity-60">Refuser</button>
            <button type="button" disabled={decide.isPending} aria-label={`Accepter ${r.person}`} onClick={() => decide.mutate({ id: r.id, accepted: true })} className="min-h-[52px] rounded-2xl bg-primary text-white font-bold disabled:opacity-60">Accepter</button>
          </div>
        </div>
      ))}
      <p><strong>Un doute ?</strong> Appelez la famille avant d&apos;accepter : quelqu&apos;un peut écrire un autre nom que le sien.</p>
      {decide.isError && <Problem>La demande n&apos;a pas pu être enregistrée. Réessayez.</Problem>}
    </section>
  );
}

function Counts({ moment: m }: { moment: HostMoment }) {
  const cards = [
    ...(m.entered ? [{ label: "Déjà arrivés", value: m.entered, help: `sur ${m.confirmed}` }] : []),
    { label: "Viennent", value: m.confirmed, help: `dont ${plural(m.children, "enfant")}` },
    { label: "Sans réponse", value: m.waiting, help: plural(m.waiting_households, "foyer") },
    { label: "Ne viennent pas", value: m.freed, help: "places libérées" },
    ...(m.entered ? [] : [{ label: "Places données", value: m.given, help: `sur ${m.capacity}, ${m.reserve} en réserve` }]),
  ];
  return (
    <dl className="grid grid-cols-2 gap-3">
      {cards.map((c) => (
        <div key={c.label} className="bg-surface rounded-2xl border border-gray-200 p-4">
          <dt className="text-dark">{c.label}</dt>
          <dd className="font-heading font-bold text-3xl text-brand tabular-nums">{c.value}</dd>
          <dd className="text-sm text-muted">{c.help}</dd>
        </div>
      ))}
    </dl>
  );
}

function Quotas({ view }: { view: HostView }) {
  return (
    <section aria-labelledby="groupes" className="space-y-3">
      <h2 id="groupes" className="font-heading font-bold text-xl text-dark">Les places de chaque groupe</h2>
      <ul className="bg-surface rounded-2xl border border-gray-200 divide-y divide-gray-100">
        {view.groups.map((g) => <li key={g.id} className="p-4"><GroupBar group={g} /></li>)}
      </ul>
    </section>
  );
}

function Guests({ households, moment, groups }: { groups: HostView["groups"]; households: HostHousehold[]; moment: HostMoment }) {
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const shown = households.filter((h) => (filter === "all" || answerOf(h) === filter) && plainText(h.name).includes(plainText(search.trim())));
  return (
    <section aria-labelledby="invites" className="space-y-3">
      <h2 id="invites" className="font-heading font-bold text-xl text-dark">Vos invités</h2>
      <label className="relative block">
        <span className="sr-only">Chercher un nom</span>
        <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
        <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Chercher un nom" className="w-full min-h-[48px] rounded-full border border-gray-300 bg-surface pl-11 pr-4 text-base text-dark" />
      </label>
      <div role="group" aria-label="Filtrer" className="flex flex-wrap gap-2">{FILTERS.map(([value, label]) => <Chip key={value} chosen={filter === value} onClick={() => setFilter(value)}>{label}</Chip>)}</div>
      {shown.length === 0 ? <p role="status" className="bg-surface rounded-2xl border border-gray-200 p-6 text-center text-dark">{households.length ? "Aucun invité ne correspond." : "La liste est encore vide."}</p> : (
        <ul className="bg-surface rounded-2xl border border-gray-200 divide-y divide-gray-100">
          {shown.map((h) => <Guest key={h.id} household={h} group={groups.find((g) => g.id === h.group)?.name} here={h.coming?.includes(moment.id) ?? false} />)}
        </ul>
      )}
    </section>
  );
}

function Guest({ household: h, here, group }: { group?: string; household: HostHousehold; here: boolean }) {
  const answer = answerOf(h);
  const text = h.arrived ? `${plural(h.arrived, "arrivé")} sur ${h.coming === null ? h.places : h.people}`
    : answer === "waiting" ? "Pas encore répondu" : answer === "no" ? "Ne vient pas"
      : h.coming === null ? plural(h.places, "attendu") : here ? `${plural(h.people, "personne")}${h.children ? `, dont ${plural(h.children, "enfant")}` : ""}` : "Ne vient pas à ce moment";
  const good = answer === "yes" && (here || h.coming === null);
  const Icon = answer === "waiting" ? Clock : good ? Check : X;
  return (
    <li className="px-4 py-3 flex items-center gap-3">
      <Icon size={20} aria-hidden className={cn("shrink-0", answer === "waiting" ? "text-amber-700" : good ? "text-green-700" : "text-red-700")} />
      <span className="flex-1 min-w-0"><strong className="text-dark">{h.name}</strong>{h.honour && <span className="text-sm text-muted"> Invité d&apos;honneur</span>}<span className="block text-dark">{text}</span>{group && <span className="block text-sm text-muted">{group}</span>}</span>
      <span className="text-sm text-muted whitespace-nowrap">{plural(h.places, "place")}</span>
    </li>
  );
}

/** The list is changed by the team: every request goes to the same people. */
function Team({ title }: { title: string }) {
  const number = useReglagesSite().data?.contact_whatsapp?.replace(/\D/g, "");
  if (!number) return null;
  const write = (text: string) => `https://wa.me/${number}?text=${encodeURIComponent(text)}`;
  return (
    <section aria-labelledby="equipe" className="space-y-3 border-t border-gray-200 pt-6">
      <h2 id="equipe" className="font-heading font-bold text-xl text-dark">Un changement ?</h2>
      <p className="text-dark">Ajouter un invité, corriger un nom, donner une place : écrivez à l&apos;équipe, elle s&apos;en occupe.</p>
      <a href={write(`Bonjour, au sujet de « ${title} » : `)} target="_blank" rel="noreferrer" className={cn(secondary, "inline-flex items-center justify-center gap-2.5")}><MessageCircle size={20} aria-hidden /> Écrire à l&apos;équipe</a>
      <a href={write(`Bonjour, pouvez-vous m'appeler au sujet de « ${title} » ?`)} target="_blank" rel="noreferrer" className={cn(secondary, "inline-flex items-center justify-center")}>Demander à être appelé</a>
    </section>
  );
}

function Chip({ chosen, onClick, children }: { chosen: boolean; onClick: () => void; children: React.ReactNode }) {
  return <button type="button" aria-pressed={chosen} onClick={onClick} className={cn("px-4 min-h-[44px] rounded-full border font-semibold", chosen ? "bg-primary border-primary text-white" : "bg-surface border-gray-300 text-dark")}>{children}</button>;
}

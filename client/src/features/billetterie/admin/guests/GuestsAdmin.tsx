"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Phone, Plus, Search, Upload } from "lucide-react";
import { toast } from "sonner";
import { Pill } from "@/components/backoffice/AdminTable";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import { cn } from "@/lib/utils";
import { errorLines } from "../form";
import type { AdminEvent } from "../types";
import AnswerPanel from "./AnswerPanel";
import { markSent, markWarned, readGuests, removeHousehold, renewLink, setDeadline } from "./api";
import Groups, { JoinGroup } from "./Groups";
import GroupsPanel from "./GroupsPanel";
import HouseholdPanel from "./HouseholdPanel";
import ImportPanel from "./ImportPanel";
import PhoneRequests from "./PhoneRequests";
import { answerLabel, changeAddress, type Filter, FILTERS, followUp, NO_GROUP, shortDay, shownHouseholds, toCall, whatsappAddress } from "./list";
import type { GuestList, Household, MomentCount } from "./types";

type Panel = { kind: "add" } | { kind: "import" } | { kind: "groups" } | { kind: "change" | "answer"; household: Household };
const REFRESH_MS = 30_000;
const action = "min-h-[36px] text-sm font-bold text-brand hover:underline disabled:opacity-50 disabled:no-underline";

export default function GuestsAdmin({ event }: { event: AdminEvent }) {
  const queryClient = useQueryClient();
  const key = ["admin", "billetterie", "guests", event.id];
  const { data, isError, refetch } = useQuery({ queryKey: key, queryFn: () => readGuests(event.id), refetchInterval: REFRESH_MS });
  const [panel, setPanel] = useState<Panel | null>(null);
  const [filter, setFilter] = useState<Filter>(useSearchParams().get("filtre") === "prevenir" ? "warn" : "all");
  const [group, setGroup] = useState("");
  const [search, setSearch] = useState("");
  const [momentId, setMomentId] = useState("");
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const update = (list: GuestList) => queryClient.setQueryData(key, list);
  const saved = (list: GuestList) => { update(list); setPanel(null); toast.success("Liste enregistrée"); };
  const sent = useMutation({ mutationFn: (id: string) => markSent(event.id, id), onSuccess: update });

  const warned = useMutation({
    mutationFn: (id: string) => markWarned(event.id, id),
    onSuccess: (list) => {
      update(list);
      queryClient.invalidateQueries({ queryKey: ["admin", "billetterie", "event", event.id] });
    },
    onError: () => toast.error("Ce foyer n'a pas pu être noté comme prévenu. Réessayez."),
  });

  if (isError && !data) return <p role="alert" className="bg-surface rounded-2xl border border-gray-100 p-8 text-center">Impossible de charger les invités. <button type="button" onClick={() => refetch()} className="font-bold text-brand hover:underline">Réessayer</button></p>;
  if (!data) return <div className="h-64 skeleton rounded-2xl" />;

  // The checked entrance is the one whose places matter first
  const main = event.moments.find((m) => m.entry_control) ?? event.moments[0];
  const count = data.moments.find((m) => m.id === (momentId || main?.id));
  const shown = shownHouseholds(data.households, filter, search, data.groups.length ? group : "");
  const groupNames = new Map(data.groups.map((g) => [g.id, g.name]));
  const calls = toCall(data.households);
  const toWarn = data.households.filter((h) => h.to_warn).length;
  const filters = FILTERS.filter((f) => f.value !== "warn" || toWarn > 0 || filter === "warn");
  const open = event.status !== "cancelled";
  const remove = (h: Household) => setConfirmation({
    titre: `Retirer ${h.name} ?`, libelle: "Retirer", danger: true,
    message: "Son lien et son QR code ne marcheront plus, et ses places redeviennent libres.",
    action: async () => {
      try {
        update(await removeHousehold(event.id, h.id));
        setPanel(null);
        toast.success("Foyer retiré");
      } catch (error) {
        toast.error(errorLines(error).join(" "));
        throw error;
      }
    },
  });

  const renew = (h: Household) => setConfirmation({
    titre: `Refaire le lien de ${h.name} ?`, libelle: "Refaire le lien",
    message: "L'ancien lien et l'ancien QR code ne marcheront plus, même sur le bon téléphone. La réponse est gardée. Envoyez ensuite le nouveau lien.",
    action: async () => {
      try {
        update(await renewLink(event.id, h.id));
        setPanel(null);
        toast.success("Lien refait. Envoyez-le maintenant.");
      } catch (error) {
        toast.error(errorLines(error).join(" "));
        throw error;
      }
    },
  });

  if (!event.moments.length) return <p className="bg-surface rounded-2xl border border-gray-100 p-8 text-center text-dark">Ajoutez d&apos;abord un moment à l&apos;événement, avec sa date et son nombre de places.</p>;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <Deadline eventId={event.id} until={data.answers_until} disabled={!open} onSaved={update} />
        {open && (
          <div className="flex flex-wrap gap-2 sm:ml-auto">
            <button type="button" onClick={() => setPanel({ kind: "import" })} className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-primary text-sm font-bold text-brand hover:bg-gray-50"><Upload size={16} aria-hidden /> Importer Excel</button>
            <button type="button" onClick={() => setPanel({ kind: "add" })} className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold"><Plus size={16} aria-hidden /> Ajouter un foyer</button>
          </div>
        )}
      </div>

      {open && <PhoneRequests eventId={event.id} requests={data.requests} onDecided={update} />}

      {toWarn > 0 && (
        <div role="status" className="rounded-2xl border border-amber-300 bg-amber-50 text-amber-950 p-4 text-sm flex flex-wrap items-center gap-x-5 gap-y-2">
          <p className="flex-1 min-w-[240px]"><strong>{toWarn} foyer{toWarn > 1 ? "s" : ""} à prévenir.</strong> {open ? "La date ou le lieu a changé." : "L'événement est annulé."} Écrivez ou appelez, puis touchez « Prévenu ». Un foyer qui ouvre sa carte est noté tout seul.</p>
          {filter !== "warn" && <button type="button" onClick={() => setFilter("warn")} className="min-h-[40px] font-bold underline underline-offset-2">Voir la liste</button>}
        </div>
      )}

      {data.moments.length > 1 && (
        <div role="group" aria-label="Moment" className="flex flex-wrap gap-2">
          {data.moments.map((m) => <Chip key={m.id} chosen={m.id === count?.id} onClick={() => setMomentId(m.id)}>{m.name}</Chip>)}
        </div>
      )}
      {count && <Counts count={count} />}
      <Groups groups={data.groups} households={data.households} chosen={group} onChoose={setGroup} onManage={open ? () => setPanel({ kind: "groups" }) : undefined} />
      {open && group === NO_GROUP && data.groups.length > 0 && shown.length > 0 && <JoinGroup eventId={event.id} groups={data.groups} households={shown} onSaved={(list) => { update(list); if (list.households.every((h) => h.group)) setGroup(""); }} />}

      <div className="flex flex-wrap items-center gap-2">
        <div role="group" aria-label="Filtrer" className="flex flex-wrap gap-2">
          {filters.map((f) => <Chip key={f.value} chosen={filter === f.value} onClick={() => setFilter(f.value)}>{f.label}</Chip>)}
        </div>
        <label className="relative w-full sm:w-64 sm:ml-auto">
          <span className="sr-only">Chercher un nom</span>
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
          <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Chercher un nom" className="w-full rounded-full border border-gray-200 bg-surface pl-10 pr-4 py-2.5 text-base sm:text-sm" />
        </label>
      </div>

      {data.households.length === 0 ? <p className="bg-surface rounded-2xl border border-gray-100 p-8 text-center text-dark">Aucun invité pour l&apos;instant. Importez une liste Excel ou ajoutez un premier foyer.</p>
        : shown.length === 0 ? <p role="status" className="bg-surface rounded-2xl border border-gray-100 p-8 text-center text-dark">Aucun foyer ne correspond.</p>
          : (
            <div className="bg-surface rounded-2xl border border-gray-100 overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="hidden lg:table-header-group"><tr className="text-left text-muted border-b border-gray-100">
                  {["Foyer", "Places", "Enfants", "Réponse", "Suivi"].map((t) => <th key={t} scope="col" className="px-4 py-3 font-semibold">{t}</th>)}<th scope="col"><span className="sr-only">Actions</span></th>
                </tr></thead>
                <tbody className="divide-y divide-gray-100">
                  {shown.map((h) => {
                    const answer = answerLabel(h);
                    return (
                      <tr key={h.id} className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 p-4 lg:p-0 lg:table-row">
                        <th scope="row" className="text-left font-bold lg:px-4 lg:py-3 text-dark">
                          {h.name}
                          {h.honour && <span className="block text-xs font-semibold text-brand">Invité d&apos;honneur{h.title && `, ${h.title}`}</span>}
                          {h.group && !group && <span className="block text-xs font-normal text-muted">{groupNames.get(h.group)}</span>}
                          {h.note && <span className="block text-xs font-normal text-muted">{h.note}</span>}
                        </th>
                        <td className="hidden lg:table-cell px-4 py-3 tabular-nums">{h.places}</td>
                        <td className="hidden lg:table-cell px-4 py-3 tabular-nums">{h.coming?.length ? h.children : ""}</td>
                        <td className="lg:px-4 lg:py-3 justify-self-end"><Pill ton={answer.tone}>{answer.text}</Pill></td>
                        <td className="col-span-2 lg:px-4 lg:py-3 text-muted"><span className="lg:hidden">{h.places} place{h.places > 1 ? "s" : ""}. </span>{h.to_warn ? "Ne connaît pas encore le changement" : followUp(h)}</td>
                        <td className="col-span-2 lg:px-4 lg:py-3">
                          {h.to_warn && (
                            <div className="flex flex-wrap gap-x-5 lg:justify-end">
                              {h.no_smartphone && !h.helper_phone ? h.phone && <a href={`tel:${h.phone}`} className={cn(action, "inline-flex items-center")} aria-label={`Appeler ${h.name}`}>Appeler</a>
                                : <a href={changeAddress(h, event, window.location.origin)} target="_blank" rel="noreferrer" onClick={() => warned.mutate(h.id)} className={cn(action, "inline-flex items-center")} aria-label={`Prévenir par WhatsApp, ${h.name}`}>Prévenir par WhatsApp</a>}
                              <button type="button" disabled={warned.isPending} onClick={() => warned.mutate(h.id)} className={action} aria-label={`Prévenu, ${h.name}`}>Prévenu</button>
                            </div>
                          )}
                          {open && (
                            <div className="flex flex-wrap gap-x-5 lg:justify-end">
                              {event.status === "published" && !h.to_warn && !h.honour && (!h.no_smartphone || h.helper_phone) && [false, true].map((spoken) => (
                                <a key={String(spoken)} href={whatsappAddress(h, event.title, data.answers_until, window.location.origin, spoken)} target="_blank" rel="noreferrer" onClick={() => sent.mutate(h.id)} title={spoken ? "Carte à écouter, avec de gros boutons" : undefined} className={cn(action, "inline-flex items-center")} aria-label={`${spoken ? "Carte à écouter" : "WhatsApp"}, ${h.name}`}>{spoken ? "À écouter" : "WhatsApp"}</a>
                              ))}
                              {event.status === "published" && <button type="button" onClick={() => setPanel({ kind: "answer", household: h })} className={action} aria-label={`Noter la réponse, ${h.name}`}>Noter</button>}
                              <button type="button" onClick={() => setPanel({ kind: "change", household: h })} className={action} aria-label={`Modifier ${h.name}`}>Modifier</button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

      {event.status === "draft" && data.households.length > 0 && <p className="rounded-2xl bg-amber-50 text-amber-900 p-4 text-sm">Publiez l&apos;événement pour envoyer les invitations et noter les réponses. Il reste invisible sur le site.</p>}
      {calls > 0 && event.status === "published" && (
        <p className="rounded-2xl bg-gray-50 border border-gray-200 p-4 text-sm text-dark flex items-center gap-3"><Phone size={20} className="text-brand shrink-0" aria-hidden />
          <span><strong>{calls} foyer{calls > 1 ? "s" : ""} à appeler.</strong> Ils l&apos;ont demandé, ou n&apos;ont pas de smartphone : notez leur réponse, ils entreront avec leur nom.</span></p>
      )}

      {(panel?.kind === "add" || panel?.kind === "change") && <HouseholdPanel eventId={event.id} moments={event.moments} groups={data.groups} group={groupNames.has(group) ? group : null} household={panel.kind === "change" ? panel.household : null} onRemove={remove} onRenew={event.status === "published" ? renew : undefined} onClose={() => setPanel(null)} onSaved={saved} />}
      {panel?.kind === "answer" && <AnswerPanel eventId={event.id} moments={event.moments} household={panel.household} onClose={() => setPanel(null)} onSaved={saved} />}
      {panel?.kind === "import" && <ImportPanel eventId={event.id} groups={data.groups} onClose={() => setPanel(null)} onSaved={saved} />}
      {panel?.kind === "groups" && <GroupsPanel eventId={event.id} groups={data.groups} available={Math.max(...data.moments.map((m) => m.available))} onClose={() => setPanel(null)} onSaved={saved} />}
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}

function Chip({ chosen, onClick, children }: { chosen: boolean; onClick: () => void; children: React.ReactNode }) {
  return <button type="button" aria-pressed={chosen} onClick={onClick} className={cn("px-4 min-h-[40px] rounded-full border text-sm font-semibold", chosen ? "bg-primary border-primary text-white" : "bg-surface border-gray-200 text-dark hover:bg-gray-50")}>{children}</button>;
}

function Counts({ count: c }: { count: MomentCount }) {
  const free = c.available - c.given;
  const cards = [
    { label: "Places données", value: `${c.given} / ${c.capacity}`, help: `${c.reserve} en réserve, ${free} libre${free > 1 ? "s" : ""}` },
    { label: "Confirmées", value: c.confirmed, help: `dont ${c.children} enfant${c.children > 1 ? "s" : ""}` },
    { label: "Sans réponse", value: c.waiting, help: `${c.waiting_households} foyer${c.waiting_households > 1 ? "s" : ""} à relancer` },
    { label: "Ne viennent pas", value: c.freed, help: "places à réattribuer" },
  ];
  return (
    <dl className="grid grid-cols-2 xl:grid-cols-4 gap-3">
      {cards.map((card) => (
        <div key={card.label} className="bg-surface rounded-2xl border border-gray-100 p-4">
          <dt className="text-sm text-muted">{card.label}</dt>
          <dd className="font-heading font-bold text-2xl text-brand tabular-nums mt-1">{card.value}</dd>
          <dd className="text-sm text-muted">{card.help}</dd>
        </div>
      ))}
    </dl>
  );
}

function Deadline({ eventId, until, disabled, onSaved }: { eventId: string; until: string | null; disabled: boolean; onSaved: (list: GuestList) => void }) {
  const [day, setDay] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: (value: string) => setDeadline(eventId, `${value}T23:59:00Z`),
    onSuccess: (list) => { onSaved(list); setDay(null); toast.success("Date limite enregistrée"); },
    onError: (error) => toast.error(errorLines(error)[0]),
  });
  if (!until) return null;
  if (day === null) return <p className="text-sm text-dark">Réponses jusqu&apos;au <strong>{shortDay(until)}</strong>{!disabled && <button type="button" onClick={() => setDay(until.slice(0, 10))} className="ml-3 font-bold text-brand hover:underline">Changer</button>}</p>;
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); save.mutate(day); }} className="flex flex-wrap items-center gap-2 text-sm">
      <label>Réponses jusqu&apos;au <input type="date" required value={day} onChange={(e) => setDay(e.target.value)} className="ml-1 rounded-xl border border-gray-200 bg-surface px-3 py-2 text-base sm:text-sm" /></label>
      <button type="submit" disabled={save.isPending} className="px-3 py-2 rounded-xl bg-primary text-white font-bold disabled:opacity-60">Enregistrer</button>
      <button type="button" onClick={() => setDay(null)} className="px-3 py-2 font-semibold text-dark">Annuler</button>
    </form>
  );
}

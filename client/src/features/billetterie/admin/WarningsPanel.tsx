import Link from "next/link";
import { Check, Phone } from "lucide-react";
import { shortDay } from "./guests/list";
import { dayAndPlace } from "./move";
import type { AdminEvent } from "./types";

const plural = (n: number, word: string) => `${n} ${word}${n > 1 ? "s" : ""}`;

/** After a new date, a new place or a cancellation: what changed, and who does not know it yet. */
export default function WarningsPanel({ event }: { event: AdminEvent }) {
  const found = event.warnings;
  if (!found) return null;
  const cancelled = event.status === "cancelled";
  const left = found.households + found.buyers;
  const voices = event.voices.filter((v) => v.outdated).map((v) => v.name);
  const waiting = found.buyers - found.to_call.length;
  return (
    <section aria-labelledby="changement" className="rounded-2xl border border-amber-300 bg-amber-50 text-amber-950 p-5 space-y-3 text-sm">
      <h2 id="changement" className="font-heading font-bold text-base">{cancelled ? "Événement annulé" : "Date ou lieu changé"} le {shortDay(found.at)}</h2>
      {!cancelled && found.moments.map((former) => {
        const moment = event.moments.find((m) => m.id === former.id);
        return moment && <p key={former.id}><strong>{moment.name} : {dayAndPlace(moment)}.</strong><br />Avant : {dayAndPlace(former)}.</p>;
      })}
      {left === 0 && <p className="flex items-center gap-2 font-semibold"><Check size={18} aria-hidden /> Tout le monde est prévenu.</p>}
      {found.households > 0 && <p><strong>{plural(found.households, "foyer")} à prévenir.</strong> <Link href={`/backoffice/billetterie/${event.id}/invites?filtre=prevenir`} className="font-bold underline underline-offset-2">Prévenir les invités</Link></p>}
      {waiting > 0 && <p><strong>{plural(waiting, "commande")} à prévenir.</strong> Les e-mails partent dans les minutes qui suivent.</p>}
      {found.to_call.length > 0 && (
        <div className="space-y-2">
          <p className="font-bold">Leur e-mail n&apos;arrive pas : appelez-les.</p>
          <ul className="space-y-1">{found.to_call.map((b) => <li key={b.phone + b.email}><a href={`tel:${b.phone}`} className="inline-flex items-center gap-2 min-h-[36px] font-semibold underline underline-offset-2"><Phone size={15} aria-hidden />{b.name}, {b.phone}</a></li>)}</ul>
        </div>
      )}
      {!cancelled && voices.length > 0 && <p><strong>Voix à refaire : {voices.join(", ")}.</strong> L&apos;enregistrement dit l&apos;ancienne date ou l&apos;ancien lieu, il n&apos;est plus joué. <Link href={`/backoffice/billetterie/${event.id}/couleurs`} className="font-bold underline underline-offset-2">Refaire les voix</Link></p>}
      {!cancelled && event.kind === "private" && event.card?.text && <p>Relisez aussi le texte de la carte : il peut citer l&apos;ancienne date.</p>}
      {found.rides > 0 && <p><strong>{plural(found.rides, "trajet")} à revoir</strong> avec Transferts ou Location{cancelled ? "." : " : l'heure réservée est l'ancienne."}</p>}
    </section>
  );
}

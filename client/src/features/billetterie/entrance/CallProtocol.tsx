import { Phone } from "lucide-react";
import type { EntranceSession } from "./types";
import { primary } from "./ui";

/** Guest of honour at the ordinary entrance: neither the name nor the table is told here (R26). */
export default function CallProtocol({ protocol }: { protocol?: EntranceSession["protocol"] }) {
  return (
    <div role="status" className="rounded-3xl p-5 bg-amber-100 text-amber-950 space-y-4">
      <p className="font-heading font-bold text-3xl">Appeler le protocole</p>
      <p className="text-lg">Demandez poliment à la personne de patienter. {protocol?.name ? <><strong>{protocol.name}</strong> vient la chercher.</> : "Le protocole vient la chercher."}</p>
      {protocol?.phone ? <a href={`tel:${protocol.phone}`} className={`${primary} inline-flex items-center justify-center gap-2.5`}><Phone size={22} aria-hidden /> Appeler</a> : <p>Prévenez le responsable de l&apos;entrée.</p>}
    </div>
  );
}

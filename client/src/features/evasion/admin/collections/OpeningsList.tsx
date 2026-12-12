"use client";

import { formatDate } from "@/lib/utils";
import { switchOpening } from "../api";
import Interrupteur from "../Interrupteur";
import { useAdminAction, useOpenings } from "../queries";

/** The zones of every country, open or closed for one collection; switched by a super administrator. */
export default function OpeningsList({ collection, collectionName }: { collection: string; collectionName: string }) {
  const { data, isLoading } = useOpenings(collection);
  const { busy, run } = useAdminAction();
  if (isLoading || !data) return <div className="h-32 skeleton rounded-2xl" />;
  return (
    <div className="space-y-2">
      <p className="text-sm font-semibold text-dark">Zones ouvertes pour « {collectionName} »</p>
      {!data.can_edit && <p className="text-xs text-muted">Seuls les super administrateurs ouvrent ou ferment une zone.</p>}
      <ul className="divide-y divide-gray-100 rounded-xl border border-gray-100">
        {data.results.map((opening) => (
          <li key={opening.zone} className="flex items-center justify-between gap-3 px-4 py-2.5">
            <div>
              <p className="font-semibold text-dark text-sm">{opening.zone_name} <span className="text-muted font-normal">· {opening.country}</span></p>
              <p className="text-xs text-muted">{opening.updated_at ? `Modifiée le ${formatDate(opening.updated_at)}${opening.updated_by && ` par ${opening.updated_by}`}` : "Jamais modifiée"}</p>
            </div>
            <Interrupteur actif={opening.is_open} verrouille={!data.can_edit || busy} libelle={`Zone ${opening.zone_name} pour ${collectionName}`}
              onChange={() => {
                const verb = opening.is_open ? "Fermer" : "Ouvrir";
                if (window.confirm(`${verb} la zone ${opening.zone_name} pour « ${collectionName} » ? Les offres de cette zone ${opening.is_open ? "disparaîtront de" : "apparaîtront dans"} la collection.`)) {
                  run(() => switchOpening(collection, opening.zone, !opening.is_open), `Zone ${opening.zone_name} ${opening.is_open ? "fermée" : "ouverte"}`);
                }
              }} />
          </li>
        ))}
      </ul>
    </div>
  );
}

"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Lock, Waves } from "lucide-react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { switchZone } from "../api";
import Fenetre, { BoutonsFenetre } from "./Fenetre";
import Interrupteur from "./Interrupteur";
import LigneLittoral from "./LigneLittoral";
import PastilleZone from "./PastilleZone";
import { ZONES, formulesSaisies } from "./libelles";
import { CLE_ZONES } from "./requetes";
import type { ZoneAdmin, ZonesAdmin } from "./types";

const dateHeure = (d: string) => `${formatDate(d, { day: "numeric", month: "short", year: "numeric" })} · ${formatDate(d, { hour: "2-digit", minute: "2-digit" })}`;

function DernierChangement({ zone }: { zone: ZoneAdmin }) {
  if (!zone.updated_at) {
    return <><p className="font-semibold text-muted">Jamais modifiée</p><p className="text-xs text-muted">Ouverte à la création</p></>;
  }
  return <><p className="font-semibold text-dark">{dateHeure(zone.updated_at)}</p>{zone.updated_by && <p className="text-xs text-muted">par {zone.updated_by}</p>}</>;
}

/** Window shown before switching a zone: what changes for travellers, and in whose name. */
function ConfirmationZone({ zone, moduleActif, nomAdmin, onFermer }: {
  zone: ZoneAdmin | null; moduleActif: boolean; nomAdmin: string; onFermer: () => void;
}) {
  const queryClient = useQueryClient();
  const [envoi, setEnvoi] = useState(false);
  if (!zone) return null;
  const ouvrir = !zone.is_open;
  const effet = ouvrir
    ? moduleActif ? "Les formules de cette zone seront visibles des voyageurs dès maintenant." : "Les formules de cette zone seront visibles des voyageurs à l'ouverture du module Évasion. Le module est encore masqué : rien ne change pour eux aujourd'hui."
    : moduleActif ? "Les formules de cette zone disparaîtront de la recherche et des fiches dès maintenant." : "Les formules de cette zone resteront masquées à l'ouverture du module Évasion. Le module est encore masqué : rien ne change pour eux aujourd'hui.";

  const valider = async () => {
    setEnvoi(true);
    try {
      queryClient.setQueryData<ZonesAdmin>(CLE_ZONES, await switchZone(zone.code, ouvrir));
      queryClient.invalidateQueries({ queryKey: ["admin", "evasion"] });
      toast.success(`Zone ${ZONES[zone.code]} ${ouvrir ? "ouverte" : "fermée"}`);
      onFermer();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <Fenetre ouverte icone={<Waves size={20} className="text-brand" />} titre={`${ouvrir ? "Ouvrir" : "Fermer"} la zone ${ZONES[zone.code]} ?`}
      texte={effet} onFermer={onFermer} envoi={envoi}>
      <dl className="rounded-xl border border-gray-100 divide-y divide-gray-100 text-sm">
        {[["Formules concernées", String(zone.offers_count)], ["État après changement", ouvrir ? "Ouverte" : "Fermée"], ["Enregistré au nom de", nomAdmin]].map(([libelle, valeur]) => (
          <div key={libelle} className="flex justify-between gap-3 px-4 py-2.5">
            <dt className="text-muted">{libelle}</dt><dd className="font-semibold text-dark">{valeur}</dd>
          </div>
        ))}
      </dl>
      <BoutonsFenetre onAnnuler={onFermer} libelle={ouvrir ? "Ouvrir la zone" : "Fermer la zone"} onValider={valider} envoi={envoi} />
    </Fenetre>
  );
}

/** Tab « Zones »: the coast line, then each zone with its boards, its last change and its switch. */
export default function OngletZones({ donnees, nomAdmin }: { donnees: ZonesAdmin; nomAdmin: string }) {
  const [cible, setCible] = useState<ZoneAdmin | null>(null);
  const { zones, can_edit: modifiable, module_active: moduleActif } = donnees;

  return (
    <div className="space-y-5">
      <LigneLittoral zones={zones} />
      <section className="bg-surface rounded-2xl border border-gray-100 overflow-hidden">
        <div className="hidden md:grid grid-cols-[3rem_1.4fr_1fr_1.2fr_auto] gap-4 px-5 py-3 text-xs font-semibold uppercase tracking-wide text-muted border-b border-gray-100">
          <span /><span>Zone</span><span>Formules saisies</span><span>Dernier changement</span><span className="text-right">Ouverture</span>
        </div>
        <ul className="divide-y divide-gray-100">
          {zones.map((z, i) => (
            <li key={z.code} className="grid grid-cols-[2.5rem_1fr_auto] md:grid-cols-[3rem_1.4fr_1fr_1.2fr_auto] gap-x-4 gap-y-2 items-center px-5 py-4">
              <span className="w-8 h-8 rounded-full bg-light-muted text-muted text-sm font-semibold flex items-center justify-center">{i + 1}</span>
              <div className="min-w-0">
                <p className="font-heading font-bold text-dark">{ZONES[z.code]}</p>
                <div className="mt-1"><PastilleZone ouverte={z.is_open} /></div>
              </div>
              <p className="col-start-2 md:col-start-auto text-sm text-muted"><span className="text-xl font-bold text-dark mr-1">{z.offers_count}</span>{formulesSaisies(z.offers_count)}</p>
              <div className="col-start-2 md:col-start-auto text-sm"><DernierChangement zone={z} /></div>
              <div className="row-start-1 col-start-3 md:row-start-auto md:col-start-auto flex items-center justify-end gap-3">
                {modifiable
                  ? <span className="hidden sm:inline text-sm text-muted">{z.is_open ? "Ouverte" : "Fermée"}</span>
                  : <span className="hidden sm:inline-flex items-center gap-1 text-xs text-muted"><Lock size={12} aria-hidden /> Lecture seule</span>}
                <Interrupteur actif={z.is_open} verrouille={!modifiable} onChange={() => setCible(z)}
                  libelle={`${z.is_open ? "Fermer" : "Ouvrir"} la zone ${ZONES[z.code]}`} />
              </div>
            </li>
          ))}
        </ul>
      </section>
      <ConfirmationZone zone={cible} moduleActif={moduleActif} nomAdmin={nomAdmin} onFermer={() => setCible(null)} />
    </div>
  );
}

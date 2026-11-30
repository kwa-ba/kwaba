"use client";

import { useState } from "react";
import { ChevronRight, Lock, Search, Waves } from "lucide-react";
import AdminTable, { Pagination, Pill, type Colonne } from "@/components/backoffice/AdminTable";
import Select from "@/components/ui/Select";
import { cn, formatDate } from "@/lib/utils";
import { PAGE_SIZE, useAdminList, useDebounced } from "@/lib/useAdminList";
import type { BoardType, CoastalZone } from "../types";
import { EtiquettePlage, EtiquetteToutCompris, EtiquetteZoneFermee } from "./Etiquettes";
import FicheFormule from "./FicheFormule";
import { FORMULES, VUES, ZONES } from "./libelles";
import type { OfferAdminRow, OffersTotals } from "./types";

const OPTIONS_ZONES = [{ value: "", label: "Toutes les zones" }, ...Object.entries(ZONES).map(([value, label]) => ({ value, label }))];
const OPTIONS_FORMULES = [{ value: "", label: "Toutes les formules" }, ...Object.entries(FORMULES).map(([value, label]) => ({ value, label }))];

function Zone({ f }: { f: OfferAdminRow }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <span className="inline-flex items-center gap-1.5 text-dark">
        <span aria-hidden className={cn("w-1.5 h-1.5 rounded-full", f.zone_open ? "bg-primary" : "bg-gray-400")} />
        {ZONES[f.coastal_zone as CoastalZone]}
      </span>
      {!f.zone_open && <EtiquetteZoneFermee />}
    </span>
  );
}

function Formule({ f }: { f: OfferAdminRow }) {
  return f.board_type === "all_inclusive" ? <EtiquetteToutCompris /> : <span className="text-dark">{FORMULES[f.board_type as BoardType]}</span>;
}

const COLONNES: Colonne<OfferAdminRow>[] = [
  { titre: "Annonce", masquerMobile: true, cellule: (f) => (
    <div className={cn(!f.zone_open && "opacity-70")}>
      <p className="font-semibold text-dark">{f.listing_name}</p>
      <p className="text-xs text-muted">{f.view ? VUES[f.view] : "Vue non précisée"}{f.removed && " · "}{f.removed && <span className="text-orange-700 font-semibold">Retirée</span>}</p>
    </div>
  ) },
  { titre: "Établissement", cellule: (f) => <span className="text-muted">{f.host_name}</span> },
  { titre: "Zone", cellule: (f) => <Zone f={f} /> },
  { titre: "Formule", cellule: (f) => <Formule f={f} /> },
  { titre: "Plage surveillée", cellule: (f) => <EtiquettePlage valeur={f.supervised_beach} /> },
  { titre: "Mise à jour", cellule: (f) => <span className="text-muted whitespace-nowrap">{formatDate(f.updated_at)}</span> },
];

/** No board entered yet: what will show here, and a way back to the zones. */
function AucuneFormule({ onVoirZones }: { onVoirZones: () => void }) {
  return (
    <div className="bg-surface rounded-2xl border border-gray-100 px-6 py-14 text-center">
      <div className="mx-auto w-14 h-14 rounded-2xl bg-light-muted flex items-center justify-center mb-4"><Waves size={26} className="text-muted" /></div>
      <p className="font-heading font-bold text-dark text-lg">Aucune formule saisie</p>
      <p className="text-sm text-muted mt-2 max-w-md mx-auto">Aucun hôte n&apos;a encore renseigné de formule « Bord de mer ». Elles apparaîtront ici dès qu&apos;une annonce du littoral en proposera une.</p>
      <button type="button" onClick={onVoirZones} className="mt-5 px-5 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-light-muted">Voir les zones</button>
    </div>
  );
}

/** Tab « Formules »: the boards entered by the hosts, filtered, and the detail of one in the side panel. */
export default function OngletFormules({ lectureSeule, onVoirZones }: { lectureSeule: boolean; onVoirZones: () => void }) {
  const [texte, setTexte] = useState("");
  const [zone, setZone] = useState("");
  const [formule, setFormule] = useState("");
  const [zoneFermee, setZoneFermee] = useState(false);
  const [ouverte, setOuverte] = useState<string | null>(null);
  const q = useDebounced(texte.trim());
  const { data, isLoading, isFetching, isError, refetch, page, setPage } = useAdminList<OfferAdminRow>(
    "evasion/offers", { q, coastal_zone: zone, board_type: formule, zone_fermee: zoneFermee ? "true" : "" });
  const totaux = (data as (typeof data & { totals?: OffersTotals }) | undefined)?.totals;

  if (totaux?.total === 0) return <AucuneFormule onVoirZones={onVoirZones} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-col lg:flex-row gap-2">
        <label className="flex-1 flex items-center gap-2 bg-surface border border-gray-200 rounded-xl px-3 focus-within:border-primary">
          <Search size={16} className="text-muted shrink-0" aria-hidden />
          <input value={texte} onChange={(e) => setTexte(e.target.value)} placeholder="Rechercher une annonce…" aria-label="Rechercher une annonce"
            className="w-full py-2.5 bg-transparent text-base sm:text-sm text-dark outline-hidden" />
        </label>
        <Select label="Zone" value={zone} onChange={setZone} options={OPTIONS_ZONES} className="lg:w-52" />
        <Select label="Formule" value={formule} onChange={setFormule} options={OPTIONS_FORMULES} className="lg:w-52" />
        <button type="button" onClick={() => setZoneFermee(!zoneFermee)} aria-pressed={zoneFermee}
          className={cn("inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border text-sm font-semibold",
            zoneFermee ? "bg-primary text-white border-primary" : "bg-surface text-dark border-gray-200 hover:bg-light-muted")}>
          <Lock size={14} aria-hidden /> Zone fermée {totaux && <span className={cn(zoneFermee ? "text-white/80" : "text-muted")}>{totaux.in_closed_zone}</span>}
        </button>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
        <p>{totaux ? `${totaux.total} formule${totaux.total > 1 ? "s" : ""} · ${totaux.in_closed_zone} dans une zone fermée` : "Chargement des formules…"}</p>
        <p className="inline-flex items-center gap-1"><Lock size={13} aria-hidden /> Zone fermée : formule masquée aux voyageurs</p>
      </div>

      <AdminTable colonnes={COLONNES} lignes={data?.results} cle={(f) => f.listing_id} chargement={isLoading || isFetching} erreur={isError} onReessayer={refetch}
        titreMobile={(f) => (
          <div>
            <p className="font-semibold text-dark">{f.listing_name}</p>
            <p className="text-xs text-muted">{f.host_name}{f.view && ` · ${VUES[f.view]}`}{f.removed && " · "}{f.removed && <Pill ton="orange">Retirée</Pill>}</p>
          </div>
        )}
        actions={(f) => (
          <button type="button" onClick={() => setOuverte(f.listing_id)} aria-label={`Ouvrir la fiche de ${f.listing_name}`}
            className="p-1.5 rounded-lg text-muted hover:text-dark hover:bg-light-muted"><ChevronRight size={18} /></button>
        )} />
      {data && <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={setPage} />}
      <FicheFormule listingId={ouverte} lectureSeule={lectureSeule} onFermer={() => setOuverte(null)} />
    </div>
  );
}

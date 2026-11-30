"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useSession } from "next-auth/react";
import { EyeOff, Lock, ShieldCheck } from "lucide-react";
import { cn } from "@/lib/utils";
import { useDroitsAdmin } from "@/features/users";
import OngletFormules from "./OngletFormules";
import OngletZones from "./OngletZones";
import { useZonesAdmin } from "./requetes";

function Bandeau({ icone, titre, texte, etiquette, ton }: { icone: React.ReactNode; titre: string; texte: string; etiquette?: string; ton: "ambre" | "neutre" }) {
  return (
    <div className={cn("flex flex-col sm:flex-row sm:items-center gap-4 rounded-2xl border p-5",
      ton === "ambre" ? "border-amber-300/70 bg-amber-50/60" : "border-gray-200 bg-surface")}>
      <div className={cn("w-11 h-11 rounded-full flex items-center justify-center shrink-0", ton === "ambre" ? "bg-amber-100 text-amber-700" : "bg-light-muted text-muted")}>{icone}</div>
      <div className="flex-1">
        <p className="font-heading font-bold text-dark">{titre}</p>
        <p className="text-sm text-muted">{texte}</p>
      </div>
      {etiquette && <span className="self-start sm:self-center px-3 py-1 rounded-full bg-amber-100 text-amber-800 text-xs font-bold">{etiquette}</span>}
    </div>
  );
}

/** Section « Kwa-Ba Évasion » of the back-office (ADR-050): the seaside zones, then the boards entered by the hosts. */
export default function EvasionAdmin() {
  const router = useRouter();
  const pathname = usePathname();
  const onglet = useSearchParams().get("onglet") === "formules" ? "formules" : "zones";
  const { data: session } = useSession();
  const { data: droits } = useDroitsAdmin();
  const { data: zones, isError, refetch } = useZonesAdmin();
  const superAdmin = zones?.can_edit ?? false;
  const lectureSeule = droits?.lecture_seule ?? true;
  const nomAdmin = session?.user?.name || session?.user?.email || "vous";
  const choisir = (id: "zones" | "formules") => router.replace(`${pathname}?onglet=${id}`);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-amber-600">Collection « Bord de mer »</p>
          <h1 className="font-heading font-bold text-2xl sm:text-3xl text-dark">Kwa-Ba Évasion</h1>
          <p className="text-muted text-sm mt-1 max-w-xl">Ouvrez le littoral togolais zone par zone et suivez les formules de séjour saisies par les hôtes.</p>
        </div>
        {zones && (
          <span className="self-start sm:self-end inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-gray-200 text-sm font-semibold text-dark">
            {superAdmin ? <><ShieldCheck size={15} aria-hidden /> Super administrateur</> : <><Lock size={15} aria-hidden /> Administrateur · lecture seule</>}
          </span>
        )}
      </div>

      {zones && !zones.module_active && (
        <Bandeau ton="ambre" icone={<EyeOff size={20} />} titre="Évasion est encore masqué au public" etiquette="Masqué"
          texte="Les voyageurs ne voient pas la collection « Bord de mer » : le module est masqué (MODULE_EVASION). Les zones restent réglables pour préparer l'ouverture." />
      )}
      {zones && !superAdmin && onglet === "zones" && (
        <Bandeau ton="neutre" icone={<Lock size={20} />} titre="Lecture seule"
          texte="Seuls les super administrateurs peuvent ouvrir ou fermer une zone. Vous pouvez consulter l'état du littoral, mais pas le modifier." />
      )}

      <div role="tablist" className="inline-flex gap-1 p-1 rounded-2xl bg-light-muted border border-gray-100">
        {([["zones", "Zones", zones?.zones.length], ["formules", "Formules", zones?.zones.reduce((n, z) => n + z.offers_count, 0)]] as const).map(([id, libelle, nombre]) => (
          <button key={id} role="tab" aria-selected={onglet === id} onClick={() => choisir(id)}
            className={cn("inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold transition-colors",
              onglet === id ? "bg-surface text-dark shadow-xs" : "text-muted hover:text-dark")}>
            {libelle}
            <span className={cn("min-w-6 px-1.5 py-0.5 rounded-full text-xs", onglet === id ? "bg-primary text-white" : "text-muted")}>{nombre ?? "–"}</span>
          </button>
        ))}
      </div>

      {onglet === "zones" ? (
        isError ? (
          <div className="bg-surface rounded-2xl border border-gray-100 p-10 text-center">
            <p className="text-dark font-semibold mb-2">Impossible de charger les zones.</p>
            <button onClick={() => refetch()} className="text-brand font-bold hover:underline">Réessayer</button>
          </div>
        ) : zones ? <OngletZones donnees={zones} nomAdmin={nomAdmin} /> : <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="h-24 skeleton rounded-2xl" />)}</div>
      ) : (
        <OngletFormules lectureSeule={lectureSeule} onVoirZones={() => choisir("zones")} />
      )}
    </div>
  );
}

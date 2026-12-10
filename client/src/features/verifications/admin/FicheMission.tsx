"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Hand, Info, Send, Undo2, UserRound } from "lucide-react";
import { apiErrorMessage, estErreurApi } from "@/lib/api";
import { agirSurMission, confierMission, lireMission, type NoteMission } from "../api";
import type { MissionEtat, TypeMission } from "../hooks";
import { formatDate } from "@/lib/utils";
import FicheLogement, { type Logement } from "./FicheLogement";
import FichePiece, { type Piece } from "./FichePiece";
import FichePhotos, { type PhotosAjoutees } from "./FichePhotos";
import RendreOuConfier from "./RendreOuConfier";
import { Attente, Notes } from "./AttenteEtNotes";

interface Fiche {
  type: TypeMission;
  type_libelle: string;
  cible: string;
  titre: string;
  sous_titre: string;
  ville: string;
  mission: MissionEtat | null;
  droits: { prendre: boolean; liberer: boolean; confier?: boolean; attendre?: boolean; decider: boolean };
  notes?: NoteMission[];
  dernier_motif_liberation?: string;
  // Depending on the type
  logement?: Logement;
  early_visit?: { start: string } | null;
  controles?: Record<string, string>;
  max_photos?: number;
  piece?: Piece;
  photos?: PhotosAjoutees;
}

/** Page of a mission: who handles it, then the check itself (depending on the type). */
export default function FicheMissionPage() {
  const { type, cible } = useParams<{ type: string; cible: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [action, setAction] = useState(false);
  const [panneau, setPanneau] = useState<"relacher" | "confier" | null>(null);
  const cle = ["agent", "mission", type, cible];

  const { data, isLoading, error } = useQuery({
    queryKey: cle,
    queryFn: () => lireMission<Fiche>(type, cible),
    retry: false,
  });

  const agir = async (quoi: "prendre" | "liberer", motif?: string) => {
    setAction(true);
    try {
      await agirSurMission(type, cible, quoi, motif);
      toast.success(quoi === "prendre" ? "Mission prise : elle est à vous." : "Mission relâchée.");
      setPanneau(null);
      await queryClient.invalidateQueries({ queryKey: ["agent"] });
      if (quoi === "liberer") router.push("/agent/a-faire");
    } catch (err) {
      toast.error(apiErrorMessage(err));
      await queryClient.invalidateQueries({ queryKey: ["agent"] });
    } finally {
      setAction(false);
    }
  };

  const confier = async (agent: string) => {
    setAction(true);
    try {
      await confierMission(type, cible, agent);
      toast.success("Mission confiée : votre collègue est prévenu.");
      setPanneau(null);
      await queryClient.invalidateQueries({ queryKey: ["agent"] });
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setAction(false);
    }
  };

  const terminee = async (message: string) => {
    toast.success(message);
    await queryClient.invalidateQueries({ queryKey: ["agent"] });
    await queryClient.invalidateQueries({ queryKey: ["verification", "compteurs"] });
    router.push("/agent/missions");
  };

  if (isLoading) return <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="h-28 skeleton rounded-2xl" />)}</div>;

  if (error || !data) {
    const introuvable = estErreurApi(error) && error.response?.status === 404;
    return (
      <div className="bg-surface rounded-2xl border border-gray-100 p-8 text-center">
        <p className="font-heading font-bold text-dark">{introuvable ? "Cette mission n'est plus à faire" : "Impossible d'ouvrir cette mission"}</p>
        <p className="text-sm text-gray-500 mt-1">{introuvable ? "Elle a été traitée ou retirée entre-temps." : apiErrorMessage(error)}</p>
        <Link href="/agent/a-faire" className="inline-block mt-4 text-brand font-bold hover:underline">Voir les missions à faire</Link>
      </div>
    );
  }

  const { mission, droits } = data;

  return (
    <div>
      <button type="button" onClick={() => router.back()} className="flex items-center gap-1.5 text-sm font-semibold text-gray-500 hover:text-brand">
        <ArrowLeft size={16} aria-hidden /> Retour
      </button>
      <p className="text-[11px] font-bold uppercase tracking-wide text-gray-500 mt-4">{data.type_libelle}</p>
      <h1 className="font-heading font-bold text-2xl text-dark leading-tight">{data.titre}</h1>
      {(data.sous_titre || data.ville) && (
        <p className="text-sm text-gray-500 mt-1">{[data.sous_titre, data.ville].filter(Boolean).join(" · ")}</p>
      )}

      {/* Who handles it */}
      <div className="mt-5 mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-3 bg-surface border border-gray-100 shadow-xs">
        <p className="flex items-center gap-2 text-sm text-dark">
          <UserRound size={18} className="text-brand shrink-0" aria-hidden />
          <span>
            {!mission ? "Personne ne s'en occupe pour le moment."
              : mission.moi ? <>Vous vous en occupez depuis le {formatDate(mission.prise_le)}.</>
                : <><strong>{mission.agent?.nom ?? "Un agent"}</strong> s&apos;en occupe depuis le {formatDate(mission.prise_le)}.</>}
            {mission?.confiee_par && <span className="block text-xs text-gray-500">Confiée par {mission.confiee_par.nom}{mission.confiee_le ? ` le ${formatDate(mission.confiee_le)}` : ""}</span>}
          </span>
        </p>
        <div className="flex gap-2">
          {droits.prendre && (
            <button type="button" onClick={() => agir("prendre")} disabled={action}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-60">
              <Hand size={16} aria-hidden /> Je m&apos;en occupe
            </button>
          )}
          {droits.confier && (
            <button type="button" onClick={() => setPanneau(panneau === "confier" ? null : "confier")} disabled={action} aria-expanded={panneau === "confier"}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-bold text-dark disabled:opacity-60">
              <Send size={16} aria-hidden /> {mission ? "Confier" : "Attribuer"}
            </button>
          )}
          {droits.liberer && (
            <button type="button" onClick={() => setPanneau(panneau === "relacher" ? null : "relacher")} disabled={action} aria-expanded={panneau === "relacher"}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-bold text-dark disabled:opacity-60">
              <Undo2 size={16} aria-hidden /> Relâcher
            </button>
          )}
        </div>
      </div>

      {panneau && (
        <RendreOuConfier mode={panneau} agentActuel={mission?.agent?.id} envoi={action}
          onRelacher={(motif) => agir("liberer", motif)} onConfier={confier} onFermer={() => setPanneau(null)} />
      )}

      {mission && (
        <Attente type={type} cible={cible} attente={mission.attente ?? null} peut={!!droits.attendre}
          onChange={() => queryClient.invalidateQueries({ queryKey: ["agent"] })} />
      )}

      {!mission && data.dernier_motif_liberation && (
        <p className="mb-5 flex items-start gap-2 text-sm bg-blue-50 text-blue-900 rounded-2xl px-4 py-3">
          <Info size={16} aria-hidden className="shrink-0 mt-0.5" /> Relâchée par l&apos;agent précédent : « {data.dernier_motif_liberation} »
        </p>
      )}

      {!droits.decider && (
        <p className="mb-5 text-sm bg-amber-50 text-amber-900 rounded-2xl px-4 py-3">
          Lecture seule : seul l&apos;agent qui s&apos;en occupe (ou un administrateur) peut décider.
        </p>
      )}

      {data.type === "logement" && data.logement && (
        <FicheLogement logement={data.logement} earlyVisit={data.early_visit ?? null} controlesLibelles={data.controles ?? {}} maxPhotos={data.max_photos ?? 10}
          peutDecider={droits.decider} onTerminee={terminee} />
      )}
      {data.type === "piece" && data.piece && (
        <FichePiece piece={data.piece} controlesLibelles={data.controles ?? {}} peutDecider={droits.decider} onTerminee={terminee} />
      )}
      {data.type === "photos" && data.photos && (
        <FichePhotos photos={data.photos} controlesLibelles={data.controles ?? {}} peutDecider={droits.decider} onTerminee={terminee} />
      )}
      <Notes type={type} cible={cible} notes={data.notes ?? []} onChange={() => queryClient.invalidateQueries({ queryKey: cle })} />
    </div>
  );
}

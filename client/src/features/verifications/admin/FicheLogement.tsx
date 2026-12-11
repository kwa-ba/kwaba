"use client";

import { useState } from "react";
import { toast } from "sonner";
import { CalendarClock, Camera, CheckCircle2, FileText, MapPin, Phone, XCircle } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { deciderVisite } from "../api";
import { cn, formatPrice, libelleType } from "@/lib/utils";
import Visionneuse from "@/components/ui/Visionneuse";
import { ouvrirPiece } from "./documents";
import { useTranslations } from "next-intl";
import { libellePiece } from "@/features/hebergements";
import PositionSurPlace from "./PositionSurPlace";
import { champsPosition, type PositionMesuree } from "./position";
import GrilleProduits from "./GrilleProduits";
import { hasGrids, verdictsComplete, verdictsToSend, type ProductGrids, type Verdicts } from "./productChecks";

const PLANNED = new Intl.DateTimeFormat("fr-FR", { timeZone: "Africa/Lome", weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

export interface Logement {
  id: string;
  name: string;
  type: string;
  city: string;
  location: string;
  /** How to find the place ("Derrière le CHU…") */
  point_repere: string;
  /** Exact position placed by the host, for the visit */
  position: { lat: number; lng: number } | null;
  description: string;
  price_per_night: number;
  max_guests: number;
  amenities: string[];
  photos: string[];
  /** Room of each photo, to compare with the place */
  legendes_photos?: Record<string, string>;
  modifiee_apres_verification: boolean;
  cree_le: string;
  /** What the products ask to check at this visit (ADR-060): an Évasion offer, for example. */
  checks?: ProductGrids;
  hote: {
    id: string;
    nom: string;
    email: string;
    telephone: string | null;
    /** copie: false for the documents verified before they were kept */
    piece: { statut: "absente" | "soumise" | "verifiee" | "refusee"; type_libelle?: string; motif_refus?: string; copie?: boolean };
  };
}

const PIECE: Record<Logement["hote"]["piece"]["statut"], { libelle: string; classe: string }> = {
  absente: { libelle: "Pièce d'identité pas encore envoyée", classe: "bg-red-50 text-red-700" },
  soumise: { libelle: "Pièce d'identité à contrôler", classe: "bg-amber-50 text-amber-800" },
  verifiee: { libelle: "Identité déjà vérifiée", classe: "bg-green-50 text-green-700" },
  refusee: { libelle: "Pièce d'identité refusée, à renvoyer", classe: "bg-red-50 text-red-700" },
};

/** Visit of a listing: the listing to compare, the checklist, the photos taken on site, the decision. */
export default function FicheLogement({ logement, controlesLibelles, maxPhotos, peutDecider, onTerminee, earlyVisit }: {
  logement: Logement;
  earlyVisit?: { start: string } | null;
  controlesLibelles: Record<string, string>;
  maxPhotos: number;
  peutDecider: boolean;
  onTerminee: (message: string) => void;
}) {
  const [controles, setControles] = useState<Record<string, boolean>>({});
  const [commentaire, setCommentaire] = useState("");
  const [earlyReason, setEarlyReason] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);
  const [position, setPosition] = useState<PositionMesuree | null>(null);
  const [envoi,setEnvoi] = useState<"validee" | "refusee" | null>(null);
  const [verdicts, setVerdicts] = useState<Verdicts>({});
  const grilles = logement.checks ?? {};
  // The agent is on site: every product item is judged before the listing is published
  const verdictsDonnes = verdictsComplete(grilles, verdicts);

  const tPieces = useTranslations("pieces");
  const tVisionneuse = useTranslations("visionneuse");
  // The cover also appears in the gallery: each photo only once
  const galerie = Array.from(new Set(logement.photos));
  const legende = (url: string) => (logement.legendes_photos?.[url] ? libellePiece(logement.legendes_photos[url], tPieces) : undefined);
  // Photo open in the full-screen viewer, to go from one to the next on the phone during the visit
  const [photoAgrandie, setPhotoAgrandie] = useState<number | null>(null);
  const toutCoche = Object.keys(controlesLibelles).every((cle) => controles[cle]);
  const piece = PIECE[logement.hote.piece.statut];
  // Verified: shown again at the visit, to compare with the person met
  const pieceVisible = logement.hote.piece.copie && ["soumise", "verifiee"].includes(logement.hote.piece.statut);
  const telephone = logement.hote.telephone?.replace(/[^\d+]/g, "");
  const destination = logement.position ? `${logement.position.lat},${logement.position.lng}` : `${logement.location}, ${logement.city}`;
  const carte = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(destination)}`;

  const decider = async (decision: "validee" | "refusee") => {
    if (decision === "refusee" && commentaire.trim().length < 10) {
      toast.error("Expliquez à l'hôte le motif du refus (10 caractères au moins).");
      return;
    }
    if (earlyVisit && earlyReason.trim().length < 5) {
      toast.error("Indiquez pourquoi vous décidez avant la visite prévue (5 caractères au moins).");
      return;
    }
    if (decision === "validee" && !window.confirm(`Publier « ${logement.name} » ?`)) return;
    setEnvoi(decision);
    const donnees = new FormData();
    donnees.append("decision", decision);
    donnees.append("controles", JSON.stringify(controles));
    donnees.append("commentaire", commentaire);
    if (earlyVisit) donnees.append("early_reason", earlyReason);
    // A refused listing is not published: its products' verdicts would mean nothing
    if (decision === "validee" && hasGrids(grilles)) donnees.append("checks", JSON.stringify(verdictsToSend(verdicts)));
    photos.forEach((photo) => donnees.append("photos", photo));
    if (position) Object.entries(champsPosition(position)).forEach(([cle, valeur]) => donnees.append(cle, valeur));
    try {
      await deciderVisite(logement.id, donnees);
      onTerminee(decision === "validee" ? "Annonce publiée, l'hôte est prévenu." : "Refus envoyé à l'hôte.");
    } catch (err) {
      toast.error(apiErrorMessage(err));
      setEnvoi(null);
    }
  };

  return (
    <div className="space-y-4">
      <section className="bg-background rounded-2xl border border-gray-100 shadow-xs p-4 space-y-3">
        <h2 className="text-xs font-bold uppercase tracking-wide text-gray-500">Hôte</h2>
        <p className="font-semibold text-dark">{logement.hote.nom} <span className="font-normal text-gray-500 break-all">· {logement.hote.email}</span></p>
        <div className="grid grid-cols-2 sm:flex sm:flex-wrap gap-2">
          {telephone && (
            <>
              <a href={`tel:${telephone}`} className="flex items-center justify-center gap-1.5 px-3 py-3 rounded-xl bg-gray-100 text-sm font-semibold text-dark"><Phone size={16} aria-hidden /> Appeler</a>
              <a href={`https://wa.me/${telephone.replace("+", "")}`} target="_blank" rel="noopener noreferrer" className="flex items-center justify-center px-3 py-3 rounded-xl bg-green-50 text-sm font-semibold text-green-700">WhatsApp</a>
            </>
          )}
          <a href={carte} target="_blank" rel="noopener noreferrer" className="col-span-2 flex items-center justify-center gap-1.5 px-3 py-3 rounded-xl bg-primary/10 text-sm font-bold text-brand"><MapPin size={16} aria-hidden /> Itinéraire</a>
        </div>
        <div className={cn("flex items-center justify-between gap-2 rounded-xl px-3 py-2 text-sm", piece.classe)}>
          <span>{piece.libelle}{logement.hote.piece.type_libelle ? ` (${logement.hote.piece.type_libelle})` : ""}</span>
          {pieceVisible && (
            <button onClick={() => ouvrirPiece(logement.hote.id)} className="flex items-center gap-1 font-bold underline"><FileText size={15} aria-hidden /> Voir</button>
          )}
        </div>
        {logement.hote.piece.statut === "verifiee" && (
          <p className="text-xs text-gray-500">
            {pieceVisible
              ? "Sur place, comparez la personne rencontrée à cette pièce."
              : "Pas de copie de la pièce (vérifiée quand Kwa-Ba ne les gardait pas) : demandez à voir l'original sur place."}
          </p>
        )}
      </section>

      <section className="bg-background rounded-2xl border border-gray-100 shadow-xs p-4 space-y-2">
        <h2 className="text-xs font-bold uppercase tracking-wide text-gray-500">Annonce à comparer au logement</h2>
        <p className="text-sm text-dark">{libelleType(logement.type, "fr")} · {logement.max_guests} voyageurs · {formatPrice(logement.price_per_night)} / nuit</p>
        <p className="text-sm text-gray-600">{logement.location ? `${logement.location}, ` : ""}{logement.city}</p>
        {logement.point_repere && <p className="text-sm text-dark">Point de repère : {logement.point_repere}</p>}
        {logement.amenities.length > 0 && <p className="text-sm text-gray-600">Équipements annoncés : {logement.amenities.join(", ")}</p>}
        {logement.description && <p className="text-sm text-gray-600 whitespace-pre-line">{logement.description}</p>}
        <div className="flex gap-2 overflow-x-auto pb-1">
          {galerie.map((url, i) => (
            <button key={url} type="button" onClick={() => setPhotoAgrandie(i)} className="group shrink-0 text-left cursor-zoom-in focus-visible:outline-hidden"
              aria-label={tVisionneuse("agrandir", { photo: `${logement.name}, photo ${i + 1}` })}>
              {/* Focus drawn inside the thumbnail: the scrolling row cuts what is outside */}
              <img src={url} alt="" className="w-32 h-24 object-cover rounded-lg group-focus-visible:outline-solid group-focus-visible:outline-[3px] group-focus-visible:outline-offset-[-3px] group-focus-visible:outline-primary" />
              {legende(url) && <span className="block text-xs text-gray-600 mt-1">{legende(url)}</span>}
            </button>
          ))}
        </div>
      </section>
      {photoAgrandie !== null && (
        <Visionneuse photos={galerie} depart={photoAgrandie} nom={logement.name} legende={legende} onClose={() => setPhotoAgrandie(null)} />
      )}

      <section className="bg-background rounded-2xl border border-gray-100 shadow-xs p-4 space-y-3">
        <h2 className="text-xs font-bold uppercase tracking-wide text-gray-500">Contrôles sur place</h2>
        {Object.entries(controlesLibelles).map(([cle, libelle]) => (
          <label key={cle} className="flex items-start gap-3 bg-gray-50 rounded-xl px-3 py-3.5 text-sm text-dark">
            <input type="checkbox" checked={!!controles[cle]} disabled={!peutDecider}
              onChange={(e) => setControles((c) => ({ ...c, [cle]: e.target.checked }))} className="mt-0.5 w-5 h-5 accent-primary shrink-0" />
            {libelle}
          </label>
        ))}

        <label className="block pt-1">
          <span className="text-xs font-bold uppercase tracking-wide text-gray-500">Photos prises sur place (facultatif, {maxPhotos} au plus)</span>
          <span className="mt-2 flex items-center justify-center gap-2 px-4 py-4 rounded-xl border border-dashed border-gray-300 text-sm font-semibold text-gray-600">
            <Camera size={20} aria-hidden /> {photos.length ? `${photos.length} photo(s) sélectionnée(s)` : "Prendre ou choisir des photos"}
          </span>
          <input type="file" accept="image/*" capture="environment" multiple className="sr-only" disabled={!peutDecider}
            onChange={(e) => setPhotos(Array.from(e.target.files ?? []).slice(0, maxPhotos))} />
        </label>
        <PositionSurPlace pointHote={logement.position} valeur={position} onChange={setPosition} desactive={!peutDecider || !!envoi} />
        <label className="block">
          <span className="text-xs font-bold uppercase tracking-wide text-gray-500">Commentaire (obligatoire en cas de refus : il est envoyé à l&apos;hôte)</span>
          <textarea value={commentaire} onChange={(e) => setCommentaire(e.target.value)} rows={3} maxLength={2000} disabled={!peutDecider}
            className="mt-2 w-full px-4 py-3 border border-gray-200 rounded-xl text-base sm:text-sm focus:outline-hidden focus:ring-2 focus:ring-primary/20 focus:border-primary"
            placeholder="Ex. : la piscine annoncée n'existe pas ; les photos montrent un autre logement…" />
        </label>
      </section>

      {hasGrids(grilles) && <GrilleProduits grids={grilles} verdicts={verdicts} desactive={!peutDecider || !!envoi} onChange={setVerdicts} />}

      {peutDecider && earlyVisit && (
        <section className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
          <p className="flex items-start gap-2 text-sm font-semibold text-amber-900">
            <CalendarClock size={18} aria-hidden className="shrink-0 mt-0.5" />
            Une visite est prévue avec l&apos;hôte le {PLANNED.format(new Date(earlyVisit.start))}. Si vous décidez maintenant, le créneau est libéré.
          </p>
          <label className="block mt-3">
            <span className="text-xs font-bold uppercase tracking-wide text-amber-900">Pourquoi décider avant la visite ? (obligatoire)</span>
            <textarea value={earlyReason} onChange={(e) => setEarlyReason(e.target.value)} rows={2} maxLength={500}
              className="mt-2 w-full px-4 py-3 border border-amber-200 rounded-xl bg-surface text-base sm:text-sm focus:outline-hidden focus:ring-2 focus:ring-primary/20 focus:border-primary"
              placeholder="Ex. : visite faite plus tôt avec l'hôte, qui était disponible" />
          </label>
        </section>
      )}

      {peutDecider && (
        <div className="grid grid-cols-2 gap-3">
          <button onClick={() => decider("refusee")} disabled={!!envoi} className="flex items-center justify-center gap-2 py-4 rounded-xl border border-red-200 bg-surface text-red-700 font-bold disabled:opacity-50">
            <XCircle size={18} aria-hidden /> {envoi === "refusee" ? "Envoi…" : "Refuser"}
          </button>
          <button onClick={() => decider("validee")} disabled={!!envoi || !toutCoche || !verdictsDonnes || logement.hote.piece.statut === "absente" || logement.hote.piece.statut === "refusee"}
            title={!toutCoche ? "Cochez tous les contrôles pour valider" : !verdictsDonnes ? "Donnez un verdict pour chaque offre à contrôler" : undefined}
            className="flex items-center justify-center gap-2 py-4 rounded-xl bg-primary text-white font-bold disabled:opacity-40">
            <CheckCircle2 size={18} aria-hidden /> {envoi === "validee" ? "Envoi…" : "Valider et publier"}
          </button>
        </div>
      )}
    </div>
  );
}

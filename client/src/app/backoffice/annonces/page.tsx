"use client";

import { modifierAnnonceAdmin, restaurerAnnonce, supprimerAnnonceAdmin } from "@/features/hebergements/api";
import { useDroitsAdmin } from "@/features/users";
import { VISIT_BLOCKER_LABELS } from "@/features/verifications";
import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, ExternalLink } from "lucide-react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { FALLBACK_IMAGE, formatDate, formatPrice, TYPE_LABELS } from "@/lib/utils";
import { PAGE_SIZE, useAdminList, useDebounced } from "@/lib/useAdminList";
import AdminTable, { ActionButton, Pagination, Pill, SearchInput, type Colonne } from "@/components/backoffice/AdminTable";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import RatingBadge from "@/components/ui/RatingBadge";
import Select from "@/components/ui/Select";
import type { AdminHebergement } from "@/types/api/admin";

const VISIBILITE = [
  { value: "", label: "Toutes" },
  { value: "true", label: "Visibles" },
  { value: "false", label: "Masquées" },
];
const VERIFICATION = [
  { value: "", label: "Toutes" },
  { value: "verifiee", label: "Vérifiées" },
  { value: "en_attente", label: "À vérifier" },
  { value: "refusee", label: "Refusées" },
];
const ARCHIVAGE = [
  { value: "", label: "Actives" },
  { value: "true", label: "Supprimées" },
];

function Annonces() {
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const [q, setQ] = useState(searchParams.get("q") ?? "");
  const [visible, setVisible] = useState(searchParams.get("visible") ?? "");
  const [statut, setStatut] = useState(searchParams.get("statut") ?? "");
  const [archivees, setArchivees] = useState(searchParams.get("archivees") ?? "");
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const recherche = useDebounced(q);
  const { data: droits } = useDroitsAdmin();
  const canValidateWithoutVisit = !!droits?.permissions.includes("validate_without_visit");

  const { data, isLoading, isFetching, isError, refetch, page, setPage } = useAdminList<AdminHebergement>("hebergements", { q: recherche, visible, statut, archivees });

  const executer = async (requete: Promise<unknown>, succes: string) => {
    try {
      await requete;
      toast.success(succes);
      queryClient.invalidateQueries({ queryKey: ["admin"] });
    } catch (err) {
      toast.error(apiErrorMessage(err));
      throw err;
    }
  };

  const colonnes: Colonne<AdminHebergement>[] = [
    {
      titre: "Annonce", masquerMobile: true,
      cellule: (h) => (
        <div className="flex items-center gap-3 min-w-0">
          <img src={h.image_url || FALLBACK_IMAGE} alt="" className="w-14 h-11 rounded-lg object-cover shrink-0" />
          <div className="min-w-0">
            <p className="font-semibold text-dark truncate flex items-center gap-1">
              {h.name} {h.est_verifie && <BadgeCheck size={14} className="text-secondary shrink-0" aria-label="Vérifiée par Kwa-Ba" />}
            </p>
            <p className="text-xs text-muted truncate">{TYPE_LABELS[h.type] ?? h.type} · {h.city}</p>
          </div>
        </div>
      ),
    },
    { titre: "Hôte", cellule: (h) => <div className="text-xs min-w-0"><p className="text-dark font-medium truncate">{h.host.nom}</p><p className="text-muted truncate">{h.host.email}</p></div> },
    { titre: "Prix / nuit", cellule: (h) => <span className="whitespace-nowrap tabular-nums">{formatPrice(h.price_per_night)}</span> },
    { titre: "Note", cellule: (h) => <RatingBadge rating={h.rating} count={h.review_count} variant="full" className="whitespace-nowrap" /> },
    {
      titre: "Statut",
      cellule: (h) => (
        h.archivee_le ? <Pill ton="rouge">Supprimée le {formatDate(h.archivee_le)}</Pill> : <div className="flex flex-col items-start gap-1">
          <Pill ton={h.is_available ? "vert" : "gris"}>{h.is_available ? "Visible" : "Masquée"}</Pill>
          {!h.est_verifie && <Pill ton={h.statut_verification === "refusee" ? "rouge" : "orange"}>{h.statut_verification === "refusee" ? "Refusée" : "À vérifier"}</Pill>}
          {/* Not in the agents' visit queue, and why (ADR-064) */}
          {h.visit_blocker && <Pill ton="gris">Bloquée : {VISIT_BLOCKER_LABELS[h.visit_blocker]}</Pill>}
          {h.est_verifie && h.validated_without_visit_at && (
            <span title={`Le ${formatDate(h.validated_without_visit_at)} : ${h.validated_without_visit_reason}`}><Pill ton="orange">Sans visite</Pill></span>
          )}
        </div>
      ),
    },
    { titre: "Créée le", className: "hidden 2xl:table-cell", cellule: (h) => <span className="text-xs text-gray-600 whitespace-nowrap">{formatDate(h.created_at)}</span> },
  ];

  const actions = (h: AdminHebergement) => h.archivee_le ? (
    <ActionButton onClick={() => setConfirmation({
      titre: "Restaurer l'annonce",
      message: <><strong>{h.name}</strong> réapparaîtra dans le back-office et dans l&apos;espace de son hôte, masquée : elle ne sera visible sur le site qu&apos;une fois republiée. Les réservations annulées lors de la suppression restent annulées.</>,
      libelle: "Restaurer",
      action: () => executer(restaurerAnnonce(h.id), "Annonce restaurée"),
    })}>Restaurer</ActionButton>
  ) : (
    <>
      <Link href={`/hebergements/${h.id}`} target="_blank" aria-label={`Voir l'annonce ${h.name} sur le site (nouvel onglet)`} className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-gray-200 text-dark hover:bg-gray-50 flex items-center gap-1">
        Voir <ExternalLink size={12} />
      </Link>
      {h.est_verifie ? (
        <ActionButton onClick={() => setConfirmation({
          titre: "Retirer la validation",
          message: <><strong>{h.name}</strong> sera retirée du site et repassera en attente de vérification. L&apos;hôte sera invité à réserver une visite.</>,
          libelle: "Retirer la validation",
          danger: true,
          action: () => executer(modifierAnnonceAdmin(h.id, { est_verifie: false }), "Annonce remise en vérification"),
        })}>Retirer validation</ActionButton>
      ) : canValidateWithoutVisit && (
        <ActionButton onClick={() => setConfirmation({
          titre: "Valider sans visite",
          message: <>Normalement, un agent valide l&apos;annonce après sa visite. <strong>{h.name}</strong> sera publiée avec le badge « Vérifié par Kwa-Ba » et marquée « Sans visite » dans le back-office. Si une visite est prévue, elle est annulée et l&apos;agent comme l&apos;hôte sont prévenus.</>,
          libelle: "Valider sans visite",
          motif: true,
          option: { label: "Conserver la visite prévue", help: "Elle devient un contrôle a posteriori : sur place, l'agent conclut « conforme » ou « non conforme », ce qui retire l'annonce du site." },
          action: (motif, keepVisit) => executer(modifierAnnonceAdmin(h.id, { est_verifie: true, motif, keep_visit: keepVisit }), "Annonce validée sans visite"),
        })}>Valider sans visite</ActionButton>
      )}
      <ActionButton onClick={() => setConfirmation({
        titre: h.is_available ? "Masquer l'annonce" : "Republier l'annonce",
        message: h.is_available
          ? <><strong>{h.name}</strong> n&apos;apparaîtra plus dans les recherches. Les réservations existantes sont conservées.</>
          : <><strong>{h.name}</strong> sera de nouveau visible par les voyageurs{h.est_verifie ? "" : ", dès qu'elle aura été vérifiée"}.</>,
        libelle: h.is_available ? "Masquer" : "Republier",
        action: () => executer(modifierAnnonceAdmin(h.id, { is_available: !h.is_available }), h.is_available ? "Annonce masquée" : "Annonce republiée"),
      })}>{h.is_available ? "Masquer" : "Republier"}</ActionButton>
      <ActionButton danger onClick={() => setConfirmation({
        titre: "Supprimer l'annonce",
        message: <>Supprimer <strong>{h.name}</strong> ? Elle disparaîtra du site et du back-office, et ses réservations en attente de paiement seront annulées. Ses réservations, avis et conversations sont conservés. Action irréversible depuis le back-office.</>,
        libelle: "Supprimer", danger: true, motif: true,
        action: (motif) => executer(supprimerAnnonceAdmin(h.id, motif), "Annonce supprimée"),
      })}>Supprimer</ActionButton>
    </>
  );

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading font-bold text-2xl sm:text-3xl text-dark">Annonces</h1>
        <p className="text-muted text-sm mt-1">{data ? `${data.count} annonce${data.count > 1 ? "s" : ""}` : "…"}</p>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <SearchInput value={q} onChange={setQ} placeholder="Nom, ville, quartier ou email de l'hôte" />
        <Select label="Visibilité" value={visible} onChange={setVisible} options={VISIBILITE} className="sm:w-44" icon={<span className="text-xs text-muted shrink-0">Visibilité</span>} />
        <Select label="Vérification" value={statut} onChange={setStatut} options={VERIFICATION} className="sm:w-48" icon={<span className="text-xs text-muted shrink-0">Vérification</span>} />
        <Select label="Annonces" value={archivees} onChange={setArchivees} options={ARCHIVAGE} className="sm:w-48" icon={<span className="text-xs text-muted shrink-0">Annonces</span>} />
      </div>

      <AdminTable
        colonnes={colonnes} lignes={data?.results} cle={(h) => h.id} actions={actions}
        titreMobile={(h) => colonnes[0].cellule(h)}
        chargement={isLoading || isFetching} erreur={isError} onReessayer={refetch}
      />
      {data && <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={setPage} />}
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}

export default function AnnoncesPage() {
  return <Suspense><Annonces /></Suspense>;
}

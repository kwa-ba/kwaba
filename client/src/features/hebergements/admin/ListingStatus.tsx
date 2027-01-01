import { Pill } from "@/components/backoffice/AdminTable";
import { VISIT_BLOCKER_LABELS } from "@/features/verifications";
import { formatDate } from "@/lib/utils";
import type { AdminHebergement } from "@/types/api/admin";
import type { OfflineReason } from "../offlineReasons";

const OFFLINE_REASONS: Record<OfflineReason, { label: string; tone: "rouge" | "orange" | "gris" }> = {
  pending_review: { label: "à vérifier", tone: "orange" },
  refused: { label: "refusée", tone: "rouge" },
  agreement_unsigned: { label: "contrat à signer", tone: "orange" },
  hidden: { label: "masquée", tone: "gris" },
  host_inactive: { label: "compte désactivé", tone: "rouge" },
  prelaunch: { label: "pré-lancement", tone: "gris" },
  archived: { label: "supprimée", tone: "rouge" },
};

/** Back-office status of a listing: online, or every reason why travellers do not see it (ADR-094). */
export default function ListingStatus({ listing }: { listing: AdminHebergement }) {
  if (listing.archivee_le) return <Pill ton="rouge">Supprimée le {formatDate(listing.archivee_le)}</Pill>;

  return (
    <div className="flex flex-col items-start gap-1">
      {listing.offline_reasons.length === 0 && <Pill ton="vert">En ligne</Pill>}
      {listing.offline_reasons.map((reason) => (
        <Pill key={reason} ton={OFFLINE_REASONS[reason].tone}>Hors ligne : {OFFLINE_REASONS[reason].label}</Pill>
      ))}
      {/* Not in the agents' visit queue, and why (ADR-064) */}
      {listing.visit_blocker && <Pill ton="gris">Visite bloquée : {VISIT_BLOCKER_LABELS[listing.visit_blocker]}</Pill>}
      {listing.est_verifie && listing.validated_without_visit_at && (
        <span title={`Le ${formatDate(listing.validated_without_visit_at)} : ${listing.validated_without_visit_reason}`}>
          <Pill ton="orange">Sans visite</Pill>
        </span>
      )}
    </div>
  );
}

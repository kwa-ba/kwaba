import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { AdminHebergement } from "@/types/api/admin";
import ListingStatus from "./ListingStatus";

vi.mock("@/features/verifications", () => ({ VISIT_BLOCKER_LABELS: { identite_absente: "pièce d'identité non envoyée" } }));

const listing = (fields: Partial<AdminHebergement>) =>
  ({ archivee_le: null, offline_reasons: [], visit_blocker: null, est_verifie: true, validated_without_visit_at: null, ...fields }) as AdminHebergement;
const text = (fields: Partial<AdminHebergement>) =>
  renderToStaticMarkup(<ListingStatus listing={listing(fields)} />).replace(/<[^>]+>/g, "|");

describe("ListingStatus", () => {
  it("says a listing is online when nothing keeps it off the site", () => {
    expect(text({})).toContain("En ligne");
  });

  it("gives every reason, and never says online at the same time", () => {
    const shown = text({ offline_reasons: ["pending_review", "agreement_unsigned"] });
    expect(shown).toContain("Hors ligne : à vérifier");
    expect(shown).toContain("Hors ligne : contrat à signer");
    expect(shown).not.toContain("En ligne");
  });

  it("only says deleted for a deleted listing", () => {
    const shown = text({ archivee_le: "2027-01-01T10:00:00Z", offline_reasons: ["hidden", "archived"] });
    expect(shown).toContain("Supprimée le");
    expect(shown).not.toContain("Hors ligne");
  });
});

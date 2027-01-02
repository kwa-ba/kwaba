import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { LegalDocumentPage, LegalDocumentUnavailable, type LegalDocumentCode } from "@/features/legal";
import { readPublicDocument } from "@/features/legal/server";
import type { ReglagesSite } from "@/lib/modules";
import { langueDe, lireApi, metadataPage } from "@/lib/seo";
import { emptyVariables } from "./emptyVariables";
import { tauxCgv } from "./rates";
import { legalVariables } from "./variables";

/** For each document edited in the back-office: its public page, its title and what an announced version means for the
 * customer (keys of "legal"). */
const PAGES = {
  terms_of_sale: { path: "/cgv", titleKey: "titres.cgv", upcomingKey: "versionAcceptee" },
  terms_of_use: { path: "/cgu", titleKey: "titres.cgu", upcomingKey: "refusVersion" },
  privacy_policy: { path: "/confidentialite", titleKey: "titres.confidentialite", upcomingKey: "refusVersion" },
  legal_notice: { path: "/mentions-legales", titleKey: "titres.mentions", upcomingKey: null },
} as const satisfies Record<LegalDocumentCode, { path: string; titleKey: string; upcomingKey: string | null }>;

export async function legalPageMetadata(code: LegalDocumentCode, params: Promise<{ locale: string }>): Promise<Metadata> {
  const locale = langueDe((await params).locale);
  const t = await getTranslations({ locale, namespace: "legal" });
  return metadataPage({ locale, chemin: PAGES[code].path, titre: t(PAGES[code].titleKey) });
}

/** The version in force of a document, published from the back-office (ADR-067, ADR-097), in French or English (the
 * French version is authoritative). Rates and company numbers are the ones of the settings. */
export default async function PublishedLegalPage({ code }: { code: LegalDocumentCode }) {
  const locale = langueDe(await getLocale());
  const [rates, document, settings, t] = await Promise.all([
    tauxCgv(locale), readPublicDocument(code, locale), lireApi<ReglagesSite>("/v1/site/", 300),
    getTranslations({ locale, namespace: "legal" }),
  ]);
  const { titleKey, upcomingKey } = PAGES[code];
  const title = t(titleKey);
  if (!document) return <LegalDocumentUnavailable title={title} />;
  return (
    <LegalDocumentPage title={title} document={document} variables={legalVariables(locale, rates, title)}
      emptyVariables={emptyVariables(settings)} upcomingNote={upcomingKey ? t(upcomingKey) : undefined} />
  );
}

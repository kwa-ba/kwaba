import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { EstablishmentTermsPlaceholder } from "@/features/evasion";
import { LegalDocumentPage, LegalDocumentUnavailable } from "@/features/legal";
import { readPublicDocument } from "@/features/legal/server";
import { langueDe, metadataPage } from "@/lib/seo";
import { tauxCgv } from "./taux";
import { variablesCgv } from "./variables";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const locale = langueDe((await params).locale);
  const t = await getTranslations({ locale, namespace: "legal.titres" });
  return metadataPage({ locale, chemin: "/cgv", titre: t("cgv") });
}

/** Legal page: the version in force, published from the back-office (ADR-067), in French or English (the French
 * version is authoritative). The fee rates are the ones set in the back-office. */
export default async function Page() {
  const locale = langueDe(await getLocale());
  const [taux, document, t] = await Promise.all([
    tauxCgv(locale), readPublicDocument("terms_of_sale", locale), getTranslations({ locale, namespace: "legal.titres" }),
  ]);
  return (
    <>
      {document
        ? <LegalDocumentPage title={t("cgv")} document={document} variables={variablesCgv(locale, taux, t("cgv"))} />
        : <LegalDocumentUnavailable title={t("cgv")} />}
      <EstablishmentTermsPlaceholder />
    </>
  );
}

import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { EstablishmentTermsPlaceholder } from "@/features/evasion";
import { LegalDocumentPage } from "@/features/legal";
import { readPublicDocument } from "@/features/legal/server";
import { langueDe, metadataPage } from "@/lib/seo";
import ContenuEn from "./en";
import ContenuFr from "./fr";
import { tauxCgv } from "./taux";
import { variablesCgv } from "./variables";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const locale = langueDe((await params).locale);
  const t = await getTranslations({ locale, namespace: "legal.titres" });
  return metadataPage({ locale, chemin: "/cgv", titre: t("cgv") });
}

/** Legal page: the version published from the back-office (ADR-067), in French or English (the French version is
 * authoritative). Until the first publication, the text written in the code. The fee rates are the ones set in the
 * back-office. */
export default async function Page() {
  const locale = langueDe(await getLocale());
  const [taux, publiee, t] = await Promise.all([
    tauxCgv(locale), readPublicDocument("terms_of_sale", locale), getTranslations({ locale, namespace: "legal.titres" }),
  ]);
  const contenu = publiee
    ? <LegalDocumentPage title={t("cgv")} document={publiee} variables={variablesCgv(locale, taux, t("cgv"))} />
    : locale === "en" ? <ContenuEn taux={taux} /> : <ContenuFr taux={taux} />;
  return (
    <>
      {contenu}
      <EstablishmentTermsPlaceholder />
    </>
  );
}

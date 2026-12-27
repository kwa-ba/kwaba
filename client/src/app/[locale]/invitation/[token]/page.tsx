import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { InvitationPage } from "@/features/billetterie";
import { langueDe, METADATA_PRIVEE } from "@/lib/seo";

type Params = { params: Promise<{ locale: string; token: string }>; searchParams: Promise<{ ecouter?: string }> };

/** The address is personal: neither its preview in a message nor its title says who is invited, or to what. */
export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const t = await getTranslations({ locale: langueDe((await params).locale), namespace: "invitation" });
  return { ...METADATA_PRIVEE, title: t("titre"), description: t("description"), referrer: "no-referrer" };
}

export default async function Page({ params, searchParams }: Params) {
  return <InvitationPage token={decodeURIComponent((await params).token)} easy={(await searchParams).ecouter === "1"} />;
}

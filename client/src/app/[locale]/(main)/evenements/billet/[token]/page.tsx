import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { TicketPage } from "@/features/billetterie";
import { langueDe, METADATA_PRIVEE } from "@/lib/seo";

type Params = { params: Promise<{ locale: string; token: string }> };

/** The address is a secret, like the one of an order. */
export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const t = await getTranslations({ locale: langueDe((await params).locale), namespace: "evenements.billet" });
  return { ...METADATA_PRIVEE, title: t("titre"), referrer: "no-referrer" };
}

export default async function Page({ params }: Params) {
  return <TicketPage token={decodeURIComponent((await params).token)} />;
}

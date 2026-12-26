import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { OrderPage } from "@/features/billetterie";
import { langueDe, METADATA_PRIVEE } from "@/lib/seo";

type Params = { params: Promise<{ locale: string; token: string }> };

/** The address is a secret: never indexed, and not told to the sites opened from this page. */
export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const t = await getTranslations({ locale: langueDe((await params).locale), namespace: "evenements.commande" });
  return { ...METADATA_PRIVEE, title: t("titre"), referrer: "no-referrer" };
}

export default async function Page({ params }: Params) {
  return <OrderPage token={decodeURIComponent((await params).token)} />;
}

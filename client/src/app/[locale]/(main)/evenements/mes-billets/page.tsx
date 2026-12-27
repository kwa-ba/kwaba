import { setRequestLocale } from "next-intl/server";
import { LostTicketsPage } from "@/features/billetterie";
import { langueDe, metadataTraduite } from "@/lib/seo";

type Params = { params: Promise<{ locale: string }> };

export function generateMetadata({ params }: Params) {
  return metadataTraduite(params, "evenements.perdus", "/evenements/mes-billets");
}

export default async function Page({ params }: Params) {
  setRequestLocale(langueDe((await params).locale));
  return <LostTicketsPage />;
}

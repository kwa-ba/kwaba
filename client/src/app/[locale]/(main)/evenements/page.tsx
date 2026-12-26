import { setRequestLocale } from "next-intl/server";
import { EventsPage, type PublicEvent } from "@/features/billetterie";
import { langueDe, lireApi, metadataTraduite } from "@/lib/seo";

type Params = { params: Promise<{ locale: string }> };

export function generateMetadata({ params }: Params) {
  return metadataTraduite(params, "evenements", "/evenements");
}

export default async function Page({ params }: Params) {
  setRequestLocale(langueDe((await params).locale));
  const events = await lireApi<{ results: PublicEvent[] }>("/v1/billetterie/events/?page_size=60", 60);
  return <EventsPage events={events?.results ?? []} />;
}

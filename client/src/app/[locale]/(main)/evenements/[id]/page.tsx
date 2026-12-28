import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { setRequestLocale } from "next-intl/server";
import { EventPage, type PublicEvent } from "@/features/billetterie";
import { ReturnOfferCard } from "@/features/transferts";
import { langueDe, lireApi, metadataPage } from "@/lib/seo";

type Params = { params: Promise<{ locale: string; id: string }> };

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** Read again every minute: a cancelled event disappears quickly. */
async function readEvent(id: string): Promise<PublicEvent | null> {
  return UUID.test(id) ? lireApi<PublicEvent>(`/v1/billetterie/events/${id}/`, 60) : null;
}

/** Decides which moments are over; read with the event, once per request. */
async function readPage(id: string) {
  return { event: await readEvent(id), now: Date.now() };
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale, id } = await params;
  const event = await readEvent(id);
  if (!event) return { robots: { index: false, follow: false } };
  return metadataPage({ locale: langueDe(locale), chemin: `/evenements/${id}`, titre: event.title,
    description: event.description.slice(0, 160) || undefined, image: event.poster });
}

export default async function Page({ params }: Params) {
  const { locale, id } = await params;
  setRequestLocale(langueDe(locale));
  const { event, now } = await readPage(id);
  if (!event) notFound();
  return <EventPage event={event} now={now}><ReturnOfferCard eventId={event.id} /></EventPage>;
}

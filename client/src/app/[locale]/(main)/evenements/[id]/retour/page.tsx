import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import type { PublicEvent } from "@/features/billetterie";
import { ReturnBooking } from "@/features/transferts";
import { langueDe, lireApi, METADATA_PRIVEE } from "@/lib/seo";

type Params = { params: Promise<{ locale: string; id: string }> };

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const t = await getTranslations({ locale: langueDe((await params).locale), namespace: "eventReturn" });
  return { ...METADATA_PRIVEE, title: t("title") };
}

export default async function Page({ params }: Params) {
  const { locale, id } = await params;
  setRequestLocale(langueDe(locale));
  const event = UUID.test(id) ? await lireApi<PublicEvent>(`/v1/billetterie/events/${id}/`, 60) : null;
  if (!event) notFound();
  return <ReturnBooking eventId={event.id} title={event.title} />;
}

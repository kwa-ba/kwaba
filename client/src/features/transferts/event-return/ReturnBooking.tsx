"use client";

import { ArrowLeft, MapPin } from "lucide-react";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { useReturnOffer } from "../hooks";
import ReturnForm from "./ReturnForm";
import ReturnPromises from "./ReturnPromises";

/** /evenements/<id>/retour: books the ride home after the event, then the page of the ride takes the payment. */
export default function ReturnBooking({ eventId, title }: { eventId: string; title: string }) {
  const t = useTranslations("eventReturn");
  const { data: session, status } = useSession();
  const { data: offer, isError, refetch } = useReturnOffer(eventId);
  const signedIn = status === "authenticated" && !!session && !session.error;
  const eventPage = `/evenements/${eventId}`;

  return (
    <div className="min-h-[70vh] bg-light">
      <div className="mx-auto max-w-2xl space-y-5 px-4 py-8 sm:px-6 sm:py-12">
        <Link href={eventPage} className="inline-flex min-h-[44px] items-center gap-2 text-sm font-semibold text-dark"><ArrowLeft size={18} aria-hidden />{title}</Link>
        <h1 className="font-heading text-2xl font-bold text-dark sm:text-3xl">{t("title")}</h1>
        {isError ? (
          <p role="alert" className="rounded-2xl bg-red-50 p-4 text-red-800">{t("unreadable")} <button type="button" onClick={() => refetch()} className="font-bold underline">{t("retry")}</button></p>
        ) : !offer || status === "loading" ? <div className="h-96 skeleton rounded-3xl" /> : !offer.offered ? <Closed text={t("notOffered")} />
          : offer.too_late ? <Closed text={t("tooLate", { hours: offer.lead_hours })} /> : offer.places_left === 0 ? <Closed text={t("full")} /> : (
            <>
              <p className="flex items-start gap-2 text-dark"><MapPin size={18} aria-hidden className="mt-0.5 shrink-0 text-brand" />{t("from", { place: offer.place })}</p>
              <ReturnPromises offer={offer} />
              {signedIn ? <ReturnForm eventId={eventId} offer={offer} /> : (
                <div className="space-y-4 rounded-3xl border border-gray-100 bg-background p-5 sm:p-8">
                  <p className="text-dark">{t("accountNeeded")}</p>
                  <Link href={`/login?callbackUrl=${encodeURIComponent(`${eventPage}/retour`)}`} className="inline-block rounded-2xl bg-secondary px-6 py-3.5 font-bold text-white">{t("signIn")}</Link>
                </div>
              )}
            </>
          )}
      </div>
    </div>
  );
}

function Closed({ text }: { text: string }) {
  return <p role="status" className="rounded-3xl border border-gray-100 bg-background p-6 text-dark">{text}</p>;
}

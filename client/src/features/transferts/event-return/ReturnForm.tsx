"use client";

import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import FormField from "@/components/ui/FormField";
import PhoneInput, { useErreurTelephone } from "@/components/ui/PhoneInput";
import Select from "@/components/ui/Select";
import Stepper from "@/components/ui/Stepper";
import { Link, useRouter } from "@/i18n/navigation";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import { bookReturn } from "../api";
import { clesTransferts, useReturnOffer } from "../hooks";
import { departuresBetween } from "./departures";
import type { ReturnOffer } from "./types";
import VehicleChoice from "./VehicleChoice";

const MAX_PASSENGERS = 7;
type Errors = Partial<Record<"departure" | "destination" | "phone" | "general", string>>;

export default function ReturnForm({ eventId, offer }: { eventId: string; offer: ReturnOffer }) {
  const t = useTranslations("eventReturn.form");
  const { dateVol, formatPrice } = useFormat();
  const router = useRouter();
  const queryClient = useQueryClient();
  const phoneError = useErreurTelephone();
  const [departure, setDeparture] = useState("");
  const [passengers, setPassengers] = useState(2);
  const [category, setCategory] = useState("");
  const [destination, setDestination] = useState("");
  const [phone, setPhone] = useState("");
  const [message, setMessage] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const departures = useMemo(() => departuresBetween(offer.first_departure, offer.last_departure), [offer.first_departure, offer.last_departure]);

  const quote = useReturnOffer(eventId, departure, passengers);
  const options = departure && quote.data?.offered ? quote.data.options : [];
  // The vehicle chosen if it still suits, else the cheapest one that does
  const vehicle = options.find((o) => o.categorie === category && o.disponible) ?? options.find((o) => o.disponible);

  const booking = useMutation({
    mutationFn: (chosen: string) => bookReturn(eventId, { departure, passengers, category: chosen, destination: destination.trim(), phone, message }),
    onSuccess: (ride) => {
      queryClient.invalidateQueries({ queryKey: clesTransferts.tous });
      router.push(`/transfert/${ride.id}`);
    },
    onError: (error) => setErrors({ general: apiErrorMessage(error, t("failed")) }),
  });

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const found: Errors = {};
    if (!departure) found.departure = t("missingDeparture");
    if (!destination.trim()) found.destination = t("missingDestination");
    const wrongPhone = phone ? phoneError(phone) : t("missingPhone");
    if (wrongPhone) found.phone = wrongPhone;
    setErrors(found);
    if (!Object.keys(found).length && vehicle) booking.mutate(vehicle.categorie);
  };

  return (
    <form method="post" noValidate onSubmit={submit} className="space-y-6 rounded-3xl border border-gray-100 bg-background p-5 shadow-xs sm:p-8">
      <div>
        <p className="mb-2 text-xs font-bold uppercase tracking-wide text-dark">{t("departure")}</p>
        <Select id="return-departure" label={t("departure")} value={departure} onChange={setDeparture}
          options={[{ value: "", label: t("chooseDeparture") }, ...departures.map((d) => ({ value: d, label: dateVol(d) }))]} />
        {errors.departure ? <p role="alert" className="mt-1.5 text-xs text-red-600">{errors.departure}</p>
          : <p className="mt-1.5 text-xs text-gray-600">{t("departureHelp")}</p>}
      </div>
      <Stepper label={t("passengers")} value={passengers} onChange={setPassengers} min={1} max={MAX_PASSENGERS} />
      {departure && options.length > 0 && <VehicleChoice options={options} chosen={vehicle?.categorie} onChoose={setCategory} loading={quote.isFetching} />}
      {departure && !quote.isFetching && !vehicle && <p role="alert" className="text-sm text-red-700">{t("noVehicle")}</p>}
      <FormField id="return-destination" label={t("destination")} value={destination} onChange={(e) => setDestination(e.target.value)}
        placeholder={t("destinationExample")} error={errors.destination} maxLength={255} required />
      <PhoneInput id="return-phone" label={t("phone")} hint={t("phoneHelp")} value={phone} onChange={setPhone} error={errors.phone} required />
      <FormField id="return-message" label={t("message")} value={message} onChange={(e) => setMessage(e.target.value)} maxLength={500} />
      {errors.general && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{errors.general}</p>}
      <button type="submit" disabled={booking.isPending || (!!departure && !vehicle)}
        className="w-full rounded-2xl bg-secondary px-5 py-3.5 font-bold text-white hover:bg-secondary-600 disabled:cursor-not-allowed disabled:opacity-60">
        {booking.isPending ? t("sending") : vehicle ? t("bookFor", { price: formatPrice(vehicle.prix) }) : t("book")}
      </button>
      <p className="text-xs text-gray-600">{t.rich("terms", { link: (text) => <Link href="/cgv" className="font-medium text-brand">{text}</Link> })}</p>
    </form>
  );
}

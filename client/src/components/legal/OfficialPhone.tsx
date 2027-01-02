"use client";

import { useReglagesSite } from "@/lib/site";
import { formaterTelephone } from "@/lib/telephone/telephone";

/** Official number of Kwa-Ba, for calls and WhatsApp (site settings), inside a sentence. Nothing while it is not
 * known, `prefix` included. */
export default function OfficialPhone({ prefix = "" }: { prefix?: string }) {
  const phone = useReglagesSite().data?.contact_whatsapp;
  if (!phone) return null;
  return <>{prefix}<a href={`tel:${phone}`}>{formaterTelephone(phone)}</a></>;
}

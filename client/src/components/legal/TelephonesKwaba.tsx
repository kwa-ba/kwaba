"use client";

import { MessageCircle, Phone } from "lucide-react";
import { useReglagesSite } from "@/lib/site";
import { formaterTelephone } from "@/lib/telephone/telephone";

/**
 * Kwa-Ba numbers (company sheet of the back-office and ASSISTANCE_TELEPHONES of the API, GET /api/v1/site/) as list
 * items: each number to call, then the WhatsApp one. Nothing while the settings are not loaded.
 */
export default function TelephonesKwaba({ classeLi, classeLien, taille = 15 }: { classeLi: string; classeLien: string; taille?: number }) {
  const reglages = useReglagesSite().data;
  const telephones = reglages?.contact_telephones ?? [];
  const whatsapp = reglages?.contact_whatsapp ?? "";
  return (
    <>
      {telephones.map((n) => (
        <li key={n} className={classeLi}>
          <Phone size={taille} className="text-brand shrink-0" aria-hidden />
          <a href={`tel:${n}`} className={classeLien}>{formaterTelephone(n)}</a>
        </li>
      ))}
      {whatsapp && (
        <li className={classeLi}>
          <MessageCircle size={taille} className="text-brand shrink-0" aria-hidden />
          <a href={`https://wa.me/${whatsapp.replace(/\D/g, "")}`} target="_blank" rel="noopener noreferrer" className={classeLien}>
            WhatsApp {formaterTelephone(whatsapp)}
          </a>
        </li>
      )}
    </>
  );
}

import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { ScanLine } from "lucide-react";
import { METADATA_PRIVEE } from "@/lib/seo";

export const metadata: Metadata = { ...METADATA_PRIVEE, title: "Kwa-Ba", referrer: "no-referrer" };

/** QR code of a ticket read with an ordinary camera (R24): the same page for every code, true or false, without a request. */
export default function CodePage() {
  const t = useTranslations("evenements.code");
  return (
    <div className="max-w-md mx-auto px-6 py-24 text-center space-y-4">
      <ScanLine size={44} className="mx-auto text-brand" aria-hidden />
      <h1 className="font-heading font-bold text-2xl text-dark">{t("titre")}</h1>
      <p className="text-gray-600">{t("texte")}</p>
    </div>
  );
}

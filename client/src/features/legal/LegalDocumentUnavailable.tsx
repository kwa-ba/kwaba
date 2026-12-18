import { useTranslations } from "next-intl";
import LienContact from "@/components/legal/LienContact";

/** The API cannot give the document right now: the page says so and gives the contact, never an outdated text. */
export default function LegalDocumentUnavailable({ title }: { title: string }) {
  const t = useTranslations("legal");
  return (
    <div className="bg-light">
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-14">
        <article className="bg-surface rounded-3xl shadow-card p-6 sm:p-10 space-y-3">
          <h1 className="font-heading font-bold text-3xl text-dark">{title}</h1>
          <p className="text-gray-700">{t("indisponible")} <LienContact sujet={title} /></p>
        </article>
      </div>
    </div>
  );
}

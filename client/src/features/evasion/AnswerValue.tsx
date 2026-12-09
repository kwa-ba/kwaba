"use client";

import { useTranslations } from "next-intl";
import type { OfferAnswer } from "./types";

/** An answer as travellers read it: yes or no, the choices' labels, the photos. */
export default function AnswerValue({ answer }: { answer: OfferAnswer }) {
  const t = useTranslations("evasion.offer");
  if (answer.type === "yes_no") return <>{t(answer.value ? "yes" : "no")}</>;
  if (answer.type === "photo" && Array.isArray(answer.shown)) {
    return (
      <span className="flex flex-wrap gap-2 mt-1">
        {(answer.shown as string[]).map((url) => (
          // eslint-disable-next-line @next/next/no-img-element
          <img key={url} src={url} alt={answer.label} className="w-24 h-24 object-cover rounded-lg" loading="lazy" />
        ))}
      </span>
    );
  }
  if (Array.isArray(answer.shown)) return <>{(answer.shown as string[]).join(", ")}</>;
  return <>{String(answer.shown ?? "")}</>;
}

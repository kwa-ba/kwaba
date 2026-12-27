"use client";

import { useTranslations } from "next-intl";
import { useMutation } from "@tanstack/react-query";
import { MailCheck } from "lucide-react";
import { Link } from "@/i18n/navigation";
import DisplayText from "./DisplayText";
import EmailForm from "./EmailForm";
import Stage from "./Stage";
import { findTickets } from "./api";
import styles from "./billetterie.module.css";

/** Never says whether the address bought something: only its owner reads the e-mail. */
export default function LostTicketsPage() {
  const t = useTranslations("evenements.perdus");
  const find = useMutation({ mutationFn: findTickets });
  return (
    <Stage>
      <div className="max-w-xl space-y-6">
        <h1 className="text-4xl sm:text-5xl"><DisplayText>{t("titre")}</DisplayText></h1>
        {find.isSuccess ? (
          <div role="status" className={`${styles.glass} p-6 space-y-3`}>
            <p className="flex items-start gap-3 text-lg font-semibold"><MailCheck className="shrink-0 mt-0.5" aria-hidden />{t("fait")}</p>
            <p className={styles.soft}>{t("rien")}</p>
            <button type="button" onClick={() => find.reset()} className="min-h-[44px] font-semibold underline underline-offset-4">{t("autre")}</button>
          </div>
        ) : (
          <>
            <p className="text-lg">{t("intro")}</p>
            <EmailForm button={t("envoyer")} busy={find.isPending} error={find.isError ? t("erreur") : null} onSend={(email) => find.mutate(email)} />
          </>
        )}
        <p className={`${styles.glass} p-5`}>{t("nom")}</p>
        <Link href="/evenements" className="inline-flex items-center min-h-[44px] font-semibold underline underline-offset-4">{t("evenements")}</Link>
      </div>
    </Stage>
  );
}

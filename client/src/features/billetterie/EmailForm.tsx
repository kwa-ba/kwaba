"use client";

import { useId, useState } from "react";
import { useTranslations } from "next-intl";
import styles from "./billetterie.module.css";

/** Checked here only to help: the server decides. */
export const looksLikeEmail = (value: string) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value.trim());

export default function EmailForm({ button, busy, error, onSend }: { button: string; busy: boolean; error?: string | null; onSend: (email: string) => void }) {
  const t = useTranslations("evenements.commande");
  const id = useId();
  const [email, setEmail] = useState("");
  const [wrong, setWrong] = useState(false);
  const shown = wrong ? t("faux.email") : error;
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    setWrong(!looksLikeEmail(email));
    if (looksLikeEmail(email)) onSend(email.trim());
  };
  return (
    <form method="post" noValidate onSubmit={submit} className="space-y-3">
      <label className={`${styles.glass} ${styles.field}`}>
        <span className={styles.soft}>{t("champs.email")}</span>
        <input name="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)}
          aria-invalid={!!shown} aria-describedby={shown ? id : undefined} />
      </label>
      {shown && <p id={id} role="alert" className={styles.error}>{shown}</p>}
      <button type="submit" disabled={busy} className={`${styles.glass} min-h-[52px] px-6 font-semibold disabled:opacity-60`}>{busy ? t("envoi") : button}</button>
    </form>
  );
}

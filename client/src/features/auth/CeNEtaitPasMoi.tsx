"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { ShieldAlert } from "lucide-react";
import { Link } from "@/i18n/navigation";
import { firstErrorMessage } from "@/lib/api";
import { signalerCompteVole } from "./api";
import AuthShell from "./AuthShell";

/**
 * « Ce n'était pas moi », reached from the "new sign-in" email (ADR-055 of kwaba). Nothing happens before the click:
 * the link checkers of mail services open links without anyone reading the email.
 */
export default function CeNEtaitPasMoi({ jeton }: { jeton: string }) {
  const t = useTranslations("pasMoi");
  const [etat, setEtat] = useState<"attente" | "envoi" | "fait" | "erreur">("attente");
  const [message, setMessage] = useState("");

  const signaler = async () => {
    setEtat("envoi");
    try {
      const { status, data } = await signalerCompteVole(jeton);
      setMessage(firstErrorMessage(data) ?? (status < 400 ? t("fait") : t("erreur")));
      setEtat(status < 400 ? "fait" : "erreur");
    } catch {
      setMessage(t("erreur"));
      setEtat("erreur");
    }
  };

  return (
    <AuthShell image="/accueil/hero-6-mobile.jpg?v=2" title={t("visuelTitre")} subtitle={t("visuelTexte")}>
      <h1 className="font-heading font-bold text-3xl text-dark mb-2 flex items-center gap-2">
        <ShieldAlert className="text-brand" aria-hidden /> {t("titre")}
      </h1>
      {etat === "fait" || etat === "erreur" ? (
        <>
          <p role="status" className="text-sm text-gray-600 mb-8">{message}</p>
          <Link href="/mot-de-passe-oublie" className="block w-full text-center bg-primary text-white font-bold py-4 rounded-xl shadow-button text-sm">
            {t("nouveauMotDePasse")}
          </Link>
        </>
      ) : (
        <>
          <p className="text-sm text-gray-600 mb-8">{t("texte")}</p>
          <button type="button" onClick={signaler} disabled={etat === "envoi"} className="w-full bg-primary text-white font-bold py-4 rounded-xl shadow-button disabled:opacity-50 text-sm">
            {etat === "envoi" ? t("envoi") : t("confirmer")}
          </button>
        </>
      )}
    </AuthShell>
  );
}

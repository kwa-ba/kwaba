"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Building2, TriangleAlert } from "lucide-react";
import { Link, useRouter } from "@/i18n/navigation";
import { apiErrorMessage } from "@/lib/api";
import { accepterInvitation, lireInvitation } from "./api";
import { etablissementsKeys, useEspaceProActif } from "./hooks";

/** Invitation link of the email: the person signed in with the invited address joins the team. */
export default function Invitation() {
  const t = useTranslations("pro.invitation");
  const tr = useTranslations("pro.roles");
  const { jeton } = useParams<{ jeton: string }>();
  const actif = useEspaceProActif();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [envoi, setEnvoi] = useState(false);
  const { data, isLoading, isError } = useQuery({
    queryKey: ["etablissements", "invitation", jeton], queryFn: () => lireInvitation(jeton), enabled: actif && Boolean(jeton), retry: false,
  });

  const accepter = async () => {
    setEnvoi(true);
    try {
      const etablissement = await accepterInvitation(jeton);
      toast.success(t("bienvenue", { nom: etablissement.nom }));
      await queryClient.invalidateQueries({ queryKey: etablissementsKeys.tous });
      router.push(`/pro?e=${etablissement.id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err));
      setEnvoi(false);
    }
  };

  return (
    <div className="max-w-lg mx-auto px-4 sm:px-6 py-14">
      <div className="rounded-3xl bg-surface border border-gray-100 shadow-xs p-6 sm:p-8 text-center">
        <span className="w-14 h-14 mx-auto rounded-2xl bg-primary/10 text-brand flex items-center justify-center"><Building2 size={26} aria-hidden /></span>
        {!actif || isError ? (
          <>
            <h1 className="font-heading font-bold text-2xl text-dark mt-4">{t("invalideTitre")}</h1>
            <p className="text-gray-600 mt-2">{t("invalide")}</p>
          </>
        ) : isLoading || !data ? (
          <div className="h-32 skeleton rounded-2xl mt-6" aria-busy />
        ) : (
          <>
            <h1 className="font-heading font-bold text-2xl text-dark mt-4">{t("titre", { nom: data.etablissement })}</h1>
            <p className="text-gray-600 mt-2">{t("texte", { role: tr(`${data.role}.nom`) })}</p>
            <p className="text-sm text-gray-500 mt-3">{tr(`${data.role}.description`)}</p>
            {data.meme_email ? (
              <button type="button" onClick={accepter} disabled={envoi}
                className="mt-6 w-full bg-primary text-white font-bold px-6 py-3 rounded-xl disabled:opacity-50">{t("accepter")}</button>
            ) : (
              <p className="mt-6 text-sm text-left bg-amber-50 text-amber-900 rounded-xl px-4 py-3 flex gap-2">
                <TriangleAlert size={18} className="shrink-0" aria-hidden /> {t("autreAdresse", { email: data.email })}
              </p>
            )}
          </>
        )}
        <Link href="/" className="inline-block mt-5 text-sm text-gray-500 hover:underline">{t("accueil")}</Link>
      </div>
    </div>
  );
}

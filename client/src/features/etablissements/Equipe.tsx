"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Crown, Mail, RotateCw, Send, UserMinus } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import { changerRole, inviterMembre, renommerEtablissement, renvoyerInvitation, retirerMembre } from "./api";
import { etablissementsKeys, useEquipe } from "./hooks";
import { peut } from "./regles";
import type { Etablissement, Membre, RoleMembre } from "./types";

const ROLES: RoleMembre[] = ["gerant", "reception", "comptabilite"];

function useAction(etablissementId: string) {
  const queryClient = useQueryClient();
  const [enCours, setEnCours] = useState(false);
  const executer = async (action: () => Promise<unknown>, succes: string): Promise<boolean> => {
    setEnCours(true);
    try {
      await action();
      toast.success(succes);
      await queryClient.invalidateQueries({ queryKey: ["etablissements", etablissementId] });
      await queryClient.invalidateQueries({ queryKey: etablissementsKeys.mes() });
      return true;
    } catch (err) {
      toast.error(apiErrorMessage(err));
      return false;
    } finally {
      setEnCours(false);
    }
  };
  return { enCours, executer };
}

function FormulaireInvitation({ etablissementId }: { etablissementId: string }) {
  const t = useTranslations("pro.equipe");
  const tr = useTranslations("pro.roles");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<RoleMembre>("reception");
  const { enCours, executer } = useAction(etablissementId);

  const envoyer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await executer(() => inviterMembre(etablissementId, email.trim(), role), t("invitationEnvoyee", { email: email.trim() }))) setEmail("");
  };

  return (
    <form onSubmit={envoyer} className="rounded-3xl bg-surface border border-gray-100 shadow-xs p-5 sm:p-6 space-y-4">
      <h3 className="font-heading font-bold text-dark">{t("inviter")}</h3>
      <div className="grid gap-3 sm:grid-cols-[1fr_auto_auto]">
        <label className="block">
          <span className="sr-only">{t("email")}</span>
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder={t("emailExemple")}
            className="w-full rounded-xl border border-gray-200 px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary/40" />
        </label>
        <label className="block">
          <span className="sr-only">{t("role")}</span>
          <select value={role} onChange={(e) => setRole(e.target.value as RoleMembre)}
            className="w-full rounded-xl border border-gray-200 px-3 py-2.5 bg-white">
            {ROLES.map((r) => <option key={r} value={r}>{tr(`${r}.nom`)}</option>)}
          </select>
        </label>
        <button type="submit" disabled={enCours || !email.trim()}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">
          <Send size={16} aria-hidden /> {t("envoyer")}
        </button>
      </div>
      <p className="text-xs text-gray-500">{t("inviterAide")}</p>
    </form>
  );
}

function LigneMembre({ membre, etablissementId, gerer }: { membre: Membre; etablissementId: string; gerer: boolean }) {
  const t = useTranslations("pro.equipe");
  const tr = useTranslations("pro.roles");
  const { formatDate } = useFormat();
  const { enCours, executer } = useAction(etablissementId);
  const nom = membre.nom || membre.email;

  return (
    <li className="flex flex-wrap items-center gap-3 py-4 border-b border-gray-100 last:border-0">
      <span className="w-10 h-10 rounded-full bg-gray-100 text-dark font-bold flex items-center justify-center shrink-0" aria-hidden>
        {nom.slice(0, 1).toUpperCase()}
      </span>
      <div className="min-w-0 flex-1">
        <p className="font-semibold text-dark truncate">{nom}</p>
        <p className="text-xs text-gray-500 truncate">
          {membre.nom ? `${membre.email} · ` : ""}
          {membre.statut === "actif" ? t("depuis", { date: formatDate(membre.accepte_le!) })
            : membre.invitation_expiree ? t("invitationExpiree") : t("invitationEnAttente", { date: formatDate(membre.invite_le) })}
        </p>
      </div>
      {gerer ? (
        <label>
          <span className="sr-only">{t("roleDe", { nom })}</span>
          <select value={membre.role} disabled={enCours}
            onChange={(e) => executer(() => changerRole(etablissementId, membre.id, e.target.value as RoleMembre), t("roleChange"))}
            className="rounded-xl border border-gray-200 px-3 py-2 text-sm bg-white">
            {ROLES.map((r) => <option key={r} value={r}>{tr(`${r}.nom`)}</option>)}
          </select>
        </label>
      ) : (
        <span className="px-3 py-1 rounded-full bg-primary/10 text-brand text-xs font-semibold">{tr(`${membre.role}.nom`)}</span>
      )}
      {gerer && membre.statut === "invite" && (
        <button type="button" disabled={enCours} onClick={() => executer(() => renvoyerInvitation(etablissementId, membre.id), t("invitationRenvoyee"))}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-full border border-primary/30 text-brand text-xs font-semibold hover:bg-primary/5 disabled:opacity-50">
          <RotateCw size={14} aria-hidden /> {t("renvoyer")}
        </button>
      )}
      {gerer && (
        <button type="button" disabled={enCours} aria-label={t("retirerNom", { nom })}
          onClick={() => window.confirm(t("retirerQuestion", { nom })) && executer(() => retirerMembre(etablissementId, membre.id), t("retire"))}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-full text-red-700 text-xs font-semibold hover:bg-red-50 disabled:opacity-50">
          <UserMinus size={14} aria-hidden /> {t("retirer")}
        </button>
      )}
    </li>
  );
}

function NomEtablissement({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.equipe");
  const [nom, setNom] = useState(etablissement.nom);
  const { enCours, executer } = useAction(etablissement.id);
  return (
    <form onSubmit={(e) => { e.preventDefault(); executer(() => renommerEtablissement(etablissement.id, nom.trim()), t("renomme")); }}
      className="rounded-3xl bg-surface border border-gray-100 shadow-xs p-5 sm:p-6 space-y-3">
      <h3 className="font-heading font-bold text-dark">{t("nomEtablissement")}</h3>
      <div className="flex gap-3">
        <input value={nom} onChange={(e) => setNom(e.target.value)} required maxLength={120} aria-label={t("nomEtablissement")}
          className="flex-1 rounded-xl border border-gray-200 px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary/40" />
        <button type="submit" disabled={enCours || !nom.trim() || nom.trim() === etablissement.nom}
          className="px-4 py-2.5 rounded-xl bg-gray-100 text-dark text-sm font-semibold hover:bg-gray-200 disabled:opacity-50">{t("enregistrer")}</button>
      </div>
    </form>
  );
}

/** The team: who has access and with which role. Only the holder invites, changes a role or takes someone out. */
export default function Equipe({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.equipe");
  const tr = useTranslations("pro.roles");
  const { data, isLoading } = useEquipe(etablissement.id);
  const gerer = peut(etablissement.capacites, "equipe_gerer");

  return (
    <div className="grid gap-8 lg:grid-cols-[1.5fr_1fr] items-start">
      <div className="space-y-6">
        {gerer && <FormulaireInvitation etablissementId={etablissement.id} />}
        <section className="rounded-3xl bg-surface border border-gray-100 shadow-xs p-5 sm:p-6">
          <h3 className="font-heading font-bold text-dark">{t("titre")}</h3>
          <ul className="mt-2">
            <li className="flex items-center gap-3 py-4 border-b border-gray-100">
              <span className="w-10 h-10 rounded-full bg-accent/20 text-dark flex items-center justify-center shrink-0" aria-hidden><Crown size={18} /></span>
              <div className="flex-1 min-w-0">
                <p className="font-semibold text-dark truncate">{etablissement.titulaire}</p>
                <p className="text-xs text-gray-500">{tr("titulaire.description")}</p>
              </div>
              <span className="px-3 py-1 rounded-full bg-accent/20 text-dark text-xs font-semibold">{tr("titulaire.nom")}</span>
            </li>
            {isLoading || !data ? (
              <li className="h-16 skeleton rounded-2xl mt-3" />
            ) : data.results.length === 0 ? (
              <li className="py-6 text-sm text-gray-500 flex items-center gap-2"><Mail size={16} aria-hidden /> {t("vide")}</li>
            ) : (
              data.results.map((m) => <LigneMembre key={m.id} membre={m} etablissementId={etablissement.id} gerer={gerer} />)
            )}
          </ul>
        </section>
        {peut(etablissement.capacites, "renommer") && <NomEtablissement etablissement={etablissement} />}
      </div>
      <aside className="rounded-3xl bg-primary/5 border border-primary/10 p-5 sm:p-6">
        <h3 className="font-heading font-bold text-dark">{t("quiFaitQuoi")}</h3>
        <dl className="mt-4 space-y-4 text-sm">
          {(["titulaire", ...ROLES] as const).map((r) => (
            <div key={r}>
              <dt className="font-semibold text-dark">{tr(`${r}.nom`)}</dt>
              <dd className="text-gray-600 mt-0.5">{tr(`${r}.description`)}</dd>
            </div>
          ))}
        </dl>
      </aside>
    </div>
  );
}

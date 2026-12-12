"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BadgeCheck, Car, CheckCircle2, FileCheck2, Handshake, Home, PenLine, Search, ShieldCheck, Smartphone, UserRound, UserRoundPlus } from "lucide-react";
import { useTranslations } from "next-intl";
import PageHero from "@/components/layout/PageHero";
import { Link } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { lireConditions } from "./api";

const ROLES = [
  { cle: "logement", href: "/hote", Icone: Home },
  { cle: "voiture", href: "/auto/inscription", Icone: Car },
  { cle: "chauffeur", href: "/chauffeur/inscription", Icone: UserRound },
] as const;
const ETAPES = [
  { cle: "inscription", Icone: UserRoundPlus },
  { cle: "pieces", Icone: FileCheck2 },
  { cle: "visite", Icone: Search },
  { cle: "contrat", Icone: PenLine },
] as const;
const LETTRES = ["a", "b", "c", "d", "e"] as const;

/** « Devenir partenaire » (T-H12): a home, a car or the wheel — the roles add up on one account (decision 3). The
 * rates shown are the current ones (Finance → Paramètres), never written in the page. */
export default function DevenirPartenaire() {
  const t = useTranslations("espacePartenaire.devenir");
  const { formatFcfa } = useFormat();
  const { data: c } = useQuery({ queryKey: ["mobilite", "conditions-partenaires"], queryFn: lireConditions, staleTime: 10 * 60_000 });
  const chiffre = (cle: (typeof ROLES)[number]["cle"]) =>
    cle === "logement" ? t("logement.chiffre")
      : !c ? null
        : cle === "voiture" ? t("voiture.chiffre", { commission: c.commission, fondateur: c.commission_fondateur })
          : t("chauffeur.chiffre", { jour: formatFcfa(c.chauffeur_jour), excellence: formatFcfa(c.chauffeur_jour_excellence) });

  return (
    <div className="bg-light pb-16">
      <PageHero surtitre={<><Handshake size={16} /> {t("surtitre")}</>} titre={t("titre")} sousTitre={t("intro")}>
        <ul className="flex flex-wrap gap-x-6 gap-y-2 mt-6 text-sm text-white/90">
          <li className="flex items-center gap-2"><BadgeCheck size={15} aria-hidden /> {t("atouts.inscription")}</li>
          <li className="flex items-center gap-2"><ShieldCheck size={15} aria-hidden /> {t("atouts.verification")}</li>
          <li className="flex items-center gap-2"><Smartphone size={15} aria-hidden /> {t("atouts.versements")}</li>
        </ul>
      </PageHero>

      <div className="max-w-6xl mx-auto px-4 sm:px-6">
        {/* The three roles */}
        <section className="pt-12 sm:pt-16" aria-labelledby="roles-titre">
          <div className="text-center max-w-2xl mx-auto">
            <h2 id="roles-titre" className="font-heading font-bold text-dark text-2xl sm:text-3xl">{t("rolesTitre")}</h2>
            <p className="text-gray-600 mt-2">{t("rolesTexte")}</p>
          </div>
          <ul className="grid md:grid-cols-3 gap-5 mt-8">
            {ROLES.map(({ cle, href, Icone }) => (
              <li key={cle} className="group bg-surface rounded-3xl border border-gray-100 shadow-xs p-6 flex flex-col transition-all hover:shadow-card hover:border-primary/30">
                <span className="w-12 h-12 rounded-2xl bg-primary/10 text-brand flex items-center justify-center"><Icone size={24} aria-hidden /></span>
                <h3 className="font-heading font-bold text-dark text-xl mt-4">{t(`${cle}.titre`)}</h3>
                <p className="text-sm text-gray-600 mt-1.5">{t(`${cle}.texte`)}</p>
                <ul className="mt-4 space-y-2 flex-1">
                  {(["a", "b", "c"] as const).map((p) => (
                    <li key={p} className="flex gap-2 text-sm text-dark"><CheckCircle2 size={16} className="text-brand shrink-0 mt-0.5" aria-hidden />{t(`${cle}.points.${p}`)}</li>
                  ))}
                </ul>
                <p className={cn("mt-5 rounded-2xl bg-accent/10 px-4 py-3 text-sm font-semibold text-dark min-h-[3.25rem] flex items-center", !chiffre(cle) && "skeleton")}>
                  {chiffre(cle)}
                </p>
                <Link href={href} className="mt-4 inline-flex items-center justify-center gap-2 rounded-2xl bg-primary px-5 py-3 text-sm font-bold text-white transition-colors hover:bg-primary-600">
                  {t(`${cle}.cta`)} <ArrowRight size={16} className="transition-transform group-hover:translate-x-0.5" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        </section>

        {/* From the sign-up to going online */}
        <section className="pt-16" aria-labelledby="etapes-titre">
          <h2 id="etapes-titre" className="font-heading font-bold text-dark text-2xl sm:text-3xl text-center">{t("etapesTitre")}</h2>
          <ol className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-8">
            {ETAPES.map(({ cle, Icone }, i) => (
              <li key={cle} className="relative bg-surface rounded-3xl border border-gray-100 p-5">
                <span className="text-xs font-bold text-brand">{String(i + 1).padStart(2, "0")}</span>
                <Icone size={22} className="text-brand mt-2" aria-hidden />
                <h3 className="font-heading font-bold text-dark mt-3">{t(`etapes.${cle}.titre`)}</h3>
                <p className="text-sm text-gray-600 mt-1">{t(`etapes.${cle}.texte`)}</p>
              </li>
            ))}
          </ol>
        </section>

        {/* What to prepare */}
        <section className="pt-16" aria-labelledby="preparer-titre">
          <h2 id="preparer-titre" className="font-heading font-bold text-dark text-2xl sm:text-3xl text-center">{t("aPreparerTitre")}</h2>
          <div className="grid md:grid-cols-2 gap-5 mt-8">
            {(["voiture", "chauffeur"] as const).map((role) => (
              <div key={role} className="bg-surface rounded-3xl border border-gray-100 p-6">
                <h3 className="font-heading font-bold text-dark flex items-center gap-2">
                  {role === "voiture" ? <Car size={18} className="text-brand" aria-hidden /> : <UserRound size={18} className="text-brand" aria-hidden />}
                  {t(`aPreparer.${role}.titre`)}
                </h3>
                <ul className="mt-4 space-y-2.5">
                  {LETTRES.map((l) => (
                    <li key={l} className="flex gap-2 text-sm text-dark"><CheckCircle2 size={16} className="text-brand shrink-0 mt-0.5" aria-hidden />{t(`aPreparer.${role}.${l}`)}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
          <p className="mt-8 max-w-3xl mx-auto flex gap-3 rounded-3xl bg-primary/5 p-5 text-sm text-dark">
            <ShieldCheck size={20} className="text-brand shrink-0" aria-hidden />{t("verification")}
          </p>
        </section>
      </div>
    </div>
  );
}

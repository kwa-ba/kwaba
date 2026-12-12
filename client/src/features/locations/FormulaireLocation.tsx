"use client";

import { listerMesReservations } from "@/features/reservations";
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { ArrowRight, CalendarRange, Car, MapPin, ShieldCheck, UserRound } from "lucide-react";
import { useTaux } from "@/features/paiements";
import { toast } from "sonner";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { apiErrorMessage } from "@/lib/api";
import PhoneInput, { useErreurTelephone } from "@/components/ui/PhoneInput";
import Select from "@/components/ui/Select";
import Stepper from "@/components/ui/Stepper";
import { BarreEtapeMobile, FilEtapes, TitreEtape } from "@/components/assistant/EtapesCourtes";
import { cn, isoDate } from "@/lib/utils";
import { useFormat } from "@/lib/format";
import { calculerDevisLocation, creerLocation, listerMesChauffeurs } from "./api";
import {
  effacerBrouillon, ecrireBrouillon, etapeAccessible, ETAPES, ID_CHAMP, lireBrouillon, manquantsEtape, MIN_PRECISIONS,
  type BrouillonLocation, type ChampLocation, type EtapeLocation, type SaisieLocation,
} from "./demande";
import type { CatalogueLocation, CategorieVehicule, Formule } from "./types";

const inputClass = "w-full px-4 py-3 bg-surface border border-gray-200 rounded-xl text-base sm:text-sm text-dark placeholder:text-gray-400 focus:outline-hidden focus:ring-2 focus:ring-primary/20 focus:border-primary";

const labelClass = "block text-xs font-bold text-dark uppercase tracking-wide mb-2";

/** Local date and time in the datetime-local field format, `jours` days from now. */
function dansJours(jours: number, heure = "10:00") {
  const d = new Date();
  d.setDate(d.getDate() + jours);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${heure}`;
}

function lire(): BrouillonLocation {
  try {
    return lireBrouillon(sessionStorage) ?? {};
  } catch {
    return {};
  }
}

/**
 * Steps 2 and 3 of a rental: when and where, then the contact and the confirmation. The quote builds up beside them;
 * on a phone the total and the step's button stay at the bottom. What is typed is kept for this tab (sign-in, back to
 * the vehicles, change of language).
 */
export default function FormulaireLocation({ catalogue, categorie, formule, etape, aller, onChanger }: {
  catalogue: CatalogueLocation; categorie: CategorieVehicule | null; formule: Formule;
  etape: Exclude<EtapeLocation, "vehicule">; aller: (etape: EtapeLocation) => void; onChanger: () => void;
}) {
  const { formatDate, formatPrice, dateVol } = useFormat();
  const t = useTranslations("location");
  const { texte: texteTaux } = useTaux();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { status } = useSession();
  const lieux = catalogue.lieux ?? [];
  const regles = catalogue.regles!;
  const avecChauffeur = formule !== "sans_chauffeur";
  // The draft is read once: this form only appears in the browser, after the catalogue
  const [b] = useState(lire);
  const [lieuPrise, setLieuPrise] = useState(b.lieuPrise ?? String(lieux[0]?.id ?? ""));
  const [lieuRetour, setLieuRetour] = useState(b.lieuRetour ?? String(lieux[0]?.id ?? ""));
  const [adressePrise, setAdressePrise] = useState(b.adressePrise ?? "");
  const [adresseRetour, setAdresseRetour] = useState(b.adresseRetour ?? "");
  const [debut, setDebut] = useState(b.debut ?? dansJours(regles.delai_min_jours + 1));
  const [fin, setFin] = useState(b.fin ?? dansJours(regles.delai_min_jours + 4));
  const placesMax = categorie?.places ?? 8;
  const [passagers, setPassagers] = useState(Math.min(b.passagers ?? 2, placesMax));
  const [telephone, setTelephone] = useState(b.telephone ?? "");
  const erreurTelephone = useErreurTelephone();
  const [precisions, setPrecisions] = useState(b.precisions ?? "");
  const [conducteur, setConducteur] = useState(b.conducteur ?? "");
  const [naissance, setNaissance] = useState(b.naissance ?? "");
  const [permisObtenu, setPermisObtenu] = useState(b.permisObtenu ?? "");
  const [horsLome, setHorsLome] = useState(b.horsLome ?? 0);
  const [horsPays, setHorsPays] = useState(b.horsPays ?? 0);
  const [chauffeurDemande, setChauffeurDemande] = useState(b.chauffeurDemande ?? "");
  const [sejour, setSejour] = useState(b.sejour ?? "");
  const [accepte, setAccepte] = useState(false);
  const [envoi, setEnvoi] = useState(false);
  const [erreurs, setErreurs] = useState<Partial<Record<ChampLocation, string>>>({});
  const oublier = (cle: ChampLocation) => setErreurs((avant) => (avant[cle] ? { ...avant, [cle]: undefined } : avant));

  useEffect(() => {
    try {
      ecrireBrouillon(sessionStorage, {
        lieuPrise, lieuRetour, adressePrise, adresseRetour, debut, fin, passagers, telephone, precisions,
        conducteur, naissance, permisObtenu, horsLome, horsPays, chauffeurDemande, sejour,
      });
    } catch { /* storage unavailable: the input lives as long as the page */ }
  }, [lieuPrise, lieuRetour, adressePrise, adresseRetour, debut, fin, passagers, telephone, precisions, conducteur, naissance, permisObtenu, horsLome, horsPays, chauffeurDemande, sejour]);

  const prise = lieux.find((l) => String(l.id) === lieuPrise);
  const retour = lieux.find((l) => String(l.id) === lieuRetour);
  const optionsLieux = lieux.map((l) => ({ value: String(l.id), label: l.nom, hint: l.frais && formule !== "chauffeur_seul" ? `+ ${formatPrice(l.frais)}` : undefined }));

  // "My driver" and Stay Pack: only for a signed-in traveller
  const mesChauffeurs = useQuery({
    queryKey: ["location", "mes-chauffeurs"],
    queryFn: listerMesChauffeurs,
    enabled: status === "authenticated" && avecChauffeur,
  });
  const sejours = useQuery({
    queryKey: ["reservations", "a-venir"],
    queryFn: async () => (await listerMesReservations()).filter((r) => r.status === "confirmed" && r.check_in > isoDate()),
    enabled: status === "authenticated",
  });

  const devis = useQuery({
    queryKey: ["location", "devis", categorie?.id, formule, lieuPrise, lieuRetour, debut, fin, horsLome, horsPays],
    queryFn: () => calculerDevisLocation({
      categorie: categorie?.id, formule, lieu_prise: lieuPrise, lieu_retour: lieuRetour, debut, fin,
      jours_hors_lome: horsLome, jours_hors_pays: horsPays,
    }),
    enabled: !!(lieuPrise && debut && fin),
    retry: false,
  });
  const erreurDevis = devis.error ? apiErrorMessage(devis.error) : null;
  const d = devis.data;

  const saisie: SaisieLocation = {
    formule, vehicule: !!categorie, lieuPrise, lieuRetour,
    adressePriseRequise: !!prise?.adresse_requise, adressePrise, adresseRetourRequise: !!retour?.adresse_requise, adresseRetour,
    debut, fin, conducteur, naissance, permisObtenu, telephone, precisions, accepte,
  };
  const accessible = etapeAccessible(saisie);
  // A step opened too early (a bookmark): the first one left incomplete
  const affichee: Exclude<EtapeLocation, "vehicule"> = etape === "confirmer" && accessible !== "confirmer" ? "location" : etape;

  /** The missing fields are named under each one, and the first one gets the focus. */
  const signaler = (manquants: ChampLocation[]) => {
    setErreurs(Object.fromEntries(manquants.map((c) => [c, c === "precisions" ? t("precisionsCourtes", { nombre: MIN_PRECISIONS }) : t("champRequis")])));
    setTimeout(() => document.getElementById(ID_CHAMP[manquants[0]])?.focus(), 50);
  };

  const continuer = () => {
    const manquants = manquantsEtape(saisie, "location");
    if (manquants.length) {
      signaler(manquants);
      return;
    }
    // The quote refuses these dates or places (delay, maximum length): they are corrected here
    if (erreurDevis) {
      document.getElementById("l-erreur-devis")?.focus();
      return;
    }
    aller("confirmer");
  };

  const reserver = async (e: React.FormEvent) => {
    e.preventDefault();
    if (affichee === "location") {
      continuer();
      return;
    }
    const manquants = manquantsEtape(saisie, "confirmer");
    if (manquants.length) {
      signaler(manquants);
      return;
    }
    if (status !== "authenticated") {
      // Everything typed is kept (draft of the tab): the sign-in brings the traveller back to this step
      router.push(`/login?callbackUrl=${encodeURIComponent(`${pathname}?${searchParams.toString()}`)}`);
      return;
    }
    const invalide = erreurTelephone(telephone);
    if (invalide) {
      setErreurs({ telephone: invalide });
      document.getElementById(ID_CHAMP.telephone)?.focus();
      return;
    }
    setEnvoi(true);
    try {
      const location = await creerLocation({
        categorie: categorie?.id ?? null, formule, lieu_prise: Number(lieuPrise), lieu_retour: Number(lieuRetour),
        adresse_prise: adressePrise, adresse_retour: adresseRetour, debut, fin, passagers, telephone, precisions,
        conducteur, conducteur_naissance: naissance || null, permis_obtenu_le: permisObtenu || null,
        jours_hors_lome: avecChauffeur ? horsLome : 0, jours_hors_pays: avecChauffeur ? horsPays : 0,
        chauffeur_demande: chauffeurDemande ? Number(chauffeurDemande) : null, reservation: sejour || null,
      });
      try {
        effacerBrouillon(sessionStorage);
      } catch { /* storage unavailable: nothing was kept */ }
      router.push(`/location/${location.id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err));
      setEnvoi(false);
    }
  };

  const erreurChamp = (cle: ChampLocation) =>
    erreurs[cle] ? <p role="alert" className="text-xs text-red-600 mt-1.5 ml-1">{erreurs[cle]}</p> : null;

  const lignesDevis = d && (
    <dl className="space-y-1.5 text-sm">
      {d.prix_vehicule > 0 && <div className="flex justify-between gap-3"><dt className="text-gray-600">{t("devisJours", { nombre: d.jours, prix: formatPrice(d.prix_jour) })}</dt><dd>{formatPrice(d.prix_vehicule)}</dd></div>}
      {d.prix_chauffeur > 0 && <div className="flex justify-between gap-3"><dt className="text-gray-600">{t("devisChauffeur", { nombre: d.jours })}</dt><dd>{formatPrice(d.prix_chauffeur)}</dd></div>}
      {d.primes > 0 && <div className="flex justify-between gap-3"><dt className="text-gray-600">{t("devisPrimes")}</dt><dd>{formatPrice(d.primes)}</dd></div>}
      {d.frais_lieux > 0 && <div className="flex justify-between gap-3"><dt className="text-gray-600">{t("frais")}</dt><dd>{formatPrice(d.frais_lieux)}</dd></div>}
      {d.caution_en_ligne && <div className="flex justify-between gap-3"><dt className="text-gray-600">{t("cautionLigne")}</dt><dd>{formatPrice(d.caution)}</dd></div>}
      <div className="flex justify-between items-center gap-3 pt-3 mt-1 border-t border-gray-100">
        <dt className="font-heading font-bold text-dark text-base">{t("total")}</dt>
        <dd className="font-heading font-bold text-brand text-2xl">{formatPrice(d.a_payer)}</dd>
      </div>
      {formule !== "chauffeur_seul" && <p className="text-xs text-gray-500 pt-1">{t("sansFrais")}</p>}
      {d.caution_en_ligne ? (
        <p className="text-xs text-gray-500">{t("cautionEnLigne", { heures: regles.restitution_caution_heures })}</p>
      ) : d.caution > 0 && <p className="text-xs text-gray-500">{t("caution", { montant: formatPrice(d.caution) })}</p>}
      {d.caution_reduite && <p className="text-xs text-green-700">{t("cautionReduite")}</p>}
      {formule === "sans_chauffeur" && categorie?.franchise != null && <p className="text-xs text-gray-600">{t("franchiseRecap", { montant: formatPrice(categorie.franchise) })}</p>}
    </dl>
  );

  const boutonEtape = (className?: string) => affichee === "confirmer" ? (
    <button type="submit" form="form-location" disabled={envoi || !d}
      className={cn("inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-2xl bg-secondary hover:bg-secondary-600 text-white font-bold shadow-md disabled:opacity-50 whitespace-nowrap", className)}>
      {envoi ? t("envoi") : status === "authenticated" ? t("reserver") : t("connexion")}
    </button>
  ) : (
    <button type="button" onClick={continuer}
      className={cn("inline-flex items-center justify-center gap-2 px-5 sm:px-7 py-3.5 rounded-2xl bg-primary hover:bg-primary-600 text-white font-bold shadow-button transition-all motion-safe:active:scale-[0.98] whitespace-nowrap", className)}>
      {t("continuer")} <ArrowRight size={18} aria-hidden />
    </button>
  );

  return (
    <>
      <form id="form-location" method="post" onSubmit={reserver} noValidate className="grid grid-cols-1 lg:grid-cols-5 gap-6 lg:gap-10">
        <div id="etapes-courtes" className="lg:col-span-3 space-y-6 scroll-mt-24">
          <FilEtapes libelle={t("etapes.libelle")} courante={affichee} accessible={accessible} onAller={aller}
            etapes={ETAPES.map((cle) => ({ cle, libelle: t(`etapes.${cle}`) }))} />

          <div key={affichee} className="assistant-entree bg-background rounded-3xl border border-gray-100 shadow-xs p-5 sm:p-8 space-y-6">
            {affichee === "location" && (
              <>
                <TitreEtape picto={CalendarRange} titre={t(formule === "chauffeur_seul" ? "missionTitre" : "locationTitre")}
                  texte={t("delai", { jours: regles.delai_min_jours })} />
                {formule === "chauffeur_seul" && <p className="text-sm bg-light-muted text-dark rounded-xl px-4 py-3">{t("chauffeurSeulAide")}</p>}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  {([["prise", lieuPrise, setLieuPrise, prise, adressePrise, setAdressePrise, debut, setDebut, "lieuPrise", "adressePrise", "debut"],
                     ["retour", lieuRetour, setLieuRetour, retour, adresseRetour, setAdresseRetour, fin, setFin, "lieuRetour", "adresseRetour", "fin"]] as const).map(
                    ([cle, lieu, setLieu, detail, adresse, setAdresse, date, setDate, cLieu, cAdresse, cDate]) => (
                      <fieldset key={cle} className="space-y-3 rounded-2xl bg-light-muted p-4">
                        <legend className="sr-only">{formule === "chauffeur_seul" ? t(cle === "prise" ? "debutMission" : "finMission") : t(cle)}</legend>
                        <p aria-hidden className="flex items-center gap-2 font-heading font-bold text-dark">
                          <MapPin size={16} className="text-brand" />{formule === "chauffeur_seul" ? t(cle === "prise" ? "debutMission" : "finMission") : t(cle)}
                        </p>
                        <div>
                          <p className={labelClass}>{t("lieu")}</p>
                          <Select id={ID_CHAMP[cLieu]} label={t(cle)} value={lieu} onChange={(v) => { setLieu(v); oublier(cLieu); }} options={optionsLieux} />
                          {erreurChamp(cLieu)}
                        </div>
                        {detail?.adresse_requise && (
                          <div>
                            <label htmlFor={ID_CHAMP[cAdresse]} className={labelClass}>{t("adresse")}</label>
                            <input id={ID_CHAMP[cAdresse]} className={inputClass} value={adresse} onChange={(e) => { setAdresse(e.target.value); oublier(cAdresse); }}
                              placeholder={t("adressePlaceholder")} required maxLength={255} />
                            {erreurChamp(cAdresse)}
                          </div>
                        )}
                        <div>
                          <label htmlFor={ID_CHAMP[cDate]} className={labelClass}>{t("dateHeure")}</label>
                          <input id={ID_CHAMP[cDate]} type="datetime-local" className={inputClass} value={date} min={dansJours(regles.delai_min_jours, "00:00")}
                            onChange={(e) => { setDate(e.target.value); oublier(cDate); }} required />
                          {erreurChamp(cDate)}
                        </div>
                      </fieldset>
                    ),
                  )}
                </div>

                <Stepper className="rounded-2xl border border-gray-200 px-4 py-3 bg-surface" label={t("passagers")} value={passagers}
                  min={1} max={placesMax} onChange={setPassagers} />

                {avecChauffeur && (
                  <fieldset className="space-y-3">
                    <legend className="font-heading font-bold text-dark mb-1">{t("chauffeurTitre")}</legend>
                    <p className="text-sm text-gray-600">{t("chauffeurConditions", { prix: formatPrice(catalogue.chauffeur?.prix_jour ?? 7000), heure: formatPrice(catalogue.chauffeur?.heure_sup ?? 1000) })}</p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div>
                        <p className={labelClass}>{t("joursHorsLome", { prime: formatPrice(catalogue.chauffeur?.prime_hors_lome ?? 1500) })}</p>
                        <Stepper className="border border-gray-200 rounded-xl px-4 py-2.5 bg-surface" label={t("joursHorsLomeCourt")} value={horsLome} min={0} max={60} onChange={setHorsLome} />
                      </div>
                      <div>
                        <p className={labelClass}>{t("joursHorsPays", { prime: formatPrice(catalogue.chauffeur?.prime_hors_pays ?? 2000) })}</p>
                        <Stepper className="border border-gray-200 rounded-xl px-4 py-2.5 bg-surface" label={t("joursHorsPaysCourt")} value={horsPays} min={0} max={60} onChange={setHorsPays} />
                      </div>
                    </div>
                    {!!mesChauffeurs.data?.length && (
                      <div>
                        <p className={labelClass}>{t("monChauffeur")}</p>
                        <Select label={t("monChauffeur")} value={chauffeurDemande} onChange={setChauffeurDemande}
                          options={[{ value: "", label: t("monChauffeurAucun") }, ...mesChauffeurs.data.map((c) => ({ value: String(c.id), label: c.nom }))]} />
                        <p className="text-xs text-gray-500 mt-1.5">{t("monChauffeurAide")}</p>
                      </div>
                    )}
                  </fieldset>
                )}

                {formule === "sans_chauffeur" && (
                  <fieldset className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <legend className="font-heading font-bold text-dark mb-3 sm:col-span-3 flex items-center gap-2"><UserRound size={16} className="text-brand" aria-hidden />{t("conducteurTitre")}</legend>
                    <div><label htmlFor={ID_CHAMP.conducteur} className={labelClass}>{t("conducteur")}</label><input id={ID_CHAMP.conducteur} className={inputClass} value={conducteur} onChange={(e) => { setConducteur(e.target.value); oublier("conducteur"); }} required maxLength={120} />{erreurChamp("conducteur")}</div>
                    <div><label htmlFor={ID_CHAMP.naissance} className={labelClass}>{t("conducteurNaissance")}</label><input id={ID_CHAMP.naissance} type="date" className={inputClass} value={naissance} onChange={(e) => { setNaissance(e.target.value); oublier("naissance"); }} required />{erreurChamp("naissance")}</div>
                    <div><label htmlFor={ID_CHAMP.permisObtenu} className={labelClass}>{t("permisObtenu")}</label><input id={ID_CHAMP.permisObtenu} type="date" className={inputClass} value={permisObtenu} onChange={(e) => { setPermisObtenu(e.target.value); oublier("permisObtenu"); }} required />{erreurChamp("permisObtenu")}</div>
                    <p className="text-xs text-gray-500 sm:col-span-3">{t("conducteurAide", { age: regles.conducteur_age_min ?? 23, ans: regles.conducteur_anciennete_permis ?? 2 })}</p>
                  </fieldset>
                )}

                {erreurDevis && <p id="l-erreur-devis" tabIndex={-1} role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl px-4 py-3 focus:outline-hidden">{erreurDevis}</p>}
              </>
            )}

            {affichee === "confirmer" && (
              <>
                <TitreEtape picto={ShieldCheck} titre={t("confirmerTitre")} texte={t("confirmerTexte")} />
                <PhoneInput
                  label={t("telephone")} labelClassName={labelClass} id={ID_CHAMP.telephone} required
                  value={telephone} onChange={(v) => { setTelephone(v); oublier("telephone"); }} error={erreurs.telephone}
                />
                {!!sejours.data?.length && (
                  <div>
                    <p className={labelClass}>{t("sejour")}</p>
                    <Select label={t("sejour")} value={sejour} onChange={setSejour}
                      options={[{ value: "", label: t("sejourAucun") }, ...sejours.data.map((r) => ({ value: r.id, label: `${r.hebergement_detail.name} · ${formatDate(r.check_in)}` }))]} />
                    {avecChauffeur && <p className="text-xs text-secondary font-semibold mt-1.5">{t("packSejour", { taux: texteTaux.reduits })}</p>}
                  </div>
                )}
                <div>
                  <label htmlFor={ID_CHAMP.precisions} className={labelClass}>{t("precisions")}</label>
                  <span className="block text-xs text-gray-500 -mt-1 mb-2">{formule === "chauffeur_seul" ? t("precisionsAideChauffeur") : t("precisionsAide")}</span>
                  <textarea id={ID_CHAMP.precisions} rows={4} className={cn(inputClass, "resize-y")} value={precisions} onChange={(e) => { setPrecisions(e.target.value); oublier("precisions"); }}
                    placeholder={t("precisionsPlaceholder")} required minLength={MIN_PRECISIONS} maxLength={2000} />
                  {erreurChamp("precisions")}
                </div>
                <div className="text-sm text-gray-600 bg-light-muted rounded-xl px-4 py-3 space-y-1">
                  <p className="font-bold text-dark">{t("conditions")}</p>
                  {regles.conditions && formule === "sans_chauffeur" && <p className="whitespace-pre-line">{regles.conditions}</p>}
                  <p>{t("annulationRegle", { heures: regles.annulation_gratuite_heures })}</p>
                </div>
                {/* On a phone the summary is not beside the step: the quote is shown here before booking */}
                <div className="lg:hidden" aria-live="polite">{lignesDevis}</div>
                <div>
                  <label className="flex items-start gap-2.5 text-xs text-gray-600 leading-relaxed cursor-pointer">
                    <input id={ID_CHAMP.accepte} type="checkbox" checked={accepte} onChange={(e) => { setAccepte(e.target.checked); oublier("accepte"); }}
                      className="mt-0.5 h-4 w-4 shrink-0 rounded-sm border-gray-300 text-brand focus:ring-primary" />
                    <span>{t.rich("accepter", {
                      cgv: (x) => <Link href="/cgv" className="text-brand font-medium">{x}</Link>,
                      annulation: (x) => <Link href="/remboursement" className="text-brand font-medium">{x}</Link>,
                    })}</span>
                  </label>
                  {erreurChamp("accepte")}
                </div>
              </>
            )}

            <div className="hidden lg:flex items-center justify-end pt-6 border-t border-gray-100">{boutonEtape()}</div>
          </div>
        </div>

        {/* What is being booked: the vehicle, the dates, then the quote, updated with every answer */}
        <aside className="hidden lg:block lg:col-span-2">
          <div className="bg-surface rounded-3xl shadow-card border border-gray-100 overflow-hidden lg:sticky lg:top-28">
            {categorie?.image && <img src={categorie.image} alt="" className="w-full h-40 object-cover" />}
            <div className="p-6 space-y-5">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-heading font-bold text-dark text-lg flex items-center gap-2">
                    {!categorie?.image && <Car size={18} className="text-brand shrink-0" aria-hidden />}
                    {categorie ? categorie.nom : t("chauffeurSeulTitre")}
                  </p>
                  <p className="text-sm text-gray-500">{t(`formules.${formule}`)}{categorie?.exemple_modele ? ` · ${categorie.exemple_modele}` : ""}</p>
                </div>
                <button type="button" onClick={onChanger} className="text-sm font-semibold text-brand hover:underline shrink-0">{categorie ? t("changer") : t("changerFormule")}</button>
              </div>
              <dl className="text-sm space-y-2">
                <div className="flex justify-between gap-3"><dt className="text-gray-600">{prise?.nom ?? t("prise")}</dt><dd className="font-medium text-dark text-right">{debut && dateVol(debut)}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-gray-600">{retour?.nom ?? t("retour")}</dt><dd className="font-medium text-dark text-right">{fin && dateVol(fin)}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-gray-600">{t("passagers")}</dt><dd className="font-medium text-dark">{passagers}</dd></div>
              </dl>
              <div className="pt-4 border-t border-gray-100" aria-live="polite">
                {devis.isFetching && !d ? <p className="text-sm text-gray-500">{t("calcul")}</p>
                  : erreurDevis ? <p className="text-sm text-red-700">{erreurDevis}</p>
                    : <div className={cn(devis.isFetching && "opacity-60")}>{lignesDevis}</div>}
              </div>
            </div>
          </div>
        </aside>
      </form>

      <BarreEtapeMobile libelleTotal={t("total")} total={d && !erreurDevis ? formatPrice(d.a_payer) : null}>
        {boutonEtape("px-4")}
      </BarreEtapeMobile>
    </>
  );
}

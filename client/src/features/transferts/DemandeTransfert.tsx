"use client";

import { lireReservation } from "@/features/reservations";
import { calculerDevis, creerTransfert, listerAeroports } from "./api";
import { clesTransferts } from "./hooks";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useSession } from "next-auth/react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Car, Check, Clock, CreditCard, Lock, Luggage, MapPin, Plane, ShieldCheck, Smartphone, Users, Wallet } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { enEuros, payerTransfert, useConfigPaiement } from "@/features/paiements";
import { cn, isoDate } from "@/lib/utils";
import Select from "@/components/ui/Select";
import { CarteChoix } from "@/components/assistant/elements";
import { BarreEtapeMobile, FilEtapes, TitreEtape, useEtapeCourte } from "@/components/assistant/EtapesCourtes";
import Stepper from "@/components/ui/Stepper";
import FormField from "@/components/ui/FormField";
import PhoneInput, { useErreurTelephone } from "@/components/ui/PhoneInput";
import { MontantDebite } from "@/components/layout/Devise";
import type { MoyenPaiement } from "@/types/api/paiement";
import { normaliserGamme, type CategorieVehicule } from "./types";
import { useGammes } from "@/features/mobilite";
import { useTranslations } from "next-intl";
import PageHero from "@/components/layout/PageHero";
import { useFormat } from "@/lib/format";
import { useConfigPublique } from "@/providers/PublicConfigProvider";
import {
  champsManquants, effacerBrouillon, ecrireBrouillon, erreursManquants, ETAPE_DU_CHAMP, ETAPES, etapeAccessible, ID_CHAMP, lireBrouillon,
  manquantsEtape, type ChampRequis,
} from "./demande";

const MOYENS: { id: MoyenPaiement; label: string; icon: typeof Smartphone }[] = [
  { id: "mobile_money", label: "mobileMoney", icon: Smartphone },
  { id: "carte", label: "carte", icon: CreditCard },
  { id: "paypal", label: "paypal", icon: Wallet },
];

const champ = "w-full py-3 px-4 bg-surface border border-gray-200 rounded-xl text-base sm:text-sm text-dark focus:outline-hidden focus:ring-2 focus:ring-primary/20 focus:border-primary";

function TransfertContent() {
  const { dateVol, formatFcfa, formatPrice } = useFormat();
  const t = useTranslations("transfert");
  const tRes = useTranslations("reservation");
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const reservationId = searchParams.get("reservation");
  const { data: session, status } = useSession();
  const connecte = status === "authenticated" && !!session && !session.error;
  const { data: config } = useConfigPaiement();

  // Prefilled from a link (Concierge: ?aeroport=LFW&date=…&heure=…&passagers=…&bagages=…)
  const nombre = (cle: string, defaut: number, max: number) => Math.min(max, Math.max(0, Number(searchParams.get(cle)) || defaut));
  const [aeroport, setAeroport] = useState(searchParams.get("aeroport")?.toUpperCase() ?? "");
  const [date, setDate] = useState(searchParams.get("date") ?? "");
  const [heure, setHeure] = useState(searchParams.get("heure") ?? "");
  const [vol, setVol] = useState("");
  const [passagers, setPassagers] = useState(Math.max(1, nombre("passagers", 1, 50)));
  const [bagages, setBagages] = useState(nombre("bagages", 1, 10));
  const [categorie, setCategorie] = useState<CategorieVehicule | null>(null);
  const [destination, setDestination] = useState("");
  // Arrival zone of the reference price (F-04): Grand Lomé unless the traveller chooses another one
  const [zone, setZone] = useState("grand_lome");
  const [telephone, setTelephone] = useState("");
  const [message, setMessage] = useState("");
  const [moyen, setMoyen] = useState<MoyenPaiement | null>(null);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const erreurTelephone = useErreurTelephone();
  const { contactEmail } = useConfigPublique();
  // The message of a field goes away as soon as it is filled in
  const oublier = (cle: string) => setErreurs((avant) => (avant[cle] ? { ...avant, [cle]: "" } : avant));

  // The request resumes where the traveller left it: back from the sign-in page, after a change of language or of
  // currency (both rebuild the page). A link's prefill (?aeroport=…) wins over the draft.
  useEffect(() => {
    try {
      const b = lireBrouillon(sessionStorage);
      if (!b) return;
      if (!searchParams.get("aeroport")) setAeroport(b.aeroport ?? "");
      if (!searchParams.get("date")) setDate(b.date ?? "");
      if (!searchParams.get("heure")) setHeure(b.heure ?? "");
      setVol(b.vol ?? "");
      if (!searchParams.get("passagers")) setPassagers(b.passagers ?? 1);
      if (!searchParams.get("bagages")) setBagages(b.bagages ?? 1);
      setCategorie(b.categorie ? normaliserGamme(b.categorie) : null);
      setDestination(b.destination ?? ""); setTelephone(b.telephone ?? ""); setMessage(b.message ?? "");
      setZone(b.zone ?? "grand_lome");
    } catch { /* storage unavailable: empty form */ }
  }, [searchParams]);

  // Every change is kept for this tab (not on the first render, which would erase the draft before reading it)
  const premierRendu = useRef(true);
  useEffect(() => {
    if (premierRendu.current) {
      premierRendu.current = false;
      return;
    }
    try {
      ecrireBrouillon(sessionStorage, { aeroport, date, heure, vol, passagers, bagages, categorie, destination, telephone, message, zone });
    } catch { /* storage unavailable: the input lives as long as the page */ }
  }, [aeroport, date, heure, vol, passagers, bagages, categorie, destination, telephone, message, zone]);

  // Ranges offered in transfer (shared mobility referential): names and descriptions in the language of the page
  const { data: gammes = [] } = useGammes("transfert");
  // F-17: the largest transfer capacity of the ranges, from the published vehicles (7 while there is none)
  const capacite = Math.max(7, ...gammes.map((g) => g.places));
  const { data: aeroports = [] } = useQuery({
    queryKey: [...clesTransferts.tous, "aeroports"],
    queryFn: listerAeroports,
    staleTime: 60 * 60 * 1000,
  });

  // Related Kwa-Ba stay: the airport, date, travellers and address are prefilled
  const { data: reservation } = useQuery({
    queryKey: ["reservation", reservationId],
    queryFn: () => lireReservation(reservationId as string),
    enabled: !!reservationId && connecte,
    retry: false,
  });

  useEffect(() => {
    if (!reservation) return;
    const h = reservation.hebergement_detail;
    setDate((d) => d || reservation.check_in);
    setPassagers(Math.min(7, reservation.guests_count));
    setDestination((d) => d || [h.name, h.location, h.city].filter(Boolean).join(", "));
    const ville = h.city.toLowerCase();
    const proche = aeroports.find((a) => ville.includes(a.ville.toLowerCase()) || a.ville.toLowerCase().includes(ville));
    if (proche) setAeroport((a) => a || proche.code);
  }, [reservation, aeroports]);

  const arrivee = date && heure ? `${date}T${heure}` : "";
  // Zones open from the chosen airport (with at least one price); from abroad, Togolese destinations only (F-05)
  const zonesAeroport = aeroports.find((a) => a.code === aeroport)?.zones ?? [];
  const zoneChoisie = zonesAeroport.some((z) => z.code === zone) ? zone : (zonesAeroport[0]?.code ?? "grand_lome");
  const { data: devis, isFetching: calcul } = useQuery({
    queryKey: [...clesTransferts.tous, "devis", aeroport, arrivee, passagers, bagages, zoneChoisie],
    queryFn: () => calculerDevis({ aeroport, arrivee, passagers, bagages, zone: zoneChoisie }),
    enabled: !!aeroport && !!arrivee,
    placeholderData: (precedent) => precedent,
  });

  const options = useMemo(() => devis?.options ?? [], [devis]);
  // Chosen vehicle, otherwise the cheapest suitable one
  const choix = options.find((o) => o.categorie === categorie && o.disponible) ?? options.find((o) => o.disponible);
  const moyensDispo = MOYENS.filter((m) => config?.moyens.includes(m.id));
  const moyenChoisi = moyen && moyensDispo.some((m) => m.id === moyen) ? moyen : moyensDispo[0]?.id;
  const enLigne = !!config?.actif;
  // "From" price of each vehicle, shown before any choice: those of the chosen airport, otherwise the lowest ones
  const prixAPartir = (c: CategorieVehicule) => {
    const liste = (aeroport ? aeroports.filter((a) => a.code === aeroport) : aeroports)
      .map((a) => (a.zones ? a.zones.find((z) => z.code === zoneChoisie)?.prix?.[c] : a.prix?.[c])).filter((p): p is number => !!p);
    return liste.length ? Math.min(...liste) : null;
  };
  // A booking too close to the arrival: no vehicle nor total is shown as bookable (M-11)
  const reservable = !!choix && !devis?.trop_tard;
  const saisie = { aeroport, date, heure, vol, vehicule: reservable, destination, telephone };
  const accessible = etapeAccessible(saisie);
  const { etape, aller } = useEtapeCourte("transfert", ETAPES, accessible);

  /** The missing fields are named, and the first one gets the focus (M-07), on its own step. */
  const signalerManquants = (manquants: ChampRequis[]) => {
    setErreurs(erreursManquants(manquants, t("champRequis")));
    const premier = manquants[0];
    if (ETAPE_DU_CHAMP[premier] !== etape) aller(ETAPE_DU_CHAMP[premier]);
    // After the step is shown
    setTimeout(() => document.getElementById(ID_CHAMP[premier])?.focus(), 50);
  };

  /** Next step, once this one is filled in. */
  const continuer = () => {
    const manquants = manquantsEtape(saisie, etape);
    if (manquants.length) {
      signalerManquants(manquants);
      return;
    }
    aller(etape === "trajet" ? "vehicule" : "confirmer");
  };

  const reserver = async (e: React.FormEvent) => {
    e.preventDefault();
    // Every missing field is named, and the first one gets the focus (M-07), before the sign-in as after it
    const manquants = champsManquants(saisie);
    if (manquants.length) {
      signalerManquants(manquants);
      return;
    }
    if (!choix) return;
    if (!connecte) {
      // The whole request is filled in without an account; sign-in is only asked here, just before payment
      try {
        ecrireBrouillon(sessionStorage, { aeroport, date, heure, vol, passagers, bagages, categorie: choix.categorie, destination, telephone, message, zone });
      } catch { /* without storage, the traveller types it again after signing in */ }
      router.push(`/login?callbackUrl=${encodeURIComponent(`${pathname}?${searchParams.toString()}`)}`);
      return;
    }
    const erreurTel = erreurTelephone(telephone);
    if (erreurTel) {
      setErreurs({ telephone: erreurTel });
      document.getElementById("t-telephone")?.focus();
      return;
    }
    setEnvoi(true);
    setErreurs({});
    try {
      const transfert = await creerTransfert({
        aeroport, arrivee, numero_vol: vol, passagers, bagages, categorie: choix.categorie,
        destination, zone: zoneChoisie, telephone, message, reservation: reservation?.id ?? null,
      });
      try {
        effacerBrouillon(sessionStorage);
      } catch { /* storage unavailable: nothing was kept */ }
      if (transfert.statut === "en_attente_paiement" && moyenChoisi) {
        try {
          await payerTransfert(transfert.id, moyenChoisi);
          return;
        } catch {
          // The payment did not start: the transfer page allows trying again
        }
      }
      router.push(`/transfert/${transfert.id}`);
    } catch (err) {
      const data = (err as { response?: { data?: Record<string, string[] | string> } }).response?.data;
      if (data && typeof data === "object" && !("detail" in data)) {
        setErreurs(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, Array.isArray(v) ? v[0] : String(v)])));
      } else {
        setErreurs({ general: apiErrorMessage(err, t("erreurReservation")) });
      }
      setEnvoi(false);
    }
  };

  const etiquette = "block text-xs font-bold text-dark uppercase tracking-wide mb-2";
  const aeroportChoisi = aeroports.find((a) => a.code === aeroport);
  const libelleBouton = !connecte
    ? t("seConnecterPourPayer")
    : envoi
      ? t("redirection")
      : choix
        ? enLigne ? tRes("payer", { montant: moyenChoisi === "paypal" && config ? enEuros(choix.prix, config.fcfa_par_euro) : formatFcfa(choix.prix) }) : t("reserver")
        : t("reserver");
  const totalCourt = reservable ? formatPrice(choix.prix) : null;

  /** Button of the step: next step, then the payment (a submit of the form). */
  const boutonEtape = (className?: string) => etape === "confirmer" ? (
    <button type="submit" form="form-transfert" disabled={envoi || !!devis?.trop_tard}
      className={cn("inline-flex items-center justify-center gap-2 bg-secondary hover:bg-secondary-600 text-white font-bold px-5 py-3.5 rounded-2xl shadow-md disabled:opacity-60 disabled:cursor-not-allowed whitespace-nowrap", className)}>
      {libelleBouton}
    </button>
  ) : (
    <button type="button" onClick={continuer} disabled={etape === "vehicule" && !!devis?.trop_tard}
      className={cn("inline-flex items-center justify-center gap-2 bg-primary hover:bg-primary-600 text-white font-bold px-5 sm:px-7 py-3.5 rounded-2xl shadow-button transition-all motion-safe:active:scale-[0.98] disabled:opacity-40 disabled:shadow-none whitespace-nowrap", className)}>
      {t(etape === "trajet" ? "voirVehicules" : "continuer")} <ArrowRight size={18} aria-hidden />
    </button>
  );

  return (
    <div className="bg-light pb-28 lg:pb-12">
      <PageHero surtitre={<><Plane size={16} /> {t("surtitre")}</>} titre={t("titre")} sousTitre={t("sousTitre")}>
        <ul className="flex flex-wrap gap-x-6 gap-y-2 mt-6 text-sm text-white/90">
          <li className="flex items-center gap-2"><Clock size={15} /> {t("attenteIncluse", { minutes: devis?.attente_incluse_minutes ?? 60 })}</li>
          <li className="flex items-center gap-2"><ShieldCheck size={15} /> {t("annulationGratuite")}</li>
          <li className="flex items-center gap-2"><Lock size={15} /> {t("aucunPrixNegocie")}</li>
        </ul>
      </PageHero>

      <form id="form-transfert" method="post" onSubmit={reserver} noValidate className="max-w-6xl mx-auto px-4 sm:px-6 py-8 grid grid-cols-1 lg:grid-cols-5 gap-6 lg:gap-10">
        <div id="etapes-courtes" className="lg:col-span-3 space-y-6 scroll-mt-24">
          <FilEtapes libelle={t("etapes.libelle")} courante={etape} accessible={accessible} onAller={aller}
            etapes={ETAPES.map((cle) => ({ cle, libelle: t(`etapes.${cle}`) }))} />

          <div key={etape} className="assistant-entree bg-background rounded-3xl border border-gray-100 shadow-xs p-5 sm:p-8 space-y-6">
            {etape === "trajet" && (
              <>
                <TitreEtape picto={Plane} titre={t("trajetTitre")} texte={t("trajetTexte")} />
                {reservation && (
                  <p className="text-sm text-dark bg-primary/5 rounded-xl px-4 py-3">
                    {t.rich("prerempli", { nom: reservation.hebergement_detail.name, strong: (x) => <strong>{x}</strong> })}
                  </p>
                )}
                <div>
                  <p id="t-aeroport-titre" className={etiquette}>{t("aeroport")}</p>
                  {/* The first card takes the focus when the airport is missing */}
                  <div role="radiogroup" aria-labelledby="t-aeroport-titre" className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                    {aeroports.map((a, i) => (
                      <div key={a.code} id={i === 0 ? "t-aeroport" : undefined} tabIndex={i === 0 ? -1 : undefined} className="grid focus:outline-hidden">
                        <CarteChoix picto={Plane} titre={a.ville} texte={`${a.code} · ${a.nom}`} choisi={aeroport === a.code}
                          onChoisir={() => { setAeroport(a.code); oublier("aeroport"); }} />
                      </div>
                    ))}
                  </div>
                  {erreurs.aeroport && <p role="alert" className="text-xs text-red-600 mt-1.5 ml-1">{erreurs.aeroport}</p>}
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label htmlFor="t-date" className={etiquette}>{t("dateArrivee")}</label>
                    <input id="t-date" type="date" min={isoDate()} value={date} onChange={(e) => { setDate(e.target.value); oublier("arrivee"); }} className={champ} required
                      aria-invalid={!date && !!erreurs.arrivee} />
                  </div>
                  <div>
                    <label htmlFor="t-heure" className={etiquette}>{t("heureAtterrissage")}</label>
                    <input id="t-heure" type="time" value={heure} onChange={(e) => { setHeure(e.target.value); oublier("arrivee"); }} className={champ} aria-describedby="t-heure-aide" required
                      aria-invalid={!heure && !!erreurs.arrivee} />
                    <p id="t-heure-aide" className="text-xs text-gray-600 mt-1.5 ml-1">{t("heureLocale")}</p>
                  </div>
                  <FormField label={t("numeroVol")} id="t-vol" value={vol} onChange={(e) => { setVol(e.target.value.toUpperCase()); oublier("numero_vol"); }}
                    placeholder="AF 520" error={erreurs.numero_vol} autoComplete="off" required />
                </div>
                {erreurs.arrivee && <p role="alert" className="text-sm text-red-700">{erreurs.arrivee}</p>}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-4 rounded-2xl bg-light-muted p-4">
                  <Stepper label={t("passagers")} value={passagers} onChange={setPassagers} min={1} max={capacite} />
                  <Stepper label={t("bagages")} hint={t("bagagesAide")} value={bagages} onChange={setBagages} min={0} max={10} />
                </div>
                {/* A group larger than the largest vehicle is not a dead end (M-09); the capacity follows the published
                    vehicles (F-17) */}
                {passagers === capacite && (
                  <p className="text-sm text-dark bg-primary/5 rounded-xl px-4 py-3">
                    {t.rich("groupe", { nombre: capacite, lien: (x) => <a href={`mailto:${contactEmail}?subject=${encodeURIComponent(t("groupeSujet"))}`} className="font-semibold text-brand underline underline-offset-2">{x}</a> })}
                  </p>
                )}
                {zonesAeroport.length > 1 && (
                  <div>
                    <p className={etiquette}>{t("zoneArrivee")}</p>
                    <Select id="t-zone" label={t("zoneArrivee")} value={zoneChoisie} onChange={(v) => setZone(v)}
                      options={zonesAeroport.map((z) => ({ value: z.code, label: t(`zones.${z.code}`) }))} />
                    <p className="text-xs text-gray-500 mt-1.5 ml-1">{t("zoneAide")}</p>
                  </div>
                )}
                <FormField label={t("adresseDestination")} id="t-destination" value={destination} onChange={(e) => { setDestination(e.target.value); oublier("destination"); }}
                  placeholder={t("adressePlaceholder")} error={erreurs.destination} required />
              </>
            )}

            {etape === "vehicule" && (
              <section id="t-vehicule" tabIndex={-1} aria-labelledby="t-vehicule-titre" className="space-y-5 focus:outline-hidden">
                <div id="t-vehicule-titre"><TitreEtape picto={Car} titre={t("vehiculeTitre")} texte={t("vehiculeTexte", { passagers, bagages })} /></div>
                {erreurs.categorie && !devis?.trop_tard && <p role="alert" className="text-sm text-red-700">{erreurs.categorie}</p>}
                {devis?.trop_tard ? (
                  <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">
                    {t("tropTard", { heures: devis.delai_min_heures })}
                  </p>
                ) : (
                  <div className={cn("grid gap-3", calcul && "opacity-60")} role="radiogroup" aria-label={t("vehicule")} aria-busy={calcul}>
                    {options.map((o) => {
                      const actif = choix?.categorie === o.categorie;
                      return (
                        <button
                          key={o.categorie} type="button" role="radio" aria-checked={actif} disabled={!o.disponible}
                          onClick={() => { setCategorie(o.categorie); oublier("categorie"); }}
                          className={cn("group relative w-full flex items-center gap-4 rounded-3xl p-3 sm:p-4 border-2 text-left transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed",
                            "focus:outline-hidden focus-visible:ring-2 focus-visible:ring-primary/40",
                            actif ? "border-primary bg-primary-50 shadow-md" : "border-gray-100 bg-surface enabled:hover:border-primary/40 enabled:hover:shadow-md motion-safe:enabled:hover:-translate-y-0.5")}
                        >
                          <span className={cn("w-14 h-14 sm:w-20 sm:h-20 rounded-2xl flex items-center justify-center shrink-0 transition-colors",
                            actif ? "bg-primary text-white" : "bg-light-muted text-brand group-hover:bg-primary-50")}>
                            <Car size={32} strokeWidth={1.5} aria-hidden />
                          </span>
                          <span className="flex-1 min-w-0">
                            <span className="flex items-baseline justify-between gap-3">
                              <span className="font-heading font-bold text-dark">{o.nom}</span>
                              <span className="font-heading font-bold text-dark sm:text-lg whitespace-nowrap">{formatPrice(o.prix)}</span>
                            </span>
                            <span className="block text-xs text-gray-600 mt-0.5">{o.description}</span>
                            <span className="flex flex-wrap items-center gap-2 mt-2 text-xs">
                              <span className="inline-flex items-center gap-1 rounded-full bg-light-muted px-2 py-0.5 text-dark"><Users size={12} aria-hidden /> {o.passagers}</span>
                              <span className="inline-flex items-center gap-1 rounded-full bg-light-muted px-2 py-0.5 text-dark"><Luggage size={12} aria-hidden /> {o.bagages}</span>
                              {!o.disponible && <span className="text-red-700 font-semibold">{passagers > o.passagers ? t("maxPassagers", { nombre: o.passagers }) : t("maxBagages", { nombre: o.bagages })}</span>}
                            </span>
                          </span>
                          {actif && (
                            <span className="absolute -top-2 -right-2 w-7 h-7 rounded-full bg-primary text-white flex items-center justify-center shadow-sm">
                              <Check size={16} aria-hidden />
                            </span>
                          )}
                        </button>
                      );
                    })}
                    {options.length > 0 && !choix && <p className="text-sm text-red-700">{t("aucunVehicule")}</p>}
                  </div>
                )}
              </section>
            )}

            {etape === "confirmer" && (
              <>
                <TitreEtape picto={ShieldCheck} titre={t("confirmerTitre")} texte={t("confirmerTexte")} />
                <PhoneInput label={t("telephone")} id="t-telephone" value={telephone}
                  onChange={(v) => { setTelephone(v); setErreurs((avant) => ({ ...avant, telephone: "" })); }}
                  error={erreurs.telephone} hint={t("telephoneAide")} required />
                <div>
                  <label htmlFor="t-message" className={etiquette}>{t("messageChauffeur")} <span className="normal-case font-normal text-gray-600">({t("facultatif")})</span></label>
                  <textarea id="t-message" rows={2} maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)}
                    placeholder={t("messagePlaceholder")} className={cn(champ, "resize-none")} />
                </div>
                {enLigne && moyensDispo.length > 0 && (
                  <fieldset>
                    <legend className={etiquette}>{t("payerAvec")}</legend>
                    <div className="grid grid-cols-3 gap-2">
                      {moyensDispo.map(({ id, label, icon: Icon }) => (
                        <button key={id} type="button" aria-pressed={moyenChoisi === id} onClick={() => setMoyen(id)}
                          className={cn("flex flex-col items-center gap-1.5 rounded-2xl border-2 p-3 text-xs font-bold transition-colors",
                            moyenChoisi === id ? "border-primary bg-primary-50 text-brand" : "border-gray-100 text-dark hover:border-primary/40")}>
                          <Icon size={20} aria-hidden /> {tRes(`moyens.${label}`)}
                        </button>
                      ))}
                    </div>
                  </fieldset>
                )}
                {erreurs.general && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.general}</p>}
                {!connecte && <p className="text-xs text-gray-600 leading-relaxed">{t("connexionDerniere")}</p>}
                <p className="text-xs text-gray-600 leading-relaxed">
                  {t.rich("infoChauffeur", { cgu: (x) => <Link href="/cgv" className="text-brand font-medium">{x}</Link> })}
                </p>
              </>
            )}

            <div className="hidden lg:flex items-center justify-between gap-3 pt-2 border-t border-gray-100">
              <span />
              {boutonEtape("mt-4")}
            </div>
          </div>
        </div>

        {/* What is being booked, building up step after step */}
        <aside className="hidden lg:block lg:col-span-2">
          <div className="bg-surface rounded-3xl shadow-card border border-gray-100 p-6 lg:sticky lg:top-28 space-y-5">
            <h2 className="font-heading font-bold text-dark text-lg">{t("recapitulatif")}</h2>
            <ol className="relative space-y-4 text-sm before:absolute before:left-[15px] before:top-4 before:bottom-4 before:w-0.5 before:bg-gray-100">
              <li className="relative flex gap-3">
                <span className="w-8 h-8 shrink-0 rounded-full bg-primary text-white flex items-center justify-center"><Plane size={15} aria-hidden /></span>
                <div className="min-w-0">
                  <p className="font-semibold text-dark">{aeroportChoisi ? `${aeroportChoisi.ville} (${aeroportChoisi.code})` : t("aeroport")}</p>
                  <p className="text-gray-500">{arrivee ? dateVol(arrivee) : t("dateArrivee")}{vol && ` · ${vol}`}</p>
                </div>
              </li>
              <li className="relative flex gap-3">
                <span className={cn("w-8 h-8 shrink-0 rounded-full flex items-center justify-center", destination ? "bg-primary text-white" : "bg-gray-100 text-gray-500")}><MapPin size={15} aria-hidden /></span>
                <div className="min-w-0">
                  <p className="font-semibold text-dark truncate">{destination || t("adresseDestination")}</p>
                  {zonesAeroport.length > 1 && <p className="text-gray-500">{t(`zones.${zoneChoisie}`)}</p>}
                </div>
              </li>
            </ol>
            {devis?.trop_tard ? (
              <p className="text-sm text-red-700">{t("recapBloque")}</p>
            ) : choix && etape !== "trajet" ? (
              <dl className="text-sm space-y-2 pt-4 border-t border-gray-100">
                <div className="flex justify-between gap-3"><dt className="text-gray-600">{t("vehicule")}</dt><dd className="font-medium text-dark">{choix.nom}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-gray-600">{t("passagersBagages")}</dt><dd className="font-medium text-dark">{passagers} · {bagages}</dd></div>
                <div className="flex justify-between items-center gap-3 pt-3 border-t border-gray-100">
                  <dt className="font-heading font-bold text-dark text-base">{t("total")}</dt>
                  <dd className="text-right"><span className="block font-heading font-bold text-brand text-2xl">{formatPrice(choix.prix)}</span><MontantDebite montant={choix.prix} /></dd>
                </div>
              </dl>
            ) : (
              <div className="pt-4 border-t border-gray-100 space-y-2">
                {gammes.filter((g) => prixAPartir(g.code) !== null).slice(0, 3).map((g) => (
                  <p key={g.code} className="flex justify-between gap-3 text-sm">
                    <span className="text-gray-600">{g.nom}</span>
                    <span className="text-dark"><span className="text-xs text-gray-500">{t("aPartirDe")} </span><span className="font-semibold">{formatPrice(prixAPartir(g.code)!)}</span></span>
                  </p>
                ))}
                <p className="text-xs text-gray-500">{t("prixApres")}</p>
              </div>
            )}
          </div>
        </aside>
      </form>

      <BarreEtapeMobile libelleTotal={t("total")} total={etape !== "trajet" ? totalCourt : null}>
        {boutonEtape("px-4")}
      </BarreEtapeMobile>
    </div>
  );
}

export default function TransfertPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-light" />}>
      <TransfertContent />
    </Suspense>
  );
}

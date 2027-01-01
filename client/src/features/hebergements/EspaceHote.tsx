"use client";

import { listerMesHebergements, listerReservationsHote, modifierHebergement, supprimerHebergement } from "./api";
import { clesHebergements, useBrouillons } from "./hooks";
import BrouillonsHote from "./BrouillonsHote";
import type { BrouillonAnnonce } from "./brouillons";
import { Link, useRouter } from "@/i18n/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useSession } from "next-auth/react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus, Pencil, Trash2, Eye, EyeOff, BedDouble, Calendar, CalendarDays, Users, MapPin, MessageCircle, ShieldCheck, Clock, AlertTriangle, Hourglass } from "lucide-react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { cn, FALLBACK_IMAGE, isoDate } from "@/lib/utils";
import HebergementForm from "./HebergementForm";
import RatingBadge from "@/components/ui/RatingBadge";
import { RevenusHote } from "@/features/paiements";
import { accesEspaceHote, useMoi } from "@/features/users";
import CandidatureHote from "./CandidatureHote";
import { PreinscriptionHote } from "@/features/contrats";
import { VisitBanner } from "@/features/agenda";
import FenetreOuverture from "./FenetreOuverture";
import { usePrelancement } from "./hooks";
import type { Hebergement, Reservation } from "@/types/api/models";
import { contacterVoyageur as conversationAvecVoyageur } from "@/features/messaging";
import { useTranslations } from "next-intl";
import { useFormat } from "@/lib/format";
import { useReglagesSite } from "@/lib/site";
import { HostInvitation, HostOfferLink, evasionPageAfterCreation } from "@/features/evasion";
import { VisitStepHint } from "@/features/verifications";

type Tab = "annonces" | "reservations" | "revenus";

// Pre-launch window already shown when the host space opened, for this browsing session
const CLE_FENETRE_VUE = "kwaba_fenetre_ouverture_vue";

const PAYMENT_LABELS: Record<string, string> = { mobile_money: "mobileMoney", carte: "carte", paypal: "paypal" };

function EspaceHoteContent() {
  const { TYPE_LABELS, formatDate, formatPrice } = useFormat();
  const t = useTranslations("espaceHote");
  const tVerif = useTranslations("espaceHote.verification");
  const tAnnonce = useTranslations("annonce");
  const tCommun = useTranslations("commun");
  const tRes = useTranslations("reservation");
  const tPre = useTranslations("prelancement");
  const prelancement = usePrelancement();
  const [fenetre, setFenetre] = useState(false);
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const { data: session, status } = useSession();
  const [tab, setTab] = useState<Tab>("annonces");
  const [editing, setEditing] = useState<Hebergement | "new" | null>(null);
  // New listing resumed from this draft
  const [reprise, setReprise] = useState<BrouillonAnnonce | null>(null);
  const [contactId, setContactId] = useState<string | null>(null);

  // Opens (or finds) the conversation with the traveller of this booking
  const contacterVoyageur = async (r: Reservation) => {
    setContactId(r.id);
    try {
      const conversation = await conversationAvecVoyageur(r.id);
      router.push(`/messages/${conversation.id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err, t("erreurConversation")));
      setContactId(null);
    }
  };

  const { data: me } = useMoi(status === "authenticated");
  const isHost = !!me && accesEspaceHote(me);

  // Pre-launch: the window comes before any new listing, and once per session when the host space opens
  const assistant = useReglagesSite().data?.modules.assistant_hote === true;
  const ouvrirNouvelle = () => (assistant ? router.push("/hote/annonce/nouvelle") : setEditing("new"));
  const nouvelle = () => (prelancement ? setFenetre(true) : ouvrirNouvelle());
  const fermerFenetre = useCallback(() => setFenetre(false), []);
  const creerDepuisFenetre = () => {
    setFenetre(false);
    ouvrirNouvelle();
  };

  useEffect(() => {
    if (!prelancement || !isHost) return;
    try {
      if (window.sessionStorage.getItem(CLE_FENETRE_VUE) === "1") return;
      window.sessionStorage.setItem(CLE_FENETRE_VUE, "1");
    } catch { /* storage unavailable: shown on every visit */ }
    setFenetre(true);
  }, [prelancement, isHost]);

  useEffect(() => {
    const onglet = searchParams.get("onglet");
    if (onglet === "revenus" || onglet === "reservations") setTab(onglet);
  }, [searchParams]);

  const { data: annonces = [], isLoading } = useQuery({
    queryKey: clesHebergements.mes,
    queryFn: listerMesHebergements,
    enabled: isHost,
  });

  const { data: brouillons = [] } = useBrouillons(isHost);

  const { data: reservations = [], isLoading: resLoading } = useQuery({
    queryKey: ["reservations", "host"],
    queryFn: listerReservationsHote,
    enabled: isHost,
  });

  if (status === "loading" || (status === "authenticated" && !me)) return <div className="max-w-6xl mx-auto px-4 py-10"><div className="h-64 skeleton rounded-3xl" /></div>;

  if (!isHost) {
    return (
      <div className="min-h-[50vh] flex flex-col items-center justify-center text-center gap-4 px-6">
        <p className="font-heading font-bold text-xl text-dark">{t(me?.candidature_hote === "refusee" ? "candidatureRefusee" : "pasHote")}</p>
        {me?.candidature_hote === "refusee" ? (
          <p className="text-sm text-gray-600 max-w-md">{me.candidature_motif}</p>
        ) : (
          <Link href="/hote" className="bg-primary text-white font-bold px-6 py-3 rounded-xl">{t("devenirHote")}</Link>
        )}
      </div>
    );
  }

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: clesHebergements.tous });
    queryClient.invalidateQueries({ queryKey: clesHebergements.villes });
  };

  const toggleAvailability = async (h: Hebergement) => {
    try {
      await modifierHebergement(h.id, { is_available: !h.is_available });
      toast.success(h.is_available ? t("masquee") : t("visible"));
      refresh();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };

  const remove = async (h: Hebergement) => {
    if (!window.confirm(t("supprimerQuestion", { nom: h.name }))) return;
    try {
      await supprimerHebergement(h.id);
      toast.success(t("supprimee"));
      refresh();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };

  const upcoming = reservations.filter((r) => r.status === "confirmed" && r.check_out >= isoDate());
  // Host's share (price of the nights minus the commission) on confirmed stays
  const revenue = reservations.filter((r) => r.status === "confirmed").reduce((s, r) => s + r.montants.montant_hote, 0);

  if (editing) {
    const fermer = () => {
      setEditing(null);
      setReprise(null);
    };
    const formulaire = (
      <HebergementForm
        key={reprise?.id ?? "nouvelle"}
        initial={editing === "new" ? undefined : editing}
        brouillon={editing === "new" ? reprise ?? undefined : undefined}
        onCancel={fermer}
        onSaved={async (h) => {
          if (editing === "new") toast.success(t("publiee"));
          // What the agent checked changed (address, a photo they saw): offline until their visit
          else if (h.statut_annonce === "en_verification" && editing.statut_annonce !== "en_verification") toast.success(t("miseAJourVerification"));
          // Photos only added: online at once, an agent checks them from a distance
          else if (h.statut_annonce === "publiee" && (h.images?.length ?? 0) > (editing.images?.length ?? 0)) toast.success(t("photosAjoutees"));
          else toast.success(t("miseAJour"));
          fermer();
          refresh();
          // A new listing that could join an Evasion collection goes to its Evasion page first (ADR-063)
          if (editing === "new") router.push((await evasionPageAfterCreation(h.id)) ?? `/hebergements/${h.id}`);
        }}
      />
    );
    return (
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8">
        <div className="mb-6 flex items-center gap-4">
          <button type="button" onClick={fermer} aria-label={tCommun("retour")}
            className="w-10 h-10 rounded-full bg-surface shadow-xs flex items-center justify-center text-dark hover:bg-light-muted transition-colors shrink-0">
            <ArrowLeft size={20} aria-hidden />
          </button>
          <h1 className="font-heading font-bold text-2xl sm:text-3xl text-dark">{editing === "new" ? t("nouvelle") : t("modifier")}</h1>
        </div>
        <div className="bg-surface rounded-3xl shadow-card p-5 sm:p-8">
          {/* Pre-launch: a new listing starts with the pre-registration (shown only if still to be accepted) */}
          {editing === "new" ? <PreinscriptionHote onCancel={fermer}>{formulaire}</PreinscriptionHote> : formulaire}
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 md:py-12">
      <FenetreOuverture ouverte={fenetre} onCreer={creerDepuisFenetre} onFermer={fermerFenetre} />
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-8">
        <div>
          <h1 className="font-heading font-bold text-2xl sm:text-3xl text-dark">{t("titre")}</h1>
          <p className="text-gray-500 text-sm mt-1">{t("sousTitre")}</p>
        </div>
        <button onClick={nouvelle} className="flex items-center justify-center gap-2 bg-primary text-white font-bold px-5 py-3 rounded-xl shadow-button hover:bg-primary-600">
          <Plus size={18} /> {t("nouvelle")}
        </button>
      </div>

      <CandidatureHote nbAnnonces={annonces.length} onNouvelle={nouvelle} />
      <VisitBanner />

      <div className="grid grid-cols-3 gap-3 sm:gap-4 mb-8">
        {[
          { label: t("stats.annonces"), value: annonces.length },
          { label: t("stats.aVenir"), value: upcoming.length },
          { label: t("stats.revenus"), value: formatPrice(revenue) },
        ].map((s) => (
          <div key={s.label} className="bg-surface rounded-2xl p-4 sm:p-5 border border-gray-100 shadow-xs min-w-0">
            <p className="text-xs text-muted font-medium">{s.label}</p>
            <p className="font-heading font-bold text-dark text-lg sm:text-2xl mt-1 truncate">{s.value}</p>
          </div>
        ))}
      </div>

      <div className="flex gap-6 border-b border-gray-200 mb-6 overflow-x-auto scrollbar-hide" role="tablist">
        {([["annonces", t("onglets.annonces", { nombre: annonces.length })], ["reservations", t("onglets.reservations", { nombre: reservations.length })], ["revenus", t("onglets.revenus")]] as const).map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
            className={cn("pb-3 text-sm font-bold whitespace-nowrap border-b-2 transition-colors", tab === id ? "text-brand border-primary" : "text-gray-400 border-transparent hover:text-dark")}>
            {label}
          </button>
        ))}
      </div>

      {tab === "annonces" && brouillons.length > 0 && (
        <BrouillonsHote brouillons={brouillons} onReprendre={(b) => {
          setReprise(b);
          setEditing("new");
        }} />
      )}

      {tab === "revenus" ? (
        <RevenusHote />
      ) : tab === "annonces" ? (
        isLoading ? (
          <div className="space-y-4">{[0, 1].map((i) => <div key={i} className="h-36 skeleton rounded-2xl" />)}</div>
        ) : annonces.length === 0 ? (
          <div className="bg-surface rounded-3xl p-10 sm:p-16 text-center border border-gray-100">
            <p className="text-gray-500 mb-4">{t("aucuneAnnonce")}</p>
            <button onClick={nouvelle} className="bg-primary text-white font-bold px-6 py-3 rounded-xl">{t("publierPremier")}</button>
          </div>
        ) : (
          <div className="space-y-4">
            {annonces.map((h) => (
              <article key={h.id} className="bg-surface rounded-2xl border border-gray-100 shadow-xs overflow-hidden flex flex-col sm:flex-row">
                <Link href={`/hebergements/${h.id}`} className="sm:w-48 h-40 sm:h-auto shrink-0 relative">
                  <img src={h.image_url || FALLBACK_IMAGE} alt={h.name} className={cn("w-full h-full object-cover", h.statut_annonce !== "publiee" && "grayscale opacity-60")} />
                  {!h.is_available && <span className="absolute top-3 left-3 bg-night text-white text-[10px] font-bold uppercase px-2 py-1 rounded-full">{t("masqueeBadge")}</span>}
                </Link>
                <div className="flex-1 p-5 min-w-0 flex flex-col">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h2 className="font-heading font-bold text-dark truncate">{h.name}</h2>
                      <p className="flex items-center gap-1 text-sm text-gray-500 mt-1"><MapPin size={13} className="text-brand" />{h.city} · {TYPE_LABELS[h.type]} · {t("pers", { nombre: h.max_guests })}</p>
                    </div>
                    <p className="font-heading font-bold text-brand whitespace-nowrap">{formatPrice(h.price_per_night)}<span className="text-xs text-gray-400 font-normal">/nuit</span></p>
                  </div>
                  <RatingBadge rating={h.rating} count={h.review_count} variant="full" className="mt-2" />
                  {(h.chambres == null || h.salles_de_bain == null || !h.point_repere) && (
                    <button type="button" onClick={() => setEditing(h)} className="relative zone-tactile flex items-start gap-1.5 text-left text-xs font-semibold text-amber-800 mt-2 hover:underline">
                      <AlertTriangle size={14} className="shrink-0 mt-px" /> {tAnnonce("detailsManquants")}
                    </button>
                  )}
                  {h.statut_annonce === "validee" && prelancement ? (
                    <div className="mt-3 text-sm bg-primary/5 text-brand rounded-xl px-3 py-2">
                      <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                        <span className="flex items-center gap-1.5 text-xs font-bold text-green-700"><ShieldCheck size={14} aria-hidden /> {tVerif("verifiee")}</span>
                        <span className="inline-flex items-center gap-1 bg-accent/15 text-amber-900 text-[11px] font-bold uppercase tracking-wide px-2 py-0.5 rounded-full">
                          <Hourglass size={12} aria-hidden /> {tPre("badge")}
                        </span>
                      </p>
                      <p className="mt-1 text-xs text-gray-600">{tPre("badgeAide")}</p>
                    </div>
                  ) : h.statut_annonce === "validee" ? (
                    <div className="mt-3 text-sm bg-amber-50 text-amber-900 rounded-xl px-3 py-2">
                      <p className="flex items-center gap-1.5 font-bold"><AlertTriangle size={14} aria-hidden /> {tPre("contratRequis")}</p>
                      <Link href="/hote/espace/contrat" className="inline-block mt-1 text-xs font-bold underline">{tPre("signerContrat")}</Link>
                    </div>
                  ) : h.statut_annonce === "publiee" || h.statut_annonce === "masquee" ? (
                    <p className="flex items-center gap-1.5 text-xs font-bold text-green-700 mt-2"><ShieldCheck size={14} /> {tVerif("verifiee")}</p>
                  ) : h.statut_annonce === "refusee" ? (
                    <div role="alert" className="mt-3 text-sm bg-red-50 text-red-800 rounded-xl px-3 py-2">
                      <p className="flex items-center gap-1.5 font-bold"><AlertTriangle size={14} /> {tVerif("refusee")}</p>
                      {h.motif_refus && <p className="mt-1">« {h.motif_refus} »</p>}
                      <p className="mt-1 text-xs">{tVerif("refuseeAide")}</p>
                      <button type="button" onClick={() => setEditing(h)} className="mt-2 inline-flex items-center gap-1.5 text-xs font-bold underline">
                        <Pencil size={13} aria-hidden /> {tVerif("corriger")}
                      </button>
                    </div>
                  ) : (
                    <div className="mt-3 text-sm bg-amber-50 text-amber-900 rounded-xl px-3 py-2">
                      <p className="flex items-center gap-1.5 font-bold"><Clock size={14} /> {tVerif("enAttente")}</p>
                      {/* What the host must do next, from the API (ADR-064) */}
                      <VisitStepHint />
                    </div>
                  )}
                  <HostInvitation listingId={h.id} moment="host_space" className="mt-3" />
                  <div className="flex flex-wrap gap-2 mt-auto pt-4">
                    <button onClick={() => setEditing(h)} className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-gray-100 text-dark text-sm font-medium hover:bg-gray-200"><Pencil size={14} /> {t("modifierCourt")}</button>
                    <Link href={`/hote/espace/calendrier/${h.id}`} className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-gray-100 text-dark text-sm font-medium hover:bg-gray-200"><CalendarDays size={14} /> {t("calendrier")}</Link>
                    <Link href={`/hote/espace/types/${h.id}`} className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-gray-100 text-dark text-sm font-medium hover:bg-gray-200"><BedDouble size={14} /> {t("typesLogement")}</Link>
                    <HostOfferLink listingId={h.id} listingType={h.type} className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-gray-100 text-dark text-sm font-medium hover:bg-gray-200" />
                    <button onClick={() => toggleAvailability(h)} className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-gray-100 text-dark text-sm font-medium hover:bg-gray-200">
                      {h.is_available ? <><EyeOff size={14} /> {t("masquer")}</> : <><Eye size={14} /> {t("publier")}</>}
                    </button>
                    <button onClick={() => remove(h)} className="flex items-center gap-1.5 px-4 py-2 rounded-full bg-red-50 text-red-700 text-sm font-medium hover:bg-red-100"><Trash2 size={14} /> Supprimer</button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )
      ) : resLoading ? (
        <div className="h-36 skeleton rounded-2xl" />
      ) : reservations.length === 0 ? (
        <div className="bg-surface rounded-3xl p-10 sm:p-16 text-center border border-gray-100 text-gray-500">{t("aucuneResa")}</div>
      ) : (
        <div className="space-y-3">
          {reservations.map((r) => (
            <article key={r.id} className="bg-surface rounded-2xl border border-gray-100 p-5 flex flex-col md:flex-row md:items-center gap-3 md:gap-6">
              <div className="flex-1 min-w-0">
                <p className="font-heading font-bold text-dark truncate">{r.hebergement_detail.name}</p>
                <p className="text-sm text-gray-500">{t("par", { nom: r.guest_name })} · <span className="font-mono text-xs">{r.reference}</span></p>
                {r.message && <p className="text-sm text-gray-600 mt-2 bg-gray-50 rounded-xl px-3 py-2 italic">« {r.message} »</p>}
              </div>
              <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm text-gray-600">
                <span className="flex items-center gap-1.5"><Calendar size={14} className="text-brand" />{formatDate(r.check_in)} → {formatDate(r.check_out)}</span>
                <span className="flex items-center gap-1.5"><Users size={14} className="text-brand" />{r.guests_count}</span>
              </div>
              <div className="flex items-center justify-between md:flex-col md:items-end gap-1">
                <span className="font-heading font-bold text-dark" title={t("montantHoteAide")}>
                  {formatPrice(r.montants.montant_hote)} <span className="text-xs font-normal text-gray-600">{t("pourVous")}</span>
                  {r.montants.frais_menage > 0 && (
                    <span className="block text-xs font-normal text-gray-600 md:text-right">{t("dontMenage", { montant: formatPrice(r.montants.frais_menage) })}</span>
                  )}
                  {!!r.montants.direct_deposit && r.status !== "cancelled" && (
                    <span className="block text-xs font-normal text-gray-600 md:text-right">{t("cautionARecevoir", { montant: formatPrice(r.montants.direct_deposit) })}</span>
                  )}
                </span>
                <span className={cn("text-xs font-bold px-2.5 py-1 rounded-full",
                  r.status === "cancelled" ? "bg-red-100 text-red-700" : r.status === "pending" ? "bg-amber-100 text-amber-800" : "bg-green-100 text-green-700")}>
                  {r.status === "cancelled"
                    ? t("annulee")
                    : r.status === "pending"
                      ? t("enAttentePaiement")
                      : `${r.paiement === "reussi" ? t("payee") : t("confirmee")} · ${tRes(`moyens.${PAYMENT_LABELS[r.payment_method] ?? "mobileMoney"}`)}`}
                </span>
                {r.status === "confirmed" && (
                  <button
                    onClick={() => contacterVoyageur(r)} disabled={contactId === r.id}
                    className="mt-1 flex items-center gap-1.5 px-4 py-2 rounded-full border border-primary/30 text-brand text-sm font-semibold hover:bg-primary/5 disabled:opacity-50"
                  >
                    <MessageCircle size={14} /> {contactId === r.id ? t("ouverture") : t("contacterNom", { nom: r.guest_name.split(" ")[0] })}
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

export default function EspaceHotePage() {
  return (
    <Suspense>
      <EspaceHoteContent />
    </Suspense>
  );
}

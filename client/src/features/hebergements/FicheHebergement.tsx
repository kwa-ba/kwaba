"use client";

import { lireHebergement } from "./api";
import { Link, useRouter } from "@/i18n/navigation";
import { Suspense, useCallback, useMemo, useRef, useState, type ReactNode } from "react";
import { motion } from "framer-motion";
import { useParams, useSearchParams } from "next/navigation";
import { useSession } from "next-auth/react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Award, BadgeCheck, MapPin, ChevronDown, ChevronUp, Share2, Calendar, MessageCircle, Pencil, ShieldCheck, Images } from "lucide-react";
import { toast } from "sonner";
import AlerteDisponibilite from "./AlerteDisponibilite";
import EquipementsLogement from "./EquipementsLogement";
import DetailsLogement from "@/components/hebergement/DetailsLogement";
import PhotosParPiece from "./PhotosParPiece";
import { libellePiece } from "./pieces";
import PolitiqueAnnulation from "@/components/hebergement/PolitiqueAnnulation";
import { FavoriteButton } from "@/features/favoris";
import RatingBadge from "@/components/ui/RatingBadge";
import { AvisSection } from "@/features/avis";
import { ProposerAuGroupe } from "@/features/voyages";
import { CarteLogement } from "@/features/carte";
import { OfferHeaderBadges, OfferSections, PackagePrice } from "@/features/evasion";
import LogementsSimilaires from "./LogementsSimilaires";
import { apiErrorMessage } from "@/lib/api";
import { addDays, calculateNights, SERVICE_FEE_RATE, cn, FALLBACK_IMAGE, isoDate, prixNuitFraisInclus } from "@/lib/utils";
import { nuitsIndisponibles, useDisponibilites } from "./disponibilites";
import DateRangeCalendar from "@/components/calendrier/DateRangeCalendar";
import Stepper from "@/components/ui/Stepper";
import Chargement from "@/components/ui/Chargement";
import Visionneuse from "@/components/ui/Visionneuse";
import { CONTOUR_FOCUS_PHOTO } from "@/components/ui/visionneuse-photos";
import { DirectDepositNotice, StayDepositLines, useDevisSejour, useTaux } from "@/features/paiements";
import { prixVariable } from "./tarifs";
import { contacterHote } from "@/features/messaging";
import { useTranslations } from "next-intl";
import { useFormat } from "@/lib/format";
import { LibelleType } from "@/components/hebergement/TypeLogement";
import { cheminQuartier, cheminVille, quartierDeAdresse, villeDuNom } from "@/lib/destinations";

/**
 * Place of photo i in the 4 × 2 desktop mosaic, so that it is always full whatever the number of photos:
 * the first one takes the left half, the others share the right half.
 */
function celluleMosaique(i: number, nombre: number) {
  if (nombre === 1) return "col-span-4 row-span-2";
  if (i === 0) return "col-span-2 row-span-2";
  if (nombre === 2) return "col-span-2 row-span-2";
  if (nombre === 3) return "col-span-2";
  // 4 photos: two small ones on top, a wide one under them
  if (nombre === 4 && i === 3) return "col-span-2";
  return "";
}

/** A gallery photo: a button that opens the viewer, or a plain frame for the placeholder image of a listing without photos. */
function CadrePhoto({ onAgrandir, label, className, children }: {
  onAgrandir?: () => void; label: string; className?: string; children: ReactNode;
}) {
  if (!onAgrandir) return <div className={className}>{children}</div>;
  return (
    <button type="button" onClick={onAgrandir} aria-label={label} className={cn(className, "cursor-zoom-in", CONTOUR_FOCUS_PHOTO)}>
      {children}
    </button>
  );
}

/** "Tokoin, Lomé", with links to the destination pages of the district and of the city when they exist. */
function Lieu({ city, location }: { city: string; location: string }) {
  const ville = villeDuNom(city);
  const quartier = ville && quartierDeAdresse(ville, location);
  const lien = "hover:text-brand hover:underline";
  return (
    <>
      {location && <>{ville && quartier ? <Link href={cheminQuartier(ville, quartier)} className={lien}>{location}</Link> : location}, </>}
      {ville ? <Link href={cheminVille(ville)} className={lien}>{city}</Link> : city}
    </>
  );
}

function HebergementContent() {
  const { formatDate, formatPrice } = useFormat();
  const { taux } = useTaux();
  const t = useTranslations("fiche");
  const tPieces = useTranslations("pieces");
  const tVisionneuse = useTranslations("visionneuse");
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const { data: session, status } = useSession();
  const today = isoDate();

  const [expanded, setExpanded] = useState(false);
  const [checkIn, setCheckIn] = useState(searchParams.get("check_in") || "");
  const [checkOut, setCheckOut] = useState(searchParams.get("check_out") || "");
  const [guests, setGuests] = useState(Number(searchParams.get("guests") || 1));
  // Unit type (a hotel's room type) and number of units: from the URL, otherwise the first type, 1 unit
  const [typeChoisi, setTypeChoisi] = useState(searchParams.get("type") || "");
  const [unites, setUnites] = useState(Math.max(1, Number(searchParams.get("unites") || 1)));
  const [contacting, setContacting] = useState(false);
  const [calendrierOuvert, setCalendrierOuvert] = useState(false);
  // Photo open in the full-screen viewer (null: closed)
  const [photoAgrandie, setPhotoAgrandie] = useState<number | null>(null);
  const carrousel = useRef<HTMLDivElement>(null);
  // Back on the page, the phone carousel shows the last photo seen in the viewer
  const fermerVisionneuse = useCallback((derniere: number) => {
    setPhotoAgrandie(null);
    const c = carrousel.current;
    if (c) c.scrollLeft = derniere * c.clientWidth;
  }, []);

  const choisirDates = (arrivee: string, depart: string) => {
    setCheckIn(arrivee);
    setCheckOut(depart);
    if (arrivee && depart) setCalendrierOuvert(false);
  };

  const { data: hebergement, isLoading, isError } = useQuery({
    queryKey: ["hebergement", params.id, status],
    queryFn: () => lireHebergement(params.id),
    enabled: status !== "loading",
    retry: false,
  });

  const types = hebergement?.types ?? [];
  const typeLogement = types.find((u) => u.id === typeChoisi) ?? types[0];
  const { data: periodes = [], isLoading: dispoChargement } = useDisponibilites(params.id, 365, typeLogement?.id);
  const indisponibles = useMemo(() => nuitsIndisponibles(periodes), [periodes]);
  const nights = calculateNights(checkIn, checkOut);
  const unitesMax = Math.min(typeLogement?.quantite ?? 1, 20);
  const nbUnites = Math.min(unites, unitesMax);
  const { data: devis, isError: devisEnErreur } = useDevisSejour(params.id, nights, typeLogement?.id, nbUnites, checkIn || undefined);

  if (isLoading || status === "loading") {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="h-10 w-2/3 skeleton rounded-xl" />
        <div className="h-72 md:h-[480px] skeleton rounded-3xl" />
      </div>
    );
  }

  if (isError || !hebergement) {
    return (
      <div className="min-h-[60vh] flex flex-col items-center justify-center gap-4 px-6 text-center">
        <p className="text-dark font-heading font-bold text-xl">{t("introuvable")}</p>
        <p className="text-muted">{t("introuvableTexte")}</p>
        <Link href="/recherche" className="bg-primary text-white font-bold px-6 py-3 rounded-xl">{t("voirHebergements")}</Link>
      </div>
    );
  }

  const isOwner = session?.user?.id === hebergement.host_id;
  const prixUnite = Number(typeLogement?.prix_nuit ?? hebergement.price_per_night);
  const capacite = (typeLogement?.capacite ?? hebergement.max_guests) * nbUnites;
  // Visitor's rate: 6 %, or 3 % if they already stayed with this host (loyal customer)
  const tauxFrais = hebergement.frais_voyageur ?? SERVICE_FEE_RATE;
  // The rate in force: a lower one is the loyal customer's
  const tauxNormal = taux.voyageur;
  // Displayed headline price: the night with service fees included, details just below
  // Price of one unit of the chosen type (the establishment's "from" price otherwise)
  const nuitTtc = prixNuitFraisInclus(prixUnite, tauxFrais);
  // Hotel or residence: price "all included", the fees melted into the price of the nights (grid of 15 December 2026)
  const toutCompris = Boolean(devis?.frais_inclus ?? hebergement.frais_inclus);
  const gallery = [hebergement.image_url, ...hebergement.images.filter((i) => i !== hebergement.image_url)].filter(Boolean);
  const photos = gallery.length ? gallery : [FALLBACK_IMAGE];
  // The placeholder image of a listing without photos does not open the viewer
  const agrandir = (i: number) => (gallery.length ? () => setPhotoAgrandie(i) : undefined);
  const reservationUrl = `/reservation/${hebergement.id}?check_in=${checkIn}&check_out=${checkOut}&guests=${Math.min(guests, capacite)}`
    + (typeLogement ? `&type=${typeLogement.id}&unites=${nbUnites}` : "");
  // Dates coming from the URL (search, shared link) but taken in the meantime
  let datesPrises = false;
  for (let d = checkIn; nights > 0 && d < checkOut; d = addDays(d, 1)) {
    if (indisponibles.has(d) || d < today) { datesPrises = true; break; }
  }
  const canBook = nights > 0 && !dispoChargement && !datesPrises && !isOwner && hebergement.is_available && !devis?.sejour_trop_court;

  const handleShare = async () => {
    const url = window.location.href;
    try {
      if (navigator.share) await navigator.share({ title: hebergement.name, url });
      else {
        await navigator.clipboard.writeText(url);
        toast.success(t("lienCopie"));
      }
    } catch {
      /* share cancelled */
    }
  };

  const handleContact = async () => {
    if (status !== "authenticated") {
      router.push(`/login?callbackUrl=${encodeURIComponent(`/hebergements/${hebergement.id}`)}`);
      return;
    }
    setContacting(true);
    try {
      const conversation = await contacterHote(hebergement.id);
      router.push(`/messages/${conversation.id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err));
      setContacting(false);
    }
  };

  const goBook = () => {
    if (!canBook) return;
    if (status !== "authenticated") router.push(`/login?callbackUrl=${encodeURIComponent(reservationUrl)}`);
    else router.push(reservationUrl);
  };

  return (
    <div className="bg-light pb-28 lg:pb-12">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3">
        <div className="flex items-center gap-2 text-sm text-muted min-w-0">
          <button onClick={() => router.back()} className="relative zone-tactile flex items-center gap-1 hover:text-brand transition-colors shrink-0">
            <ArrowLeft size={14} /> {t("retour")}
          </button>
          <span>/</span>
          <span className="text-dark truncate">{hebergement.name}</span>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 mb-6">
          <div className="min-w-0">
            <h1 className="font-heading font-bold text-dark text-2xl sm:text-3xl">{hebergement.name}</h1>
            {hebergement.est_verifie && (
              <p className="mt-2 inline-flex items-center gap-1.5 text-xs font-bold text-secondary bg-secondary/10 px-2.5 py-1 rounded-full">
                <BadgeCheck size={14} /> {t("verifieSurPlace")}
              </p>
            )}
            <OfferHeaderBadges listingId={hebergement.id} />
            <div className="flex items-center gap-x-3 gap-y-1 mt-2 flex-wrap text-sm">
              <a href="#avis" className="hover:underline" aria-label={hebergement.review_count ? t("noteVoirAvis", { note: hebergement.rating.toFixed(1), nombre: hebergement.review_count }) : t("nouveauVoirAvis")}>
                <RatingBadge rating={hebergement.rating} count={hebergement.review_count} variant="full" />
              </a>
              <span className="text-muted">·</span>
              <span className="flex items-center gap-1 text-muted"><MapPin size={14} /><span><Lieu city={hebergement.city} location={hebergement.location} /></span></span>
              <span className="text-muted">·</span>
              <LibelleType type={hebergement.type} className="text-muted" />
              <span className="text-muted">·</span>
              <span className="text-muted">{t("jusquA", { nombre: hebergement.max_guests })}</span>
              {hebergement.statut_verification === "verifiee" && (
                <>
                  <span className="text-muted">·</span>
                  <span className="flex items-center gap-1 font-semibold text-brand" title={t("verifieAide")}>
                    <BadgeCheck size={15} /> {t("verifieBadge")}
                  </span>
                </>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button onClick={handleShare} aria-label={t("partager")} className="relative zone-tactile flex items-center gap-2 border border-gray-200 rounded-xl px-4 py-2 text-sm text-dark hover:bg-light-muted transition-colors">
              <Share2 size={15} /><span className="hidden sm:inline">{t("partager")}</span>
            </button>
            <FavoriteButton variant="button" hebergementId={hebergement.id} initial={hebergement.is_favorite} />
          </div>
        </div>

        {/* Gallery: horizontal carousel on mobile, mosaic on desktop; a photo opens the full-screen viewer */}
        <div ref={carrousel} className="md:hidden -mx-4 mb-8 flex overflow-x-auto snap-x snap-mandatory scrollbar-hide" tabIndex={0} role="region" aria-label={hebergement.name}>
          {photos.map((img, i) => (
            <div key={img + i} className="snap-center shrink-0 w-full px-4">
              <CadrePhoto onAgrandir={agrandir(i)} label={tVisionneuse("agrandir", { photo: `${hebergement.name}, photo ${i + 1}` })} className="relative block w-full rounded-2xl">
                <img src={img} alt={`${hebergement.name}, photo ${i + 1}`} className="w-full h-64 object-cover rounded-2xl" />
                {hebergement.legendes_photos?.[img] && <span className="absolute bottom-3 left-3 bg-surface/90 text-dark text-xs font-semibold px-2.5 py-1 rounded-full">{libellePiece(hebergement.legendes_photos[img], tPieces)}</span>}
                <span className="absolute bottom-3 right-3 bg-black/60 text-white text-xs px-2 py-1 rounded-full">{i + 1}/{photos.length}</span>
              </CadrePhoto>
            </div>
          ))}
        </div>
        <div className="relative hidden md:grid grid-cols-4 grid-rows-2 gap-3 h-[420px] lg:h-[480px] rounded-3xl overflow-hidden mb-12 shadow-card">
          {photos.slice(0, 5).map((img, i) => (
            <CadrePhoto key={img + i} onAgrandir={agrandir(i)} label={tVisionneuse("agrandir", { photo: `${hebergement.name}, photo ${i + 1}` })}
              className={cn("relative block w-full h-full overflow-hidden", celluleMosaique(i, Math.min(photos.length, 5)))}>
              <img src={img} alt={`${hebergement.name}, photo ${i + 1}`} className="w-full h-full object-cover hover:scale-105 transition-transform duration-700" />
              {hebergement.legendes_photos?.[img] && <span className="absolute bottom-3 left-3 bg-surface/90 text-dark text-xs font-semibold px-2.5 py-1 rounded-full">{libellePiece(hebergement.legendes_photos[img], tPieces)}</span>}
            </CadrePhoto>
          ))}
          {gallery.length > 5 && (
            <button type="button" onClick={() => setPhotoAgrandie(0)}
              className="absolute bottom-4 right-4 flex items-center gap-2 bg-surface text-dark text-sm font-semibold px-4 py-2.5 rounded-xl shadow-card hover:bg-light focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-primary">
              <Images size={16} aria-hidden /> {t("voirPhotos", { nombre: gallery.length })}
            </button>
          )}
        </div>
        {photoAgrandie !== null && (
          <Visionneuse photos={gallery} depart={photoAgrandie} nom={hebergement.name} onClose={fermerVisionneuse}
            legende={(url) => (hebergement.legendes_photos?.[url] ? libellePiece(hebergement.legendes_photos[url], tPieces) : undefined)} />
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          <div className="lg:col-span-2 space-y-6">
            <section className="bg-background rounded-2xl shadow-card p-5 sm:p-6 flex items-center justify-between gap-4">
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-12 h-12 rounded-full bg-primary/10 text-brand font-bold flex items-center justify-center shrink-0">
                  {hebergement.host_name?.[0]?.toUpperCase() ?? "H"}
                </div>
                <div className="min-w-0">
                  <p className="text-sm text-muted">{t("hote")}</p>
                  <p className="font-heading font-bold text-dark truncate">{hebergement.host_name || t("hoteKwaba")}</p>
                  {(hebergement.hote_verifie || hebergement.hote_fondateur) && (
                    <div className="flex flex-wrap gap-x-3 gap-y-0.5 mt-0.5">
                      {hebergement.hote_verifie && (
                        <p className="flex items-center gap-1 text-xs font-bold text-green-700" title={t("hoteVerifieAide")}>
                          <ShieldCheck size={13} /> {t("hoteVerifie")}
                        </p>
                      )}
                      {hebergement.hote_fondateur && (
                        <p className="flex items-center gap-1 text-xs font-bold text-amber-700" title={t("hoteFondateurAide")}>
                          <Award size={13} aria-hidden /> {t("hoteFondateur")}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              </div>
              {isOwner ? (
                <Link href="/hote/espace" className="flex items-center gap-2 text-sm font-bold text-brand border border-primary/30 rounded-xl px-4 py-2 hover:bg-primary/5">
                  <Pencil size={15} /> {t("gerer")}
                </Link>
              ) : (
                <button onClick={handleContact} disabled={contacting} className="flex items-center gap-2 text-sm font-bold text-brand border border-primary/30 rounded-xl px-4 py-2 hover:bg-primary/5 disabled:opacity-50 shrink-0">
                  <MessageCircle size={15} /> {contacting ? t("ouverture") : t("contacter")}
                </button>
              )}
            </section>

            <section className="bg-background rounded-2xl shadow-card p-5 sm:p-6">
              <h2 className="font-heading font-bold text-dark text-xl mb-4">{t("description")}</h2>
              <div className="text-gray-600 leading-relaxed">
                <motion.div animate={{ height: expanded ? "auto" : "4.8rem" }} transition={{ duration: 0.3 }} className="overflow-hidden" style={{ height: "4.8rem" }}>
                  <p className="whitespace-pre-line">{hebergement.description || t("aucuneDescription")}</p>
                </motion.div>
                {(hebergement.description?.length ?? 0) > 180 && (
                  <button onClick={() => setExpanded(!expanded)} className="flex items-center gap-1 text-brand font-medium text-sm mt-3 hover:underline">
                    {expanded ? <>{t("voirMoins")} <ChevronUp size={14} /></> : <>{t("voirPlus")} <ChevronDown size={14} /></>}
                  </button>
                )}
              </div>
            </section>

            <OfferSections listingId={hebergement.id} />
            <DetailsLogement h={hebergement} />
            <PhotosParPiece photos={gallery} legendes={hebergement.legendes_photos} nom={hebergement.name}
              onAgrandir={(url) => setPhotoAgrandie(gallery.indexOf(url))} />

            <section className="bg-background rounded-2xl shadow-card p-5 sm:p-6">
              <h2 className="font-heading font-bold text-dark text-xl mb-4">{t("equipements")}</h2>
              <EquipementsLogement amenities={hebergement.amenities} />
            </section>

            <PolitiqueAnnulation politique={hebergement.politique_annulation ?? "moderee"} />

            <AvisSection hebergementId={hebergement.id} isOwner={isOwner} hostName={hebergement.host_name || t("lHote")} />

            <section className="bg-background rounded-2xl shadow-card p-5 sm:p-6">
              <h2 className="font-heading font-bold text-dark text-xl mb-4">{t("localisation")}</h2>
              {hebergement.position && (
                <div className="h-56 sm:h-72 rounded-xl overflow-hidden bg-light-muted mb-3">
                  <CarteLogement key={hebergement.id} position={hebergement.position} />
                </div>
              )}
              <p className="text-sm font-semibold text-dark"><Lieu city={hebergement.city} location={hebergement.location} /></p>
              <p className="text-sm text-muted mt-0.5">{t("adresseApres")}</p>
            </section>
          </div>

          <div className="lg:col-span-1" id="reserver">
            <div className="bg-surface rounded-3xl shadow-soft border border-gray-100 p-5 sm:p-7 lg:sticky lg:top-28">
              <div className="mb-5">
                <div className="flex flex-wrap items-baseline gap-x-2">
                  <span className="text-dark font-heading font-bold text-3xl">{formatPrice(nuitTtc.total)}</span>
                  <span className="text-muted text-sm font-medium whitespace-nowrap">{t(toutCompris ? "parNuitToutCompris" : "parNuitFraisInclus")}</span>
                </div>
                {!toutCompris && (
                  <PackagePrice listingId={hebergement.id}>
                    <p className="text-xs text-gray-500 mt-1">
                      {t("detailNuit", { prix: formatPrice(prixUnite), frais: formatPrice(nuitTtc.frais), taux: Math.round(tauxFrais * 100) })}
                    </p>
                  </PackagePrice>
                )}
              </div>

              {types.length > 1 && (
                <fieldset className="mb-4 space-y-2">
                  <legend className="text-[10px] text-dark font-bold uppercase tracking-widest mb-2">{t("typeLogement")}</legend>
                  {types.map((u) => (
                    <label key={u.id} className={cn("flex items-center justify-between gap-3 border rounded-xl px-3 py-2.5 cursor-pointer",
                      u.id === typeLogement?.id ? "border-primary bg-primary/5" : "border-gray-200 hover:border-primary/40")}>
                      <span className="flex items-center gap-2 min-w-0">
                        <input type="radio" name="type-logement" checked={u.id === typeLogement?.id} className="accent-primary"
                          onChange={() => { setTypeChoisi(u.id); setUnites(1); }} />
                        <span className="min-w-0">
                          <span className="block text-sm font-semibold text-dark truncate">{u.nom}</span>
                          <span className="block text-xs text-gray-500">{t("capaciteUnite", { nombre: u.capacite })}</span>
                        </span>
                      </span>
                      <span className="text-sm font-semibold text-dark whitespace-nowrap">{formatPrice(u.prix_nuit)}</span>
                    </label>
                  ))}
                </fieldset>
              )}

              <div className="border border-gray-200 rounded-2xl overflow-hidden mb-4">
                <div className="grid grid-cols-2 divide-x divide-gray-200">
                  {([[t("arrivee"), checkIn], [t("depart"), checkOut]] as const).map(([libelle, valeur]) => (
                    <button
                      key={libelle} type="button" onClick={() => setCalendrierOuvert(!calendrierOuvert)} aria-expanded={calendrierOuvert}
                      className={cn("px-4 py-3 text-left hover:bg-gray-50", calendrierOuvert && "bg-gray-50")}
                    >
                      <span className="text-[10px] text-dark font-bold uppercase tracking-widest mb-1.5 flex items-center gap-1"><Calendar size={10} />{libelle}</span>
                      <span className={cn("text-sm font-medium", valeur ? "text-dark" : "text-gray-400")}>
                        {valeur ? formatDate(valeur, { day: "numeric", month: "short", year: "numeric" }) : t("ajouter")}
                      </span>
                    </button>
                  ))}
                </div>
                {calendrierOuvert && (
                  <div className="border-t border-gray-200 p-3">
                    <DateRangeCalendar checkIn={checkIn} checkOut={checkOut} onChange={choisirDates} indisponibles={indisponibles} chargement={dispoChargement} />
                  </div>
                )}
                {unitesMax > 1 && (
                  <Stepper
                    className="border-t border-gray-200 px-4 py-3"
                    label={t("unites")} hint={t("maximum", { nombre: unitesMax })}
                    value={nbUnites} min={1} max={unitesMax} onChange={setUnites}
                  />
                )}
                <Stepper
                  className="border-t border-gray-200 px-4 py-3"
                  label={t("voyageurs")} hint={t("maximum", { nombre: capacite })}
                  value={Math.min(guests, capacite)} min={1} max={capacite} onChange={setGuests}
                />
              </div>

              {datesPrises && (
                <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3 mb-3">
                  {t("datesPrises")}{" "}
                  <button type="button" onClick={() => { choisirDates("", ""); setCalendrierOuvert(true); }} className="font-bold underline">{t("autresDates")}</button>
                </p>
              )}
              {datesPrises && checkIn >= today && !isOwner && (
                <AlerteDisponibilite key={`${checkIn}-${checkOut}-${typeLogement?.id ?? ""}`} hebergementId={hebergement.id}
                  checkIn={checkIn} checkOut={checkOut} typeLogement={typeLogement?.id} nbUnites={nbUnites} />
              )}

              {devis?.sejour_trop_court && (
                <p role="alert" className="text-sm bg-amber-50 text-amber-900 rounded-xl px-3 py-2">{t("sejourMinimum", { nombre: devis.sejour_min ?? 1 })}</p>
              )}
              {nights > 0 && !datesPrises && (
                <div className="space-y-3 py-4 border-t border-gray-100 text-sm">
                  <div className="flex justify-between gap-2">
                    <span className="text-gray-600">
                      {toutCompris
                        ? <>{nbUnites > 1 && <>{t("unitesNombre", { nombre: nbUnites })} × </>}{t("nuitsToutCompris", { nombre: nights })}</>
                        : prixVariable(devis?.prix_nuits, prixUnite, nbUnites, nights)
                        ? <>{nbUnites > 1 && <>{t("unitesNombre", { nombre: nbUnites })} × </>}{t("nuitsPrixVariable", { nombre: nights })}</>
                        : <>{formatPrice(prixUnite)} × {nbUnites > 1 && <>{t("unitesNombre", { nombre: nbUnites })} × </>}{t("nuits", { nombre: nights })}</>}
                    </span>
                    <span className="text-dark">{devis ? formatPrice(devis.prix_nuits + (toutCompris ? devis.frais_service : 0)) : <Chargement />}</span>
                  </div>
                  {!toutCompris && <div className="flex justify-between gap-2">
                    <span className="text-gray-600">
                      {t("fraisService", { taux: Number((tauxFrais * 100).toFixed(2)) })}
                      {tauxFrais < tauxNormal && <span className="block text-xs text-secondary font-semibold">{t("clientFidele")}</span>}
                    </span>
                    <span className="text-dark">{devis ? formatPrice(devis.frais_service) : <Chargement />}</span>
                  </div>}
                  {devis && devis.frais_menage > 0 && (
                    <div className="flex justify-between gap-2">
                      <span className="text-gray-600">{t("fraisMenage")}</span>
                      <span className="text-dark">{formatPrice(devis.frais_menage)}</span>
                    </div>
                  )}
                  {devis && <StayDepositLines showNone={!devis.direct_deposit} deposit={devis.deposit} guaranteeFee={devis.guarantee_fee}
                    guaranteeCover={devis.guarantee_cover} />}
                  <div className="flex justify-between font-heading font-bold pt-3 border-t border-gray-100 text-lg">
                    <span className="text-dark">{t("total")}</span>
                    <span className="text-brand">{devis ? formatPrice(devis.total) : <Chargement />}</span>
                  </div>
                  <DirectDepositNotice amount={devis?.direct_deposit} />
                  {devisEnErreur && <p role="alert" className="text-xs text-red-700">{t("prixIndisponible")}</p>}
                </div>
              )}

              <button onClick={goBook} disabled={!canBook} className="w-full bg-primary text-white font-heading font-bold text-center py-4 rounded-xl hover:bg-primary-600 shadow-md transition-all mt-2 disabled:opacity-50 disabled:cursor-not-allowed">
                {isOwner ? t("votreHebergement") : !hebergement.is_available ? t("indisponible") : nights > 0 ? t("reserver") : t("selectionnezDates")}
              </button>
              <p className="text-center text-muted text-xs mt-3">{t("debiteEnsuite")}</p>
              {!isOwner && <div className="mt-4"><ProposerAuGroupe hebergementId={hebergement.id} /></div>}
            </div>
          </div>
        </div>

        <LogementsSimilaires hebergement={hebergement} />
      </div>

      {/* Mobile booking bar */}
      <div className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-surface border-t border-gray-100 px-4 py-3 flex items-center justify-between gap-3 shadow-[0_-4px_20px_rgba(0,0,0,0.06)]">
        <div className="min-w-0">
          <p className="font-heading font-bold text-dark truncate">{formatPrice(devis && nights > 0 ? devis.total : nuitTtc.total)}</p>
          <p className="text-xs text-muted">{nights > 0 ? t(toutCompris ? "nuitsToutCompris" : "nuitsFraisInclus", { nombre: nights }) : t(toutCompris ? "parNuitToutCompris" : "parNuitFraisInclus")}</p>
        </div>
        <button
          onClick={() => (canBook ? goBook() : document.getElementById("reserver")?.scrollIntoView({ behavior: "smooth" }))}
          disabled={isOwner}
          className="bg-primary text-white font-bold px-6 py-3 rounded-xl disabled:opacity-50 shrink-0"
        >
          {isOwner ? t("votreAnnonce") : canBook ? t("reserver") : t("choisirDates")}
        </button>
      </div>
    </div>
  );
}

export default function HebergementPage() {
  return (
    <Suspense>
      <HebergementContent />
    </Suspense>
  );
}

"use client";

import { chercherHebergements } from "./api";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { usePathname, useRouter } from "@/i18n/navigation";
import { useSession } from "next-auth/react";
import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, List, Map as IconeCarte, Search, SlidersHorizontal, X } from "lucide-react";
import { cn } from "@/lib/utils";
import Chargement from "@/components/ui/Chargement";
import PropertyCard from "@/components/hebergement/PropertyCard";
import { BandeauBientot } from "./BientotDisponible";
import { useAucunLogement } from "./hooks";
import DateRangeField from "@/components/ui/DateRangeField";
import GuestsField from "@/components/ui/GuestsField";
import Select from "@/components/ui/Select";
import { useTranslations } from "next-intl";
import ChampDestination from "./ChampDestination";
import { EQUIPEMENTS_PRINCIPAUX, IDS_EQUIPEMENTS, estRegle, useEquipements } from "./AmenityBadge";
import { CarteResultats } from "@/features/carte";
import { useFormat } from "@/lib/format";
import { ICONES_TYPES, TYPES_LOGEMENT } from "@/components/hebergement/TypeLogement";
import { EvasionFilters, OfferCardBadges, clearedEvasionParams, evasionParams, useEvasionOffers } from "@/features/evasion";

const SORTS = [
  { id: "", label: "pertinence" },
  { id: "prix_asc", label: "prixCroissant" },
  { id: "prix_desc", label: "prixDecroissant" },
  { id: "note", label: "meilleuresNotes" },
];


// Behind « more amenities »: every other amenity, and the house rules a traveller looks for
const REGLES_RECHERCHEES = ["animaux_acceptes", "non_fumeur", "fumeur_autorise", "fetes_autorisees"];
const AUTRES_EQUIPEMENTS = IDS_EQUIPEMENTS.filter((id) => !EQUIPEMENTS_PRINCIPAUX.includes(id)
  && (!estRegle(id) || REGLES_RECHERCHEES.includes(id)));

const FILTER_KEYS = ["city", "check_in", "check_out", "guests", "type", "sort", "price_min", "price_max", "petit_dejeuner", "equipements", "disponibles"] as const;

function RechercheContent() {
  const { AMENITIES } = useEquipements();
  const { formatDate, TYPE_LABELS } = useFormat();
  const t = useTranslations("recherche");
  const aucunLogement = useAucunLogement();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { status } = useSession();

  // The URL is the source of truth: shareable and works with the back button
  const params = Object.fromEntries(FILTER_KEYS.map((k) => [k, searchParams.get(k) ?? ""])) as Record<(typeof FILTER_KEYS)[number], string>;

  const [city, setCity] = useState(params.city);
  const [checkIn, setCheckIn] = useState(params.check_in);
  const [checkOut, setCheckOut] = useState(params.check_out);
  const [guests, setGuests] = useState(params.guests || "1");
  const [priceMin, setPriceMin] = useState(params.price_min);
  const [priceMax, setPriceMax] = useState(params.price_max);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [carte, setCarte] = useState(false);
  // Listing pointed at in the list: its price stands out on the map
  const [survol, setSurvol] = useState<string | null>(null);
  const [tousEquipements, setTousEquipements] = useState(false);

  // Syncs the form again when the URL changes (search from the navbar, back button…)
  useEffect(() => {
    setCity(searchParams.get("city") ?? "");
    setCheckIn(searchParams.get("check_in") ?? "");
    setCheckOut(searchParams.get("check_out") ?? "");
    setGuests(searchParams.get("guests") || "1");
    setPriceMin(searchParams.get("price_min") ?? "");
    setPriceMax(searchParams.get("price_max") ?? "");
  }, [searchParams]);

  // Kwa-Ba Évasion: its collection, zone and field filters (f_<field>) go to the API as they are
  const evasion = evasionParams(searchParams);

  const pushParams = (patch: Partial<Record<(typeof FILTER_KEYS)[number], string>> | Record<string, string>) => {
    const next = new URLSearchParams(searchParams.toString());
    for (const [k, v] of Object.entries(patch)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    router.push(`${pathname}?${next.toString()}`, { scroll: false });
  };

  const submitSearch = (e?: React.FormEvent) => {
    e?.preventDefault();
    const validDates = checkIn && checkOut && checkOut > checkIn;
    pushParams({
      city: city.trim(),
      check_in: validDates ? checkIn : "",
      check_out: validDates ? checkOut : "",
      guests: guests === "1" ? "" : guests,
      price_min: priceMin,
      price_max: priceMax,
    });
    setFiltersOpen(false);
  };

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["hebergements", "recherche", searchParams.toString(), status],
    queryFn: async () => {
      const query: Record<string, string> = {};
      for (const k of FILTER_KEYS) if (params[k]) query[k] = params[k];
      return chercherHebergements({ ...query, ...evasion });
    },
    enabled: status !== "loading",
  });

  const results = data?.results ?? [];
  const avecDates = Boolean(params.check_in && params.check_out);
  const nbDisponibles = results.filter((h) => h.disponibilite?.disponible).length;
  const stayQuery = params.check_in && params.check_out
    ? `?check_in=${params.check_in}&check_out=${params.check_out}&guests=${params.guests || 1}`
    : "";
  const equipements = params.equipements ? params.equipements.split(",") : [];
  const basculerEquipement = (id: string) => {
    const suivants = equipements.includes(id) ? equipements.filter((e) => e !== id) : [...equipements, id];
    pushParams({ equipements: suivants.join(",") });
  };
  const activeCount = [params.type, params.sort, params.price_min, params.price_max, params.petit_dejeuner, evasion.evasion_collection].filter(Boolean).length + equipements.length;
  const { data: offresEvasion } = useEvasionOffers(results.map((h) => h.id));
  const grille = cn("grid grid-cols-1 sm:grid-cols-2 gap-5", !carte && "xl:grid-cols-3");

  const typesChips = (
    <div className="flex flex-wrap gap-2">
      {["", ...TYPES_LOGEMENT].map((id) => {
        const Icone = id ? ICONES_TYPES[id as keyof typeof ICONES_TYPES] : null;
        return (
          <button
            key={id}
            onClick={() => pushParams({ type: id })}
            aria-pressed={params.type === id}
            className={cn("flex items-center gap-1.5 px-3 py-2 rounded-full text-sm border transition-colors", params.type === id ? "bg-primary text-white border-primary" : "bg-surface text-dark border-gray-200 hover:border-primary/40")}
          >
            {Icone && <Icone size={15} aria-hidden />}
            {id ? TYPE_LABELS[id] : t("types.tous")}
          </button>
        );
      })}
    </div>
  );

  const filtersPanel = (
    <div className="space-y-6">
      <div>
        <p className="text-xs text-muted font-bold uppercase tracking-wider mb-2">{t("typeLogement")}</p>
        {typesChips}
      </div>

      <div>
        <p className="text-xs text-muted font-bold uppercase tracking-wider mb-2">{t("equipements")}</p>
        <div className="flex flex-wrap gap-2">
          {[...EQUIPEMENTS_PRINCIPAUX, ...AUTRES_EQUIPEMENTS.filter((id) => tousEquipements || equipements.includes(id))].map((id) => [id, AMENITIES[id]] as const).map(([id, { label }]) => (
            <button
              key={id}
              onClick={() => basculerEquipement(id)}
              aria-pressed={equipements.includes(id)}
              className={cn("px-3 py-1.5 rounded-full text-sm border transition-colors", equipements.includes(id) ? "bg-primary text-white border-primary" : "bg-surface text-dark border-gray-200 hover:border-primary/40")}
            >
              {label}
            </button>
          ))}
        </div>
        <button type="button" onClick={() => setTousEquipements((v) => !v)} aria-expanded={tousEquipements}
          className="mt-2 text-sm font-bold text-brand hover:underline">
          {tousEquipements ? t("moinsEquipements") : t("plusEquipements")}
        </button>
      </div>

      <div>
        <p className="text-xs text-muted font-bold uppercase tracking-wider mb-2">{t("trierPar")}</p>
        <Select
          label={t("trierPar")} value={params.sort}
          onChange={(v) => pushParams({ sort: v })}
          options={SORTS.map((o) => ({ value: o.id, label: t(`tris.${o.label}`) }))}
        />
      </div>

      <EvasionFilters search={searchParams} onChange={pushParams} />

      <label className="flex items-center gap-3 cursor-pointer">
        <input type="checkbox" className="accent-primary w-5 h-5" checked={params.petit_dejeuner === "inclus"}
          onChange={(e) => pushParams({ petit_dejeuner: e.target.checked ? "inclus" : "" })} />
        <span className="text-sm font-semibold text-dark">{t("petitDejInclus")}</span>
      </label>

      <div>
        <p className="text-xs text-muted font-bold uppercase tracking-wider mb-2">{t("prixParNuit")}</p>
        <div className="flex items-center gap-2">
          <input type="number" inputMode="numeric" min={0} placeholder={t("min")} value={priceMin} onChange={(e) => setPriceMin(e.target.value)} className="w-full min-w-0 border border-gray-200 rounded-lg px-3 py-2 text-base sm:text-sm text-dark outline-hidden" />
          <span className="text-muted">-</span>
          <input type="number" inputMode="numeric" min={0} placeholder={t("max")} value={priceMax} onChange={(e) => setPriceMax(e.target.value)} className="w-full min-w-0 border border-gray-200 rounded-lg px-3 py-2 text-base sm:text-sm text-dark outline-hidden" />
        </div>
        <button onClick={() => submitSearch()} className="mt-3 w-full bg-primary text-white py-2.5 rounded-xl text-sm font-medium hover:bg-primary-700 transition-colors">
          {t("appliquer")}
        </button>
      </div>

      {activeCount > 0 && (
        <button
          onClick={() => { setPriceMin(""); setPriceMax(""); pushParams({ type: "", sort: "", price_min: "", price_max: "", petit_dejeuner: "", equipements: "", ...clearedEvasionParams(searchParams) }); }}
          className="w-full text-sm font-semibold text-gray-500 hover:text-brand"
        >
          {t("effacerFiltres")}
        </button>
      )}
    </div>
  );

  return (
    <div className="min-h-screen bg-light">
      <div className="bg-surface border-b border-gray-100 shadow-xs px-4 sm:px-6 py-4">
        <form method="post" onSubmit={submitSearch} className="max-w-7xl mx-auto grid grid-cols-2 lg:flex gap-2 sm:gap-3 items-stretch">
          <label className="col-span-2 lg:flex-1 flex items-center gap-3 border border-gray-200 rounded-xl px-4 py-3 bg-surface focus-within:border-primary transition-colors">
            <Search size={16} className="text-muted shrink-0" />
            <ChampDestination
              value={city} onChange={setCity}
              // Suggested city chosen: the search starts right away
              onVille={(ville) => pushParams({ city: ville })}
              placeholder={t("destinationExemple")}
              ariaLabel={t("destination")}
              className="flex-1 min-w-0"
              inputClassName="w-full text-base sm:text-sm text-dark placeholder:text-muted outline-hidden bg-transparent"
              listeClassName="-left-11 -right-4"
            />
          </label>
          <DateRangeField
            checkIn={checkIn} checkOut={checkOut}
            onChange={(a, d) => { setCheckIn(a); setCheckOut(d); }}
            className="col-span-2 lg:w-[20rem]"
          />
          <GuestsField value={Number(guests) || 1} onChange={(n) => setGuests(String(n))} className="lg:w-48" />
          <button type="submit" className="bg-primary text-white px-6 py-3 rounded-xl flex items-center justify-center gap-2 font-medium text-sm hover:bg-primary-700 transition-colors">
            <Search size={16} />
            {t("rechercher")}
          </button>
        </form>
      </div>

      <div className={cn("mx-auto px-4 sm:px-6 py-6", carte ? "max-w-[100rem]" : "max-w-7xl")}>
        <div className={cn("flex", carte ? "flex-col lg:flex-row lg:gap-6" : "gap-8")}>
          {!carte && (
            <aside className="w-64 shrink-0 hidden lg:block">
              <div className="bg-surface rounded-2xl shadow-card p-5 sticky top-24">
                <div className="flex items-center gap-2 mb-5">
                  <SlidersHorizontal size={16} className="text-brand" />
                  <h2 className="font-heading font-semibold text-dark">{t("filtres")}</h2>
                </div>
                {filtersPanel}
              </div>
            </aside>
          )}

          <div className={cn("flex-1 min-w-0", carte && "lg:flex-none lg:w-[55%] xl:w-1/2")}>
            {/* Below md the buttons go under the title and may wrap: on one line they made the page wider than a phone screen */}
            <div className="flex flex-col gap-3 mb-6 md:flex-row md:items-center md:justify-between">
              {isLoading ? (
                <p className="text-muted text-sm">{t("rechercheEnCours")}</p>
              ) : (
                <div className="min-w-0">
                <h1 className="text-dark font-medium">
                  <span className="font-heading font-bold text-2xl">{results.length}</span>{" "}
                  {t("hebergements", { nombre: results.length })}
                  {params.city && <span className="text-muted font-normal"> {t("aVille", { ville: params.city })}</span>}
                  {avecDates && <span className="text-muted font-normal text-sm"> · {t("disponiblesSurPeriode", { nombre: nbDisponibles, debut: formatDate(params.check_in, { day: "numeric", month: "numeric", year: "numeric" }), fin: formatDate(params.check_out, { day: "numeric", month: "numeric", year: "numeric" }) })}</span>}
                </h1>
                {results.length > 0 && (
                  <p className="flex items-center gap-1.5 text-xs font-semibold text-green-700 mt-1">
                    <BadgeCheck size={14} aria-hidden /> {t("tousVerifies")}
                  </p>
                )}
                </div>
              )}
              <div className="flex flex-wrap items-center gap-2 md:shrink-0">
                {avecDates && (
                  <button onClick={() => pushParams({ disponibles: params.disponibles ? "" : "true" })} aria-pressed={Boolean(params.disponibles)}
                    className={cn("flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold border",
                      params.disponibles ? "bg-primary text-white border-primary" : "bg-surface text-dark border-gray-200")}>
                    {t("disponiblesUniquement")}
                  </button>
                )}
                <button onClick={() => setCarte((c) => !c)} aria-pressed={carte} className="flex items-center gap-2 border border-gray-200 bg-surface rounded-full px-4 py-2 text-sm font-semibold text-dark">
                  {carte ? <List size={15} /> : <IconeCarte size={15} />} {carte ? t("masquerCarte") : t("afficherCarte")}
                </button>
                <button onClick={() => setFiltersOpen(true)} className={cn("flex items-center gap-2 border border-gray-200 bg-surface rounded-full px-4 py-2 text-sm font-semibold text-dark", !carte && "lg:hidden")}>
                  <SlidersHorizontal size={15} /> {t("filtres")}{activeCount > 0 && <span className="bg-primary text-white text-[10px] rounded-full w-5 h-5 flex items-center justify-center">{activeCount}</span>}
                </button>
              </div>
            </div>

            {/* Types always visible without the side panel (the other filters are in the "Filters" panel) */}
            <div className={cn("-mt-2 mb-5 overflow-x-auto", !carte && "lg:hidden")}>{typesChips}</div>

            {/* On a phone, the map replaces the list */}
            <div className={cn(carte && "hidden lg:block")}>
              {isError ? (
                <div className="bg-surface rounded-2xl shadow-card p-12 text-center">
                  <p className="text-dark font-semibold mb-2">{t("erreurChargement")}</p>
                  <button onClick={() => refetch()} className="text-brand font-bold hover:underline">{t("reessayer")}</button>
                </div>
              ) : isLoading ? (
                <div className={grille}>
                  {[0, 1, 2, 3, 4, 5].map((i) => <div key={i} className="h-72 rounded-2xl skeleton" />)}
                </div>
              ) : results.length === 0 && aucunLogement ? (
                <BandeauBientot />
              ) : results.length === 0 ? (
                <div className="bg-surface rounded-2xl shadow-card p-10 sm:p-16 text-center">
                  <div className="mx-auto w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mb-4">
                    <Search size={28} className="text-brand" />
                  </div>
                  <p className="text-dark font-heading font-semibold text-xl mb-2">{t("aucunResultat")}</p>
                  <p className="text-muted">{t("aucunResultatTexte")}</p>
                  <button onClick={() => router.push(pathname)} className="mt-4 text-brand font-bold hover:underline">{t("voirTous")}</button>
                </div>
              ) : (
                <section aria-labelledby="liste-resultats" className={grille}>
                  <h2 id="liste-resultats" className="sr-only">{t("listeResultats")}</h2>
                  {results.map((h) => (
                    <div key={h.id} className="relative" onMouseEnter={carte ? () => setSurvol(h.id) : undefined} onMouseLeave={carte ? () => setSurvol(null) : undefined}>
                      <PropertyCard property={h} query={stayQuery} />
                      <OfferCardBadges offers={offresEvasion?.[h.id]} />
                    </div>
                  ))}
                </section>
              )}
            </div>
          </div>

          {carte && (
            // Whole screen on a phone; beside the list on a computer, without going past the bottom of the screen
            <div className="fixed inset-0 z-50 bg-light-muted lg:z-auto lg:sticky lg:top-24 lg:flex-1 lg:h-[calc(100dvh-14rem)] lg:min-h-112 lg:rounded-2xl lg:overflow-hidden lg:shadow-card">
              <CarteResultats logements={results} query={stayQuery} ville={params.city} survol={survol} />
              <div className="lg:hidden absolute top-3 left-3 flex gap-2">
                <button onClick={() => setCarte(false)} className="flex items-center gap-2 bg-surface rounded-full px-4 py-2 text-sm font-semibold text-dark shadow-md">
                  <List size={15} /> {t("masquerCarte")}
                </button>
                <button onClick={() => setFiltersOpen(true)} className="flex items-center gap-2 bg-surface rounded-full px-4 py-2 text-sm font-semibold text-dark shadow-md">
                  <SlidersHorizontal size={15} /> {t("filtres")}{activeCount > 0 && <span className="bg-primary text-white text-[10px] rounded-full w-5 h-5 flex items-center justify-center">{activeCount}</span>}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {filtersOpen && (
        <div className={cn("fixed inset-0 z-60", !carte && "lg:hidden")} role="dialog" aria-modal="true" aria-label={t("filtres")}>
          <div className="absolute inset-0 bg-black/40" onClick={() => setFiltersOpen(false)} />
          <div className="absolute bottom-0 inset-x-0 bg-surface rounded-t-3xl p-5 pb-8 max-h-[85vh] overflow-y-auto lg:top-0 lg:right-auto lg:w-96 lg:max-h-none lg:rounded-none lg:rounded-r-3xl">
            <div className="flex items-center justify-between mb-5">
              <h2 className="font-heading font-bold text-lg text-dark">{t("filtres")}</h2>
              <button onClick={() => setFiltersOpen(false)} className="p-2 -mr-2" aria-label={t("fermer")}><X size={20} /></button>
            </div>
            {filtersPanel}
          </div>
        </div>
      )}
    </div>
  );
}

export default function RecherchePage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-light flex items-center justify-center"><p className="text-muted"><Chargement /></p></div>}>
      <RechercheContent />
    </Suspense>
  );
}

"use client";

import { fermerDates, rouvrirDates } from "./api";
import { clesHebergements, useHebergementHote } from "./hooks";
import { useMemo, useState } from "react";
import { Link } from "@/i18n/navigation";
import { useParams, useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Lock, Trash2, User } from "lucide-react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { addDays, calculateNights, cn, isoDate } from "@/lib/utils";
import { useDisponibilites, type PeriodeIndispo } from "./disponibilites";
import MonthGrid from "@/components/calendrier/MonthGrid";
import SubPageHeader from "@/components/layout/SubPageHeader";
import { useTranslations } from "next-intl";
import { useFormat } from "@/lib/format";

export default function CalendrierHotePage() {
  const { formatDate } = useFormat();
  const t = useTranslations("calendrierHote");
  // Opened from the establishment space (ADR-051): back there
  const retour = useSearchParams().get("depuis") === "pro" ? "/pro/annonces" : "/hote/espace";
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const today = isoDate();
  const [month, setMonth] = useState(() => new Date());
  // Selection in nights (bounds included): from the evening of `debut` to the evening of `fin`
  const [debut, setDebut] = useState("");
  const [fin, setFin] = useState("");
  const [motif, setMotif] = useState("");
  const [envoi, setEnvoi] = useState(false);
  // Unit type shown and closed ("": the whole establishment)
  const [typeChoisi, setTypeChoisi] = useState("");
  // Rooms of the type to close ("": all of them), for the ones sold elsewhere (reception, other sites)
  const [quantite, setQuantite] = useState("");

  const { data: hebergement } = useHebergementHote(id);
  const types = hebergement?.types ?? [];
  const { data: periodes = [], isLoading } = useDisponibilites(id, 540, typeChoisi || undefined);
  const nomType = types.find((u) => u.id === typeChoisi)?.nom;
  // The type concerned by a closure: the one shown, or the only one of the establishment
  const typeFerme = typeChoisi || (types.length === 1 ? types[0].id : "");
  const unitesType = types.find((u) => u.id === typeFerme)?.quantite ?? 1;
  const plusieursUnites = unitesType > 1;

  const choisirType = (valeur: string) => {
    setTypeChoisi(valeur);
    setDebut(""); setFin(""); setQuantite("");
  };
  // "Closed · Suite", "Booked · Awa K. · 2 rooms"
  const precision = (p: PeriodeIndispo) => [p.type_logement ?? (p.type === "blocage" && types.length > 1 ? t("toutEtablissement") : null),
    p.nb_unites && (p.nb_unites > 1 || p.type === "blocage") ? t("unitesNombre", { nombre: p.nb_unites }) : null].filter(Boolean).join(" · ");

  // For each booked night: the period covering it (booking or closure)
  const parNuit = useMemo(() => {
    const m = new Map<string, PeriodeIndispo>();
    for (const p of periodes) for (let d = p.debut; d < p.fin; d = addDays(d, 1)) m.set(d, p);
    return m;
  }, [periodes]);

  // Several rooms of the type: a night with bookings or some rooms closed can still be closed in part (the API checks
  // the rooms left); only a full closure stops it
  const nuitsFermees = useMemo(() => {
    const s = new Set<string>();
    for (const p of periodes) if (p.type === "blocage" && !p.nb_unites) for (let d = p.debut; d < p.fin; d = addDays(d, 1)) s.add(d);
    return s;
  }, [periodes]);
  const bloquee = (iso: string) => (plusieursUnites ? nuitsFermees.has(iso) : parNuit.has(iso));

  const selectionLibre = (a: string, b: string) => {
    for (let d = a; d <= b; d = addDays(d, 1)) if (bloquee(d)) return false;
    return true;
  };

  const clic = (iso: string) => {
    if (bloquee(iso) || iso < today) return;
    if (!debut || fin || iso < debut) {
      setDebut(iso);
      setFin("");
    } else if (selectionLibre(debut, iso)) {
      setFin(iso);
    } else {
      toast.error(t("selectionInvalide"));
    }
  };

  const finSel = fin || debut;

  const renderDay = (iso: string) => {
    const p = parNuit.get(iso);
    const passe = iso < today;
    const selectionne = !!debut && iso >= debut && iso <= finSel;
    return {
      disabled: passe || bloquee(iso),
      title: p ? [p.type === "reservation" ? `${t("reserve")} · ${p.voyageur}` : `${t("ferme")}${p.motif ? ` · ${p.motif}` : ""}`, precision(p)]
        .filter(Boolean).join(" · ") : undefined,
      className: cn(
        "rounded-lg mx-0.5",
        passe && "text-gray-300",
        !passe && !p && !selectionne && "text-dark hover:bg-gray-100 font-medium",
        p?.type === "reservation" && !passe && "bg-blue-100 text-blue-800 font-semibold",
        p?.type === "blocage" && !passe && "bg-[repeating-linear-gradient(135deg,var(--color-gray-100),var(--color-gray-100)_4px,var(--color-gray-200)_4px,var(--color-gray-200)_8px)] text-gray-500 line-through",
        selectionne && "bg-dark text-inverse font-bold",
      ),
    };
  };

  const rafraichir = () => queryClient.invalidateQueries({ queryKey: clesHebergements.disponibilites(id) });

  const fermer = async () => {
    if (!debut) return;
    setEnvoi(true);
    try {
      const partielle = plusieursUnites && Number(quantite) > 0;
      await fermerDates(id, {
        debut, fin: addDays(finSel, 1), motif: motif.trim(),
        ...(partielle ? { type_logement: typeFerme, quantite: Number(quantite) } : typeChoisi ? { type_logement: typeChoisi } : {}),
      });
      toast.success(t("datesFermees"));
      setDebut(""); setFin(""); setMotif(""); setQuantite("");
      rafraichir();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  const rouvrir = async (p: PeriodeIndispo) => {
    try {
      await rouvrirDates(p.id as string);
      toast.success(t("datesRouvertes"));
      rafraichir();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };

  const aVenir = periodes.filter((p) => p.fin > today);
  const nbNuits = debut ? calculateNights(debut, addDays(finSel, 1)) : 0;

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 md:py-12">
      <SubPageHeader title={t("titre")} subtitle={hebergement?.name ?? "…"} back={retour} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-surface rounded-3xl shadow-card p-4 sm:p-6">
          {(types.length > 1 || plusieursUnites) && (
            <label className="flex flex-col sm:flex-row sm:items-center gap-2 mb-4">
              <span className="text-sm font-medium text-dark">{t("typeAffiche")}</span>
              <select value={typeChoisi} onChange={(e) => choisirType(e.target.value)}
                className="border border-gray-200 rounded-xl px-3 py-2 text-base sm:text-sm outline-hidden focus:border-primary bg-surface">
                {types.length > 1 && <option value="">{t("toutEtablissement")}</option>}
                {types.map((u) => <option key={u.id} value={u.id}>{u.nom}</option>)}
              </select>
            </label>
          )}
          {isLoading ? <div className="h-80 skeleton rounded-2xl" /> : (
            <MonthGrid month={month} onMonthChange={setMonth} count={2} minMonth={new Date()} renderDay={renderDay} onDayClick={clic} />
          )}
          <div className="flex flex-wrap gap-4 mt-5 text-xs text-gray-600">
            <span className="flex items-center gap-1.5"><span className="w-4 h-4 rounded-sm bg-surface border border-gray-200" /> {t("libre")}</span>
            <span className="flex items-center gap-1.5"><span className="w-4 h-4 rounded-sm bg-blue-100" /> {t("reserve")}</span>
            <span className="flex items-center gap-1.5"><span className="w-4 h-4 rounded-sm bg-[repeating-linear-gradient(135deg,var(--color-gray-100),var(--color-gray-100)_3px,var(--color-gray-200)_3px,var(--color-gray-200)_6px)]" /> {t("fermeParVous")}</span>
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-surface rounded-3xl shadow-card p-5">
            <h2 className="font-heading font-bold text-dark mb-2 flex items-center gap-2"><Lock size={16} className="text-brand" /> {t("fermerTitre")}</h2>
            {!debut ? (
              <p className="text-sm text-muted">{t("aide")}{types.length > 1 && <> {nomType ? t("aideType", { nom: nomType }) : t("aideEtablissement")}</>}</p>
            ) : (
              <div className="space-y-3">
                <p className="text-sm text-dark">
                  {t.rich("nuitsDu", { debut: formatDate(debut, { day: "numeric", month: "long" }), fin: formatDate(finSel, { day: "numeric", month: "long" }), strong: (x) => <strong>{x}</strong> })}
                  <span className="text-muted"> ({nbNuits} nuit{nbNuits > 1 ? "s" : ""})</span>
                </p>
                {types.length > 1 && <p className="text-xs font-semibold text-dark">{nomType ?? t("toutEtablissement")}</p>}
                {!fin && <p className="text-xs text-muted">{t("etendre")}</p>}
                {plusieursUnites && (
                  <label className="block">
                    <span className="text-sm font-medium text-dark">{t("quantiteFermer")}</span>
                    <input type="number" inputMode="numeric" min={1} max={unitesType} value={quantite} onChange={(e) => setQuantite(e.target.value)}
                      placeholder={t("toutes", { nombre: unitesType })}
                      className="mt-1 w-full border border-gray-200 rounded-xl px-3 py-2.5 text-base sm:text-sm outline-hidden focus:border-primary" />
                    <span className="block text-xs text-muted mt-1">{t("quantiteAide")}</span>
                  </label>
                )}
                <input value={motif} onChange={(e) => setMotif(e.target.value)} maxLength={120} placeholder={t("motif")}
                  className="w-full border border-gray-200 rounded-xl px-3 py-2.5 text-base sm:text-sm outline-hidden focus:border-primary" />
                <div className="flex gap-2">
                  <button onClick={() => { setDebut(""); setFin(""); }} className="flex-1 py-2.5 rounded-xl border border-gray-200 text-sm font-medium">{t("annuler")}</button>
                  <button onClick={fermer} disabled={envoi} className="flex-1 py-2.5 rounded-xl bg-dark text-inverse text-sm font-bold disabled:opacity-50">
                    {envoi ? "..." : t("fermerDates")}
                  </button>
                </div>
              </div>
            )}
          </div>

          <div className="bg-surface rounded-3xl shadow-card p-5">
            <h2 className="font-heading font-bold text-dark mb-3">{t("aVenir")}</h2>
            {aVenir.length === 0 ? (
              <p className="text-sm text-muted">{t("rienAVenir")}</p>
            ) : (
              <ul className="space-y-2">
                {aVenir.map((p) => (
                  <li key={`${p.type}-${p.id}`} className={cn("rounded-xl p-3 text-sm flex items-start justify-between gap-2", p.type === "reservation" ? "bg-blue-50" : "bg-gray-50")}>
                    <div className="min-w-0">
                      <p className="font-semibold text-dark">
                        {p.type === "blocage"
                          ? t("nuitsDuTexte", { debut: formatDate(p.debut, { day: "numeric", month: "short" }), fin: formatDate(addDays(p.fin, -1), { day: "numeric", month: "short" }) })
                          : `${formatDate(p.debut, { day: "numeric", month: "short" })} → ${formatDate(p.fin, { day: "numeric", month: "short" })}`}
                      </p>
                      <p className="text-xs text-gray-600 flex items-center gap-1 truncate">
                        {p.type === "reservation" ? <><User size={12} /> {p.voyageur} · {p.reference}</> : <><Lock size={12} /> {p.motif || t("ferme")}</>}
                        {precision(p) && <> · {precision(p)}</>}
                      </p>
                    </div>
                    {p.type === "blocage" && (
                      <button onClick={() => rouvrir(p)} className="flex items-center gap-1 text-xs font-semibold text-red-600 hover:underline shrink-0">
                        <Trash2 size={13} /> {t("rouvrir")}
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
            <Link href="/hote/espace" className="block mt-4 text-sm font-semibold text-brand hover:underline">{t("voirToutes")}</Link>
          </div>
        </div>
      </div>
    </div>
  );
}

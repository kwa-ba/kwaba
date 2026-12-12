"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { CalendarRange, ChevronDown, Plus, Trash2 } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { creerTarif, listerTarifs, supprimerTarif, type TarifPeriode } from "./api";
import { JOURS_SEMAINE, resumeJours } from "./tarifs";

const CHAMP = "w-full rounded-xl border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40";

function Formulaire({ typeId, onFin }: { typeId: string; onFin: () => void }) {
  const t = useTranslations("tarifsPeriode");
  const queryClient = useQueryClient();
  const [libelle, setLibelle] = useState("");
  const [debut, setDebut] = useState("");
  const [fin, setFin] = useState("");
  const [jours, setJours] = useState<number[]>([]);
  const [prix, setPrix] = useState("");
  const [minimum, setMinimum] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const basculer = (jour: number) => setJours((j) => (j.includes(jour) ? j.filter((x) => x !== jour) : [...j, jour]));

  const enregistrer = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnvoi(true);
    try {
      await creerTarif(typeId, {
        libelle: libelle.trim(), debut, fin, jours,
        prix_nuit: prix ? Number(prix) : null, sejour_min: minimum ? Number(minimum) : null,
      });
      toast.success(t("ajoute"));
      await queryClient.invalidateQueries({ queryKey: ["hebergements", "tarifs", typeId] });
      onFin();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <form onSubmit={enregistrer} className="mt-3 rounded-2xl border border-gray-100 bg-gray-50 p-4 space-y-3">
      <label className="block text-sm">
        <span className="font-semibold text-dark">{t("libelle")}</span>
        <input value={libelle} onChange={(e) => setLibelle(e.target.value)} maxLength={60} placeholder={t("libelleExemple")} className={cn(CHAMP, "mt-1")} />
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label className="block text-sm">
          <span className="font-semibold text-dark">{t("du")}</span>
          <input type="date" required value={debut} onChange={(e) => setDebut(e.target.value)} className={cn(CHAMP, "mt-1")} />
        </label>
        <label className="block text-sm">
          <span className="font-semibold text-dark">{t("au")}</span>
          <input type="date" required value={fin} min={debut || undefined} onChange={(e) => setFin(e.target.value)} className={cn(CHAMP, "mt-1")} />
        </label>
      </div>
      <p className="text-xs text-gray-500 -mt-1">{t("auAide")}</p>
      <fieldset>
        <legend className="text-sm font-semibold text-dark">{t("nuits")}</legend>
        <div className="mt-1.5 flex flex-wrap gap-1.5">
          {JOURS_SEMAINE.map((jour) => (
            <button key={jour} type="button" aria-pressed={jours.includes(jour)} onClick={() => basculer(jour)}
              className={cn("px-3 py-1.5 rounded-full text-xs font-semibold border",
                jours.includes(jour) ? "bg-primary text-white border-primary" : "bg-white text-dark border-gray-200 hover:bg-gray-100")}>
              {t(`jours.${jour}`)}
            </button>
          ))}
        </div>
        <p className="text-xs text-gray-500 mt-1">{t("nuitsAide")}</p>
      </fieldset>
      <div className="grid grid-cols-2 gap-3">
        <label className="block text-sm">
          <span className="font-semibold text-dark">{t("prix")}</span>
          <input type="number" min={1} inputMode="numeric" value={prix} onChange={(e) => setPrix(e.target.value)} className={cn(CHAMP, "mt-1")} />
        </label>
        <label className="block text-sm">
          <span className="font-semibold text-dark">{t("sejourMin")}</span>
          <input type="number" min={1} max={30} inputMode="numeric" value={minimum} onChange={(e) => setMinimum(e.target.value)} className={cn(CHAMP, "mt-1")} />
        </label>
      </div>
      <div className="flex gap-2">
        <button type="submit" disabled={envoi || !debut || !fin || (!prix && !minimum)}
          className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">{t("ajouter")}</button>
        <button type="button" onClick={onFin} className="px-4 py-2 rounded-xl bg-gray-100 text-dark text-sm font-semibold hover:bg-gray-200">{t("annuler")}</button>
      </div>
    </form>
  );
}

function LignePeriode({ periode, typeId }: { periode: TarifPeriode; typeId: string }) {
  const t = useTranslations("tarifsPeriode");
  const { formatDate, formatPrice } = useFormat();
  const queryClient = useQueryClient();
  const nomsJours = periode.jours.map((j) => t(`jours.${j}`));

  const retirer = async () => {
    if (!window.confirm(t("supprimerQuestion"))) return;
    try {
      await supprimerTarif(periode.id);
      await queryClient.invalidateQueries({ queryKey: ["hebergements", "tarifs", typeId] });
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };

  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5 border-b border-gray-100 last:border-0 text-sm">
      <span className="font-semibold text-dark">{periode.libelle || t("sansNom")}</span>
      <span className="text-gray-600">{t("periode", { du: formatDate(periode.debut), au: formatDate(periode.fin) })}</span>
      {nomsJours.length > 0 && <span className="text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">{resumeJours(nomsJours)}</span>}
      <span className="ml-auto flex items-center gap-3">
        {periode.prix_nuit !== null && <span className="font-bold text-dark">{formatPrice(Number(periode.prix_nuit))}</span>}
        {periode.sejour_min !== null && <span className="text-xs text-gray-600">{t("minimumNuits", { n: periode.sejour_min })}</span>}
        <button type="button" onClick={retirer} aria-label={t("supprimer")} className="p-1.5 rounded-full text-red-700 hover:bg-red-50"><Trash2 size={14} /></button>
      </span>
    </li>
  );
}

/** Prices by period and minimum stays of a unit type (ADR-051, lot 2), folded under the type's card. */
export default function TarifsPeriode({ typeId }: { typeId: string }) {
  const t = useTranslations("tarifsPeriode");
  const [ouvert, setOuvert] = useState(false);
  const [ajout, setAjout] = useState(false);
  const { data } = useQuery({ queryKey: ["hebergements", "tarifs", typeId], queryFn: () => listerTarifs(typeId), enabled: ouvert });

  return (
    <div className="mt-4 border-t border-gray-100 pt-3">
      <button type="button" onClick={() => setOuvert((o) => !o)} aria-expanded={ouvert}
        className="w-full flex items-center gap-2 text-sm font-semibold text-brand">
        <CalendarRange size={16} aria-hidden /> {t("titre")}
        <ChevronDown size={16} className={cn("ml-auto transition-transform", ouvert && "rotate-180")} aria-hidden />
      </button>
      {ouvert && (
        <div className="mt-2">
          <p className="text-xs text-gray-500">{t("aide")}</p>
          {data && data.results.length > 0 && (
            <ul className="mt-2">{data.results.map((p) => <LignePeriode key={p.id} periode={p} typeId={typeId} />)}</ul>
          )}
          {data && data.results.length === 0 && !ajout && <p className="text-sm text-gray-500 mt-2">{t("vide")}</p>}
          {ajout ? <Formulaire typeId={typeId} onFin={() => setAjout(false)} /> : (
            <button type="button" onClick={() => setAjout(true)} className="mt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-brand hover:underline">
              <Plus size={14} aria-hidden /> {t("nouvelle")}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

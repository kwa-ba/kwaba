"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { ChevronDown, Copy, Link2, Plus, RefreshCw, RotateCw, Trash2, TriangleAlert } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { ajouterCalendrier, lireIcal, nouvelleAdresseIcal, supprimerCalendrier, synchroniserCalendrier, type EtatIcal } from "./api";

const CHAMP = "w-full rounded-xl border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40";

/**
 * Calendar synchronisation with the other platforms by iCal (ADR-051, lot 4): the address to give them, and their
 * calendars read here every 30 minutes (their nights close one room of the type).
 */
export default function SynchroIcal({ typeId, ouvertParDefaut = false }: { typeId: string; ouvertParDefaut?: boolean }) {
  const t = useTranslations("synchroIcal");
  const { formatDate } = useFormat();
  const queryClient = useQueryClient();
  const cle = ["hebergements", "ical", typeId];
  const [ouvert, setOuvert] = useState(ouvertParDefaut);
  const [ajout, setAjout] = useState(false);
  const [nom, setNom] = useState("");
  const [url, setUrl] = useState("");
  const [enCours, setEnCours] = useState(false);
  const { data } = useQuery({ queryKey: cle, queryFn: () => lireIcal(typeId), enabled: ouvert });

  const agir = async (action: () => Promise<EtatIcal>, succes?: string) => {
    setEnCours(true);
    try {
      queryClient.setQueryData(cle, await action());
      if (succes) toast.success(succes);
      return true;
    } catch (err) {
      toast.error(apiErrorMessage(err));
      return false;
    } finally {
      setEnCours(false);
    }
  };

  const copier = async (adresse: string) => {
    await navigator.clipboard.writeText(adresse);
    toast.success(t("copiee"));
  };

  const ajouter = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await agir(() => ajouterCalendrier(typeId, nom.trim(), url.trim()), t("ajoute"))) {
      setNom("");
      setUrl("");
      setAjout(false);
    }
  };

  return (
    <div className="mt-3 border-t border-gray-100 pt-3">
      <button type="button" onClick={() => setOuvert((o) => !o)} aria-expanded={ouvert} className="w-full flex items-center gap-2 text-sm font-semibold text-brand">
        <Link2 size={16} aria-hidden /> {t("titre")}
        <ChevronDown size={16} className={cn("ml-auto transition-transform", ouvert && "rotate-180")} aria-hidden />
      </button>
      {ouvert && data && (
        <div className="mt-3 space-y-4 text-sm">
          <section>
            <h3 className="font-semibold text-dark">{t("exportTitre")}</h3>
            <p className="text-xs text-gray-500 mt-0.5">{t("exportAide")}</p>
            {data.export ? (
              <div className="mt-2 flex gap-2">
                <input readOnly value={data.export} aria-label={t("exportTitre")} className={cn(CHAMP, "font-mono text-xs bg-gray-50")} onFocus={(e) => e.target.select()} />
                <button type="button" onClick={() => copier(data.export!)} aria-label={t("copier")} className="px-3 rounded-xl bg-gray-100 hover:bg-gray-200"><Copy size={14} /></button>
                <button type="button" disabled={enCours} onClick={() => window.confirm(t("regenererQuestion")) && agir(() => nouvelleAdresseIcal(typeId), t("regeneree"))}
                  aria-label={t("regenerer")} title={t("regenerer")} className="px-3 rounded-xl bg-gray-100 hover:bg-gray-200 disabled:opacity-50"><RotateCw size={14} /></button>
              </div>
            ) : (
              <button type="button" disabled={enCours} onClick={() => agir(() => nouvelleAdresseIcal(typeId))}
                className="mt-2 px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">{t("creerAdresse")}</button>
            )}
          </section>

          <section>
            <h3 className="font-semibold text-dark">{t("importTitre")}</h3>
            <p className="text-xs text-gray-500 mt-0.5">{t("importAide")}</p>
            {data.sources.length > 0 && (
              <ul className="mt-2">
                {data.sources.map((s) => (
                  <li key={s.id} className="py-2.5 border-b border-gray-100 last:border-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-dark">{s.nom}</span>
                      <span className={s.statut === "erreur" ? "text-xs px-2 py-0.5 rounded-full bg-red-50 text-red-700" : "text-xs px-2 py-0.5 rounded-full bg-primary/10 text-brand"}>
                        {s.statut === "erreur" ? t("enErreur") : t("nuitsImportees", { n: s.nb_evenements })}
                      </span>
                      <span className="ml-auto flex items-center gap-1">
                        <button type="button" disabled={enCours} onClick={() => agir(() => synchroniserCalendrier(s.id), t("synchronise"))}
                          aria-label={t("synchroniser")} title={t("synchroniser")} className="p-1.5 rounded-full hover:bg-gray-100 disabled:opacity-50"><RefreshCw size={14} /></button>
                        <button type="button" disabled={enCours} onClick={() => window.confirm(t("supprimerQuestion", { nom: s.nom })) && agir(() => supprimerCalendrier(s.id), t("supprime"))}
                          aria-label={t("supprimer")} title={t("supprimer")} className="p-1.5 rounded-full text-red-700 hover:bg-red-50 disabled:opacity-50"><Trash2 size={14} /></button>
                      </span>
                    </div>
                    <p className="text-xs text-gray-500 mt-0.5">
                      {s.derniere_synchro ? t("lu", { date: formatDate(s.derniere_synchro, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) }) : t("jamaisLu")}
                    </p>
                    {s.erreur && <p className="text-xs text-red-700 mt-1 flex gap-1"><TriangleAlert size={12} className="shrink-0 mt-0.5" aria-hidden /> {s.erreur}</p>}
                  </li>
                ))}
              </ul>
            )}
            {ajout ? (
              <form onSubmit={ajouter} className="mt-2 rounded-2xl border border-gray-100 bg-gray-50 p-3 space-y-2">
                <input required value={nom} onChange={(e) => setNom(e.target.value)} maxLength={60} placeholder={t("nomExemple")} aria-label={t("nom")} className={CHAMP} />
                <input required type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://…/calendar.ics" aria-label={t("adresse")} className={cn(CHAMP, "font-mono text-xs")} />
                <div className="flex gap-2">
                  <button type="submit" disabled={enCours || !nom.trim() || !url.trim()} className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">{t("ajouter")}</button>
                  <button type="button" onClick={() => setAjout(false)} className="px-4 py-2 rounded-xl bg-gray-100 text-dark text-sm font-semibold hover:bg-gray-200">{t("annuler")}</button>
                </div>
              </form>
            ) : data.sources.length < data.max_sources && (
              <button type="button" onClick={() => setAjout(true)} className="mt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-brand hover:underline">
                <Plus size={14} aria-hidden /> {t("nouveau")}
              </button>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

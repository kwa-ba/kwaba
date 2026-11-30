"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Download, FileSpreadsheet } from "lucide-react";
import { useFormat } from "@/lib/format";
import { messageErreurPdf, telechargerPdf } from "@/lib/documents";
import { lireReleve, urlReleveCsv } from "./api";
import { etablissementsKeys } from "./hooks";
import { derniersMois } from "./regles";
import type { Etablissement } from "./types";

/** Monthly statement (ADR-051, lot 3): stays whose departure falls in the month, amounts frozen at booking. */
export default function Releves({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.releves");
  const { formatDate, formatPrice } = useFormat();
  const mois = derniersMois(new Date(), 12);
  const [choisi, setChoisi] = useState(mois[0]);
  const [export_, setExport] = useState(false);
  const { data, isLoading } = useQuery({
    queryKey: etablissementsKeys.releve(etablissement.id, choisi), queryFn: () => lireReleve(etablissement.id, choisi),
  });

  const telecharger = async () => {
    setExport(true);
    try {
      await telechargerPdf(urlReleveCsv(etablissement.id, choisi), `releve-kwaba-${choisi}.csv`);
    } catch (err) {
      toast.error(await messageErreurPdf(err, t("exportImpossible")));
    } finally {
      setExport(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <label className="text-sm">
          <span className="block font-semibold text-dark mb-1">{t("mois")}</span>
          <select value={choisi} onChange={(e) => setChoisi(e.target.value)} className="rounded-xl border border-gray-200 px-3 py-2.5 bg-white first-letter:uppercase">
            {mois.map((m) => <option key={m} value={m}>{formatDate(`${m}-01`, { month: "long", year: "numeric" })}</option>)}
          </select>
        </label>
        <button type="button" onClick={telecharger} disabled={export_ || !data?.lignes.length}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">
          <Download size={16} aria-hidden /> {export_ ? t("export") : t("telecharger")}
        </button>
      </div>
      <p className="text-sm text-gray-600">{t("aide")}</p>

      {isLoading || !data ? <div className="h-64 skeleton rounded-3xl" aria-busy /> : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {([["sejours", String(data.totaux.sejours)], ["prixNuits", formatPrice(data.totaux.prix_nuits)],
              ["commission", formatPrice(data.totaux.commission)], ["partHote", formatPrice(data.totaux.part_hote)]] as const).map(([cle, valeur]) => (
              <div key={cle} className={cle === "partHote" ? "rounded-2xl bg-primary text-white p-5" : "rounded-2xl bg-surface border border-gray-100 shadow-xs p-5"}>
                <p className={cle === "partHote" ? "text-sm text-white/80" : "text-sm text-gray-600"}>{t(`totaux.${cle}`)}</p>
                <p className="font-heading font-bold text-2xl mt-1">{valeur}</p>
              </div>
            ))}
          </div>
          {data.lignes.length === 0 ? (
            <p className="flex items-center gap-2 text-sm text-gray-500 rounded-2xl border border-dashed border-gray-200 p-5">
              <FileSpreadsheet size={18} aria-hidden /> {t("vide")}
            </p>
          ) : (
            <div className="overflow-x-auto rounded-3xl bg-surface border border-gray-100 shadow-xs">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs text-gray-500 border-b border-gray-100">
                    <th className="px-4 py-3 font-medium">{t("colonnes.reference")}</th>
                    <th className="px-4 py-3 font-medium">{t("colonnes.sejour")}</th>
                    <th className="px-4 py-3 font-medium hidden md:table-cell">{t("colonnes.chambre")}</th>
                    <th className="px-4 py-3 font-medium text-right">{t("colonnes.prix")}</th>
                    <th className="px-4 py-3 font-medium text-right">{t("colonnes.commission")}</th>
                    <th className="px-4 py-3 font-medium text-right">{t("colonnes.part")}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.lignes.map((l) => (
                    <tr key={l.reference + l.check_in} className="border-b border-gray-50 last:border-0">
                      <td className="px-4 py-3 font-mono text-xs">{l.reference}</td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        {formatDate(l.check_in, { day: "numeric", month: "short" })} → {formatDate(l.check_out, { day: "numeric", month: "short" })}
                        <span className="text-gray-500"> · {t("nuits", { n: l.nuits })}</span>
                      </td>
                      <td className="px-4 py-3 text-gray-600 hidden md:table-cell">{l.type || l.annonce}{l.nb_unites > 1 ? ` × ${l.nb_unites}` : ""}</td>
                      <td className="px-4 py-3 text-right">{formatPrice(l.prix_nuits)}</td>
                      <td className="px-4 py-3 text-right text-gray-600">− {formatPrice(l.commission)}</td>
                      <td className="px-4 py-3 text-right font-semibold text-dark">{formatPrice(l.part_hote)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="text-xs text-gray-500">{t("versements")}</p>
        </>
      )}
    </div>
  );
}

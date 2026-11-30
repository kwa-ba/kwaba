"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Check, ChevronLeft, ChevronRight, LogIn, LogOut, MessageSquareText, Moon, Phone, Undo2, Users } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import { annulerArrivee, pointerArrivee } from "./api";
import { useReception } from "./hooks";
import { aujourdHui, decalerJour, jourAccessible, lienTelephone, peut, trierArrivees } from "./regles";
import type { Etablissement, Sejour } from "./types";

type Section = "arrivees" | "departs" | "en_sejour";
const ICONES = { arrivees: LogIn, departs: LogOut, en_sejour: Moon } as const;

function CarteSejour({ sejour, section, pointable, enCours, onPointer, onAnnuler }: {
  sejour: Sejour; section: Section; pointable: boolean; enCours: boolean; onPointer: () => void; onAnnuler: () => void;
}) {
  const t = useTranslations("pro.reception");
  const { formatDate } = useFormat();
  const arrive = Boolean(sejour.arrivee);
  return (
    <li className={arrive ? "rounded-2xl border border-primary/20 bg-primary/5 p-4" : "rounded-2xl border border-gray-100 bg-surface shadow-xs p-4"}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-heading font-bold text-dark">{sejour.voyageur.nom || t("voyageur")}</p>
          <p className="text-sm text-gray-600 mt-0.5">
            {[sejour.type || sejour.annonce, sejour.nb_unites > 1 ? t("unites", { n: sejour.nb_unites }) : null].filter(Boolean).join(" · ")}
          </p>
          <p className="text-xs text-gray-500 mt-1 flex flex-wrap gap-x-3 gap-y-1">
            <span className="inline-flex items-center gap-1"><Users size={12} aria-hidden /> {t("voyageurs", { n: sejour.voyageurs })}</span>
            <span>{t("sejour", { arrivee: formatDate(sejour.check_in, { day: "numeric", month: "short" }), depart: formatDate(sejour.check_out, { day: "numeric", month: "short" }), nuits: sejour.nuits })}</span>
            <span className="font-mono">{sejour.reference}</span>
          </p>
        </div>
        {sejour.voyageur.telephone && (
          <a href={lienTelephone(sejour.voyageur.telephone)} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-full bg-gray-100 text-dark text-sm font-medium hover:bg-gray-200">
            <Phone size={14} aria-hidden /> {sejour.voyageur.telephone}
          </a>
        )}
      </div>
      {sejour.message && (
        <p className="mt-3 text-sm text-gray-600 bg-gray-50 rounded-xl px-3 py-2 flex gap-2"><MessageSquareText size={16} className="shrink-0 mt-0.5" aria-hidden /> {sejour.message}</p>
      )}
      {section === "arrivees" && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          {arrive ? (
            <>
              <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand">
                <Check size={16} aria-hidden /> {t("arrive", { heure: formatDate(sejour.arrivee!.pointee_le, { hour: "2-digit", minute: "2-digit" }), par: sejour.arrivee!.par || "—" })}
              </span>
              {pointable && (
                <button type="button" onClick={onAnnuler} disabled={enCours} className="inline-flex items-center gap-1 text-xs text-gray-500 hover:underline disabled:opacity-50">
                  <Undo2 size={12} aria-hidden /> {t("annuler")}
                </button>
              )}
            </>
          ) : pointable ? (
            <button type="button" onClick={onPointer} disabled={enCours}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">
              <Check size={16} aria-hidden /> {t("pointer")}
            </button>
          ) : (
            <span className="text-xs text-gray-500">{t("attendu")}</span>
          )}
        </div>
      )}
    </li>
  );
}

/** Reception of a day: arrivals (marked as they come), departures, stays under way. Today by default, a week around. */
export default function Reception({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.reception");
  const { formatDate } = useFormat();
  const queryClient = useQueryClient();
  const today = aujourdHui();
  const [jour, setJour] = useState(today);
  const [enCours, setEnCours] = useState<string | null>(null);
  const { data, isLoading } = useReception(etablissement.id, jour);
  const pointable = jour === today && peut(etablissement.capacites, "pointer");

  const agir = async (reservationId: string, action: () => Promise<void>, succes: string) => {
    setEnCours(reservationId);
    try {
      await action();
      toast.success(succes);
      await queryClient.invalidateQueries({ queryKey: ["etablissements", etablissement.id] });
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnCours(null);
    }
  };

  const sections: { cle: Section; sejours: Sejour[] }[] = data
    ? [{ cle: "arrivees", sejours: trierArrivees(data.arrivees) }, { cle: "departs", sejours: data.departs }, { cle: "en_sejour", sejours: data.en_sejour }]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-heading font-bold text-xl text-dark first-letter:uppercase">
          {formatDate(jour, { weekday: "long", day: "numeric", month: "long" })}
        </h2>
        <div className="flex items-center gap-2">
          <button type="button" aria-label={t("veille")} disabled={!jourAccessible(decalerJour(jour, -1), today)} onClick={() => setJour(decalerJour(jour, -1))}
            className="w-10 h-10 rounded-full bg-surface shadow-xs flex items-center justify-center text-dark hover:bg-gray-100 disabled:opacity-40"><ChevronLeft size={18} /></button>
          <button type="button" onClick={() => setJour(today)} disabled={jour === today}
            className="px-4 py-2 rounded-full bg-surface shadow-xs text-sm font-semibold text-dark hover:bg-gray-100 disabled:opacity-60">{t("aujourdhui")}</button>
          <button type="button" aria-label={t("lendemain")} disabled={!jourAccessible(decalerJour(jour, 1), today)} onClick={() => setJour(decalerJour(jour, 1))}
            className="w-10 h-10 rounded-full bg-surface shadow-xs flex items-center justify-center text-dark hover:bg-gray-100 disabled:opacity-40"><ChevronRight size={18} /></button>
        </div>
      </div>
      {jour !== today && <p className="text-sm text-gray-600 bg-amber-50 text-amber-900 rounded-xl px-3 py-2">{t("pointageAujourdhui")}</p>}

      {isLoading || !data ? (
        <div className="h-72 skeleton rounded-3xl" aria-busy />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {sections.map(({ cle, sejours }) => {
            const Icone = ICONES[cle];
            return (
              <section key={cle} aria-labelledby={`section-${cle}`}>
                <h3 id={`section-${cle}`} className="flex items-center gap-2 font-heading font-bold text-dark mb-3">
                  <Icone size={18} className="text-brand" aria-hidden /> {t(`sections.${cle}`)}
                  <span className="ml-auto text-xs font-semibold px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">{sejours.length}</span>
                </h3>
                {sejours.length === 0 ? (
                  <p className="text-sm text-gray-500 rounded-2xl border border-dashed border-gray-200 p-4">{t(`vide.${cle}`)}</p>
                ) : (
                  <ul className="space-y-3">
                    {sejours.map((s) => (
                      <CarteSejour key={s.reservation_id} sejour={s} section={cle} pointable={pointable} enCours={enCours === s.reservation_id}
                        onPointer={() => agir(s.reservation_id, () => pointerArrivee(etablissement.id, s.reservation_id), t("pointe"))}
                        onAnnuler={() => agir(s.reservation_id, () => annulerArrivee(etablissement.id, s.reservation_id), t("pointageAnnule"))} />
                    ))}
                  </ul>
                )}
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}

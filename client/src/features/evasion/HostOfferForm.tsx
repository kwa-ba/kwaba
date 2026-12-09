"use client";

import { useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import Select from "@/components/ui/Select";
import { cn } from "@/lib/utils";
import { BOARD_TYPES, COASTAL_ZONES, MAX_SWIMMING_RULES_LENGTH, VIEWS } from "./catalog";
import InclusionsPicker from "./InclusionsPicker";
import { initialOffer, toInput } from "./offerForm";
import type { SeasideBoard, OfferInput } from "./types";

const SUPERVISED = [["unknown", null], ["yes", true], ["no", false]] as const;

interface HostOfferFormProps {
  saved: SeasideBoard | null;
  saving: boolean;
  onSave: (offer: OfferInput) => void;
  onRemove: () => void;
}

/** Block "Board & inclusions" of the host (EVA-06): the price stays the listing's, the package price. */
export default function HostOfferForm({ saved, saving, onSave, onRemove }: HostOfferFormProps) {
  const t = useTranslations("evasion");
  const [offer, setOffer] = useState<OfferInput>(() => initialOffer(saved));
  const change = (patch: Partial<OfferInput>) => setOffer((current) => ({ ...current, ...patch }));
  const submit = (e: FormEvent) => {
    e.preventDefault();
    onSave(toInput(offer));
  };

  return (
    <form onSubmit={submit} className="bg-surface rounded-3xl shadow-card p-5 sm:p-6 space-y-6">
      <div className="grid sm:grid-cols-2 gap-4">
        <div>
          <p className="text-sm font-semibold text-dark mb-1.5">{t("host.zone")}</p>
          <Select label={t("host.zone")} value={offer.coastal_zone} onChange={(v) => change({ coastal_zone: v })}
            options={COASTAL_ZONES.map((zone) => ({ value: zone, label: t(`zones.${zone}`) }))} />
        </div>
        <div>
          <p className="text-sm font-semibold text-dark mb-1.5">{t("host.view")}</p>
          <Select label={t("host.view")} value={offer.view} onChange={(v) => change({ view: v })}
            options={[{ value: "" as const, label: t("host.noView") }, ...VIEWS.map((view) => ({ value: view, label: t(`views.${view}`) }))]} />
        </div>
      </div>

      <fieldset>
        <legend className="text-sm font-semibold text-dark mb-2">{t("host.board")}</legend>
        <div className="space-y-2">
          {BOARD_TYPES.map((board) => (
            <label key={board} className={cn("flex items-start gap-3 border rounded-xl px-3 py-2.5 cursor-pointer",
              offer.board_type === board ? "border-primary bg-primary/5" : "border-gray-200 hover:border-primary/40")}>
              <input type="radio" name="board_type" className="accent-primary mt-1" checked={offer.board_type === board}
                onChange={() => change({ board_type: board })} />
              <span>
                <span className="block text-sm font-semibold text-dark">{t(`boards.${board}.name`)}</span>
                <span className="block text-xs text-gray-500">{t(`boards.${board}.description`)}</span>
              </span>
            </label>
          ))}
        </div>
        <p className="text-xs text-muted mt-2">{t("host.breakfastHint")}</p>
      </fieldset>

      <div>
        <p className="text-sm font-semibold text-dark mb-1">{t("host.inclusions")}</p>
        <p className="text-xs text-muted mb-3">{t("host.inclusionsHint")}</p>
        <InclusionsPicker value={offer.inclusions} onChange={(inclusions) => change({ inclusions })} />
      </div>

      <fieldset>
        <legend className="text-sm font-semibold text-dark mb-2">{t("safety.supervisedBeach")}</legend>
        <div className="flex flex-wrap gap-4">
          {SUPERVISED.map(([answer, value]) => (
            <label key={answer} className="flex items-center gap-2 text-sm text-dark cursor-pointer">
              <input type="radio" name="supervised_beach" className="accent-primary" checked={offer.supervised_beach === value}
                onChange={() => change({ supervised_beach: value })} />
              {t(`safety.answers.${answer}`)}
            </label>
          ))}
        </div>
        <p className="text-xs text-muted mt-2">{t("host.poolHint")}</p>
      </fieldset>

      <label className="block">
        <span className="block text-sm font-semibold text-dark mb-1.5">{t("safety.rules")}</span>
        <textarea value={offer.swimming_rules} maxLength={MAX_SWIMMING_RULES_LENGTH} rows={4}
          onChange={(e) => change({ swimming_rules: e.target.value })} placeholder={t("host.rulesPlaceholder")}
          className="w-full border border-gray-200 rounded-xl px-3 py-2 text-base sm:text-sm text-dark outline-hidden focus:border-primary" />
      </label>

      <p className="text-xs text-muted">{t("host.priceHint")}</p>

      <div className="flex flex-wrap gap-3">
        <button type="submit" disabled={saving}
          className="bg-primary text-white font-bold px-6 py-3 rounded-xl hover:bg-primary-600 disabled:opacity-50">
          {t("host.save")}
        </button>
        {/* A board taken out by the team cannot be deleted by its host (the API refuses: ADR-050) */}
        {saved && !saved.removal && (
          <button type="button" onClick={onRemove} disabled={saving}
            className="border border-gray-200 text-dark font-semibold px-6 py-3 rounded-xl hover:bg-light-muted disabled:opacity-50">
            {t("host.remove")}
          </button>
        )}
      </div>
    </form>
  );
}

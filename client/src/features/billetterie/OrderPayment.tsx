"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { useMutation } from "@tanstack/react-query";
import { Check, CreditCard, Loader2, Lock, Smartphone, Wallet } from "lucide-react";
import { enEuros, providerName, useConfigPaiement, versPagePaiement } from "@/features/paiements";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import type { MoyenPaiement } from "@/types/api/paiement";
import { orderRefusal, startPayment } from "./api";
import type { Order } from "./types";
import styles from "./billetterie.module.css";

const METHODS: { id: MoyenPaiement; label: "mobileMoney" | "carte" | "paypal"; icon: typeof Smartphone }[] = [
  { id: "mobile_money", label: "mobileMoney", icon: Smartphone },
  { id: "carte", label: "carte", icon: CreditCard },
  { id: "paypal", label: "paypal", icon: Wallet },
];

/** The buyer pays on the page of the provider, which sends them back to the order. `onRefresh` reads the order again. */
export default function OrderPayment({ order, onRefresh }: { order: Order; onRefresh: () => void }) {
  const t = useTranslations("evenements.commande");
  const tStay = useTranslations("reservation");
  const tPayment = useTranslations("paiement");
  const { formatFcfa } = useFormat();
  const { data: config, isPending } = useConfigPaiement();
  const [chosen, setChosen] = useState<MoyenPaiement | null>(null);
  const pay = useMutation({
    mutationFn: async (method: MoyenPaiement) => versPagePaiement(await startPayment(order.token, method)),
    // Paid or expired meanwhile: the page says so once the order is read again
    onError: (error) => { if (orderRefusal(error)) onRefresh(); },
  });
  const { reset } = pay;

  // Back from the payment page with the browser's button: the page is shown as it was left
  useEffect(() => {
    const shown = (event: PageTransitionEvent) => { if (event.persisted) { reset(); onRefresh(); } };
    window.addEventListener("pageshow", shown);
    return () => window.removeEventListener("pageshow", shown);
  }, [reset, onRefresh]);

  const methods = METHODS.filter(({ id }) => config?.moyens.includes(id));
  const method = chosen ?? methods[0]?.id;
  // Still true once started: the browser is leaving the page
  const busy = pay.isPending || pay.isSuccess;

  if (isPending) return <p role="status" className={`${styles.glass} flex items-center gap-3 p-6`}><Loader2 className="animate-spin" aria-hidden />{t("chargement")}</p>;
  if (!config?.actif || !method) {
    return (
      <div role="status" className={`${styles.glass} p-6 space-y-2`}>
        <p className="flex items-center gap-3 text-lg font-semibold"><Check aria-hidden />{t("enregistre")}</p>
        <p className={styles.soft}>{t("paiementBientot")}</p>
      </div>
    );
  }
  return (
    <div className="space-y-4">
      {order.payment === "waiting" && (
        <div role="status" className={`${styles.glass} p-6 space-y-2`}>
          <p className="flex items-center gap-3 text-lg font-semibold"><Loader2 className="animate-spin shrink-0" aria-hidden />{t("attente")}</p>
          <p className={styles.soft}>{t("attenteTexte")}</p>
        </div>
      )}
      {order.payment === "failed" && <p role="status" className={styles.error}>{t("echoue")}</p>}
      <fieldset disabled={busy}>
        <legend className="text-xl font-semibold mb-3">{t(order.payment === "waiting" ? "reprendre" : "payerAvec")}</legend>
        <div className="grid gap-3">
          {methods.map(({ id, label, icon: Icon }) => (
            <button key={id} type="button" aria-pressed={method === id} onClick={() => setChosen(id)}
              className={`${styles.card} ${method === id ? styles.selected : ""} flex items-center gap-4 min-h-[64px] px-5 text-left text-lg font-semibold`}>
              <Icon size={24} aria-hidden /><span className="flex-1">{tStay(`moyens.${label}`)}</span>{method === id && <Check aria-hidden />}
            </button>
          ))}
        </div>
      </fieldset>
      <div className={styles.halo}>
        <button type="button" disabled={busy} onClick={() => pay.mutate(method)} className={styles.action}>
          <span>{busy ? tPayment("redirection") : tStay("payer", { montant: method === "paypal" ? enEuros(order.total, config.fcfa_par_euro) : formatFcfa(order.total) })}</span>
        </button>
      </div>
      <p className={`${styles.soft} flex items-center justify-center gap-2 text-sm`}><Lock size={14} aria-hidden />{tPayment("securisePar", { prestataire: providerName(config, method) })}</p>
      {pay.isError && !orderRefusal(pay.error) && <p role="alert" className={styles.error}>{apiErrorMessage(pay.error, tPayment("paiementNonDemarre"))}</p>}
    </div>
  );
}

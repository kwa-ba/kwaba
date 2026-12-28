"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { CreditCard, Lock, Smartphone, Wallet } from "lucide-react";
import type { MoyenPaiement } from "@/types/api/paiement";
import SubPageHeader from "@/components/layout/SubPageHeader";
import { providerName, useConfigPaiement, useOperateursMobileMoney } from "@/features/paiements";

const METHODS: { icon: typeof Smartphone; id: string; method: MoyenPaiement }[] = [
  { icon: Smartphone, id: "mobileMoney", method: "mobile_money" },
  { icon: CreditCard, id: "carte", method: "carte" },
  { icon: Wallet, id: "paypal", method: "paypal" },
];

export default function PaymentMethodsPage() {
  const t = useTranslations("moyensPaiement");
  const operateurs = useOperateursMobileMoney();
  // PayPal only shows if the API offers it (payment methods not open at launch)
  const { data: config } = useConfigPaiement();
  const paypal = config?.moyens.includes("paypal") ?? false;
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 md:py-12">
      <SubPageHeader title={t("titre")} subtitle={t("sousTitre")} />

      <div className="bg-surface rounded-3xl shadow-card p-5 sm:p-8 space-y-4">
        {METHODS.filter((m) => m.id !== "paypal" || paypal).map(({ icon: Icon, id, method }) => (
          <div key={id} className="flex items-center gap-4 p-4 rounded-2xl border border-gray-100">
            <div className="w-12 h-12 rounded-xl bg-primary/10 text-brand flex items-center justify-center shrink-0"><Icon size={22} /></div>
            <div>
              <p className="font-bold text-dark">{t(`moyens.${id}.titre`)}</p>
              <p className="text-sm text-muted">{t(`moyens.${id}.texte`, { operateurs, prestataire: providerName(config, method) })}</p>
            </div>
          </div>
        ))}

        <p className="flex items-start gap-3 text-sm text-gray-600 bg-gray-50 rounded-2xl p-4">
          <Lock size={18} className="text-secondary shrink-0 mt-0.5" />
          <span>
            {t(paypal ? "securitePaypal" : "securite", { prestataire: providerName(config, "mobile_money") })}{" "}
            <Link href="/remboursement" className="text-brand font-semibold hover:underline">{t("enSavoirPlus")}</Link>
          </span>
        </p>
      </div>
    </div>
  );
}

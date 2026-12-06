"use client";

import { useTranslations } from "next-intl";
import SubPageHeader from "@/components/layout/SubPageHeader";
import { ConnectedDevices } from "@/features/users";

export default function ConnectedDevicesPage() {
  const t = useTranslations("appareils");
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 md:py-12">
      <SubPageHeader title={t("titre")} subtitle={t("sousTitre")} />
      <div className="bg-surface rounded-3xl shadow-card p-5 sm:p-8">
        <ConnectedDevices />
      </div>
    </div>
  );
}

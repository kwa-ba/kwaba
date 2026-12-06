"use client";

import { useTranslations } from "next-intl";
import { Monitor, Smartphone } from "lucide-react";
import { useFormat } from "@/lib/format";
import type { ConnectedDevice } from "./api";
import { useConnectedDevices, useSignOutDevice, useSignOutOtherDevices } from "./hooks";
import { deviceName } from "./label";

/**
 * "My devices" (ADR-054 of kwaba): every open session of the account, the current one first, with its last activity.
 * Signing a device out takes effect at its next request.
 */
export default function ConnectedDevices() {
  const t = useTranslations("appareils");
  const { data: devices, isLoading, isError } = useConnectedDevices();
  const signOutOthers = useSignOutOtherDevices();

  if (isLoading) return <p className="text-muted text-sm">{t("chargement")}</p>;
  if (isError || !devices) return <p role="alert" className="text-sm text-red-600">{t("erreur")}</p>;

  const sorted = [...devices].sort((a, b) => Number(b.current) - Number(a.current));
  const others = devices.filter((device) => !device.current);

  return (
    <div className="space-y-6">
      <ul className="divide-y divide-gray-100">
        {sorted.map((device) => <DeviceRow key={device.id} device={device} />)}
      </ul>
      {others.length > 0 && (
        <button
          type="button"
          disabled={signOutOthers.isPending}
          onClick={() => window.confirm(t("toutDeconnecterQuestion", { nombre: others.length })) && signOutOthers.mutate()}
          className="w-full sm:w-auto px-5 py-3 rounded-xl border border-red-200 text-red-700 font-semibold text-sm hover:bg-red-50 disabled:opacity-50"
        >
          {t("toutDeconnecter")}
        </button>
      )}
      {signOutOthers.isError && <p role="alert" className="text-sm text-red-600">{t("erreurDeconnexion")}</p>}
    </div>
  );
}

function DeviceRow({ device }: { device: ConnectedDevice }) {
  const t = useTranslations("appareils");
  const { formatDate } = useFormat();
  const signOut = useSignOutDevice();
  const Icon = device.client === "web" && device.operating_system !== "iOS" && device.operating_system !== "Android" ? Monitor : Smartphone;
  const name = deviceName(device) || t(`inconnu.${device.client}`);
  const lastSeen = formatDate(device.last_seen_at, { dateStyle: "medium", timeStyle: "short" });

  return (
    <li className="flex items-center gap-4 py-4">
      <Icon size={22} className="text-brand shrink-0" aria-hidden />
      <div className="flex-1 min-w-0">
        <p className="font-semibold text-dark truncate">
          {name}
          {device.client !== "web" && <span className="text-muted font-normal"> · {t("application")}</span>}
        </p>
        <p className="text-sm text-muted">
          {device.current ? t("cetAppareil") : t("derniereActivite", { date: lastSeen })}
        </p>
      </div>
      {!device.current && (
        <button
          type="button"
          disabled={signOut.isPending}
          onClick={() => signOut.mutate(device.id)}
          className="shrink-0 px-4 py-2 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:border-red-300 hover:text-red-700 disabled:opacity-50"
          aria-label={t("deconnecterAppareil", { nom: name })}
        >
          {t("deconnecter")}
        </button>
      )}
    </li>
  );
}

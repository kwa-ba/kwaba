import { useLocale, useTranslations } from "next-intl";
import type { Wallet } from "./entrance/types";
import { walletsFor } from "./wallets";
import styles from "./billetterie.module.css";

/** Official buttons of Apple and Google, never redrawn (public/brand/wallet). Only drawn in the browser. */
export default function WalletButtons({ wallets, token, changed }: { wallets: Wallet[]; token: string; changed: boolean }) {
  const t = useTranslations("evenements.billet");
  const locale = useLocale();
  const shown = walletsFor(wallets, navigator.userAgent);
  if (shown.length === 0) return null;
  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-center gap-4">
        {shown.map((wallet) => (
          // A plain link: the phone opens the file or the page of Google by itself
          <a key={wallet} href={`/api/proxy/v1/billetterie/tickets/${token}/wallet/${wallet}?lang=${locale}`} rel="noreferrer" className="rounded-full">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`/brand/wallet/${wallet}-${locale}.svg`} alt={t(`${wallet}Wallet`)} className="h-[55px] w-auto" />
          </a>
        ))}
      </div>
      {changed && <p className={`${styles.soft} text-center text-sm`}>{t("walletAncien")}</p>}
    </div>
  );
}

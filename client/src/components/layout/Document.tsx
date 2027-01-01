import type { Metadata } from "next";
import localFont from "next/font/local";
import "@/app/globals.css";
import Providers from "@/providers/Providers";
import ConsentProvider from "@/providers/ConsentProvider";
import AuthProvider from "@/providers/AuthProvider";
import ExpiredDataPurge from "@/providers/ExpiredDataPurge";
import PublicConfigProvider from "@/providers/PublicConfigProvider";
import { lireConfigPublique } from "@/lib/public-config";
import ThemeProvider from "@/providers/ThemeProvider";
import SynchroLangue from "@/components/layout/SynchroLangue";
import { DeviseProvider } from "@/components/layout/Devise";
import ThemedToaster from "@/components/layout/ThemedToaster";
import { headers } from "next/headers";
import { NextIntlClientProvider } from "next-intl";
import { getMessages, getTranslations } from "next-intl/server";
import type { Langue } from "@/i18n/routing";
import { IMAGE_PARTAGE, SITE_URL } from "@/lib/seo";

// Variable fonts, latin subset, kept in the repository (licences next to the files): the image build no longer
// downloads them from Google Fonts, whose answers made it fail at random
const montserrat = localFont({
  src: "../../fonts/montserrat-latin-wght-normal.woff2",
  weight: "100 900",
  variable: "--font-montserrat",
});

const inter = localFont({
  src: "../../fonts/inter-latin-wght-normal.woff2",
  weight: "100 900",
  variable: "--font-inter",
});

/**
 * Default values of all pages. No canonical URL nor language versions here: they are specific to each page
 * (lib/seo.ts), otherwise every page would declare itself a variant of the home page.
 */
export async function metadataDuSite(locale: Langue): Promise<Metadata> {
  const t = await getTranslations({ locale, namespace: "meta" });
  const titre = t("titre");
  return {
    metadataBase: new URL(SITE_URL),
    title: { default: titre, template: "%s · Kwa-Ba" },
    description: t("description"),
    applicationName: "Kwa-Ba",
    openGraph: {
      type: "website",
      locale: locale === "en" ? "en_GB" : "fr_FR",
      alternateLocale: locale === "en" ? "fr_FR" : "en_GB",
      siteName: "Kwa-Ba",
      title: titre,
      description: t("description"),
      images: [{ url: IMAGE_PARTAGE, width: 1200, height: 630, alt: t("slogan") }],
    },
    twitter: { card: "summary_large_image", title: titre, description: t("description"), images: [IMAGE_PARTAGE] },
    icons: { apple: "/brand/kwaba-icone-180.png" },
  };
}

/**
 * Full HTML page (fonts, providers, skip link) in a given language.
 * Rendered by app/[locale]/layout.tsx: changing the language rebuilds the whole tree,
 * texts of the client components included.
 *
 * Reading the headers makes every page rendered on request: a page generated at build time could not carry the nonce of
 * the response (proxy.ts), and the browser would block its scripts.
 */
export default async function Document({ locale, children }: { locale: Langue; children: React.ReactNode }) {
  const nonce = (await headers()).get("x-nonce") ?? undefined;
  const t = await getTranslations({ locale, namespace: "commun" });
  const messages = await getMessages({ locale });
  return (
    <html lang={locale} data-scroll-behavior="smooth" suppressHydrationWarning>
      <body className={`${montserrat.variable} ${inter.variable} font-body`}>
        <NextIntlClientProvider locale={locale} messages={messages}>
        <PublicConfigProvider value={lireConfigPublique()}>
        <SynchroLangue />
        <ExpiredDataPurge />
        <ThemeProvider nonce={nonce}>
          <AuthProvider>
            <Providers>
              <ConsentProvider>
              {/* Skip link: first element reached with the keyboard */}
              <a href="#contenu" className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-200 focus:px-4 focus:py-3 focus:rounded-xl focus:bg-dark focus:text-inverse focus:font-bold">
                {t("allerAuContenu")}
              </a>
              <DeviseProvider>{children}</DeviseProvider>
              <ThemedToaster />
              </ConsentProvider>
            </Providers>
          </AuthProvider>
        </ThemeProvider>
        </PublicConfigProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}

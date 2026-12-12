import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { langueDe } from "@/lib/seo";

/** Driver's sign-up wizard: its own title, never indexed. */
export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const t = await getTranslations({ locale: langueDe((await params).locale), namespace: "assistantChauffeur" });
  return {
    title: t("meta"),
    alternates: { canonical: null, languages: {} },
    robots: { index: false, follow: false },
  };
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}

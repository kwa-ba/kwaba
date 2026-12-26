import type { Metadata } from "next";
import Document, { metadataDuSite } from "@/components/layout/Document";

// Phones of the reception of an event (ADR-073): in French, without an account, never indexed. The address is a secret.
export async function generateMetadata(): Promise<Metadata> {
  return { ...(await metadataDuSite("fr")), title: "Entrée · Kwa-Ba", robots: { index: false, follow: false }, referrer: "no-referrer" };
}

export default function EntranceLayout({ children }: { children: React.ReactNode }) {
  return <Document locale="fr"><main id="contenu" tabIndex={-1} className="min-h-dvh bg-canvas outline-hidden">{children}</main></Document>;
}

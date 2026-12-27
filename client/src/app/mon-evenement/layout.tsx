import type { Metadata } from "next";
import Document, { metadataDuSite } from "@/components/layout/Document";

// Page of the host of a private event (ADR-076): in French, without an account, never indexed. The address is a secret.
export async function generateMetadata(): Promise<Metadata> {
  return { ...(await metadataDuSite("fr")), title: "Mon événement · Kwa-Ba", robots: { index: false, follow: false }, referrer: "no-referrer" };
}

export default function HostLayout({ children }: { children: React.ReactNode }) {
  return <Document locale="fr"><main id="contenu" tabIndex={-1} className="min-h-dvh bg-canvas outline-hidden">{children}</main></Document>;
}

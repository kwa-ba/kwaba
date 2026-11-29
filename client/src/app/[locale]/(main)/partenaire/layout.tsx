import { metadataTraduite } from "@/lib/seo";

/** Public page « Devenir partenaire » (T-H12): a home, a car or the wheel. */
export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }) {
  return metadataTraduite(params, "devenirPartenaire", "/partenaire");
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}

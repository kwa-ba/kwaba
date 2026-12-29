import type { Metadata } from "next";
import { CeNEtaitPasMoi } from "@/features/auth";

// The address is a secret link: no other site receives it
export const metadata: Metadata = { referrer: "no-referrer" };

export default async function NotMePage({ params }: { params: Promise<{ jeton: string }> }) {
  const { jeton } = await params;
  return <CeNEtaitPasMoi jeton={jeton} />;
}

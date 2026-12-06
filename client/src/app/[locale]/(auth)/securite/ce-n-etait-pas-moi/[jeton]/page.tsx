import { CeNEtaitPasMoi } from "@/features/auth";

export default async function NotMePage({ params }: { params: Promise<{ jeton: string }> }) {
  const { jeton } = await params;
  return <CeNEtaitPasMoi jeton={jeton} />;
}

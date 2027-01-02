import PublishedLegalPage, { legalPageMetadata } from "../_legal/PublishedLegalPage";

export const generateMetadata = ({ params }: { params: Promise<{ locale: string }> }) => legalPageMetadata("privacy_policy", params);

export default function Page() {
  return <PublishedLegalPage code="privacy_policy" />;
}

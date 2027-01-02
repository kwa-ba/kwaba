import PublishedLegalPage, { legalPageMetadata } from "../_legal/PublishedLegalPage";

export const generateMetadata = ({ params }: { params: Promise<{ locale: string }> }) => legalPageMetadata("legal_notice", params);

export default function Page() {
  return <PublishedLegalPage code="legal_notice" />;
}

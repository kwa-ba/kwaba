import { EstablishmentTermsPlaceholder } from "@/features/evasion";
import PublishedLegalPage, { legalPageMetadata } from "../_legal/PublishedLegalPage";

export const generateMetadata = ({ params }: { params: Promise<{ locale: string }> }) => legalPageMetadata("terms_of_sale", params);

export default function Page() {
  return (
    <>
      <PublishedLegalPage code="terms_of_sale" />
      <EstablishmentTermsPlaceholder />
    </>
  );
}

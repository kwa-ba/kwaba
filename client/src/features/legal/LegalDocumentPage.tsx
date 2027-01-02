import { useTranslations } from "next-intl";
import { Info } from "lucide-react";
import LegalPage, { VersionFrancaiseFaitFoi, type SectionLegale } from "@/components/legal/LegalPage";
import { useFormat } from "@/lib/format";
import LegalBlocks, { headingId, plainText } from "./LegalBlocks";
import { withoutItemsAbout } from "./hiddenItems";
import type { Block, LegalVariables, PublicLegalDocument } from "./types";

/** A legal document published from the back-office (ADR-067), in the layout of the other legal pages. */
export default function LegalDocumentPage({ title, document, variables, emptyVariables = [], upcomingNote }: {
  title: string;
  document: PublicLegalDocument;
  variables: LegalVariables;
  /** Variables without value yet: the list items about them are hidden. */
  emptyVariables?: string[];
  /** What an announced version means for the customer, under the summary of its changes. */
  upcomingNote?: string;
}) {
  const t = useTranslations("legal");
  const { formatDate } = useFormat();
  const { intro, sections } = splitIntoArticles(withoutItemsAbout(document.blocks, emptyVariables));
  const upcoming = document.upcoming;
  return (
    <LegalPage
      titre={title}
      miseAJour={formatDate(document.effective_on)}
      intro={
        <>
          <p className="text-sm text-gray-600">{t("versionEnVigueur", { number: document.number, date: formatDate(document.effective_on) })}</p>
          {upcoming && (
            <div role="note" className="flex gap-3 rounded-2xl border border-primary/20 bg-primary/5 p-4 text-sm">
              <Info size={18} className="shrink-0 mt-0.5 text-brand" aria-hidden />
              <div className="space-y-1">
                <p className="font-semibold text-dark">{t("nouvelleVersion", { date: formatDate(upcoming.effective_on) })}</p>
                <p>{t("ceQuiChange")} {upcoming.change_summary}</p>
                {upcomingNote && <p className="text-gray-600">{upcomingNote}</p>}
              </div>
            </div>
          )}
          {document.language === "en" && <VersionFrancaiseFaitFoi />}
          <LegalBlocks blocks={intro} variables={variables} />
        </>
      }
      sections={sections.map((article, i): SectionLegale => ({
        id: headingId(article.heading, i),
        titre: plainText(article.heading.content),
        numero: "",
        contenu: <LegalBlocks blocks={article.blocks} variables={variables} />,
      }))}
    />
  );
}

type Heading = Extract<Block, { type: "heading" }>;

/** Text before the first article title, then one section per article ("##"). */
function splitIntoArticles(blocks: Block[]) {
  const intro: Block[] = [];
  const sections: { heading: Heading; blocks: Block[] }[] = [];
  for (const block of blocks) {
    if (block.type === "heading" && block.level === 2) sections.push({ heading: block, blocks: [] });
    else (sections.at(-1)?.blocks ?? intro).push(block);
  }
  return { intro, sections };
}

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { LegalDocumentScreen } from "../types";
import HowItWorks from "./HowItWorks";
import PublishPanel from "./PublishPanel";

vi.mock("@/components/backoffice/Panneau", () => ({
  default: ({ children }: { children: React.ReactNode }) => <form>{children}</form>,
  Champ: ({ label, aide, children }: { label: string; aide?: string; children: React.ReactNode }) => <label>{label}{aide}{children}</label>,
  Saisie: () => <input />,
  erreursApi: () => ({}),
}));

const screen = (fields: Partial<LegalDocumentScreen>) => ({
  document: "terms_of_use", title: "Conditions générales d'utilisation", notice_article: "CGU art. 14.2", acceptance_note: "Chaque compte garde la version.",
  notice_days: 30, notice_recipients: 12, earliest_effective_date: "2027-02-01", upcoming: null, ...fields,
}) as LegalDocumentScreen;
const legalNotice = screen({ document: "legal_notice", title: "Mentions légales", notice_article: null, acceptance_note: "" });

function html(element: React.ReactNode) {
  return renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}>{element}</QueryClientProvider>);
}

describe("rules of each legal document in the back-office", () => {
  it("announces an important change with the article of the document", () => {
    const panel = html(<PublishPanel screen={screen({})} open onClose={() => {}} />);
    expect(panel).toContain("Modification importante");
    expect(panel).toContain("CGU art. 14.2");
    expect(panel).toContain("Chaque compte garde la version.");
    expect(html(<HowItWorks screen={screen({})} />)).toContain("30 jours");
  });

  it("publishes the legal notice at once, without notice nor choice", () => {
    const panel = html(<PublishPanel screen={legalNotice} open onClose={() => {}} />);
    expect(panel).not.toContain("Modification importante");
    expect(panel).not.toContain("entrée en vigueur");
    expect(panel).toContain("applique dès maintenant");
    expect(html(<HowItWorks screen={legalNotice} />)).toContain("sans préavis ni email");
  });
});

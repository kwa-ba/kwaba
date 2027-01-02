/** Text of a legal document, parsed by the server (server/apps/legal/markup.py, ADR-067): never HTML. */
export type Inline =
  | { type: "text"; value: string }
  | { type: "bold"; content: Inline[] }
  | { type: "link"; href: string; content: Inline[] }
  | { type: "variable"; name: string };

export type Block =
  | { type: "heading"; level: 2 | 3; anchor: string | null; content: Inline[] }
  | { type: "paragraph"; content: Inline[] }
  | { type: "list"; items: Inline[][] }
  | { type: "table"; header: Inline[][] | null; rows: Inline[][][] }
  | { type: "variable"; name: string };

/** Value of each variable on the page that shows the text: a rate, a company number, a table. */
export type LegalVariables = Record<string, React.ReactNode>;

/** Back-office preview: the real tables of the text, given by the page (a feature does not import another one). */
export type PreviewTables = (language: "fr" | "en") => LegalVariables;

export type LegalDocumentCode = "terms_of_sale" | "terms_of_use" | "privacy_policy" | "legal_notice";

export interface ListedLegalDocument {
  document: LegalDocumentCode;
  title: string;
}

export interface PublicLegalDocument {
  number: number;
  effective_on: string;
  language: "fr" | "en";
  blocks: Block[];
  headings: Extract<Block, { type: "heading" }>[];
  upcoming: { number: number; effective_on: string; change_summary: string } | null;
}

export interface NoticeProgress {
  total: number;
  sent: number;
  failed: number;
}

export interface VersionSummary {
  id: string;
  number: number | null;
  status: "draft" | "published";
  minor: boolean;
  effective_on: string | null;
  published_at: string | null;
  published_by: string;
  change_summary_fr: string;
  change_summary_en: string;
  notices: NoticeProgress | null;
}

export interface FullVersion extends VersionSummary {
  body_fr: string;
  body_en: string;
  updated_at: string;
  updated_by: string;
  /** What prevents publishing, by field (body_fr, body_en). */
  problems: Record<string, string[]>;
}

export interface LegalDocumentScreen {
  document: LegalDocumentCode;
  title: string;
  page_path: string;
  can_edit: boolean;
  /** Article that imposes the notice and the email; null: every version applies at once, without email. */
  notice_article: string | null;
  /** Where the version accepted by the customers is kept; empty: nobody accepts the document. */
  acceptance_note: string;
  notice_days: number;
  /** Accounts an important change would reach by email (travellers and hosts). */
  notice_recipients: number;
  earliest_effective_date: string;
  variables: { inline: Record<string, string>; block: Record<string, string> };
  cited_articles: Record<string, string>;
  in_force: VersionSummary | null;
  upcoming: VersionSummary | null;
  draft: FullVersion | null;
  history: VersionSummary[];
}

export interface DraftTexts {
  body_fr?: string;
  body_en?: string;
  change_summary_fr?: string;
  change_summary_en?: string;
}

export interface Preview {
  blocks: Block[];
  errors: string[];
}

import { renderToStaticMarkup } from "react-dom/server";
import { NextIntlClientProvider } from "next-intl";
import { expect, it, vi } from "vitest";
import messages from "../../../messages/fr.json";
import DirectDepositNotice from "./DirectDepositNotice";

vi.mock("./paiement", () => ({ useConfigPaiement: () => ({ data: { direct_deposit: { return_hours: 48 } } }) }));
vi.mock("@/lib/format", () => ({ useFormat: () => ({ formatPrice: (n: number) => `${n} F` }) }));
vi.mock("@/i18n/navigation", () => ({ Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a> }));

const render = (amount?: number) => renderToStaticMarkup(
  <NextIntlClientProvider locale="fr" messages={messages} timeZone="Africa/Lome"><DirectDepositNotice amount={amount} /></NextIntlClientProvider>);

it("says the deposit goes to the host, out of the total, and when it comes back", () => {
  const html = render(12000);
  expect(html).toContain("12000 F");
  expect(html).toContain("contre reçu");
  expect(html).toContain("pas comprise dans le total");
  expect(html).toContain("48 heures");
});

it("shows nothing for a stay without deposit", () => {
  expect(render(0)).toBe("");
  expect(render()).toBe("");
});

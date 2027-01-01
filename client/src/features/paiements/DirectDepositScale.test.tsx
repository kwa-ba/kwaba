import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import DirectDepositScale from "./DirectDepositScale";

const scale = {
  rate_proposed: 10, rate_max: 40, minimum: 5000, rounding: 500, ceiling_nights: 1, ceiling: 50000,
  return_hours: 48, host_claim_hours: 48, customer_reply_hours: 72, contest_days: 7,
};
const config = vi.hoisted(() => ({ data: undefined as unknown }));
vi.mock("./paiement", () => ({ useConfigPaiement: () => config }));
vi.mock("@/lib/format", () => ({ useFormat: () => ({ formatPrice: (n: number) => `${n} F` }) }));

const render = (language: "fr" | "en", changes = {}) => {
  config.data = { direct_deposit: { ...scale, ...changes } };
  return renderToStaticMarkup(<DirectDepositScale language={language} />);
};

describe("DirectDepositScale", () => {
  it("says the host gives the deposit back, and nothing of the former model", () => {
    const html = render("fr");
    expect(html).toContain("au départ, au plus tard sous 48 heures");
    expect(html).toContain("50000 F");
    expect(html).toContain("prix d&#x27;une nuit");
    expect(html).not.toMatch(/renforcée|restituée? par Kwa-Ba/i);
  });

  it("hides the cap in nights when it is set to 0", () => {
    expect(render("fr", { ceiling_nights: 0 })).not.toContain("Plafond selon le prix des nuits");
  });

  it("exists in English", () => {
    expect(render("en")).toContain("at departure, within 48 hours at the latest");
  });
});

import { renderToStaticMarkup } from "react-dom/server";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";
import type { DepositOption } from "@/types/api/models";
import messages from "../../../messages/fr.json";
import DepositSettings from "./DepositSettings";

const rules = { rate_max: 40, rate_proposed: 10, rate_warning: 20, minimum: 5000, ceiling: 150000, rounding: 500, guarantee_multiple: 5 };
const scale = {
  rate_proposed: 10, rate_max: 40, minimum: 5000, rounding: 500, ceiling_nights: 1, ceiling: 50000,
  return_hours: 48, host_claim_hours: 48, customer_reply_hours: 72, contest_days: 7,
};
const open = vi.hoisted(() => ({ guarantee_open: true, escrow_open: false, direct_open: false }));
vi.mock("@/features/paiements", () => ({ useConfigPaiement: () => ({ data: { deposit: { ...rules, ...open }, direct_deposit: scale } }) }));
vi.mock("@/lib/format", () => ({ useFormat: () => ({ formatFcfa: (n: number) => `${n} F` }) }));

const render = (option: DepositOption, newTerms: boolean) => {
  Object.assign(open, { guarantee_open: !newTerms, direct_open: newTerms });
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="fr" messages={messages} timeZone="Africa/Lome">
      <DepositSettings value={{ option, rate: "20", fee: "5000" }} onChange={() => {}} nightPrice={20000} inputClass="" />
    </NextIntlClientProvider>);
};

describe("DepositSettings", () => {
  it("offers the guarantee and not the direct deposit under the former terms", () => {
    const html = render("none", false);
    expect(html).toContain("Garantie Kwa-Ba renforcée");
    expect(html).not.toContain("Caution remise à l&#x27;hôte");
  });

  it("offers the direct deposit alone under the new terms, with its real amounts", () => {
    const html = render("direct", true);
    expect(html).not.toContain("Garantie Kwa-Ba renforcée");
    expect(html).toContain("8000 F");
    expect(html).toContain("20000 F");
    expect(html).toContain("prix d’une nuit, ni plus de 50000 F");
  });

  it("asks a host still on the guarantee to choose another option", () => {
    expect(render("enhanced_guarantee", true)).toContain("plus proposée");
  });
});

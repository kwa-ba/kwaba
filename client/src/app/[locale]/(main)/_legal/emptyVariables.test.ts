import { describe, expect, it } from "vitest";
import type { ReglagesSite } from "@/lib/modules";
import { emptyVariables } from "./emptyVariables";

const settings = (ipdcp: string, phone?: string) => ({
  mentions: { rccm: "", nif: "", commerce_electronique: "CE-1", ipdcp }, contact_whatsapp: phone,
}) as ReglagesSite;

describe("emptyVariables", () => {
  it("lists the optional numbers not known yet, never the RCCM nor the NIF", () => {
    expect(emptyVariables(settings(""))).toEqual(["company.ipdcp", "company.phone"]);
    expect(emptyVariables(settings("D-1", "+22890000000"))).toEqual([]);
  });

  it("hides nothing when the settings cannot be read", () => {
    expect(emptyVariables(null)).toEqual([]);
  });
});

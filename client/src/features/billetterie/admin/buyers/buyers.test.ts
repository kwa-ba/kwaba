import { describe, expect, it } from "vitest";
import { type Buyer, sendingLabel, whatsappAddress } from "./buyers";

const buyer = { phone: "+22890123456", link: "secret", language: "fr", valid: true, sending: "sent" } as Buyer;

describe("buyers of an event", () => {
  it("writes to the buyer in their language, with the link of the order", () => {
    const french = decodeURIComponent(whatsappAddress(buyer, "Soirée", "https://kwa-ba.test"));
    expect(french).toContain("https://wa.me/22890123456?text=Bonjour");
    expect(french).toContain("https://kwa-ba.test/evenements/commande/secret\n");
    expect(decodeURIComponent(whatsappAddress({ ...buyer, language: "en" }, "Soirée", "https://kwa-ba.test"))).toContain("https://kwa-ba.test/en/evenements/commande/secret");
  });

  it("says first that the tickets are cancelled", () => {
    expect(sendingLabel({ ...buyer, valid: false }).text).toBe("Billets annulés");
    expect(sendingLabel({ ...buyer, sending: "failed" }).tone).toBe("rouge");
  });
});

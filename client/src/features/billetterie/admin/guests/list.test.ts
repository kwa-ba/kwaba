import { describe, expect, it } from "vitest";
import { answerLabel, followUp, shownHouseholds, toCall, whatsappAddress } from "./list";
import type { Household } from "./types";

const household = (values: Partial<Household> = {}): Household => ({
  id: "1", name: "Famille Mensah", places: 4, moments: ["r"], phone: "+22890123456", no_smartphone: false, helper_name: "", helper_phone: "",
  note: "", link: "abc", sent_at: null, reminded_at: null, coming: null, people: 0, children: 0, answered_at: null, answered_how: "", call_asked_at: null, honour: false, title: "", table: null, ...values,
});

describe("guest list", () => {
  it("finds a name without its accents, and filters", () => {
    const list = [household(), household({ name: "Dédé Adjavon", no_smartphone: true }), household({ name: "Yao", coming: [] })];
    expect(shownHouseholds(list, "all", "dede adj").map((h) => h.name)).toEqual(["Dédé Adjavon"]);
    expect(shownHouseholds(list, "waiting", "")).toHaveLength(2);
    expect(shownHouseholds(list, "out", "").map((h) => h.name)).toEqual(["Yao"]);
    expect(toCall(list)).toBe(1);
    expect(toCall([household({ no_smartphone: true, helper_phone: "+22890000000" })])).toBe(0);
    expect(toCall([household({ call_asked_at: "2027-05-03T10:00:00Z" })])).toBe(1);
  });

  it("expects a guest of honour without an answer", () => {
    const chief = household({ honour: true, no_smartphone: true });
    expect(shownHouseholds([chief], "waiting", "")).toHaveLength(0);
    expect(toCall([chief])).toBe(0);
    expect(answerLabel(chief)).toEqual({ tone: "vert", text: "4 attendus" });
    expect(followUp(chief)).toBe("Reçu par le protocole");
  });

  it("tells the answer and where it comes from", () => {
    expect(answerLabel(household({ coming: ["r"], people: 1 })).text).toBe("1 confirmé");
    expect(answerLabel(household({ coming: [], places: 1 })).text).toBe("Ne vient pas");
    expect(followUp(household())).toBe("Pas encore envoyée");
    expect(followUp(household({ sent_at: "2027-05-03T10:00:00Z" }))).toBe("Envoyée le 3 mai");
    expect(followUp(household({ coming: ["r"], answered_how: "helper", helper_name: "Efua" }))).toBe("Par Efua, personne de confiance");
  });

  it("writes to the person who receives the invitation", () => {
    const direct = new URL(whatsappAddress(household(), "Mariage d'Awa & Koffi", "2027-05-22T23:59:00Z", "https://kwa-ba.com"));
    expect(direct.pathname).toBe("/22890123456");
    const text = direct.searchParams.get("text")!;
    expect(text).toContain("Mariage d'Awa & Koffi");
    expect(text).toContain("avant le 22 mai");
    expect(text).toContain("https://kwa-ba.com/invitation/abc");
    const helped = new URL(whatsappAddress(household({ helper_name: "Efua", helper_phone: "+33612345678" }), "Mariage", null, "https://kwa-ba.com"));
    expect(helped.pathname).toBe("/33612345678");
    expect(helped.searchParams.get("text")).toContain("Bonjour Efua");
    expect(new URL(whatsappAddress(household(), "Mariage", null, "https://kwa-ba.com", true)).searchParams.get("text")).toContain("/invitation/abc?ecouter=1");
    expect(whatsappAddress(household({ phone: "" }), "Mariage", null, "https://kwa-ba.com")).toMatch(/^https:\/\/wa\.me\/\?text=/);
  });
});

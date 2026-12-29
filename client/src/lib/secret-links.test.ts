import { describe, expect, it } from "vitest";
import { dynamicPages } from "./dynamic-pages.testing";
import { withoutSecret } from "./secret-links";

const SECRET_PARAMETER = /\[(?:token|jeton|link|code)\]/;
const secretPages = dynamicPages().filter((page) => SECRET_PARAMETER.test(page));

describe("withoutSecret", () => {
  it("finds the secret pages, whatever their part of the site", () => {
    expect(secretPages).toEqual(expect.arrayContaining(["/contrat/[jeton]", "/securite/ce-n-etait-pas-moi/[jeton]", "/entree/poste/[token]"]));
  });

  it.each(secretPages)("hides the secret of %s", (page) => {
    const path = page.replace(SECRET_PARAMETER, "s3cret");
    expect(withoutSecret(path)).not.toContain("s3cret");
    expect(withoutSecret(`https://kwa-ba.com/en${path}`)).not.toContain("s3cret");
  });

  it("hides the secret of the API routes, and keeps what follows", () => {
    expect(withoutSecret("https://kwa-ba.com/api/proxy/v1/billetterie/entry/links/s3cret/open/"))
      .toBe("https://kwa-ba.com/api/proxy/v1/billetterie/entry/links/***/open/");
  });

  it.each(["https://kwa-ba.com/", "https://kwa-ba.com/hebergements/12", "/evenements", "/evenements/12", "inline"])("leaves %s as it is", (address) => {
    expect(withoutSecret(address)).toBe(address);
  });
});
